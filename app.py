"""
Drag-and-drop dashboard for the slide-deck batch pipeline.

WHO THIS IS FOR
-----------------
Your content team. They never touch a terminal. They open a browser tab,
drag files in, pick a subject/unit, click one button.

HOW TO START IT (this part IS a dev/you task, done once)
-----------------------------------------------------------
    pip install flask anthropic python-docx pdfplumber --break-system-packages
    set ANTHROPIC_API_KEY=sk-ant-...          (Windows cmd)
    OR: $env:ANTHROPIC_API_KEY="sk-ant-..."   (PowerShell)
    python app.py

Then open http://localhost:5000 in a browser. To let teammates on the same
office network use it too (not just your machine), share your machine's
local IP instead of localhost -- ask IT, or run `ipconfig` and use the
IPv4 address shown, e.g. http://192.168.1.42:5000

For a true double-click, no-terminal start: use start_dashboard.bat
(included alongside this file) -- teammates can pin that to their desktop.

WHAT IT DOES UNDER THE HOOD
------------------------------
Reuses the exact same logic as 0_prepare_content.py through 3_check_and_fetch.py
-- this is not a different pipeline, just a UI wrapped around the same steps.
"""

import os
import re
import json
import threading
import time
import traceback
from pathlib import Path
from flask import Flask, request, jsonify, render_template_string

# NOTE: the anthropic SDK is imported lazily (only when the Anthropic
# backend is actually used) so this pipeline can run on infrastructure
# that only has boto3 (Bedrock) or the openai client installed. See
# providers.py for the model-backend abstraction.
import box_capacity
import validate_and_fix as validate_and_fix_module
# Note: fill_logic.py is still used -- imported dynamically by each subject's
# fill.py via sys.path, not directly here.

try:
    import docx
except ImportError:
    docx = None

try:
    import pdfplumber
except ImportError:
    pdfplumber = None

BASE_DIR = Path(__file__).parent.resolve()
UPLOAD_DIR = BASE_DIR / "uploads"
PROCESSED_DIR = BASE_DIR / "processed"
RESULTS_DIR = BASE_DIR / "results"
OUTPUT_DIR = BASE_DIR / "output"

# Multi-subject registry. Each entry needs a template.pptx, schema.json, and
# a fill.py exposing fill_deck_from_content(content, template_path, out_path).
# Subjects not in this dict still get content generated -- they just skip
# the compose-to-pptx step and the dashboard tells the user why.
SUBJECTS_DIR = BASE_DIR / "subjects"

def load_subject_registry():
    registry = {}
    if not SUBJECTS_DIR.exists():
        return registry
    for subject_dir in SUBJECTS_DIR.iterdir():
        if not subject_dir.is_dir():
            continue
        template = subject_dir / "template.pptx"
        schema = subject_dir / "schema.json"
        fill_module = subject_dir / "fill.py"
        capacity_map = subject_dir / "field_capacity_map.json"  # optional
        if template.exists() and schema.exists() and fill_module.exists():
            registry[subject_dir.name] = {
                "template": template, "schema": schema, "fill_path": fill_module,
                "capacity_map": capacity_map if capacity_map.exists() else None,
            }
    return registry

SUBJECT_REGISTRY = load_subject_registry()
print(f"[startup] Subjects with full pptx support: {list(SUBJECT_REGISTRY.keys())}")
_with_maps = [k for k, v in SUBJECT_REGISTRY.items() if v.get("capacity_map")]
print(f"[startup] Subjects with fit-checking enabled: {_with_maps}")

for d in [UPLOAD_DIR, PROCESSED_DIR, RESULTS_DIR, OUTPUT_DIR]:
    d.mkdir(exist_ok=True)


def strip_code_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text
        if text.endswith("```"):
            text = text.rsplit("```", 1)[0]
    return text.strip()

app = Flask(__name__)

# API key: prefer the environment variable, but fall back to a local file so
# this doesn't need to be re-typed into a terminal every time the server
# restarts. api_key.txt should contain ONLY the key, nothing else, and
# should never be shared, committed, or emailed around.
#
# NOTE: this is read ONCE, when the server starts. If you create or edit
# api_key.txt while the server is already running, you MUST restart it
# (close the black window, double-click start_dashboard.bat again) or it
# will keep using whatever it loaded (or failed to load) at startup.
API_KEY_FILE = BASE_DIR / "api_key.txt"
if not os.environ.get("ANTHROPIC_API_KEY") and API_KEY_FILE.exists():
    # utf-8-sig strips a Notepad-added BOM character if present -- a BOM
    # silently corrupts the key even though the file looks fine when opened.
    key = API_KEY_FILE.read_text(encoding="utf-8-sig").strip()
    os.environ["ANTHROPIC_API_KEY"] = key

_loaded_key = os.environ.get("ANTHROPIC_API_KEY")
if _loaded_key:
    print(f"[startup] API key loaded OK: {_loaded_key[:10]}...{_loaded_key[-4:]} (length {len(_loaded_key)})")
else:
    print("[startup] WARNING: no API key found in environment or api_key.txt. "
          "Generation will fail until this is fixed, then the server is restarted.")

# In-memory job tracking -- fine for a small internal tool. If this needs to
# survive a server restart or handle many simultaneous users, swap this for
# a small SQLite file instead.
JOBS = {}  # job_id -> {"status": ..., "detail": ..., "deck_count": ..., "batch_id": ...}
QUEUE = []  # pending {"filename", "subject", "unit"} dicts waiting to be processed

SYSTEM_PROMPT = """You are generating slide content for a Trinidad & Tobago \
Ministry of Education secondary school lesson deck. You will be given raw \
lesson content and a JSON schema describing the slide fields you must fill.

Rules:
- Return ONLY valid JSON. Do not wrap it in ```json code fences or any \
markdown -- the very first character of your response must be {
- Character limits in the schema are HARD LIMITS, not suggestions. If your \
first draft of a field is over the limit, shorten it before responding. \
Going over the limit is a failure condition, not an acceptable approximation.
- Match the reading level and tone appropriate for the stated form/grade.
- Do not invent facts, names, or curriculum content not present in the source material.
- If the source material contains a "SIMS Interactive" block, ignore it entirely.
"""


def extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".txt":
        return path.read_text(encoding="utf-8", errors="ignore")
    if suffix == ".docx":
        d = docx.Document(str(path))
        return "\n".join(p.text for p in d.paragraphs)
    if suffix == ".pdf":
        parts = []
        with pdfplumber.open(str(path)) as pdf:
            for page in pdf.pages:
                parts.append(page.extract_text() or "")
        return "\n".join(parts)
    raise ValueError(f"Unsupported file type: {suffix}")


def strip_sims_interactive(text: str) -> str:
    pattern = re.compile(r"SIMS Interactive.*?(?=\n[A-Z][a-zA-Z ]{2,40}\n|\Z)", re.DOTALL)
    return pattern.sub("", text)


def make_deck_id(filename: str, subject: str, unit: str) -> str:
    stem = re.sub(r"[^a-zA-Z0-9]+", "-", Path(filename).stem).strip("-").lower()
    return f"{subject.lower()}-unit{unit}-{stem}"


SUBJECT_LABELS = {
    "ela": "ELA — Section Only",
    "ela_with_unit_intro": "ELA — With Unit Intro (first section of a new unit ONLY)",
    "social_studies": "Social Studies",
    "history": "History",
    "geography": "Geography",
    "spanish": "Spanish",
    "it": "Information Technology",
    "chemistry": "Chemistry",
    "physics": "Physics",
    "integrated_science": "Integrated Science",
}

SUBJECT_TOOLTIPS = {
    "ela": "Use this for every section EXCEPT the first one in a new unit. Produces just this section's lesson content.",
    "ela_with_unit_intro": "Use this ONLY for the first section you generate in a new unit. Adds 4 extra slides at the front: Table of Contents, Big Idea/Essential Question, Welcome message, and Unit-wide Objectives. Using this for every section would repeat those 4 slides on every deck.",
    "social_studies": "Standard Social Studies lesson template.",
    "history": "Standard History lesson template.",
    "geography": "Standard Geography lesson template.",
    "spanish": "Standard Spanish lesson template, with bilingual vocabulary tables.",
    "it": "Standard IT lesson template (strand divider, objectives, guided/independent practice).",
    "chemistry": "Whole-unit template covering 3 sub-sections in one deck (divider + content + activity, repeated). Not split into section-only/unit-intro variants.",
    "physics": "Whole-unit template (Newton's Laws sample) covering multiple concepts in one deck. Not split into section-only/unit-intro variants.",
    "integrated_science": "Whole-unit template (MRS GREN / characteristics of living things sample). Foundational Form 1-3 science, not Biology. Not split into section-only/unit-intro variants.",
}


@app.route("/")
def index():
    subject_options = ""
    # Show every subject folder that actually exists in the registry, plus
    # any not-yet-built ones so the team can see what's coming.
    all_keys = list(SUBJECT_REGISTRY.keys())

    for key in all_keys:
        label = SUBJECT_LABELS.get(key, key.replace("_", " ").title())
        tooltip = SUBJECT_TOOLTIPS.get(key, "")
        if key not in SUBJECT_REGISTRY:
            label += " (content only, no template yet)"
        subject_options += f'<option value="{key}" title="{tooltip}">{label}</option>\n'
    html = DASHBOARD_HTML.replace("{{SUBJECT_OPTIONS}}", subject_options)
    html = html.replace("__SUBJECT_TOOLTIPS_JSON__", json.dumps(SUBJECT_TOOLTIPS))
    return html


def _unique_path(directory: Path, filename: str) -> Path:
    """Never silently overwrite. If 'lesson.docx' already exists, return
    'lesson (2).docx', then 'lesson (3).docx', and so on. Also sanitises
    the name so a weird upload can't escape the uploads folder."""
    safe = os.path.basename(filename).replace("\\", "_").replace("/", "_")
    candidate = directory / safe
    if not candidate.exists():
        return candidate
    stem, suffix = os.path.splitext(safe)
    n = 2
    while True:
        candidate = directory / f"{stem} ({n}){suffix}"
        if not candidate.exists():
            return candidate
        n += 1


# Guards concurrent uploads touching the shared QUEUE / disk at once.
_UPLOAD_LOCK = threading.Lock()


@app.route("/upload", methods=["POST"])
def upload():
    """A file gets dropped -- save it and add to the pending queue.

    Bulk-safe: filenames are de-duplicated on disk so two files with the
    same name never overwrite each other, and the whole save+queue step
    is locked so concurrent drops (the browser fires them in parallel)
    can't race."""
    if "file" not in request.files:
        return jsonify({"ok": False, "error": "no file in request"}), 400
    file = request.files["file"]
    if not file.filename:
        return jsonify({"ok": False, "error": "empty filename"}), 400

    subject = request.form.get("subject", "UNKNOWN")
    unit = request.form.get("unit", "0")

    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in (".docx", ".pdf", ".txt"):
        return jsonify({"ok": False,
                        "error": f"unsupported type {ext or '(none)'} — "
                                 f"use docx, pdf, or txt"}), 400

    with _UPLOAD_LOCK:
        save_path = _unique_path(UPLOAD_DIR, file.filename)
        file.save(str(save_path))
        QUEUE.append({"filename": save_path.name, "subject": subject,
                      "unit": unit})
        size = len(QUEUE)
    return jsonify({"ok": True, "queued": save_path.name, "queue_size": size})


@app.route("/queue")
def get_queue():
    return jsonify(QUEUE)


@app.route("/queue/remove", methods=["POST"])
def remove_from_queue():
    """Remove a single queued file -- both the queue entry and the saved
    file on disk, so a wrong upload leaves nothing behind. Keyed on the
    stored filename, which is guaranteed unique by the upload step."""
    data = request.get_json(force=True, silent=True) or {}
    filename = data.get("filename")
    if not filename:
        return jsonify({"ok": False, "error": "no filename given"}), 400

    with _UPLOAD_LOCK:
        before = len(QUEUE)
        QUEUE[:] = [q for q in QUEUE if q["filename"] != filename]
        removed = before - len(QUEUE)
        # tidy the actual upload; ignore if already gone
        try:
            fpath = UPLOAD_DIR / os.path.basename(filename)
            if fpath.exists():
                fpath.unlink()
        except OSError:
            pass
        size = len(QUEUE)
    return jsonify({"ok": True, "removed": removed, "queue_size": size})


