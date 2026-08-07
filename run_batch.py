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

DRY RUN (--dry-run): resolve every job through the REAL offline path
(extract text, pick schema, make deck_id) but STOP before the two spend
points -- it never instantiates a provider (no API key needed) and never
calls generate_batch. Instead it writes a dry_run_report.json that groups
each would-be deck by routing engine (generate+compose vs generate-only
fallback for subjects with no template) and estimates prompt tokens + a
dollar cost, so a 20k-slide batch can be sized and reviewed BEFORE any
live model spend is approved. Exit code 0; produces zero decks and $0 cost.

Examples:
  # size a batch with NO spend and NO key -- prints routing + cost estimate
  python run_batch.py --manifest run.json --output ./plan --dry-run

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


# ----------------------------------------------------------------------
# Dry-run cost model. Prices are USD per 1M tokens (input, output) and are
# advisory only -- they let a 20k-slide batch be sized before spend is
# approved. Update as needed; unknown models fall back to DEFAULT_PRICE.
# ----------------------------------------------------------------------
_PRICE_PER_MTOK = {
    # model substring -> (input_per_1M, output_per_1M) USD
    "claude-sonnet-4-5":            (3.00, 15.00),
    "claude-3-5-sonnet":            (3.00, 15.00),
    "claude-opus":                  (15.00, 75.00),
    "claude-haiku":                 (0.80, 4.00),
    "claude-3-5-haiku":             (0.80, 4.00),
}
_DEFAULT_PRICE = (3.00, 15.00)          # assume Sonnet-class if unknown
_CHARS_PER_TOKEN = 4                    # standard rough estimate
# Batch APIs (Anthropic Message Batches, Bedrock) bill at ~50% of on-demand.
_BATCH_DISCOUNT = 0.5
# Typical OUTPUT size per deck, grounded in the repo's real generated
# artifacts: examples/*/example_content.json measure 845-3,622 tokens
# (mean ~1,922). We bill the mean, NOT DECK_MAX_TOKENS (64k) -- that is the
# max_tokens CEILING, not typical usage, and using it overstates output cost
# ~30x. The report carries the ceiling separately as a worst-case bound.
_TYPICAL_OUTPUT_TOKENS = 2000
# Override for sizing: DECK_DRYRUN_OUTPUT_TOKENS wins if set.


def _price_for(model):
    m = (model or "").lower()
    for key, price in _PRICE_PER_MTOK.items():
        if key in m:
            return price
    return _DEFAULT_PRICE


