"""
Model-provider abstraction for the slide pipeline.

The pipeline's only dependency on any specific AI vendor is ONE call:
turn (system prompt + schema + lesson text) into slide JSON. Everything
else -- templates, text fitting, layout healing, auditing, PowerPoint
composition -- runs on CPU with no model involved.

This module isolates that one call behind a single interface so the same
pipeline runs against whatever infrastructure is available:

  * "anthropic"  -- Anthropic API (Cam's current setup; batch-capable)
  * "bedrock"    -- AWS Bedrock (Claude, Llama, Titan, etc. via boto3)
  * "openai"     -- any OpenAI-compatible endpoint (vLLM / TGI / SageMaker
                    with an OpenAI shim / Azure OpenAI / OpenAI itself)

Select the backend with the DECK_MODEL_BACKEND env var (default:
"anthropic"). Each backend reads its own config from env vars documented
below. No pipeline code changes when the backend changes.

Every backend exposes the same method:

    generate_batch(jobs) -> dict[str, GenResult]

where `jobs` is a list of {"id": str, "system": str, "user": str} and
GenResult carries .text (the model output) and .ok / .error.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass


DEFAULT_MAX_TOKENS = int(os.environ.get("DECK_MAX_TOKENS", "64000"))


@dataclass
class GenResult:
    id: str
    text: str = ""
    ok: bool = True
    error: str = ""


# --------------------------------------------------------------------------
# Base
# --------------------------------------------------------------------------
class Provider:
    name = "base"

    def generate_batch(self, jobs):
        """jobs: list of {"id","system","user"} -> {id: GenResult}.
        Default: loop the single-call path. Backends with a native batch
        API (Anthropic) override this for throughput/cost."""
        out = {}
        for j in jobs:
            try:
                out[j["id"]] = GenResult(j["id"],
                                         text=self.generate_one(j["system"], j["user"]))
            except Exception as e:  # noqa: BLE001 - report, never crash the batch
                out[j["id"]] = GenResult(j["id"], ok=False, error=str(e))
        return out

    def generate_one(self, system, user):
        raise NotImplementedError


# --------------------------------------------------------------------------
# Anthropic (Cam's current backend; native Batch API)
# --------------------------------------------------------------------------
class AnthropicProvider(Provider):
    name = "anthropic"

    def __init__(self):
        import anthropic
        self._client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
        self.model = os.environ.get("DECK_MODEL", "claude-sonnet-4-5")
        self.poll_s = int(os.environ.get("DECK_BATCH_POLL_SECONDS", "15"))

    def generate_one(self, system, user):
        msg = self._client.messages.create(
            model=self.model, max_tokens=DEFAULT_MAX_TOKENS,
            system=system, messages=[{"role": "user", "content": user}])
        return "".join(b.text for b in msg.content if b.type == "text")

    def generate_batch(self, jobs, progress=None):
        reqs = [{
            "custom_id": j["id"],
            "params": {"model": self.model, "max_tokens": DEFAULT_MAX_TOKENS,
                       "system": j["system"],
                       "messages": [{"role": "user", "content": j["user"]}]},
        } for j in jobs]
        batch = self._client.messages.batches.create(requests=reqs)
        while True:
            batch = self._client.messages.batches.retrieve(batch.id)
            if progress:
                c = batch.request_counts
                progress(f"{c.succeeded} done, {c.processing} processing, "
                         f"{c.errored} errored")
            if batch.processing_status == "ended":
                break
            time.sleep(self.poll_s)
        out = {}
        for r in self._client.messages.batches.results(batch.id):
            d = json.loads(r.model_dump_json())
            cid = d["custom_id"]
            if d["result"]["type"] == "succeeded":
                txt = d["result"]["message"]["content"][0]["text"]
                out[cid] = GenResult(cid, text=txt)
            else:
                out[cid] = GenResult(cid, ok=False,
                                     error=d["result"].get("type", "failed"))
        return out


# --------------------------------------------------------------------------
# AWS Bedrock (Claude / Llama / Titan / Mistral, via the Converse API)
# --------------------------------------------------------------------------
class BedrockProvider(Provider):
    """Uses the Bedrock Converse API, which normalises the message format
    across model families, so the same code works whether the AWS team
    points DECK_MODEL at a Claude, Llama, Mistral, or Titan model id.

    Env:
      AWS creds via the standard chain (instance role / env / profile)
      AWS_REGION           e.g. us-east-1
      DECK_MODEL           a Bedrock model id or inference-profile ARN,
                           e.g. anthropic.claude-3-5-sonnet-20241022-v2:0
      DECK_BEDROCK_MAX_CONCURRENCY  parallel requests (default 4)
    """
    name = "bedrock"

    def __init__(self):
        import boto3
        region = os.environ.get("AWS_REGION", "us-east-1")
        self._client = boto3.client("bedrock-runtime", region_name=region)
        self.model = os.environ["DECK_MODEL"]
        self.concurrency = int(os.environ.get("DECK_BEDROCK_MAX_CONCURRENCY", "4"))

    def generate_one(self, system, user):
        resp = self._client.converse(
            modelId=self.model,
            system=[{"text": system}],
            messages=[{"role": "user", "content": [{"text": user}]}],
            inferenceConfig={"maxTokens": DEFAULT_MAX_TOKENS},
        )
        parts = resp["output"]["message"]["content"]
        return "".join(p.get("text", "") for p in parts)

    def generate_batch(self, jobs, progress=None):
        # Bedrock has an async batch (CreateModelInvocationJob via S3), but
        # for typical unit-sized runs, bounded parallel Converse calls are
        # simpler and fast. Swap in the S3 batch job for very large runs.
        from concurrent.futures import ThreadPoolExecutor, as_completed
        out, done = {}, 0
        with ThreadPoolExecutor(max_workers=self.concurrency) as ex:
            fut = {ex.submit(self._safe, j): j["id"] for j in jobs}
            for f in as_completed(fut):
                res = f.result()
                out[res.id] = res
                done += 1
                if progress:
                    progress(f"{done}/{len(jobs)} generated")
        return out

    def _safe(self, j):
        try:
            return GenResult(j["id"], text=self.generate_one(j["system"], j["user"]))
        except Exception as e:  # noqa: BLE001
            return GenResult(j["id"], ok=False, error=str(e))


# --------------------------------------------------------------------------
# OpenAI-compatible endpoint (vLLM / TGI / SageMaker shim / Azure / OpenAI)
# --------------------------------------------------------------------------
class OpenAICompatProvider(Provider):
    """Any server that speaks the OpenAI Chat Completions API. This is what
    most self-hosted GPU inference stacks expose (vLLM and TGI both do), so
    if the AWS team serves an open-weight model on their GPUs, point us at
    it with two env vars and nothing else changes.

    Env:
      DECK_OPENAI_BASE_URL   e.g. http://their-gpu-host:8000/v1
      DECK_OPENAI_API_KEY    token if the endpoint needs one (else "none")
      DECK_MODEL             served model name
      DECK_OPENAI_CONCURRENCY  parallel requests (default 4)
    """
    name = "openai"

    def __init__(self):
        from openai import OpenAI
        self._client = OpenAI(
            base_url=os.environ.get("DECK_OPENAI_BASE_URL"),
            api_key=os.environ.get("DECK_OPENAI_API_KEY", "none"),
        )
        self.model = os.environ["DECK_MODEL"]
        self.concurrency = int(os.environ.get("DECK_OPENAI_CONCURRENCY", "4"))

    def generate_one(self, system, user):
        r = self._client.chat.completions.create(
            model=self.model, max_tokens=DEFAULT_MAX_TOKENS,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": user}])
        return r.choices[0].message.content or ""

    def generate_batch(self, jobs, progress=None):
        from concurrent.futures import ThreadPoolExecutor, as_completed
        out, done = {}, 0
        with ThreadPoolExecutor(max_workers=self.concurrency) as ex:
            fut = {ex.submit(self._safe, j): j["id"] for j in jobs}
            for f in as_completed(fut):
                res = f.result()
                out[res.id] = res
                done += 1
                if progress:
                    progress(f"{done}/{len(jobs)} generated")
        return out

    def _safe(self, j):
        try:
            return GenResult(j["id"], text=self.generate_one(j["system"], j["user"]))
        except Exception as e:  # noqa: BLE001
            return GenResult(j["id"], ok=False, error=str(e))


# --------------------------------------------------------------------------
# Factory
# --------------------------------------------------------------------------
_BACKENDS = {
    "anthropic": AnthropicProvider,
    "bedrock": BedrockProvider,
    "openai": OpenAICompatProvider,
}


def get_provider():
    """Instantiate the backend named by DECK_MODEL_BACKEND (default
    'anthropic'). Raises a clear error if misconfigured."""
    name = os.environ.get("DECK_MODEL_BACKEND", "anthropic").lower()
    if name not in _BACKENDS:
        raise ValueError(
            f"Unknown DECK_MODEL_BACKEND={name!r}. "
            f"Choose one of: {', '.join(_BACKENDS)}")
    return _BACKENDS[name]()
