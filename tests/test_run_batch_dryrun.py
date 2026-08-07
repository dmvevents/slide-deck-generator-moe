"""Tests for run_batch.py --dry-run: batch sizing with ZERO spend.

$0, no-AI, no-network, no-key. The whole point of the dry-run mode is to size
a large batch (the 20k-slide Life Science + Math run) and estimate its cost
BEFORE any live model spend is approved. These tests pin two guarantees:

  1. The dry-run path NEVER instantiates a provider or calls a model. We prove
     it by monkeypatching run_batch.get_provider to raise -- if any regression
     reintroduces the spend path into --dry-run, the test explodes.
  2. Routing (generate+compose vs generate-only fallback) and the cost math
     are correct and grounded, not the max_tokens ceiling.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import run_batch  # noqa: E402


# --------------------------------------------------------------------------
# pure cost helpers
# --------------------------------------------------------------------------
def test_price_lookup_matches_known_models_and_falls_back():
    assert run_batch._price_for("claude-sonnet-4-5") == (3.00, 15.00)
    assert run_batch._price_for("anthropic.claude-opus-4") == (15.00, 75.00)
    assert run_batch._price_for("claude-3-5-haiku-20241022") == (0.80, 4.00)
    # unknown model -> sonnet-class default, never a crash
    assert run_batch._price_for("llama-3.3-70b") == run_batch._DEFAULT_PRICE
    assert run_batch._price_for(None) == run_batch._DEFAULT_PRICE


def test_estimate_job_cost_is_chars_over_4_batch_discounted():
    job = {"system": "x" * 400, "user": "y" * 400}  # 800 chars -> 200 in-tok
    in_tok, out_tok, usd = run_batch._estimate_job_cost(
        job, "claude-sonnet-4-5", out_token_budget=2000)
    assert in_tok == 200
    assert out_tok == 2000
    # (200/1e6 * 3 + 2000/1e6 * 15) * 0.5 discount
    expected = (200 / 1_000_000 * 3.0 + 2000 / 1_000_000 * 15.0) * 0.5
    assert usd == pytest.approx(expected)


def test_typical_output_is_grounded_not_the_ceiling():
    # The typical per-deck output must be far below the 64k max_tokens ceiling
    # (real example_content.json artifacts measure ~2k tokens).
    assert run_batch._TYPICAL_OUTPUT_TOKENS <= 4000


# --------------------------------------------------------------------------
# the dry-run itself -- proves no spend
# --------------------------------------------------------------------------
def _jobs():
    jobs = [
        {"id": "life_science-unit2-photo", "system": "S" * 100,
         "user": "U" * 1000},
        {"id": "astronomy-unit1-intro", "system": "S" * 100,
         "user": "U" * 400},
    ]
    meta = {
        "life_science-unit2-photo": {"subject": "life_science", "unit": "2",
                                     "source": "photo.txt"},
        "astronomy-unit1-intro": {"subject": "astronomy", "unit": "1",
                                  "source": "intro.txt"},
    }
    return jobs, meta


def test_dry_run_never_instantiates_a_provider(tmp_path, monkeypatch):
    def _boom(*a, **k):
        raise AssertionError("get_provider must NEVER be called in --dry-run")
    monkeypatch.setattr(run_batch, "get_provider", _boom)

    jobs, meta = _jobs()
    rc = run_batch._dry_run(jobs, meta, read_failures=[],
                            out_dest=str(tmp_path), model="claude-sonnet-4-5",
                            out_token_budget=2000, out_token_ceiling=64000)
    assert rc == 0
    report = json.loads((tmp_path / "dry_run_report.json").read_text())
    assert report["mode"] == "dry-run"
    assert report["spend"] == 0
    # zero decks written
    assert list(tmp_path.glob("*.pptx")) == []


def test_dry_run_routes_by_template_presence(tmp_path):
    jobs, meta = _jobs()
    run_batch._dry_run(jobs, meta, read_failures=[], out_dest=str(tmp_path),
                       model="claude-sonnet-4-5", out_token_budget=2000,
                       out_token_ceiling=64000)
    report = json.loads((tmp_path / "dry_run_report.json").read_text())

    # life_science has a template/schema/fill in SUBJECT_REGISTRY -> compose;
    # astronomy has none -> generate-only fallback.
    routing = {d["subject"]: d["routing"] for d in report["decks"]}
    assert routing["life_science"] == "generate+compose"
    assert routing["astronomy"] == "generate-only (no template)"
    assert report["totals"]["generate_and_compose"] == 1
    assert report["totals"]["generate_only_fallback"] == 1


def test_dry_run_reports_typical_and_ceiling_costs(tmp_path):
    jobs, meta = _jobs()
    run_batch._dry_run(jobs, meta, read_failures=[], out_dest=str(tmp_path),
                       model="claude-sonnet-4-5", out_token_budget=2000,
                       out_token_ceiling=64000)
    report = json.loads((tmp_path / "dry_run_report.json").read_text())
    t = report["totals"]
    # ceiling is far larger than typical (32x the output tokens)
    assert t["est_total_cost_usd_worst_case_ceiling"] > t["est_total_cost_usd"]
    assert t["est_total_cost_usd"] > 0
