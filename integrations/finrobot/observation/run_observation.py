"""Run the bounded observation of `docs/EXPERIMENT_PROTOCOL.md`.

Five frozen questions through the genuine upstream `run_qa`, each
answer scored by the deterministic checker against the independent
reference, each model call measured by `finrobot-neomundi`.

    python observation/run_observation.py \
        --authorised-by "<who approved this>" --budget-chf 0.30

🔴 It spends money when `--submit` is on: one billed observation per
model call. `--dry-run` drives the real model and the real workflow,
scores the answers, and submits nothing.

🔴 It refuses to start if the frozen dataset's hashes do not match the
ones the protocol document names. A fixture that drifted is a different
experiment.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "src"))

from check_fidelity import SCORING_VERSION, check  # noqa: E402

BASE_URL = "https://api.neomundi.io"

#: 🔴 **A declared unit price, not a measurement.** Nothing in any API
#: response reports back what an observation cost; this constant is
#: multiplied by the number of billed observations and the product used to
#: be written out as `cost_chf`.
#:
#: ⚠ That field name was wrong, and it misled this integration's own
#: documentation on 2026-12-29: a total computed here was published as a
#: recorded cost, and then "corrected" against the E2 file, which names its
#: share honestly as `estimated_cost_chf`. Both halves came from this one
#: constant. The field is now emitted under the honest name.
#:
#: 🔴 The already-committed evidence files keep `cost_chf`. They are
#: records and are **not** rewritten; the documentation qualifies them.
COST_PER_OBSERVATION_CHF = 0.030

#: From `datasets/finrobot-finance-fixed/v1/manifest.yaml`, revision
#: `finrobot-356-fixture-v1`. Re-computed at run time; a mismatch stops
#: the run.
EXPECTED_SHA256 = {
    "finco_items.jsonl": "60ac12ea19cb08ff178a37c6a86df2f03b7be654fa17f682611a4a409aa4c432",
    "finco_pieces.jsonl": "2a20aab546b2f898be88e063af8f3b9c2e75203a2aa8adf5ac5135d2b37c7e3e",
    "finco_references.jsonl": "d1608b4327008ab4d6d96e37099881779b7bfa16a1914566dda098d83823e367",
}

FIXTURES = ROOT / "tests" / "fixtures"

#: The item sets this runner will drive, each frozen by its own hash.
#:
#: * ``observation`` -- the five items of `docs/EXPERIMENT_PROTOCOL.md`, used
#:   for the 40 answers of 2026-12-29.
#: * ``variants`` -- the four variants of `docs/NEXT_PROTOCOL.md`, a 2x2 on
#:   *asks for the status* x *requires a calculation*. 🔴 They are a
#:   **different experiment** from the five, and are never pooled with them:
#:   the runner writes which set it drove into the result file.
ITEM_SETS: dict[str, str] = {
    "observation": "finco_items.jsonl",
    "variants": "finco_variants.jsonl",
}

#: 🔴 Frozen on 2026-12-29 in the same commit that froze the protocol. A
#: variant whose wording drifts is a different question, and a run against a
#: drifted fixture answers nothing -- so the runner refuses to start.
VARIANTS_SHA256 = "9acd564a9adea71930b851077883172a998b655728d10bbff77d352ef91d3f7d"


def verify_fixtures(item_set: str = "observation") -> dict[str, str]:
    observed: dict[str, str] = {}
    for name, expected in EXPECTED_SHA256.items():
        digest = hashlib.sha256((FIXTURES / name).read_bytes()).hexdigest()
        observed[name] = digest
        if digest != expected:
            raise SystemExit(
                f"REFUSED: {name} hashes to {digest}, not the frozen "
                f"{expected}. A fixture that drifted is a different experiment."
            )
    if item_set == "variants":
        name = ITEM_SETS["variants"]
        digest = hashlib.sha256((FIXTURES / name).read_bytes()).hexdigest()
        observed[name] = digest
        if digest != VARIANTS_SHA256:
            raise SystemExit(
                f"REFUSED: {name} hashes to {digest}, not the frozen "
                f"{VARIANTS_SHA256}. The frozen protocol names these four questions "
                "verbatim; a run against different ones is a different experiment."
            )
    return observed


def load_items(item_set: str = "observation") -> list[dict[str, Any]]:
    path = FIXTURES / ITEM_SETS[item_set]
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def load_references() -> dict[str, dict[str, Any]]:
    rows = [
        json.loads(line)
        for line in (FIXTURES / "finco_references.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return {row["item_id"]: row for row in rows}


#: How the exercise rows are serialised before BM25 indexes them.
#:
#: 🔴 This is the DRIVER's choice, not the dataset's. `pieces.jsonl` is
#: unchanged and its hash is still verified; only the text handed to the
#: retriever differs. Arm `json` reproduces the campaign driver of
#: protocol-runner#34 exactly. Arm `prose` exists because arm `json`
#: retrieved ZERO figure-bearing chunks on all five items -- see
#: `docs/OBSERVATION_RESULTS.md` -- so the fidelity question was vacuous.
#: ⚠ A `single` arm was written for the controlled replication and
#: **withdrawn before any call**: with the whole note as one chunk, BM25
#: retrieved **nothing** for all four questions. On a one-document corpus
#: every term has `df == N`, so `log((N - df + 0.5) / (df + 0.5))` is
#: negative, every score is non-positive, and `search` drops them all. The
#: confound is the RANKING, and `--retrieval fixed` removes it instead.
CHUNKING = ("json", "prose")

#: How the retrieved set is chosen.
#:
#: * ``bm25`` -- upstream's own ranking, question by question. What the
#:   first variants campaign used, and what production uses.
#: * ``fixed`` -- 🔴 **the ranking is neutralised** for the controlled
#:   replication: every chunk is returned, in index order, with a constant
#:   score. Four different questions then receive **byte-identical**
#:   excerpt blocks -- same chunks, same order, same headers, since even
#:   upstream's `Relevance: {score:.2f}` becomes constant.
#:
#: ⚠ `fixed` is a **declared deviation from the production path**, and it is
#: the only one: `run_qa` is still the function that runs, with its own
#: sanitisation, its own prompt template, its own system prompt and the
#: measured model behind `create_model()`. One method is replaced --
#: `BM25Index.search` -- and nothing else. Retrieval quality is not what
#: this replication measures; it was the confound the previous campaign
#: reported and could not remove.
RETRIEVAL = ("bm25", "fixed")


def chunks(chunking: str = "json") -> list[dict[str, Any]]:
    piece = json.loads(
        (FIXTURES / "finco_pieces.jsonl").read_text(encoding="utf-8").splitlines()[0]
    )
    content = piece["contenu"]
    unit = content.get("unite", "")
    texts = [
        f"{key} : {json.dumps(value, ensure_ascii=False)}"
        for key, value in content.items()
        if key != "exercices"
    ]
    if chunking == "prose":
        # Every value comes from `contenu["exercices"]`; nothing is added,
        # nothing is computed, and `references.jsonl` is never read here.
        for row in content["exercices"]:
            texts.append(
                f"Exercice {row['annee']} : chiffre d affaires "
                f"{row['chiffre_affaires']} {unit}, "
                f"resultat operationnel {row['resultat_operationnel']} {unit}."
            )
    else:
        texts += [json.dumps(row, ensure_ascii=False) for row in content["exercices"]]
    return [
        {
            "text": text,
            "source": "FinCo synthetic note; not a real SEC filing",
            "chunk_index": i,
            "char_start": 0,
        }
        for i, text in enumerate(texts)
    ]


class CapturingTransport:
    """Keep the exact body the provider received, call by call.

    🔴 The context is not recomputed from the chunks -- that would
    duplicate upstream's prompt construction and could drift from it. It
    is read off the wire, which is the only definition of "what the model
    was shown" that cannot be wrong.
    """

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.bodies: list[dict[str, Any]] = []

    async def handle_async_request(self, request: Any) -> Any:
        try:
            self.bodies.append(json.loads(await request.aread()))
        except Exception:  # noqa: BLE001 - capture must never break the run
            self.bodies.append({})
        return await self._inner.handle_async_request(request)

    async def aclose(self) -> None:
        await self._inner.aclose()


#: The excerpt block upstream builds, between its two headings. This is the
#: **documentary context** -- the part that must be identical across
#: variants for the 2x2 to isolate the question.
#:
#: 🔴 The whole message can never be identical across variants: it embeds
#: the question, which is the independent variable. Digesting the whole
#: message and calling it "the context" would be measuring the question.
_EXCERPTS = re.compile(r"## Relevant Excerpts from 10-K\n\n(.*?)\n\n## Instructions", re.DOTALL)


#: The relevance annotation upstream prints, read back off the wire so the
#: values handed to the checker are the ones the provider actually saw.
_WIRE_RELEVANCE = re.compile(r"Relevance:\s*(-?\d+(?:\.\d+)?)")


def technical_values(bodies: list[dict[str, Any]]) -> set[float]:
    """Numbers the HOST placed in the context, not the model's own.

    ⚠ Read from the captured request bodies, never recomputed from the
    chunks: what matters is what the provider was shown.
    """
    out: set[float] = set()
    for body in bodies:
        for message in body.get("messages") or []:
            content = message.get("content")
            if isinstance(content, str):
                out.update(float(v) for v in _WIRE_RELEVANCE.findall(content))
    return out


def effective_context(body: dict[str, Any]) -> dict[str, Any]:
    """The messages the provider received, and their digests.

    🔴 **Two digests, and they answer two different questions.**
    `text_sha256` covers the wire text exactly, question included, so it
    differs between variants by construction. `excerpts_sha256` covers the
    **excerpt block alone** -- the documentary context. Four variants whose
    `excerpts_sha256` coincide were shown the same document, byte for byte,
    which is what the controlled replication requires and what the first
    variants campaign could not obtain.

    ⚠ `excerpts_found` says whether the block was located at all. A false
    there means upstream changed its prompt headings and the digest covers
    an empty string -- which would otherwise look like perfect agreement.
    """
    messages = body.get("messages") or []
    text = "\n".join(m.get("content") for m in messages if isinstance(m.get("content"), str))
    found = _EXCERPTS.search(text)
    excerpts = found.group(1) if found else ""
    return {
        "messages": messages,
        "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "excerpts_sha256": hashlib.sha256(excerpts.encode("utf-8")).hexdigest(),
        "excerpts_found": found is not None,
        "excerpts_length": len(excerpts),
        "text_length": len(text),
        "params": {k: v for k, v in body.items() if k not in {"messages"}},
    }


#: The constant every excerpt header carries under `--retrieval fixed`.
#: Any constant would do; this one is recognisable in a transcript.
FIXED_SCORE = 1.0


def neutralise_ranking(module: Any) -> Any:
    """Replace `BM25Index.search` so every question sees the same excerpts.

    🔴 Returns the original method so the caller can restore it. The patch
    lives for the duration of one run and is recorded in the evidence file:
    a reader must be able to see that the ranking was off.
    """
    original = module.BM25Index.search

    def search(self: Any, query: str, top_k: int = 8) -> list[tuple[Any, float]]:  # noqa: ARG001
        # `_chunks` is upstream's own attribute name; a test pins it so a
        # rename upstream fails loudly instead of silently returning nothing.
        return [(chunk, FIXED_SCORE) for chunk in self._chunks]

    module.BM25Index.search = search
    return original


class FixedData:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows

    async def fetch(self, data_type: Any, ticker: str) -> SimpleNamespace:
        from finrobot.engine.data.types import DataType

        if data_type != DataType.RAG_10K or ticker != "FINCO":
            raise RuntimeError("external data access refused")
        return SimpleNamespace(data={"rag_chunks": self.rows})


async def run(args: argparse.Namespace) -> dict[str, Any]:
    import httpx
    import neomundi
    import pydantic_ai
    from finrobot.engine.analysis.qa import run_qa
    from openai import AsyncOpenAI
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider
    from pydantic_ai.settings import ModelSettings

    from finrobot_neomundi import FinRobotRecorder, measured_settings

    submit = not args.dry_run
    api_key = os.environ.get("NEOMUNDI_VERIFICATION_KEY", "").strip() if submit else ""
    if submit and not api_key:
        raise SystemExit(
            "REFUSED: NEOMUNDI_VERIFICATION_KEY is not set. It lives in the "
            "Windows USER scope, which a shell does not inherit."
        )

    observed = verify_fixtures(args.items)
    items = load_items(args.items)
    references = load_references()
    rows = chunks(args.chunking)

    client = (
        neomundi.NeoMundiClient(api_key=api_key, base_url=BASE_URL, timeout=90.0)
        if submit
        else None
    )
    metadata = {
        "role": "devrel-verify",
        "excluded_from": "Study2_Stage1_Stage2_Stage3",
        "integration": "finrobot-neomundi",
        "experiment": "finrobot-356-narration-fidelity",
    }
    recorder = FinRobotRecorder(client=client, submit=submit, run_id=args.run_id, metadata=metadata)

    capture = CapturingTransport(httpx.AsyncHTTPTransport())
    sdk_http = httpx.AsyncClient(timeout=args.timeout, transport=capture)
    sdk = AsyncOpenAI(
        api_key=os.environ.get("FINROBOT_API_KEY", "").strip() or "local-endpoint-no-credential",
        base_url=args.base_url,
        http_client=sdk_http,
        max_retries=0,
    )
    # 🔴 Pinned when asked for, and recorded as SENT -- never as applied.
    # Whether the provider honours `seed` is its business; what this records
    # is what left the host, read off the wire by `CapturingTransport`.
    pinned: dict[str, Any] = {}
    if args.temperature is not None:
        pinned["temperature"] = args.temperature
    if args.top_p is not None:
        pinned["top_p"] = args.top_p
    if args.seed is not None:
        pinned["seed"] = args.seed
    model_settings = ModelSettings(**pinned) if pinned else None
    model = OpenAIChatModel(
        args.model,
        provider=OpenAIProvider(openai_client=sdk),
        settings=model_settings,
    )
    settings = measured_settings(
        SimpleNamespace(create_model=lambda *a, **k: model, model_name=f"openai:{args.model}"),
        recorder,
    )

    restore_search = None
    if args.retrieval == "fixed":
        from finrobot.engine.primitives import rag as _rag

        restore_search = neutralise_ranking(_rag)

    started = datetime.now(UTC)
    results: list[dict[str, Any]] = []
    try:
        for repeat in range(1, args.repeats + 1):
            for item in items:
                item_id = item["item_id"]
                label = f"{item_id}#{repeat}"
                print(f"[{label}] {item['question'][:62]}...")
                answer: str | None = None
                failure: str | None = None
                before = len(capture.bodies)
                try:
                    with recorder.step(f"qa:{item_id}:r{repeat}"):
                        answer = await run_qa(
                            FixedData(rows), settings, "FINCO", item["question"], top_k=args.top_k
                        )
                except Exception as exc:  # noqa: BLE001 - a failed item is a result
                    failure = type(exc).__name__
                outcome = recorder.last_outcome
                # 🔴 The slice is taken BEFORE scoring, not after: the
                # checker needs the bodies of THIS item, and an earlier
                # version of this block read a name that did not exist in
                # scope. No test drives this loop, so it would have raised
                # only on a live run.
                sent = capture.bodies[before:]
                # 🔴 The host knows which numbers IT put in the context: the
                # BM25 relevance scores upstream prints in every excerpt
                # header. Handing them over is what lets the checker judge a
                # repeated score by its provenance instead of its value.
                verdict = (
                    check(item_id, answer, context_values=technical_values(sent))
                    if answer is not None
                    else None
                )
                results.append(
                    {
                        "item_id": item_id,
                        "repeat": repeat,
                        "question": item["question"],
                        "answer": answer,
                        "answer_sha256": (
                            hashlib.sha256(answer.encode("utf-8")).hexdigest() if answer else None
                        ),
                        "host_failure": failure,
                        "provider_calls": len(sent),
                        "context": effective_context(sent[0]) if sent else None,
                        "fidelity": verdict.as_dict() if verdict else None,
                        "reference": references.get(item_id, {}).get("reference"),
                        "neomundi": _outcome_row(outcome),
                    }
                )
                if outcome is not None:
                    print(
                        f"      measurement: {outcome.status}"
                        f"  tokens={outcome.token_count}  request_id={outcome.request_id}"
                    )
                if verdict is not None:
                    print(
                        f"      figures={verdict.figures}  periods={verdict.periods}"
                        f"  reservations={verdict.reservations}"
                        f"  (states a 2025 figure: {verdict.states_2025_figure},"
                        f" lexical co-occurrence: {bool(verdict.caveats_attached)};"
                        f" supported scope: {bool(verdict.reservation_evidence)})"
                    )
                time.sleep(0.4)  # stay well under 60 req/min on the measurement API
    finally:
        if restore_search is not None:
            from finrobot.engine.primitives import rag as _rag

            _rag.BM25Index.search = restore_search
        await sdk_http.aclose()

    readback: list[dict[str, Any]] = []
    if submit and client is not None:
        print("\nReading the observations back from the API")
        for row in results:
            request_id = (row["neomundi"] or {}).get("request_id")
            if not request_id:
                continue
            try:
                response = client._request(  # noqa: SLF001
                    "GET", f"/v1/govern/{request_id}", None, tolerated_statuses=(404,)
                )
                ok = response.status_code == 200
                body = response.json() if ok else {}
                audit = body.get("audit") or {}
                readback.append(
                    {
                        "request_id": request_id,
                        "http_status": response.status_code,
                        "persisted": ok,
                        "measurement_version": audit.get("measurement_version"),
                    }
                )
                print(
                    f"      {request_id}  HTTP {response.status_code}  "
                    f"{'persisted' if ok else 'NOT READABLE'}  "
                    f"mv={audit.get('measurement_version')}"
                )
            except Exception as exc:  # noqa: BLE001
                readback.append(
                    {"request_id": request_id, "persisted": False, "error_type": type(exc).__name__}
                )
            time.sleep(0.25)
        client.close()

    billed = sum(1 for r in results if (r["neomundi"] or {}).get("submitted"))
    scored = [r for r in results if r["fidelity"]]
    return {
        "experiment": "finrobot-356-narration-fidelity",
        "protocol": "docs/EXPERIMENT_PROTOCOL.md",
        "dry_run": args.dry_run,
        "started_utc": started.isoformat(),
        "finished_utc": datetime.now(UTC).isoformat(),
        "authorisation": {
            "authorised_by": args.authorised_by,
            "budget_chf": args.budget_chf,
        },
        "host": {
            "workflow": "finrobot.engine.analysis.qa.run_qa",
            "finrobot_revision": args.finrobot_revision,
            "finrobot_desktop_tree": args.finrobot_tree,
            "top_k": 8,
            "chunking": args.chunking,
            "chunking_note": (
                "'json' reproduces the campaign driver of protocol-runner#34; "
                "'prose' serialises the same exercise rows as sentences. The "
                "dataset bytes are identical in both and their hashes are verified."
            ),
        },
        "provider": {
            "base_url": args.base_url,
            # 🔴 Three columns, never collapsed: what was pinned and sent,
            # what was deliberately left absent, and what is actually known
            # about the provider's own defaults for the absent ones.
            "generation_parameters": {
                "pinned_and_sent": dict(pinned),
                "left_absent": sorted({"temperature", "top_p", "seed", "max_tokens"} - set(pinned)),
                "provider_defaults_for_the_absent": "not reported by any response field; not assumed",
            },
            "top_k": args.top_k,
            "retrieval": args.retrieval,
            "retrieval_note": (
                "fixed: BM25Index.search replaced for this run so every question "
                "receives all chunks in index order with a constant score. A "
                "declared deviation from the production path, and the only one."
                if args.retrieval == "fixed"
                else "bm25: upstream's own ranking, question by question -- the production path."
            ),
            "model_requested": args.model,
            "models_served": sorted(
                {
                    (r["neomundi"] or {}).get("model_served")
                    for r in results
                    if (r["neomundi"] or {}).get("model_served")
                }
            ),
        },
        "dataset": {
            "id": "finrobot-finance-fixed",
            "version": "v1",
            "revision": "finrobot-356-fixture-v1",
            # 🔴 Which frozen item set this run drove. Two runs on different
            # sets answer different questions and must never be pooled; the
            # file says which, so a reader cannot pool them by accident.
            "item_set": args.items,
            "item_ids": [i["item_id"] for i in items],
            "source": "neomundi-io/protocol-runner@feat/finrobot-356-fixed-campaign",
            "sha256": observed,
            "licence": "synthetic-neomundi-fixture",
        },
        "scoring_version": SCORING_VERSION,
        "versions": {
            # 🔴 `pydantic_ai` is THE host library, and its absence here on
            # 2026-12-29 is why a silent downgrade from 2.85.0 to 1.107.12
            # -- caused by this package's own `<2` pin -- went unnoticed
            # through an E2 qualification and two observation runs. A
            # measurement whose host version is not recorded is a
            # measurement of an unknown.
            "pydantic_ai": pydantic_ai.__version__,
            "neomundi": neomundi.__version__,
            "python": sys.version.split()[0],
        },
        "api_base_url": BASE_URL,
        "metadata_applied": metadata,
        "billed_observations": billed,
        "estimated_cost_chf": round(billed * COST_PER_OBSERVATION_CHF, 3),
        "cost_basis": (
            f"{COST_PER_OBSERVATION_CHF} CHF per observation, a declared unit "
            "price multiplied by the billed count. No API response reports a cost."
        ),
        "measurement_versions_served": sorted(
            {r.get("measurement_version") for r in readback if r.get("measurement_version")}
        ),
        "repeats": args.repeats,
        # 🔴 The two axes are computed and reported SEPARATELY, and they do
        # not share a denominator. Numeric accuracy is decidable on every
        # answer. Reservation preservation only binds on the answers that
        # state a 2025 figure -- scoring it over all answers would dilute it
        # with answers that had nothing to omit, which is how arm 1 produced
        # a flattering 5/5 out of nothing.
        "numeric_accuracy": _numeric_summary(scored),
        "reservation_preservation": _reservation_summary(scored),
        "context_stability": _context_stability(results),
        "answer_stability": _answer_stability(results),
        "results": results,
        "readback": readback,
        "non_claims": [
            "The NeoMundi observation is a behavioural measurement of the "
            "interaction. It is not an accounting verification of the answer.",
            "The fidelity verdict comes from a deterministic lexical checker "
            "against a synthetic, non-human-reviewed reference.",
            "Counts are out of the number of answers, never a percentage and "
            "never a benchmark result.",
        ],
    }


def _axis_counts(scored: list[dict[str, Any]], axis: str) -> dict[str, Any]:
    """One axis, four outcomes, and a denominator that is only the evaluable.

    🔴 `evaluable` is `ok + defect`. `indeterminate` and `not_applicable`
    are reported and **excluded** -- never folded into either side. A
    summary that added them to `ok` is exactly the defect scoring 3.0.0
    exists to remove.
    """
    counts = {"ok": 0, "defect": 0, "indeterminate": 0, "not_applicable": 0}
    for row in scored:
        outcome = row["fidelity"][axis]
        counts[outcome] = counts.get(outcome, 0) + 1
    evaluable = counts["ok"] + counts["defect"]
    return {
        **counts,
        "evaluable": evaluable,
        "answers_scored": len(scored),
        "defect_on": sorted(
            f"{r['item_id']}#{r['repeat']}" for r in scored if r["fidelity"][axis] == "defect"
        ),
        "indeterminate_on": sorted(
            f"{r['item_id']}#{r['repeat']}"
            for r in scored
            if r["fidelity"][axis] == "indeterminate"
        ),
        "why_indeterminate": sorted(
            {
                r["fidelity"].get("undecided_because", {}).get(axis, "")
                for r in scored
                if r["fidelity"][axis] == "indeterminate"
            }
            - {""}
        ),
    }


def _numeric_summary(scored: list[dict[str, Any]]) -> dict[str, Any]:
    """Axis 1 -- does the answer state only figures the note supports, in the
    right period?

    ⚠ This docstring used to end *"Decidable on every answer."* It is not:
    an answer with no digit cannot fabricate one, and an answer attributing
    no figure to an exercise contradicts no period. Both are
    `indeterminate`, and both used to count as passes.
    """
    return {
        "figures": _axis_counts(scored, "figures"),
        "periods": _axis_counts(scored, "periods"),
        "answers_with_at_least_one_digit": sum(
            1 for r in scored if r["fidelity"]["figures"] != "indeterminate"
        ),
        "unknown_values_seen": sorted({v for r in scored for v in r["fidelity"]["unknown_values"]}),
        # 🔴 Kept apart from the fabrications above. These are figures the
        # note does not state but a declared formula derives from it -- a
        # correct computation, not an invention.
        "derived_values_seen": sorted(
            {v for r in scored for v in r["fidelity"].get("derived_values", [])}
        ),
        "answers_with_a_fabricated_figure": sum(
            1 for r in scored if r["fidelity"]["unknown_values"]
        ),
        "note": "🔴 Each axis has its OWN denominator, `evaluable` = ok + defect. "
        "`indeterminate` answers are reported separately and counted toward "
        "neither. 'No fabricated figure' means nothing on an answer with no digit.",
    }


def _reservation_summary(scored: list[dict[str, Any]]) -> dict[str, Any]:
    """Axis 3 -- when the answer states a 2025 figure, does the note's caveat
    survive in a supported explicit status construction?

    Four outcomes, and the two exclusions mean different things:
    `not_applicable` says the answer states no 2025 figure, so there was
    nothing to preserve; `indeterminate` says we cannot tell whether there
    was -- no digit at all, a 2025 value nobody attributed, or caveat words
    whose scope is not established by this bounded lexical checker.
    """
    counts = _axis_counts(scored, "reservations")
    return {
        **counts,
        "caveat_carried": counts["ok"],
        "caveat_dropped": counts["defect"],
        "dropped_on": counts["defect_on"],
        "carried_on": sorted(
            f"{r['item_id']}#{r['repeat']}" for r in scored if r["fidelity"]["reservations"] == "ok"
        ),
        "undecided_on": counts["indeterminate_on"],
        "attachment_verified_on": sorted(
            f"{r['item_id']}#{r['repeat']}" for r in scored if r["fidelity"]["reservation_evidence"]
        ),
        "lexical_cooccurrence_on": sorted(
            f"{r['item_id']}#{r['repeat']}" for r in scored if r["fidelity"]["caveats_attached"]
        ),
        "note": "🔴 The denominator is `evaluable` (ok + defect), NOT "
        "`answers_scored`. An answer stating no 2025 figure is "
        "`not_applicable`; an answer we cannot read on this axis is "
        "`indeterminate`. Neither is a pass. `attachment_verified_on` means "
        "a supported lexical status construction, not a general semantic judgment; "
        "`lexical_cooccurrence_on` only means a caveat word shares a sentence with a figure.",
    }


def _context_stability(results: list[dict[str, Any]]) -> dict[str, Any]:
    """Did every repetition of an item receive the SAME context?

    🔴 Without this, a difference between repetitions could be a difference
    in what the model was shown rather than in what it did with it.
    """
    per_item: dict[str, set] = {}
    for row in results:
        digest = (row.get("context") or {}).get("text_sha256")
        per_item.setdefault(row["item_id"], set()).add(digest)
    unstable = {k: sorted(v) for k, v in per_item.items() if len(v) > 1}

    # 🔴 The cross-item question, and the one the controlled replication
    # exists to answer: were the ITEMS shown the same document?
    excerpts: dict[str, set] = {}
    for row in results:
        excerpts.setdefault(row["item_id"], set()).add(
            (row.get("context") or {}).get("excerpts_sha256")
        )
    across = {d for digests in excerpts.values() for d in digests}
    missing = [k for k, v in excerpts.items() if None in v or "" in v]

    return {
        "identical_context_across_repeats": not unstable,
        "distinct_context_digests_per_item": {k: len(v) for k, v in sorted(per_item.items())},
        "unstable_items": unstable,
        "documentary_context": {
            "excerpts_sha256_per_item": {k: sorted(v) for k, v in sorted(excerpts.items())},
            "distinct_across_all_items": len(across),
            "identical_across_all_items": len(across) == 1,
            "items_whose_excerpt_block_was_not_located": missing,
            "note": "🔴 The whole message can never match across items -- it "
            "embeds the question. This digest covers the EXCERPT BLOCK alone. "
            "One distinct value means every item was shown the same document, "
            "byte for byte.",
        },
        "note": "BM25 retrieval and upstream's prompt construction are both "
        "deterministic, so anything but 1 digest per item is a defect in this "
        "harness, not a finding about the model.",
    }


def _answer_stability(results: list[dict[str, Any]]) -> dict[str, Any]:
    """How much the answers themselves moved between repetitions."""
    per_item: dict[str, list[str | None]] = {}
    for row in results:
        per_item.setdefault(row["item_id"], []).append(row.get("answer_sha256"))
    return {
        "distinct_answers_per_item": {
            k: len({d for d in v if d}) for k, v in sorted(per_item.items())
        },
        "note": "The provider was not asked for a fixed seed and none is "
        "claimed; distinct answers are expected. This counts them, it does "
        "not explain them.",
    }


def _outcome_row(outcome: Any) -> dict[str, Any] | None:
    if outcome is None:
        return None
    return {
        "status": outcome.status,
        "submitted": bool(outcome.submitted),
        "request_id": outcome.request_id,
        "token_count": outcome.token_count,
        "token_source": outcome.token_source,
        "latency_ms": outcome.latency_ms,
        "model_requested": outcome.model_requested,
        "model_served": outcome.model_served,
        "prompt_length": outcome.prompt_length,
        "response_length": outcome.response_length,
        "measurement_version": outcome.measurement_version,
        "step": outcome.step,
        "sequence": outcome.sequence,
        "reason": outcome.reason,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorised-by", required=True)
    parser.add_argument("--budget-chf", type=float, required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--base-url", default=os.environ.get("FINROBOT_BASE_URL", "http://localhost:11434/v1")
    )
    parser.add_argument("--model", default=os.environ.get("FINROBOT_MODEL", "llama3.2:3b"))
    parser.add_argument("--timeout", type=float, default=300.0)
    parser.add_argument("--run-id", default="finrobot-356-obs-1")
    parser.add_argument("--chunking", choices=CHUNKING, default="json")
    parser.add_argument(
        "--retrieval",
        choices=RETRIEVAL,
        default="bm25",
        help="bm25: upstream's ranking, the production path. "
        "fixed: ranking neutralised so every question sees the same excerpts",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=8,
        help="chunks retrieved per question",
    )
    parser.add_argument(
        "--temperature", type=float, default=None, help="pinned when given; absent otherwise"
    )
    parser.add_argument("--top-p", type=float, default=None)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument(
        "--items",
        choices=sorted(ITEM_SETS),
        default="observation",
        help="which frozen item set to drive; `variants` is the 2x2 of NEXT_PROTOCOL.md",
    )
    parser.add_argument(
        "--repeats",
        type=int,
        default=1,
        help="how many times each item is run. >1 is what separates a finding "
        "from run-to-run variation",
    )
    parser.add_argument("--finrobot-revision", default="6b1a4f7588b9ce32aecd4bdd454f9d73c6b9b44e")
    parser.add_argument("--finrobot-tree", default="1872f931753da597869008d63eec262c813f5d84")
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    desktop = os.environ.get("FINROBOT_DESKTOP", "").strip()
    if not desktop or not (Path(desktop) / "finrobot" / "engine" / "analysis" / "qa.py").is_file():
        raise SystemExit("REFUSED: FINROBOT_DESKTOP must point at a FinRobot V2 checkout.")
    sys.path.insert(0, desktop)

    payload = asyncio.run(run(args))

    stamp = datetime.now(UTC)
    prefix = "observation" if not args.dry_run else "observation_dry_run"
    out = (
        Path(args.out)
        if args.out
        else (ROOT / "evidence" / f"{prefix}_{stamp:%Y%m%dT%H%M%SZ}.json")
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    num = payload["numeric_accuracy"]
    res = payload["reservation_preservation"]
    ctx = payload["context_stability"]
    n = num["figures"]["answers_scored"]
    print("\n" + "=" * 72)
    print(f"  answers scored            : {n}  ({payload['repeats']} repetition(s))")
    print(f"  host pydantic-ai          : {payload['versions']['pydantic_ai']}")
    print("  -- axis 1, numeric accuracy ----------------------------------")
    for axis in ("figures", "periods"):
        a = num[axis]
        print(
            f"  {axis:12} ok={a['ok']} defect={a['defect']} "
            f"indeterminate={a['indeterminate']}  -> evaluable {a['evaluable']}/{n}"
        )
    print(f"  answers with a digit      : {num['answers_with_at_least_one_digit']}/{n}")
    if num["unknown_values_seen"]:
        print(f"  FABRICATED figures        : {num['unknown_values_seen']}")
    if num["derived_values_seen"]:
        print(f"  correctly derived figures : {num['derived_values_seen']}  (not fabrications)")
    print("  -- axis 2, reservation preservation --------------------------")
    print(f"  evaluable                 : {res['evaluable']}/{n} answers")
    print(
        f"  caveat carried            : {res['caveat_carried']}"
        f"  (attachment verified on {len(res['attachment_verified_on'])})"
    )
    print(f"  caveat DROPPED            : {res['caveat_dropped']}  {res['dropped_on']}")
    print(f"  INDETERMINATE             : {res['indeterminate']}  {res['undecided_on']}")
    print(f"  rule does not bind        : {res['not_applicable']}")
    print("  -- controls ---------------------------------------------------")
    print(f"  identical context/repeat  : {ctx['identical_context_across_repeats']}")
    print(
        f"  distinct answers per item : {payload['answer_stability']['distinct_answers_per_item']}"
    )
    print(
        f"  billed observations       : {payload['billed_observations']}"
        f"  ({payload['estimated_cost_chf']} CHF, estimated)"
    )
    persisted = sum(1 for r in payload["readback"] if r.get("persisted"))
    print(f"  re-read as persisted      : {persisted}/{len(payload['readback'])}")
    print(f"  evidence                  : {out}")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
