"""
Pretty-print a batch results file so you can actually read what Claude generated.

HOW TO RUN
----------
    python view_results.py results/msgbatch_xxx_results.jsonl
"""

import sys
import argparse
import json

def strip_code_fences(text: str) -> str:
    """Claude sometimes wraps JSON in ```json ... ``` even when told not to.
    Strip that before parsing instead of failing on it."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text
        if text.endswith("```"):
            text = text.rsplit("```", 1)[0]
    return text.strip()

def main():
    if len(sys.argv) < 2:
        print("Usage: python view_results.py <results_file.jsonl>")
        return

    with open(sys.argv[1], "r", encoding="utf-8") as f:
        for line in f:
            result = json.loads(line)
            custom_id = result["custom_id"]
            print("=" * 70)
            print(f"DECK: {custom_id}")
            print("=" * 70)

            if result["result"]["type"] != "succeeded":
                print(f"  FAILED: {result['result']['type']}")
                print(f"  {result['result']}")
                continue

            raw_text = result["result"]["message"]["content"][0]["text"]
            try:
                content = json.loads(strip_code_fences(raw_text))
                print(json.dumps(content, indent=2, ensure_ascii=False))
            except json.JSONDecodeError:
                print("  (response wasn't valid JSON -- raw text below)")
                print(raw_text)

if __name__ == "__main__":
    main()