def _estimate_job_cost(job, model, out_token_budget):
    """(in_tokens, out_tokens, usd) for one resolved job, batch-discounted."""
    prompt_chars = len(job.get("system", "")) + len(job.get("user", ""))
    in_tok = max(1, prompt_chars // _CHARS_PER_TOKEN)
    out_tok = out_token_budget
    in_price, out_price = _price_for(model)
    usd = ((in_tok / 1_000_000) * in_price
           + (out_tok / 1_000_000) * out_price) * _BATCH_DISCOUNT
    return in_tok, out_tok, usd


def _dry_run(jobs, meta, read_failures, out_dest, model,
             out_token_budget, out_token_ceiling=None):
    """Everything run_batch does EXCEPT the two spend points (get_provider,
    generate_batch). Groups would-be decks by routing engine, estimates
    tokens + cost, writes dry_run_report.json. Returns exit code 0.

    out_token_budget is the TYPICAL per-deck output (grounded on real
    artifacts); out_token_ceiling (optional) is the max_tokens worst case,
    reported alongside so the batch's upper cost bound is visible too."""
    # Routing: a subject with a full template/schema/fill entry goes
    # generate+compose; anything else can still be generated but has no
    # template to compose into (this mirrors compose_deck's own gate).
    has_template = set(getattr(pipeline, "SUBJECT_REGISTRY", {}).keys())

    by_routing = {"generate+compose": [], "generate-only (no template)": []}
    by_subject = {}
    totals = {"in_tokens": 0, "out_tokens": 0, "usd": 0.0, "usd_ceiling": 0.0}
    deck_rows = []

    for job in jobs:
        info = meta[job["id"]]
        subject = info["subject"]
        routing = ("generate+compose" if subject in has_template
                   else "generate-only (no template)")
        in_tok, out_tok, usd = _estimate_job_cost(job, model, out_token_budget)
        totals["in_tokens"] += in_tok
        totals["out_tokens"] += out_tok
        totals["usd"] += usd
        if out_token_ceiling:
            _, _, usd_ceil = _estimate_job_cost(job, model, out_token_ceiling)
            totals["usd_ceiling"] += usd_ceil

        row = {"deck_id": job["id"], "subject": subject, "unit": info["unit"],
               "source": info["source"], "routing": routing,
               "est_input_tokens": in_tok, "est_output_tokens": out_tok,
               "est_cost_usd": round(usd, 4),
               "has_capacity_map": bool(
                   getattr(pipeline, "SUBJECT_REGISTRY", {})
                   .get(subject, {}).get("capacity_map"))}
        deck_rows.append(row)
        by_routing[routing].append(job["id"])
        by_subject.setdefault(subject, {"count": 0, "routing": routing,
                                        "est_cost_usd": 0.0})
        by_subject[subject]["count"] += 1
        by_subject[subject]["est_cost_usd"] = round(
            by_subject[subject]["est_cost_usd"] + usd, 4)

    report = {
        "mode": "dry-run",
        "spend": 0,
        "note": "No provider instantiated, no API key required, no model "
                "calls made. Token/cost figures are estimates (chars/4, "
                "batch-discounted) to size the batch before spend approval.",
        "model_assumed": model or "(default: claude-sonnet-4-5)",
        "output_tokens_per_deck_typical": out_token_budget,
        "output_tokens_per_deck_ceiling": out_token_ceiling,
        "totals": {
            "jobs_resolved": len(jobs),
            "read_failures": len(read_failures),
            "generate_and_compose": len(by_routing["generate+compose"]),
            "generate_only_fallback":
                len(by_routing["generate-only (no template)"]),
            "est_input_tokens": totals["in_tokens"],
            "est_output_tokens": totals["out_tokens"],
            "est_total_cost_usd": round(totals["usd"], 2),
            "est_total_cost_usd_worst_case_ceiling":
                round(totals["usd_ceiling"], 2) if out_token_ceiling else None,
        },
        "by_routing": {k: len(v) for k, v in by_routing.items()},
        "by_subject": by_subject,
        "decks": deck_rows,
        "read_failures": read_failures,
    }

    # Write locally (never to s3 in a dry run -- keep it side-effect free
    # beyond one local report file).
    dest = Path(out_dest) if not _is_s3(out_dest) else Path(".")
    dest.mkdir(parents=True, exist_ok=True)
    rp = dest / "dry_run_report.json"
    json.dump(report, open(rp, "w"), indent=2)

    t = report["totals"]
    print(f"[dry-run] {t['jobs_resolved']} job(s) resolved, "
          f"{t['read_failures']} unreadable", flush=True)
    print(f"[dry-run] routing: {t['generate_and_compose']} generate+compose, "
          f"{t['generate_only_fallback']} generate-only (no template)",
          flush=True)
    print(f"[dry-run] est tokens: {t['est_input_tokens']:,} in / "
          f"{t['est_output_tokens']:,} out", flush=True)
    ceil = t.get("est_total_cost_usd_worst_case_ceiling")
    ceil_str = f" (worst-case ceiling ${ceil:.2f})" if ceil else ""
    print(f"[dry-run] est cost: ${t['est_total_cost_usd']:.2f}{ceil_str} "
          f"(batch-discounted, model={report['model_assumed']}, "
          f"~{out_token_budget} out tok/deck)", flush=True)
    print(f"[dry-run] report -> {rp}  |  $0 spent, 0 decks composed",
          flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser(description="Headless slide-deck batch runner")
    ap.add_argument("--input", help="folder or s3:// prefix of lesson files")
    ap.add_argument("--manifest", help="JSON manifest with per-file subject/unit")
    ap.add_argument("--subject", default=None, help="default subject for all files")
    ap.add_argument("--unit", default="0", help="default unit number")
    ap.add_argument("--output", required=True, help="folder or s3:// prefix for decks")
    ap.add_argument("--image-manifest-url", default=None,
                    help="optional image asset_manifest.json URL")
    ap.add_argument("--dry-run", action="store_true",
                    help="resolve jobs + size the batch WITHOUT instantiating "
                         "a provider or calling any model (no key, $0, 0 decks)")
    args = ap.parse_args()

    if args.image_manifest_url:
        os.environ["DECK_IMAGE_MANIFEST_URL"] = args.image_manifest_url

    manifest = json.load(open(args.manifest)) if args.manifest else None
    src = args.input or (manifest and manifest.get("input"))
    if not src:
        ap.error("provide --input or a manifest with an 'input' field")

    # In a dry run we never touch a provider (no key, no client, no spend).
    # The real run instantiates it up front so a misconfig fails fast.
    provider = None
    if not args.dry_run:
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

        if args.dry_run:
            # Same real job-resolution above; stop before any spend and size
            # the batch instead. Report goes to --output locally.
            model = os.environ.get("DECK_MODEL", "claude-sonnet-4-5")
            out_typical = int(os.environ.get("DECK_DRYRUN_OUTPUT_TOKENS",
                                             str(_TYPICAL_OUTPUT_TOKENS)))
            out_ceiling = int(os.environ.get("DECK_MAX_TOKENS", "64000"))
            return _dry_run(jobs, meta, read_failures, args.output,
                            model, out_typical, out_ceiling)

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