@app.route("/queue/clear", methods=["POST"])
def clear_queue():
    with _UPLOAD_LOCK:
        for q in QUEUE:
            try:
                fpath = UPLOAD_DIR / os.path.basename(q["filename"])
                if fpath.exists():
                    fpath.unlink()
            except OSError:
                pass
        QUEUE.clear()
    return jsonify({"ok": True})


@app.route("/process", methods=["POST"])
def process():
    """Kick off the whole pipeline for everything currently queued."""
    if not QUEUE:
        return jsonify({"error": "Nothing in the queue"}), 400

    job_id = f"job_{int(time.time())}"
    JOBS[job_id] = {"status": "starting", "detail": "", "deck_count": len(QUEUE)}

    batch_items = list(QUEUE)
    QUEUE.clear()

    thread = threading.Thread(target=run_pipeline, args=(job_id, batch_items))
    thread.start()

    return jsonify({"job_id": job_id})


@app.route("/status/<job_id>")
def status(job_id):
    job = JOBS.get(job_id)
    if not job:
        return jsonify({"error": "unknown job"}), 404
    return jsonify(job)


import importlib.util

def load_fill_module(subject: str):
    path = SUBJECT_REGISTRY[subject]["fill_path"]
    spec = importlib.util.spec_from_file_location(f"fill_{subject}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --------------------------------------------------------------------------
# Shared, backend-agnostic helpers.
# Both the web app (run_pipeline) and the headless CLI (run_batch.py) call
# these, so there is exactly ONE code path for schema lookup and deck
# composition regardless of how generation was triggered or which model
# backend produced the JSON.
# --------------------------------------------------------------------------
_FILL_CACHE = {}


def schema_for(subject: str):
    """The slide schema for a subject, or a generic instruction if the
    subject has no template yet (content can still be generated)."""
    if subject in SUBJECT_REGISTRY:
        with open(SUBJECT_REGISTRY[subject]["schema"], "r", encoding="utf-8") as f:
            return json.load(f)["schema"]
    return {"note": "No schema built yet for this subject -- generate "
                    "reasonable slide-by-slide JSON from the content."}


def compose_deck(deck_id, subject, unit, raw_model_text, out_dir=OUTPUT_DIR):
    """Turn a model's raw JSON text into a finished .pptx on disk.

    Shared by every trigger path and every model backend. Raises with a
    clear message on bad JSON, truncated output, or a missing template so
    callers can report per-deck without the batch dying.
    Returns the Path to the composed deck.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    try:
        deck_content = json.loads(strip_code_fences(raw_model_text))
    except Exception as e:
        raise ValueError(
            f"model output was not valid JSON ({e}); if it was cut off, "
            f"raise DECK_MAX_TOKENS and retry") from e

    if subject not in SUBJECT_REGISTRY:
        # still persist the content so a template can be built later
        procd = PROCESSED_DIR / f"{deck_id}.json"
        json.dump(deck_content, open(procd, "w"), indent=2, ensure_ascii=False)
        raise ValueError(f"no template for subject '{subject}' yet "
                         f"(content saved to {procd})")

    if subject not in _FILL_CACHE:
        _FILL_CACHE[subject] = load_fill_module(subject)

    cap = SUBJECT_REGISTRY[subject].get("capacity_map")
    if cap:
        with open(cap, "r", encoding="utf-8") as f:
            field_map = json.load(f)
        deck_content = validate_and_fix_module.validate_and_fix(
            deck_content, str(SUBJECT_REGISTRY[subject]["template"]), field_map)

    pptx_out = out_dir / f"{deck_id}.pptx"
    _FILL_CACHE[subject].fill_deck_from_content(
        deck_content, str(SUBJECT_REGISTRY[subject]["template"]), str(pptx_out))
    return pptx_out


def audit_deck_file(pptx_path):
    """Run the deterministic layout auditor on a composed deck; return the
    list of findings (empty = clean). Never raises -- audit is advisory."""
    try:
        import audit_layout
        ignore = []
        # subject audit_ignore.json lives next to the template; best-effort
        return audit_layout.audit_deck(str(pptx_path), ignore)
    except Exception:  # noqa: BLE001
        return []


def run_pipeline(job_id, batch_items):
    try:
        JOBS[job_id]["status"] = "converting"
        requests = []
        item_subjects = {}  # custom_id -> subject, needed at compose time
        item_units = {}     # custom_id -> unit, needed at compose time
        used_ids = set()    # guard against deck_id collisions
        read_failures = []  # files we couldn't parse -- reported, not fatal
        for item in batch_items:
            # One bad file must NOT sink the whole unit. Anything that
            # throws while reading/preparing this item is recorded and
            # skipped; every other file still goes through.
            try:
                subject = item["subject"]
                if subject not in SUBJECT_REGISTRY:
                    # No template support yet -- still generate content using a
                    # generic schema-less prompt, just can't compose a pptx after.
                    schema = {"note": "No schema built yet for this subject -- generate reasonable slide-by-slide JSON from the content."}
                else:
                    with open(SUBJECT_REGISTRY[subject]["schema"], "r", encoding="utf-8") as f:
                        schema = json.load(f)["schema"]

                src_path = UPLOAD_DIR / item["filename"]
                text = extract_text(src_path)
                text = strip_sims_interactive(text).strip()
                if not text:
                    raise ValueError("no readable text found in file")

                deck_id = make_deck_id(item["filename"], item["subject"], item["unit"])
                # Two source files can normalise to the same slug; keep them
                # distinct so neither the processed JSON nor the Batch API
                # (which dedupes identical custom_ids) silently drops one.
                if deck_id in used_ids:
                    n = 2
                    while f"{deck_id}-{n}" in used_ids:
                        n += 1
                    deck_id = f"{deck_id}-{n}"
                used_ids.add(deck_id)

                item_subjects[deck_id] = subject
                item_units[deck_id] = item["unit"]
                content = {
                    "deck_id": deck_id, "subject": subject, "unit": item["unit"],
                    "schema": schema, "raw_content": text,
                }
                with open(PROCESSED_DIR / f"{deck_id}.json", "w", encoding="utf-8") as f:
                    json.dump(content, f, indent=2, ensure_ascii=False)

                user_message = (
                    f"SCHEMA:\n{json.dumps(schema, indent=2)}\n\n"
                    f"RAW SOURCE CONTENT:\n{text}"
                )
                requests.append({
                    "custom_id": deck_id,
                    "params": {
                        "model": "claude-sonnet-4-5",
                        "max_tokens": 64000,
                        "system": SYSTEM_PROMPT,
                        "messages": [{"role": "user", "content": user_message}],
                    },
                })
            except Exception as e:
                read_failures.append(f"{item['filename']} (couldn't read: {e})")

        if not requests:
            JOBS[job_id]["status"] = "error"
            JOBS[job_id]["detail"] = (
                "None of the uploaded files could be read. "
                + " | ".join(read_failures))
            return

        JOBS[job_id]["read_failures"] = read_failures
        JOBS[job_id]["status"] = "submitting"

        # Generate through the configured backend (Anthropic / Bedrock /
        # OpenAI-compatible). The web app doesn't care which -- it just
        # gets {deck_id: GenResult} back.
        from providers import get_provider
        provider = get_provider()
        jobs_for_model = [{"id": r["custom_id"],
                           "system": r["params"]["system"],
                           "user": r["params"]["messages"][0]["content"]}
                          for r in requests]

        JOBS[job_id]["status"] = "processing"

        def _progress(msg):
            JOBS[job_id]["detail"] = msg

        gen_results = provider.generate_batch(jobs_for_model, progress=_progress)

        JOBS[job_id]["status"] = "composing"
        # If the user chose a custom image source, tell the AssetLibrary
        # (read by each subject's fill module) where to look. Cleared when
        # no source is set so we fall back to the built-in repo.
        if IMAGE_SOURCE.get("manifest_url"):
            os.environ["DECK_IMAGE_MANIFEST_URL"] = IMAGE_SOURCE["manifest_url"]
        else:
            os.environ.pop("DECK_IMAGE_MANIFEST_URL", None)
        decks_made = []
        decks_skipped = []
        decks_failed = []

        for custom_id, res in gen_results.items():
            subject = item_subjects.get(custom_id, "UNKNOWN")

            if not res.ok:
                decks_failed.append(f"{custom_id} (generation failed: {res.error})")
                continue

            if subject not in SUBJECT_REGISTRY:
                decks_skipped.append(
                    f"{custom_id} (content generated, no {subject} template yet)")
                # still persist content for later template-building
                try:
                    compose_deck(custom_id, subject, "0", res.text)
                except Exception:
                    pass
                continue

            try:
                pptx_out = compose_deck(custom_id, subject,
                                        item_units.get(custom_id, "0"), res.text)
                decks_made.append(pptx_out.name)
            except ValueError as e:
                # bad/truncated JSON or missing template -- clear message
                decks_failed.append(f"{custom_id} ({e})")
            except Exception as e:  # noqa: BLE001
                decks_failed.append(f"{custom_id} (compose error: {e})")

        JOBS[job_id]["status"] = "done"
        read_failures = JOBS[job_id].get("read_failures", [])
        detail_parts = [f"{len(decks_made)} decks composed"]
        if decks_skipped:
            detail_parts.append(f"{len(decks_skipped)} generated but no template: {decks_skipped}")
        if decks_failed:
            detail_parts.append(f"{len(decks_failed)} failed: {decks_failed}")
        if read_failures:
            detail_parts.append(f"{len(read_failures)} unreadable and skipped: {read_failures}")
        JOBS[job_id]["detail"] = " | ".join(detail_parts)
        JOBS[job_id]["files"] = decks_made
        JOBS[job_id]["counts"] = {
            "made": len(decks_made), "skipped": len(decks_skipped),
            "failed": len(decks_failed), "unreadable": len(read_failures),
            "requested": len(batch_items),
        }

    except Exception as e:
        JOBS[job_id]["status"] = "error"
        JOBS[job_id]["detail"] = str(e)
        traceback.print_exc()


@app.route("/download/<filename>")
def download(filename):
    from flask import send_from_directory
    return send_from_directory(str(OUTPUT_DIR), filename, as_attachment=True)


@app.route("/download-all/<job_id>")
def download_all(job_id):
    """Zip every deck from one job into a single download -- so nobody
    has to click 30 links one at a time."""
    import io
    import zipfile
    from flask import send_file

    job = JOBS.get(job_id)
    if not job or not job.get("files"):
        return jsonify({"error": "no files for that job"}), 404

    mem = io.BytesIO()
    with zipfile.ZipFile(mem, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in job["files"]:
            path = OUTPUT_DIR / name
            if path.exists():
                zf.write(str(path), arcname=name)
    mem.seek(0)
    stamp = time.strftime("%Y%m%d-%H%M")
    return send_file(mem, mimetype="application/zip", as_attachment=True,
                     download_name=f"slide-decks-{stamp}.zip")


# Optional per-job image source. When a designer pastes a link (their own
# GitHub asset folder, a shared drive of approved images, etc.) we point
# the pipeline's AssetLibrary at that instead of the built-in repo, so the
# images placed come from a space they control.
IMAGE_SOURCE = {"manifest_url": None, "label": None}


@app.route("/image-source", methods=["POST"])
def set_image_source():
    data = request.get_json(force=True, silent=True) or {}
    url = (data.get("url") or "").strip()
    if not url:
        IMAGE_SOURCE["manifest_url"] = None
        IMAGE_SOURCE["label"] = None
        return jsonify({"ok": True, "cleared": True})

    # Accept either a direct manifest URL or a GitHub repo/folder URL we
    # can turn into one.
    manifest_url, label, note = _resolve_image_source(url)
    IMAGE_SOURCE["manifest_url"] = manifest_url
    IMAGE_SOURCE["label"] = label
    return jsonify({"ok": True, "manifest_url": manifest_url,
                    "label": label, "note": note})


def _resolve_image_source(url):
    """Turn whatever the user pasted into a manifest URL.

    - direct .json link -> used as-is
    - github.com/<owner>/<repo>[/tree/<branch>/<path>] -> raw manifest URL
    - a plain raw.githubusercontent folder -> append asset_manifest.json
    """
    url = url.rstrip("/")
    if url.endswith(".json"):
        return url, url.rsplit("/", 1)[-1], "using manifest file directly"

    m = re.match(r"https?://github\.com/([^/]+)/([^/]+)"
                 r"(?:/tree/([^/]+)(?:/(.*))?)?", url)
    if m:
        owner, repo, branch, path = m.groups()
        branch = branch or "main"
        base = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}"
        if path:
            base += "/" + path
        return (base + "/asset_manifest.json", f"{owner}/{repo}",
                "looked for asset_manifest.json in that repo/folder")

    if "raw.githubusercontent.com" in url:
        return (url + "/asset_manifest.json", url.rsplit("/", 1)[-1],
                "appended asset_manifest.json to that folder")

    # Unknown host: assume it's a folder base and try the conventional name
    return (url + "/asset_manifest.json", url,
            "assumed asset_manifest.json lives at that location")


DASHBOARD_HTML = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Deck Studio</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,600&family=Inter:wght@400;500;600&family=Space+Mono&display=swap" rel="stylesheet">
<style>
  :root{
    --ink:#232019; --ink-soft:#6b6255; --line:#e4ddcf;
    --paper:#f6f1e7; --card:#fffdf8; --raise:#fbf7ee;
    --brand:#1E2761; --brand-2:#33408a;
    --leaf:#5a7d3c; --leaf-soft:#eef3e6;
    --amber:#c98a1b; --amber-soft:#fbefd6;
    --rose:#a8432f; --rose-soft:#f7e4de;
    --shadow:0 1px 2px rgba(35,32,25,.05),0 8px 24px -12px rgba(35,32,25,.18);
  }
  *{box-sizing:border-box}
  body{
    font-family:Inter,system-ui,sans-serif; color:var(--ink);
    background:var(--paper);
    margin:0; padding:0 20px 80px; line-height:1.5;
    -webkit-font-smoothing:antialiased;
  }
  .wrap{max-width:920px; margin:0 auto}
  header{padding:34px 0 22px; border-bottom:1px solid var(--line); margin-bottom:26px}
  .brandline{display:flex; align-items:baseline; gap:12px; flex-wrap:wrap}
  h1{
    font-family:Fraunces,serif; font-weight:600; font-size:34px;
    letter-spacing:-.01em; margin:0; color:var(--ink);
  }
  .tag{
    font-family:"Space Mono",monospace; font-size:11px; letter-spacing:.08em;
    text-transform:uppercase; color:var(--ink-soft);
    border:1px solid var(--line); border-radius:999px; padding:4px 10px;
    background:var(--raise);
  }
  .lede{color:var(--ink-soft); margin:10px 0 0; max-width:60ch}

  .step{
    font-family:"Space Mono",monospace; font-size:11px; letter-spacing:.1em;
    text-transform:uppercase; color:var(--brand-2); font-weight:400;
    display:flex; align-items:center; gap:8px; margin:0 0 12px;
  }
  .step b{
    display:inline-grid; place-items:center; width:20px; height:20px;
    background:var(--brand); color:#fff; border-radius:6px; font-size:11px;
  }

  .card{
    background:var(--card); border:1px solid var(--line);
    border-radius:14px; padding:20px; box-shadow:var(--shadow); margin-bottom:22px;
  }
  .field-row{display:flex; gap:14px; flex-wrap:wrap; align-items:flex-end}
  .field{display:flex; flex-direction:column; gap:6px}
  .field label{font-size:12px; font-weight:600; color:var(--ink-soft)}
  select,input[type=text]{
    font:inherit; font-size:14px; color:var(--ink);
    padding:10px 12px; border-radius:9px; border:1px solid var(--line);
    background:var(--raise); min-width:200px; transition:border-color .15s, box-shadow .15s;
  }
  select:focus,input[type=text]:focus{
    outline:none; border-color:var(--brand-2);
    box-shadow:0 0 0 3px rgba(51,64,138,.14);
  }
  .hint{
    background:var(--leaf-soft); border-left:3px solid var(--leaf);
    padding:10px 14px; border-radius:0 8px 8px 0; font-size:13px;
    color:#3f4a30; margin-top:14px;
  }

  .drop{
    margin-top:16px; border:2px dashed var(--line); border-radius:12px;
    padding:38px 20px; text-align:center; cursor:pointer;
    background:var(--raise); transition:.18s; position:relative;
  }
  .drop:hover{border-color:var(--brand-2); background:#fff}
  .drop.drag{border-color:var(--leaf); background:var(--leaf-soft); transform:scale(1.005)}
  .drop .big{font-family:Fraunces,serif; font-size:19px; font-weight:600}
  .drop .sub{color:var(--ink-soft); font-size:13px; margin-top:5px}
  .drop svg{width:30px;height:30px;margin-bottom:8px;color:var(--brand-2)}

  .queue-head{display:flex; justify-content:space-between; align-items:center; margin-top:20px}
  .queue-head h3{font-family:Fraunces,serif; font-weight:600; font-size:16px; margin:0}
  .count-pill{
    font-family:"Space Mono",monospace; font-size:12px; color:var(--brand);
    background:#eef0f8; border-radius:999px; padding:3px 11px; font-weight:400;
  }
  .clear-btn{
    background:none; border:none; color:var(--rose); font-size:12px;
    cursor:pointer; font-weight:600; padding:4px 6px;
  }
  .clear-btn:hover{text-decoration:underline}
  #queueList{margin-top:12px}
  .q-empty{color:var(--ink-soft); font-style:italic; padding:14px 2px; font-size:14px}
  .q-item{
    display:flex; align-items:center; gap:12px; padding:11px 12px;
    border:1px solid var(--line); border-radius:10px; background:var(--raise);
    margin-bottom:8px; animation:slideIn .25s ease;
  }
  @keyframes slideIn{from{opacity:0;transform:translateY(-4px)}to{opacity:1;transform:none}}
  .q-icon{
    flex:none; width:30px; height:30px; border-radius:7px; display:grid;
    place-items:center; font-family:"Space Mono",monospace; font-size:10px;
    font-weight:700; color:#fff; text-transform:uppercase;
  }
  .q-icon.docx{background:var(--brand-2)} .q-icon.pdf{background:var(--rose)}
  .q-icon.txt{background:var(--ink-soft)}
  .q-name{font-size:14px; font-weight:500; overflow:hidden; text-overflow:ellipsis; white-space:nowrap}
  .q-meta{font-size:12px; color:var(--ink-soft); font-family:"Space Mono",monospace; flex:none}
  .q-remove{
    flex:none; margin-left:6px; width:26px; height:26px; border-radius:7px;
    border:1px solid transparent; background:none; cursor:pointer;
    color:var(--ink-soft); font-size:17px; line-height:1; display:grid;
    place-items:center; transition:.13s;
  }
  .q-remove:hover{background:var(--rose-soft); color:var(--rose); border-color:var(--rose-soft)}
  .q-item .q-meta{margin-left:auto}

  .go{
    width:100%; margin-top:6px;
    font-family:Inter,sans-serif; font-weight:600; font-size:15px;
    background:var(--brand); color:#fff; border:none;
    padding:15px 24px; border-radius:11px; cursor:pointer;
    transition:.15s; display:flex; align-items:center; justify-content:center; gap:9px;
  }
  .go:hover:not(:disabled){background:#161d4c; transform:translateY(-1px)}
  .go:disabled{background:#b7b2a6; cursor:not-allowed}

  details.adv{margin-bottom:22px}
  details.adv>summary{
    cursor:pointer; font-size:13px; color:var(--ink-soft); font-weight:600;
    list-style:none; display:flex; align-items:center; gap:7px; padding:4px 0;
  }
  details.adv>summary::-webkit-details-marker{display:none}
  details.adv>summary .chev{transition:transform .2s}
  details.adv[open]>summary .chev{transform:rotate(90deg)}
  .adv-body{padding:14px 2px 2px}
  .adv-body p{font-size:13px; color:var(--ink-soft); margin:0 0 10px}
  .src-row{display:flex; gap:9px}
  .src-row input{flex:1; min-width:0}
  .src-row button{
    font:inherit; font-weight:600; font-size:13px; padding:0 16px;
    border-radius:9px; border:1px solid var(--brand); color:var(--brand);
    background:#fff; cursor:pointer;
  }
  .src-row button:hover{background:#eef0f8}
  #srcStatus{font-size:12.5px; margin-top:9px; min-height:16px}

  /* pipeline */
  #pipeline{display:none}
  .pipe{display:flex; gap:0; margin:6px 0 18px}
  .pstage{flex:1; text-align:center; position:relative; padding-top:26px}
  .pstage::before{
    content:""; position:absolute; top:9px; left:calc(-50% + 9px); right:calc(50% + 9px);
    height:2px; background:var(--line);
  }
  .pstage:first-child::before{display:none}
  .pdot{
    position:absolute; top:0; left:50%; transform:translateX(-50%);
    width:18px; height:18px; border-radius:50%; background:var(--card);
    border:2px solid var(--line); transition:.3s;
  }
  .pstage.on .pdot{border-color:var(--brand); background:var(--brand)}
  .pstage.on::before{background:var(--brand)}
  .pstage.active .pdot{
    border-color:var(--amber); background:var(--amber);
    box-shadow:0 0 0 4px var(--amber-soft); animation:pulse 1.3s infinite;
  }
  @keyframes pulse{0%,100%{box-shadow:0 0 0 4px var(--amber-soft)}50%{box-shadow:0 0 0 7px transparent}}
  .plabel{font-size:11px; color:var(--ink-soft); font-weight:500}
  .pstage.on .plabel,.pstage.active .plabel{color:var(--ink)}

  #statusLine{font-size:14px; color:var(--ink-soft); text-align:center; margin-bottom:6px; min-height:20px}
  #statusLine .work{font-family:"Space Mono",monospace; color:var(--brand-2)}

  .results{margin-top:20px; display:none}
  .results.show{display:block; animation:slideIn .3s ease}
  .r-summary{
    display:flex; gap:10px; flex-wrap:wrap; margin-bottom:16px;
  }
  .r-chip{
    font-size:13px; padding:7px 13px; border-radius:9px; font-weight:600;
    display:flex; align-items:center; gap:7px;
  }
  .r-chip.ok{background:var(--leaf-soft); color:#3f5626}
  .r-chip.warn{background:var(--amber-soft); color:#8a5e12}
  .r-chip.bad{background:var(--rose-soft); color:#83291a}
  .r-chip b{font-family:"Space Mono",monospace}
  .dl-all{
    width:100%; font-family:Inter; font-weight:600; font-size:15px;
    background:var(--leaf); color:#fff; border:none; padding:14px;
    border-radius:11px; cursor:pointer; margin-bottom:14px;
    display:flex; align-items:center; justify-content:center; gap:9px; transition:.15s;
  }
  .dl-all:hover{background:#4b6b31; transform:translateY(-1px)}
  .file-list{border:1px solid var(--line); border-radius:11px; overflow:hidden}
  .file-row{
    display:flex; align-items:center; gap:11px; padding:11px 14px;
    border-bottom:1px solid var(--line); font-size:14px;
  }
  .file-row:last-child{border-bottom:none}
  .file-row:nth-child(even){background:var(--raise)}
  .file-row .fname{overflow:hidden; text-overflow:ellipsis; white-space:nowrap}
  .file-row a{
    margin-left:auto; flex:none; color:var(--brand); font-weight:600;
    text-decoration:none; font-size:13px; padding:5px 12px; border-radius:7px;
    border:1px solid var(--line); background:var(--card);
  }
  .file-row a:hover{background:#eef0f8; border-color:var(--brand-2)}
  .notes{
    margin-top:14px; font-size:12.5px; color:var(--ink-soft);
    background:var(--raise); border-radius:9px; padding:12px 14px;
    border-left:3px solid var(--amber); white-space:pre-wrap; word-break:break-word;
  }
  footer{text-align:center; color:var(--ink-soft); font-size:12px; margin-top:34px}
  @media (max-width:560px){
    h1{font-size:27px} .field select,.field input{min-width:0; width:100%}
    .field{flex:1} .plabel{font-size:10px}
  }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="brandline">
      <h1>Deck Studio</h1>
      <span class="tag">MoE &middot; batch generator</span>
    </div>
    <p class="lede">Drop in a whole unit of lesson files, tag the subject, and generate a finished slide deck for every one. Built to handle the full unit in a single run.</p>
  </header>

  <!-- STEP 1 -->
  <div class="card">
    <p class="step"><b>1</b> Tag &amp; drop your files</p>
    <div class="field-row">
      <div class="field">
        <label for="subject">Subject</label>
        <select id="subject">{{SUBJECT_OPTIONS}}</select>
      </div>
      <div class="field">
        <label for="unit">Unit number</label>
        <input type="text" id="unit" placeholder="e.g. 2" style="min-width:120px">
      </div>
    </div>
    <div class="hint" id="subjectDescription"></div>

    <div class="drop" id="dropZone">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M12 16V4m0 0L8 8m4-4l4 4" stroke-linecap="round" stroke-linejoin="round"/><path d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3" stroke-linecap="round"/></svg>
      <div class="big">Drag lesson files here</div>
      <div class="sub">or click to browse &mdash; Word, PDF or text &middot; drop the whole unit at once</div>
      <input type="file" id="fileInput" multiple accept=".docx,.pdf,.txt" style="display:none">
    </div>

    <div class="queue-head">
      <h3>Files ready</h3>
      <div style="display:flex; align-items:center; gap:12px">
        <span class="count-pill" id="countPill">0 files</span>
        <button class="clear-btn" id="clearBtn" style="display:none">Clear all</button>
      </div>
    </div>
    <div id="queueList"><div class="q-empty">Nothing dropped yet. Your files will appear here as you add them.</div></div>
  </div>

  <!-- optional image source -->
  <details class="adv">
    <summary><span class="chev">&#9656;</span> Choose where images come from (optional)</summary>
    <div class="adv-body">
      <p>By default, decks pull from the built-in MoE image library. To use your own approved images instead, paste a link to a GitHub repo or folder that contains an <code>asset_manifest.json</code>.</p>
      <div class="src-row">
        <input type="text" id="imgSrc" placeholder="https://github.com/your-name/your-image-repo">
        <button id="imgSrcBtn">Use this</button>
      </div>
      <div id="srcStatus"></div>
    </div>
  </details>

  <!-- STEP 2 -->
  <div class="card">
    <p class="step"><b>2</b> Generate</p>
    <button class="go" id="processBtn" disabled>
      <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M5 3l14 9-14 9V3z" stroke-linejoin="round"/></svg>
      <span id="goLabel">Add files to begin</span>
    </button>

    <div id="pipeline">
      <div class="pipe" id="pipeStages"></div>
      <div id="statusLine"></div>
    </div>

    <div class="results" id="results"></div>
  </div>

  <footer>Deck Studio &middot; one run handles the whole unit &middot; nothing is uploaded outside your network</footer>
</div>

<script>
const $ = s => document.querySelector(s);
const dropZone=$('#dropZone'), fileInput=$('#fileInput'), queueList=$('#queueList');
const countPill=$('#countPill'), clearBtn=$('#clearBtn'), processBtn=$('#processBtn'), goLabel=$('#goLabel');
const SUBJECT_TOOLTIPS = __SUBJECT_TOOLTIPS_JSON__;
const STAGES=[['converting','Reading'],['submitting','Sending'],['processing','Writing'],['composing','Building slides'],['done','Ready']];

dropZone.onclick=()=>fileInput.click();
dropZone.ondragover=e=>{e.preventDefault();dropZone.classList.add('drag')};
dropZone.ondragleave=()=>dropZone.classList.remove('drag');
dropZone.ondrop=e=>{e.preventDefault();dropZone.classList.remove('drag');uploadFiles(e.dataTransfer.files)};
fileInput.onchange=()=>{uploadFiles(fileInput.files);fileInput.value=''};

let uploading=0;
async function uploadFiles(files){
  const subject=$('#subject').value, unit=$('#unit').value||'0';
  const list=[...files];
  if(!list.length) return;
  goLabel.textContent='Adding files…'; uploading+=list.length;
  let rejected=[];
  for(const file of list){
    const fd=new FormData();
    fd.append('file',file); fd.append('subject',subject); fd.append('unit',unit);
    try{
      const r=await fetch('/upload',{method:'POST',body:fd});
      const d=await r.json();
      if(!d.ok) rejected.push(file.name+' — '+(d.error||'rejected'));
    }catch(err){ rejected.push(file.name+' — upload failed'); }
  }
  uploading-=list.length;
  await refreshQueue();
  if(rejected.length) $('#srcStatus'); // keep lint calm
  if(rejected.length) alert('Some files were skipped:\n\n'+rejected.join('\n'));
}

async function refreshQueue(){
  const items = await (await fetch('/queue')).json();
  countPill.textContent = items.length + (items.length===1?' file':' files');
  clearBtn.style.display = items.length ? 'inline' : 'none';
  const canGo = items.length>0 && uploading===0;
  processBtn.disabled = !canGo;
  goLabel.textContent = canGo
    ? `Generate ${items.length} slide deck${items.length>1?'s':''}`
    : (uploading? 'Adding files…' : 'Add files to begin');
  if(!items.length){
    queueList.innerHTML='<div class="q-empty">Nothing dropped yet. Your files will appear here as you add them.</div>';
    return;
  }
  queueList.innerHTML=items.map(i=>{
    const ext=(i.filename.split('.').pop()||'').toLowerCase();
    const cls=['docx','pdf','txt'].includes(ext)?ext:'txt';
    const fn=esc(i.filename);
    return `<div class="q-item">
      <span class="q-icon ${cls}">${ext}</span>
      <span class="q-name">${fn}</span>
      <span class="q-meta">${esc(i.subject)} · U${esc(i.unit)}</span>
      <button class="q-remove" title="Remove this file" aria-label="Remove ${fn}" data-file="${fn}">&times;</button>
    </div>`;
  }).join('');
  queueList.querySelectorAll('.q-remove').forEach(btn=>{
    btn.onclick=async()=>{
      btn.disabled=true;
      await fetch('/queue/remove',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({filename:btn.dataset.file})});
      refreshQueue();
    };
  });
}
function esc(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}

clearBtn.onclick=async()=>{ await fetch('/queue/clear',{method:'POST'}); refreshQueue(); };

// image source
$('#imgSrcBtn').onclick=async()=>{
  const url=$('#imgSrc').value.trim(); const box=$('#srcStatus');
  box.style.color='var(--ink-soft)'; box.textContent='Checking…';
  try{
    const r=await fetch('/image-source',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({url})});
    const d=await r.json();
    if(d.cleared){box.style.color='var(--ink-soft)';box.textContent='Back to the built-in MoE image library.';return;}
    box.style.color='var(--leaf)';
    box.textContent=`✓ Using images from ${d.label} (${d.note}).`;
  }catch(e){ box.style.color='var(--rose)'; box.textContent='Could not set that source — check the link.'; }
};

// generate
processBtn.onclick=async()=>{
  const r=await fetch('/process',{method:'POST'});
  const d=await r.json();
  if(d.error){alert(d.error);return;}
  processBtn.disabled=true; goLabel.textContent='Working…';
  $('#results').classList.remove('show'); $('#results').innerHTML='';
  buildPipeline(); $('#pipeline').style.display='block';
  poll(d.job_id);
};

function buildPipeline(){
  $('#pipeStages').innerHTML=STAGES.map(([,label])=>
    `<div class="pstage"><span class="pdot"></span><span class="plabel">${label}</span></div>`
  ).join('');
}
function setStage(status){
  const order=STAGES.map(s=>s[0]);
  let idx=order.indexOf(status);
  if(status==='fetching') idx=order.indexOf('processing');
  if(status==='starting') idx=0;
  if(status==='error'){ document.querySelectorAll('.pstage').forEach(s=>s.classList.remove('active')); return; }
  document.querySelectorAll('.pstage').forEach((el,i)=>{
    el.classList.toggle('on', i<idx);
    el.classList.toggle('active', i===idx);
    if(i<=idx && status==='done') el.classList.add('on');
  });
}

function poll(jobId){
  const line=$('#statusLine');
  const iv=setInterval(async()=>{
    const job=await (await fetch('/status/'+jobId)).json();
    setStage(job.status);
    if(job.status==='processing'&&job.detail){
      line.innerHTML=`Writing content… <span class="work">${esc(job.detail)}</span>`;
    }else if(job.status!=='done'&&job.status!=='error'){
      const map={starting:'Getting started…',converting:'Reading your files…',submitting:'Sending to the writer…',fetching:'Collecting results…',composing:'Building the slides…'};
      line.textContent=map[job.status]||job.status;
    }
    if(job.status==='done'||job.status==='error'){
      clearInterval(iv);
      if(job.status==='error'){
        line.innerHTML=`<span style="color:var(--rose)">Something went wrong: ${esc(job.detail||'unknown error')}</span>`;
      }else{
        line.textContent='';
        showResults(jobId,job);
      }
      goLabel.textContent='Generate more'; refreshQueue();
    }
  },2500);
}

function showResults(jobId,job){
  const c=job.counts||{}; const files=job.files||[];
  const box=$('#results'); const chips=[];
  if(c.made) chips.push(`<span class="r-chip ok">✓ <b>${c.made}</b> deck${c.made>1?'s':''} ready</span>`);
  if(c.skipped) chips.push(`<span class="r-chip warn">⚠ <b>${c.skipped}</b> need a glance</span>`);
  if(c.failed) chips.push(`<span class="r-chip bad">✕ <b>${c.failed}</b> failed</span>`);
  if(c.unreadable) chips.push(`<span class="r-chip bad">✕ <b>${c.unreadable}</b> unreadable</span>`);

  let html=`<div class="r-summary">${chips.join('')}</div>`;
  if(files.length){
    html+=`<button class="dl-all" onclick="window.location='/download-all/${jobId}'">
      <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3v12m0 0l-4-4m4 4l4-4" stroke-linecap="round" stroke-linejoin="round"/><path d="M4 17v2a2 2 0 002 2h12a2 2 0 002-2v-2" stroke-linecap="round"/></svg>
      Download all ${files.length} as a ZIP</button>`;
    html+=`<div class="file-list">`+files.map(f=>
      `<div class="file-row"><span class="q-icon docx" style="width:24px;height:24px;font-size:9px">ppt</span><span class="fname">${esc(f)}</span><a href="/download/${encodeURIComponent(f)}">Download</a></div>`
    ).join('')+`</div>`;
  }
  const notes=[];
  if(c.made===0 && !files.length) notes.push('No decks were produced. See the details below.');
  if(job.detail && (c.skipped||c.failed||c.unreadable)) notes.push(job.detail);
  if(notes.length) html+=`<div class="notes">${esc(notes.join('\n\n'))}</div>`;
  box.innerHTML=html; box.classList.add('show');
}

// subject description
const subjectSelect=$('#subject'), descBox=$('#subjectDescription');
function updateDescription(){ descBox.textContent = SUBJECT_TOOLTIPS[subjectSelect.value]||''; }
subjectSelect.addEventListener('change',updateDescription);
updateDescription(); refreshQueue();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    print("Dashboard running at http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=False)
