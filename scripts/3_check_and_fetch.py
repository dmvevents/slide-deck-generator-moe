"""
Step 3: Check on the batch, and pull results once it's done.

HOW TO RUN
----------
    # Just check status (run this every so often, or loop it):
    python3 3_check_and_fetch.py

    # Or point at a specific batch ID instead of reading batch_id.txt:
    python3 3_check_and_fetch.py --batch-id msgbatch_abc123

WHAT YOU GET
------------
results/<batch_id>_results.jsonl -- one line per deck, matched back to your
original custom_id. Results are NOT in the same order you submitted them,
which is why custom_id matters.

Note: results expire from Anthropic's servers after 29 days -- this script
downloads them locally immediately, don't rely on re-fetching later.
"""

import argparse
import json
import os
import time
import anthropic


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch-id", default=None)
    ap.add_argument("--wait", action="store_true",
                     help="Poll every 30s until the batch finishes instead of checking once")
    args = ap.parse_args()

    batch_id = args.batch_id
    if not batch_id:
        with open("batch_id.txt") as f:
            batch_id = f.read().strip()

    client = anthropic.Anthropic()

    while True:
        batch = client.messages.batches.retrieve(batch_id)
        print(f"Status: {batch.processing_status}  "
              f"(succeeded={batch.request_counts.succeeded}, "
              f"errored={batch.request_counts.errored}, "
              f"processing={batch.request_counts.processing})")

        if batch.processing_status == "ended":
            break
        if not args.wait:
            print("Batch still processing. Re-run this script later, or add --wait to poll.")
            return
        time.sleep(30)

    os.makedirs("results", exist_ok=True)
    out_path = f"results/{batch_id}_results.jsonl"

    count = 0
    with open(out_path, "w", encoding="utf-8") as out_f:
        for result in client.messages.batches.results(batch_id):
            out_f.write(result.model_dump_json() + "\n")
            count += 1

    print(f"\nSaved {count} results -> {out_path}")
    print("Next: python3 4_fill_template.py --results", out_path)


if __name__ == "__main__":
    main()
