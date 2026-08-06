#!/usr/bin/env python3
"""
Headless batch runner for the slide pipeline -- no web UI, no clicking.

This is the entrypoint an agent, a cron job, an AWS Step Function, or a
plain shell script can call. It reads lesson files, generates slide JSON
via whatever model backend is configured (see providers.py), composes the
PowerPoint decks with the deterministic engine, audits them, and writes
the results out.

INPUT can be:
  * a local folder of lesson files (--input ./lessons ...), or
  * an S3 prefix (--input s3://bucket/lessons/ ...), or
  * a manifest JSON listing files with their subject+unit (--manifest ...)

OUTPUT (--output) is a local folder or an S3 prefix. Each deck plus a
run_report.json (per-file status + audit findings) is written there.

Subject/unit can be given globally (--subject it --unit 2) or per-file in
a manifest. Files whose name can't be mapped to a subject are skipped and
reported -- one bad file never sinks the batch.

Examples:
  # simplest: a folder, one subject, Anthropic backend (default)
  python run_batch.py --input ./lessons --subject it --unit 2 --output ./decks

  # AWS: read from S3, generate on Bedrock, write decks back to S3
  DECK_MODEL_BACKEND=bedrock DECK_MODEL=anthropic.claude-3-5-sonnet-20241022-v2:0 \
  python run_batch.py --input s3://moe-lessons/it/ --subject it --unit 2 \
                      --output s3://moe-decks/it/

  # self-hosted GPU model behind an OpenAI-compatible endpoint
  DECK_MODEL_BACKEND=openai DECK_OPENAI_BASE_URL=http://gpu:8000/v1 \
  DECK_MODEL=llama-3.3-70b python run_batch.py --manifest run.json --output ./decks

Exit code is 0 if at least one deck was produced, 1 otherwise.
"""
import argparse
import importlib.util
import json
import os
import sys
import tempfile
import time
from pathlib import Path

# pipeline modules
sys.path.insert(0, str(Path(__file__).resolve().parent))
import app as pipeline           # reuse extract_text, schema loading, compose  # noqa: E402
from providers import get_provider  # noqa: E402


# ----------------------------------------------------------------------
# tiny S3 helpers (only imported/used when an s3:// path is given)
# ----------------------------------------------------------------------
def _is_s3(p):
    return str(p).startswith("s3://")


def _s3_split(uri):
    rest = uri[len("s3://"):]
    bucket, _, key = rest.partition("/")
    return bucket, key


def _download_inputs(src, workdir):
    """Return a list of local file paths for every lesson file in src."""
    if _is_s3(src):
        import boto3
        s3 = boto3.client("s3")
        bucket, prefix = _s3_split(src.rstrip("/") + "/")
        local = []
        token = None
        while True:
            kw = {"Bucket": bucket, "Prefix": prefix}
            if token:
                kw["ContinuationToken"] = token
            resp = s3.list_objects_v2(**kw)
            for obj in resp.get("Contents", []):
                key = obj["Key"]
                if key.endswith("/"):
                    continue
                dest = Path(workdir) / Path(key).name
                s3.download_file(bucket, key, str(dest))
                local.append(dest)
            if not resp.get("IsTruncated"):
                break
            token = resp.get("NextContinuationToken")
        return local
    return [p for p in Path(src).iterdir()
            if p.suffix.lower() in (".docx", ".pdf", ".txt")]


def _upload_output(local_path, dest):
    """Copy one produced file to dest (local dir or s3:// prefix)."""
    if _is_s3(dest):
        import boto3
        s3 = boto3.client("s3")
        bucket, prefix = _s3_split(dest.rstrip("/") + "/")
        s3.upload_file(str(local_path), bucket, prefix + Path(local_path).name)
        return f"{dest.rstrip('/')}/{Path(local_path).name}"
    outdir = Path(dest)
    outdir.mkdir(parents=True, exist_ok=True)
    target = outdir / Path(local_path).name
    if Path(local_path) != target:
        target.write_bytes(Path(local_path).read_bytes())
    return str(target)


