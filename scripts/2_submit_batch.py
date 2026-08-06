"""
Step 2: Submit the batch to Anthropic.

SETUP (one-time)
-----------------
    pip install anthropic
    export ANTHROPIC_API_KEY="sk-ant-..."      # from console.anthropic.com -> API Keys

HOW TO RUN
----------
    python3 2_submit_batch.py --batch-file batches/unit3_batch.jsonl

WHAT YOU GET
------------
A batch ID printed to your terminal (and saved to batch_id.txt). You need
this ID to check status and pull results in step 3. Processing usually
finishes in minutes to a few hours -- hard SLA cap is 24 hours.
"""

import argparse
import json
import anthropic


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch-file", required=True)
    args = ap.parse_args()

    requests = []
    with open(args.batch_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                requests.append(json.loads(line))

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from env

    batch = client.messages.batches.create(requests=requests)

    print(f"Submitted batch: {batch.id}")
    print(f"Status: {batch.processing_status}")
    print(f"Requests in batch: {len(requests)}")

    with open("batch_id.txt", "w") as f:
        f.write(batch.id)

    print("\nSaved batch ID to batch_id.txt")
    print("Next: python3 3_check_and_fetch.py")


if __name__ == "__main__":
    main()
