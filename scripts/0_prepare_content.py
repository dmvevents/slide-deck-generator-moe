"""
Step 0 (NEW): Turn raw content files into valid content JSON -- automatically.

THIS REPLACES HAND-EDITING JSON.
----------------------------------
You never touch a JSON file again. Content team (or you) drop their normal
docx/pdf/txt lesson files into a folder. This script reads each one, extracts
the text, and writes a correctly-formatted content/*.json file -- with all
quotes and line breaks escaped properly, because Python's json library does
that automatically. There is no way to "paste wrong" anymore, because no one
is typing JSON syntax by hand.

WHO CAN RUN THIS
-----------------
Anyone who can save a file into a folder and run one command. Does NOT
require understanding JSON, escaping, or any of what just went wrong in
VS Code. This is the fix for "bottlenecked to just me."

COST
-----
$0. This step never calls Claude or any API. It's pure file parsing --
same cost whether you run it on 1 file or 10,000.

HOW TO RUN
----------
    # Point it at a folder of raw docx/pdf/txt files, one per section:
    python3 0_prepare_content.py \
        --raw-dir raw_content/ \
        --schema-template schema_template.json \
        --subject ELA --unit 2 \
        --out-dir content/

Each raw file becomes one content/<filename>.json, ready for 1_build_batch.py.
The SAME schema_template.json is reused for every file in the folder (assumes
one schema per template/slide-family -- if a unit mixes deck types, run this
once per subfolder with a different --schema-template).
"""

import argparse
import json
import re
from pathlib import Path

try:
    import docx  # python-docx
except ImportError:
    docx = None

try:
    import pdfplumber
except ImportError:
    pdfplumber = None


def extract_text(path: Path) -> str:
    suffix = path.suffix.lower()

    if suffix == ".txt":
        return path.read_text(encoding="utf-8", errors="ignore")

    if suffix == ".docx":
        if docx is None:
            raise SystemExit("Run: pip install python-docx")
        d = docx.Document(str(path))
        return "\n".join(p.text for p in d.paragraphs)

    if suffix == ".pdf":
        if pdfplumber is None:
            raise SystemExit("Run: pip install pdfplumber")
        text_parts = []
        with pdfplumber.open(str(path)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text() or ""
                text_parts.append(page_text)
        return "\n".join(text_parts)

    raise SystemExit(f"Unsupported file type: {path.name} (use .docx, .pdf, or .txt)")


def strip_sims_interactive(text: str) -> str:
    """Cut the 'SIMS Interactive' dev-spec block if present -- it's a separate
    system's content, not slide material. Belt-and-suspenders alongside the
    system prompt rule, since removing it here means it never even reaches
    the token count."""
    pattern = re.compile(r"SIMS Interactive.*?(?=\n[A-Z][a-zA-Z ]{2,40}\n|\Z)", re.DOTALL)
    return pattern.sub("", text)


def make_deck_id(filename: str, subject: str, unit: str) -> str:
    stem = re.sub(r"[^a-zA-Z0-9]+", "-", filename).strip("-").lower()
    return f"{subject.lower()}-unit{unit}-{stem}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", required=True, help="folder of raw .docx/.pdf/.txt section files")
    ap.add_argument("--schema-template", required=True, help="JSON file containing just the 'schema' block, reused for every section")
    ap.add_argument("--subject", required=True)
    ap.add_argument("--unit", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    raw_dir = Path(args.raw_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    with open(args.schema_template, "r", encoding="utf-8") as f:
        schema = json.load(f)["schema"]

    raw_files = sorted(list(raw_dir.glob("*.docx")) + list(raw_dir.glob("*.pdf")) + list(raw_dir.glob("*.txt")))
    if not raw_files:
        raise SystemExit(f"No .docx/.pdf/.txt files found in {raw_dir}")

    for raw_file in raw_files:
        text = extract_text(raw_file)
        text = strip_sims_interactive(text)
        text = text.strip()

        deck_id = make_deck_id(raw_file.stem, args.subject, args.unit)

        content = {
            "deck_id": deck_id,
            "subject": args.subject,
            "unit": args.unit,
            "section": raw_file.stem,
            "schema": schema,
            "raw_content": text,   # json.dump escapes quotes/newlines automatically -- no manual editing possible
        }

        out_path = out_dir / f"{deck_id}.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(content, f, indent=2, ensure_ascii=False)

        print(f"  {raw_file.name}  ->  {out_path}   ({len(text)} chars)")

    print(f"\nConverted {len(raw_files)} files -> {out_dir}/")
    print("Next: python3 1_build_batch.py --content-dir", args.out_dir, "--subject", args.subject, "--unit", args.unit, "--out batches/batch.jsonl")


if __name__ == "__main__":
    main()
