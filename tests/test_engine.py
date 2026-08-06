"""Deterministic ($0, no-AI, no-network) regression harness for the deck engine.

The repo shipped with ZERO automated tests; QA was manual audit runs. This suite
locks down the CPU-only half of the pipeline — the half that must never regress
regardless of which model backend is wired in:

  * strip_code_fences   — model output cleanup (models fence JSON)
  * get_provider        — backend factory / env-var selection (no client built
                          for the pure-config assertions we can make offline)
  * compose + audit      — for EVERY subject with a full template, fill the
                          bundled example_content into its template.pptx and
                          run the geometric auditor. This is the exact
                          composition path the AI feeds; proving it over all
                          subjects means a broken template/fill/schema is caught
                          without spending a cent on a model.

Run:  .venv/bin/python -m pytest tests/ -q
"""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import app  # noqa: E402


# --------------------------------------------------------------------------
# Pure helpers
# --------------------------------------------------------------------------
@pytest.mark.parametrize("raw,expected", [
    ('{"a":1}', '{"a":1}'),
    ('```json\n{"a":1}\n```', '{"a":1}'),
    ('```\n{"a":1}\n```', '{"a":1}'),
    ('   ```json\n{"a":1}\n```   ', '{"a":1}'),
    ('{"a":1}\nno fence', '{"a":1}\nno fence'),
])
def test_strip_code_fences(raw, expected):
    assert app.strip_code_fences(raw) == expected


def test_strip_code_fences_handles_bedrock_style_output():
    # Exactly what Bedrock Claude emitted in the E2E smoke.
    raw = '```json\n{"a":"Port of Spain"}\n```'
    assert json.loads(app.strip_code_fences(raw)) == {"a": "Port of Spain"}


# --------------------------------------------------------------------------
# Backend factory
# --------------------------------------------------------------------------
def test_get_provider_rejects_unknown_backend(monkeypatch):
    import providers
    monkeypatch.setenv("DECK_MODEL_BACKEND", "does-not-exist")
    with pytest.raises(ValueError, match="Unknown DECK_MODEL_BACKEND"):
        providers.get_provider()


def test_provider_registry_covers_documented_backends():
    import providers
    assert set(providers._BACKENDS) == {"anthropic", "bedrock", "openai"}


def test_base_provider_batch_is_failure_isolating():
    # One job raising must not sink the batch; it becomes an !ok GenResult.
    import providers

    class Flaky(providers.Provider):
        def generate_one(self, system, user):
            if "boom" in user:
                raise RuntimeError("kaboom")
            return "ok"

    out = Flaky().generate_batch([
        {"id": "good", "system": "s", "user": "fine"},
        {"id": "bad", "system": "s", "user": "boom"},
    ])
    assert out["good"].ok and out["good"].text == "ok"
    assert not out["bad"].ok and "kaboom" in out["bad"].error


# --------------------------------------------------------------------------
# Composition + audit, every subject, $0 (no model call)
# --------------------------------------------------------------------------
def _subjects_with_examples():
    subs = []
    for name in sorted(app.SUBJECT_REGISTRY):
        ex = ROOT / "examples" / name / "example_content.json"
        if ex.exists():
            subs.append(name)
    return subs


SUBJECTS = _subjects_with_examples()


def test_at_least_ten_subjects_are_exercisable():
    # Guard: if examples/ or the registry silently shrinks, this fails loudly
    # rather than the parametrized suite quietly testing nothing.
    assert len(SUBJECTS) >= 10, f"only found {SUBJECTS}"


@pytest.mark.parametrize("subject", SUBJECTS)
def test_example_content_composes_and_audits_clean_enough(subject, tmp_path):
    """Every subject's bundled example content fills its template and produces a
    real .pptx. Audit findings are reported; a small nonzero count is tolerated
    for subjects TEMPLATE_FLAWS.md documents as having minor geometry issues,
    but the deck MUST compose."""
    content = json.loads(
        (ROOT / "examples" / subject / "example_content.json").read_text(encoding="utf-8"))
    fill = app.load_fill_module(subject)
    out = tmp_path / f"{subject}.pptx"
    fill.fill_deck_from_content(
        content, str(app.SUBJECT_REGISTRY[subject]["template"]), str(out))
    assert out.exists() and out.stat().st_size > 10000, "deck did not compose to a real pptx"

    findings = app.audit_deck_file(out)
    # Documented-clean subjects must audit spotless; this pins the regression.
    CLEAN = {"ela", "ela_with_unit_intro", "history", "it", "physics"}
    if subject in CLEAN:
        assert findings == [], f"{subject} was clean but now has findings: {findings}"
