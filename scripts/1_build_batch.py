"""
Step 1: Build a Claude Batch API request from your structured content.

WHAT THIS DOES
---------------
Reads every content JSON file in content/ (one file = one section/deck's
worth of raw material), wraps each one in a Claude API request, and writes
them all into a single batch file ready to submit.

You do NOT send raw docx/pdf into this script. Content team output should
already be split into one JSON file per section (see content/example_section.json
for the expected shape). If your content team's docs are still messy prose,
that's a separate "structuring" pass -- ask Cameron/Claude to build that step
once you see how the content is actually formatted coming out of MoE's process.

HOW TO RUN
----------
    python3 1_build_batch.py --content-dir content/ --subject ELA --unit 3 --out batches/unit3_batch.jsonl

WHAT YOU GET
------------
A single .jsonl file where each line is one deck's worth of work. Anthropic's
batch API reads this whole file as ONE submission.
"""

import argparse
import json
import os
from pathlib import Path

# ---------------------------------------------------------------------------
# EDIT THIS: your style bible / system prompt.
# This gets sent with EVERY request in the batch, so keep it tight -- every
# extra sentence here gets multiplied by however many decks you're generating.
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = """You are generating slide content for a Trinidad & Tobago \
Ministry of Education secondary school lesson deck. You will be given raw \
lesson content (learning objectives, source text, questions) and a JSON \
schema describing the slide fields you must fill.

Rules:
- Return ONLY valid JSON. Do not wrap it in ```json code fences or any \
markdown -- the very first character of your response must be {
- Character limits in the schema are HARD LIMITS, not suggestions. If your \
first draft of a field is over the limit, shorten it before responding. \
Going over the limit is a failure condition, not an acceptable approximation.
- Match the reading level and tone appropriate for the stated form/grade.
- Do not invent facts, names, or curriculum content not present in the \
source material.
- If the source material contains a "SIMS Interactive" block (a separate \
interactive-activity dev spec, not slide content), IGNORE it entirely -- \
do not turn it into a slide.
"""


def load_content_files(content_dir: str):
    """Each file in content_dir = one deck's worth of raw material + schema."""
    files = sorted(Path(content_dir).glob("*.json"))
    if not files:
        raise SystemExit(f"No .json files found in {content_dir}")
    return files


def build_request(content_file: Path, subject: str, unit: str):
    with open(content_file, "r", encoding="utf-8") as f:
        payload = json.load(f)

    # custom_id must be unique within the batch -- this is how you match
    # results back to decks later. Make it meaningful.
    custom_id = payload.get("deck_id") or f"{subject}-unit{unit}-{content_file.stem}"

    user_message = (
        "SCHEMA (fill every field, respect char limits):\n"
        f"{json.dumps(payload['schema'], indent=2)}\n\n"
        "RAW SOURCE CONTENT:\n"
        f"{payload['raw_content']}"
    )

    return {
        "custom_id": custom_id,
        "params": {
            # Sonnet 5 -- see README for why this is the right tier for this task
            "model": "claude-sonnet-4-5",
            "max_tokens": 64000,
            "system": SYSTEM_PROMPT,
            "messages": [
                {"role": "user", "content": user_message}
            ],
        },
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--content-dir", required=True)
    ap.add_argument("--subject", required=True)
    ap.add_argument("--unit", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    files = load_content_files(args.content_dir)
    requests = [build_request(f, args.subject, args.unit) for f in files]

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for req in requests:
            f.write(json.dumps(req) + "\n")

    print(f"Built {len(requests)} requests -> {args.out}")
    print("Next: python3 2_submit_batch.py --batch-file", args.out)


if __name__ == "__main__":
    main()