# ----------------------------------------------------------------------
def _build_jobs(files, default_subject, default_unit, manifest):
    """Resolve each input file to (subject, unit) and read its text.
    Returns (jobs, read_failures). jobs feed the model; each carries the
    deck_id so we can compose the right template afterwards."""
    per_file = {}
    if manifest:
        for entry in manifest.get("files", []):
            per_file[entry["filename"]] = (entry.get("subject", default_subject),
                                           str(entry.get("unit", default_unit)))

    jobs, meta, failures, used = [], {}, [], set()
    for fp in files:
        subject, unit = per_file.get(fp.name, (default_subject, default_unit))
        if not subject:
            failures.append(f"{fp.name} (no subject given)")
            continue
        try:
            text = pipeline.strip_sims_interactive(
                pipeline.extract_text(fp)).strip()
            if not text:
                raise ValueError("no readable text")
            schema = pipeline.schema_for(subject)  # see app.py helper
            deck_id = pipeline.make_deck_id(fp.name, subject, unit)
            n = 2
            base = deck_id
            while deck_id in used:
                deck_id = f"{base}-{n}"; n += 1
            used.add(deck_id)
            jobs.append({
                "id": deck_id,
                "system": pipeline.SYSTEM_PROMPT,
                "user": f"SCHEMA:\n{json.dumps(schema, indent=2)}\n\n"
                        f"RAW SOURCE CONTENT:\n{text}",
            })
            meta[deck_id] = {"subject": subject, "unit": unit,
                             "source": fp.name}
        except Exception as e:  # noqa: BLE001
            failures.append(f"{fp.name} (couldn't read: {e})")
    return jobs, meta, failures


def main():
    ap = argparse.ArgumentParser(description="Headless slide-deck batch runner")
    ap.add_argument("--input", help="folder or s3:// prefix of lesson files")
    ap.add_argument("--manifest", help="JSON manifest with per-file subject/unit")
    ap.add_argument("--subject", default=None, help="default subject for all files")
    ap.add_argument("--unit", default="0", help="default unit number")
    ap.add_argument("--output", required=True, help="folder or s3:// prefix for decks")
    ap.add_argument("--image-manifest-url", default=None,
                    help="optional image asset_manifest.json URL")
    args = ap.parse_args()

    if args.image_manifest_url:
        os.environ["DECK_IMAGE_MANIFEST_URL"] = args.image_manifest_url

    manifest = json.load(open(args.manifest)) if args.manifest else None
    src = args.input or (manifest and manifest.get("input"))
    if not src:
        ap.error("provide --input or a manifest with an 'input' field")

    provider = get_provider()
    print(f"[run] backend={provider.name} "
          f"model={os.environ.get('DECK_MODEL','(default)')}", flush=True)

    with tempfile.TemporaryDirectory() as work:
        files = _download_inputs(src, work)
        print(f"[run] {len(files)} input file(s)", flush=True)

        jobs, meta, read_failures = _build_jobs(
            files, args.subject, args.unit, manifest)
        for f in read_failures:
            print(f"[skip] {f}", flush=True)
        if not jobs:
            json.dump({"decks": [], "read_failures": read_failures},
                      open(Path(work) / "run_report.json", "w"), indent=2)
            _upload_output(Path(work) / "run_report.json", args.output)
            print("[run] nothing to generate", flush=True)
            return 1

        print(f"[run] generating {len(jobs)} deck(s)…", flush=True)
        results = provider.generate_batch(
            jobs, progress=lambda s: print(f"[gen] {s}", flush=True))

        report = {"backend": provider.name,
                  "model": os.environ.get("DECK_MODEL", "default"),
                  "decks": [], "read_failures": read_failures}
        made = 0
        for deck_id, res in results.items():
            info = meta[deck_id]
            entry = {"deck_id": deck_id, **info}
            if not res.ok:
                entry["status"] = "generation_failed"
                entry["error"] = res.error
                report["decks"].append(entry)
                continue
            try:
                deck_path = pipeline.compose_deck(
                    deck_id, info["subject"], info["unit"], res.text,
                    out_dir=Path(work))
                findings = pipeline.audit_deck_file(deck_path)
                uploaded = _upload_output(deck_path, args.output)
                entry.update(status="ok", output=uploaded,
                             audit_findings=len(findings))
                made += 1
            except Exception as e:  # noqa: BLE001
                entry.update(status="compose_failed", error=str(e))
            report["decks"].append(entry)

        rp = Path(work) / "run_report.json"
        json.dump(report, open(rp, "w"), indent=2)
        _upload_output(rp, args.output)
        print(f"[run] done: {made}/{len(jobs)} decks composed -> {args.output}",
              flush=True)
        return 0 if made else 1


if __name__ == "__main__":
    sys.exit(main())
