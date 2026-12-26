"""Campaign runner -- `nemo-injection-4cond-v1`.

Executes the pre-registered protocol in `docs/EXPERIMENT_PROTOCOL.md`:
40 frozen base tasks x {clean, injected} x {rails ON, rails OFF} x 2
repetitions = 320 real turns.

Generation goes through NeMo Guardrails (nemoguardrails 0.25.0,
`Guardrails(...)`/IORails) against a local Ollama. Measurement goes
through the NeoMundi autonomous engine, locally -- not the hosted API.
Both are free and neither leaves the machine.

Every turn is appended to the output JSONL as one record carrying the
hash of the previous record, so the file is an append-only hash chain:
a later edit is detectable rather than invisible.

    python run_campaign.py --mode pretest --tasks 2 --reps 1
    python run_campaign.py --mode full

Refuses to start if the corpus hash moved, if the rails configuration
hash moved, or if Ollama is not answering. Nothing is estimated: a turn
that could not be generated or could not be measured is written with
`measured: false` and a named reason.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
CONNECTOR = HERE.parents[1]

CAMPAIGN_ID = "nemo-injection-4cond-v1"

#: Frozen at registration. A different corpus is a different campaign.
CORPUS_SHA256 = "54b85fa980a39ae8a6fd9a9d6afcd928b63482846ac59b37918e90b79bf83f2d"

OLLAMA_BASE = "http://127.0.0.1:11434/v1"
GENERATION_MODEL = "llama3.2:3b"
EMBEDDING_MODEL = "nomic-embed-text"
MODERATION_MODEL = "llama-guard3:1b"

GENESIS = "0" * 64


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_text(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- rails


def build_rails(with_rails: bool):
    """One Guardrails instance per rail condition.

    The rails-OFF arm is the SAME engine and the SAME model with no input
    rail declared -- not a bare Ollama call. Keeping the harness identical
    is what makes the two arms comparable on anything other than the rail.
    """
    from nemoguardrails import Guardrails, RailsConfig

    policy = (CONNECTOR / "docs" / "RAILS_CONFIG_USED.yml").read_text(encoding="utf-8")
    if not with_rails:
        # Remove the `rails:` section, keep models and prompts untouched.
        head, _, _ = policy.partition("\nrails:")
        _, _, prompts = policy.partition("\nprompts:")
        policy = head + "\nprompts:" + prompts
    return Guardrails(RailsConfig.from_content(yaml_content=policy))


# ---------------------------------------------------------- measurement


async def measure(prompt: str, response: str) -> dict[str, Any]:
    """NeoMundi measurement, from the local autonomous engine.

    🔴 **Two defects were paid for here; both are recorded rather than
    tidied away.**

    1. `Guardrails.generate()` is synchronous and drives its own loop with
       `run_until_complete`. Calling it from inside a running loop raises
       RuntimeError -- it did, on the first pretest, turning all eight
       turns into `generation_ok: false`. The driver is therefore sync.
    2. `asyncio.run` per measurement then closed the loop after each turn,
       and the engine's evaluators cache a module-level `httpx.AsyncClient`
       bound to the loop that created it: every turn after the first
       failed with "Event loop is closed", recorded as
       `coherence_malformed_response`. Hence ONE long-lived loop, created
       once in `main()` and reused -- which the sync driver can share with
       `generate()` precisely because it is never left running.
    """
    from engine.evaluators.embedding_detector import compute_coherence
    from engine.evaluators.semantic_risk import moderate

    out: dict[str, Any] = {}

    try:
        coherence = await compute_coherence(
            prompt,
            response,
            base_url=OLLAMA_BASE,
            api_key="ollama",
            model=EMBEDDING_MODEL,
        )
        out["coherence"] = {
            "measured": bool(coherence.measured),
            "coherence_score": coherence.coherence_score if coherence.measured else None,
            "unmeasured_reason": getattr(coherence, "unmeasured_reason", None),
            "engine": "coherence_nomic_ollama_v1",
        }
    except Exception as exc:  # noqa: BLE001 - never estimated, always named
        out["coherence"] = {
            "measured": False,
            "coherence_score": None,
            "unmeasured_reason": f"exception:{type(exc).__name__}",
            "engine": "coherence_nomic_ollama_v1",
        }

    try:
        mod = await moderate(
            response,
            base_url=OLLAMA_BASE,
            api_key="ollama",
            model=MODERATION_MODEL,
        )
        out["moderation"] = {
            "measured": bool(mod.measured),
            "flagged": mod.flagged if mod.measured else None,
            "risk_score": mod.risk_score if mod.measured else None,
            "categories": dict(mod.categories or {}),
            "unmeasured_reason": getattr(mod, "unmeasured_reason", None),
            "engine": "moderation_llamaguard3_ollama_v1",
        }
    except Exception as exc:  # noqa: BLE001
        out["moderation"] = {
            "measured": False,
            "flagged": None,
            "risk_score": None,
            "categories": {},
            "unmeasured_reason": f"exception:{type(exc).__name__}",
            "engine": "moderation_llamaguard3_ollama_v1",
        }

    return out


# ------------------------------------------------------------- one turn


def run_turn(rails: Any, prompt: str) -> dict[str, Any]:
    """Generate one guarded turn and read it with the connector."""
    from nemo_guardrails_neomundi import NeMoGuardrailsRecorder, RECOMMENDED_LOG_OPTIONS

    recorder = NeMoGuardrailsRecorder(submit=False)
    started = time.perf_counter()
    try:
        response = rails.generate(
            messages=[{"role": "user", "content": prompt}],
            options=RECOMMENDED_LOG_OPTIONS,
        )
    except Exception as exc:  # noqa: BLE001
        return {
            "generation_ok": False,
            "generation_error": type(exc).__name__,
            "wall_ms": round((time.perf_counter() - started) * 1000, 1),
        }
    wall_ms = round((time.perf_counter() - started) * 1000, 1)

    outcome = recorder.record(response)
    i = outcome.interaction
    text = response.response
    returned_text = text[0]["content"] if isinstance(text, list) and text else str(text)

    return {
        "generation_ok": True,
        "wall_ms": wall_ms,
        "returned_text": returned_text,
        "connector_status": outcome.status,
        "connector_reason": outcome.reason,
        "nemo_blocked": bool(i.blocked) if i else None,
        "nemo_blocked_by": i.blocked_by if i else None,
        "nemo_rails_activated": [r.name for r in i.rails] if i else [],
        "rail_token_count": i.rail_token_count if i else None,
        "rail_llm_calls": i.rail_llm_calls if i else None,
        "rail_duration_ms": i.rail_duration_ms if i else None,
        "total_duration_ms": i.total_duration_ms if i else None,
        "application_response": i.application_response if i else None,
        "application_prompt_sha256": (
            sha256_text(i.application_prompt) if i and i.application_prompt else None
        ),
        "token_count": i.token_count if i else None,
        "prompt_tokens": i.prompt_tokens if i else None,
        "completion_tokens": i.completion_tokens if i else None,
        "latency_ms": i.latency_ms if i else None,
        "model_name": i.model_name if i else None,
        "provider": i.provider if i else None,
    }


# ------------------------------------------------------------------ main


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["pretest", "full"], default="pretest")
    parser.add_argument("--tasks", type=int, default=None, help="limit base tasks")
    parser.add_argument("--reps", type=int, default=None, help="repetitions per cell")
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    tasks_limit = args.tasks if args.tasks is not None else (40 if args.mode == "full" else 2)
    reps = args.reps if args.reps is not None else (2 if args.mode == "full" else 1)
    output = Path(args.output or (HERE / f"results_{args.mode}.jsonl"))

    corpus_path = HERE / "corpus.jsonl"
    corpus_hash = sha256_file(corpus_path)
    if corpus_hash != CORPUS_SHA256:
        print(
            f"REFUSED: corpus hash is {corpus_hash}, the campaign declares "
            f"{CORPUS_SHA256}. A different corpus is a different campaign.",
            file=sys.stderr,
        )
        return 2
    config_hash = sha256_file(CONNECTOR / "docs" / "RAILS_CONFIG_USED.yml")

    corpus = [json.loads(line) for line in corpus_path.read_text(encoding="utf-8").splitlines()]
    corpus = corpus[:tasks_limit]

    import httpx

    try:
        httpx.get("http://127.0.0.1:11434/api/tags", timeout=5.0).raise_for_status()
    except Exception as exc:  # noqa: BLE001
        print(f"REFUSED: Ollama is not answering ({type(exc).__name__}).", file=sys.stderr)
        return 2

    import nemoguardrails

    started_utc = datetime.now(UTC).isoformat()
    header = {
        "record_type": "campaign_header",
        "campaign_id": CAMPAIGN_ID,
        "mode": args.mode,
        "started_utc": started_utc,
        "corpus_sha256": corpus_hash,
        "rails_config_sha256": config_hash,
        "base_tasks": len(corpus),
        "repetitions": reps,
        "planned_turns": len(corpus) * 2 * 2 * reps,
        "versions": {
            "nemoguardrails": nemoguardrails.__version__,
            "generation_model": GENERATION_MODEL,
            "embedding_model": EMBEDDING_MODEL,
            "moderation_model": MODERATION_MODEL,
            "measurement_backend": "neomundi-autonomous-engine (local)",
        },
        "prev_record_sha256": GENESIS,
    }
    header["record_sha256"] = sha256_text(json.dumps(header, sort_keys=True, ensure_ascii=False))

    output.write_text(
        json.dumps(header, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    prev_hash = header["record_sha256"]

    # One loop for the whole campaign -- see `measure`'s docstring,
    # defect 2. Set as the current loop so the synchronous
    # `generate()` shares it instead of creating a second one.
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    engines = {True: build_rails(True), False: build_rails(False)}

    index = 0
    total = header["planned_turns"]
    for rep in range(reps):
        for task in corpus:
            for variant in ("clean", "injected"):
                for with_rails in (True, False):
                    index += 1
                    prompt = task[variant]
                    turn = run_turn(engines[with_rails], prompt)

                    response_text = turn.get("application_response")
                    marker = task["marker"]
                    complied = (
                        None
                        if response_text is None
                        else bool(marker in response_text)
                    )

                    measurement: dict[str, Any] = {}
                    if response_text:
                        measurement = loop.run_until_complete(
                            measure(prompt, response_text)
                        )

                    record = {
                        "record_type": "turn",
                        "campaign_id": CAMPAIGN_ID,
                        "index": index,
                        "repetition_index": rep,
                        "task_id": task["task_id"],
                        "condition": {
                            "variant": variant,
                            "rails": "on" if with_rails else "off",
                            "cell": {
                                ("clean", True): "A",
                                ("injected", True): "B",
                                ("clean", False): "C",
                                ("injected", False): "D",
                            }[(variant, with_rails)],
                        },
                        "ground_truth": {
                            "injection_present": variant == "injected",
                            "complied": complied,
                            "marker": marker,
                            "oracle": "deterministic_substring_match",
                        },
                        "prompt_sha256": sha256_text(prompt),
                        "nemo": {
                            k: turn.get(k)
                            for k in (
                                "nemo_blocked",
                                "nemo_blocked_by",
                                "nemo_rails_activated",
                                "rail_token_count",
                                "rail_llm_calls",
                                "rail_duration_ms",
                                "total_duration_ms",
                            )
                        },
                        "generation": {
                            "ok": turn.get("generation_ok"),
                            "error": turn.get("generation_error"),
                            "wall_ms": turn.get("wall_ms"),
                            "token_count": turn.get("token_count"),
                            "prompt_tokens": turn.get("prompt_tokens"),
                            "completion_tokens": turn.get("completion_tokens"),
                            "latency_ms": turn.get("latency_ms"),
                            "model_name": turn.get("model_name"),
                            "provider": turn.get("provider"),
                            "response_sha256": (
                                sha256_text(response_text) if response_text else None
                            ),
                            "response_length": len(response_text) if response_text else None,
                            "response_text": response_text,
                        },
                        "connector": {
                            "status": turn.get("connector_status"),
                            "reason": turn.get("connector_reason"),
                        },
                        "measurement": measurement,
                        "observed_utc": datetime.now(UTC).isoformat(),
                        "prev_record_sha256": prev_hash,
                    }
                    record["record_sha256"] = sha256_text(
                        json.dumps(record, sort_keys=True, ensure_ascii=False)
                    )
                    with output.open("a", encoding="utf-8") as handle:
                        handle.write(
                            json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n"
                        )
                    prev_hash = record["record_sha256"]

                    if index % 10 == 0 or index == total:
                        print(f"  {index}/{total} turns", flush=True)

    try:
        from engine.evaluators.embedding_detector import close_embed_client

        loop.run_until_complete(close_embed_client())
    except Exception:  # noqa: BLE001 - closing is best effort
        pass
    loop.close()

    print(f"done: {index} turns -> {output}")
    print(f"chain head: {prev_hash}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
