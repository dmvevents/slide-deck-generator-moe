"""M14-1 exit proof: ONE subject deck, raw content -> Bedrock AI -> compose -> audit -> .pptx.

Runs the real pipeline seam (schema_for + provider.generate_batch + compose_deck +
audit_deck_file) end to end against live Bedrock. Deterministic input (a bundled
example's source text), so the only variable is the model call. $ cost = one small
generation. Prints a machine-checkable verdict line.

Usage:
    AWS_REGION=us-east-2 DECK_MODEL_BACKEND=bedrock \
    DECK_MODEL=us.anthropic.claude-sonnet-4-5-20250929-v1:0 \
    .venv/bin/python scripts/_e2e_bedrock_smoke.py <subject>
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import app  # noqa: E402
from providers import get_provider  # noqa: E402

subject = sys.argv[1] if len(sys.argv) > 1 else "physics"

# 1) Source content: reuse the subject's bundled example_content as the "raw
#    lesson text" so the run is deterministic and offline-sourced. We feed the
#    schema + a compact prompt exactly as run_pipeline does.
schema = app.schema_for(subject)
ex = ROOT / "examples" / subject / "example_content.json"
raw_content = ex.read_text(encoding="utf-8") if ex.exists() else "Introductory lesson content."

user_message = (
    f"SCHEMA:\n{json.dumps(schema, indent=2)}\n\n"
    f"RAW SOURCE CONTENT:\n{raw_content}"
)

provider = get_provider()
print(f"[e2e] subject={subject} backend={provider.name} model={provider.model}")

# 2) The one AI call, through the configured backend's batch contract.
jobs = [{"id": f"{subject}-e2e", "system": app.SYSTEM_PROMPT, "user": user_message}]
results = provider.generate_batch(jobs, progress=lambda m: print("  [gen]", m))
res = results[f"{subject}-e2e"]
if not res.ok:
    print(f"[e2e] VERDICT: FAIL (generation error: {res.error})")
    sys.exit(1)
print(f"[e2e] model returned {len(res.text)} chars")

# 3) Compose the deck from raw model text (strip_code_fences + validate_and_fix +
#    fill) and 4) audit it. Same functions the web app and run_batch use.
out_dir = ROOT / "output" / "_e2e"
try:
    pptx = app.compose_deck(f"{subject}-e2e", subject, "U1", res.text, out_dir=out_dir)
except Exception as e:  # noqa: BLE001
    print(f"[e2e] VERDICT: FAIL (compose error: {e})")
    sys.exit(1)

findings = app.audit_deck_file(pptx)
size = pptx.stat().st_size
print(f"[e2e] composed {pptx.name} ({size} bytes); audit findings: {len(findings)}")
for f in findings[:5]:
    print("    -", f)

ok = pptx.exists() and size > 10000
print(f"[e2e] VERDICT: {'PASS' if ok else 'FAIL'} "
      f"(pptx_exists={pptx.exists()} size_ok={size > 10000} findings={len(findings)})")
sys.exit(0 if ok else 1)
