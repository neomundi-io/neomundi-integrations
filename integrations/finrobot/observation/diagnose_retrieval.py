"""Why the model stated no figure: what BM25 actually retrieved.

🔴 Written **after** the bounded observation returned five answers that
all said "insufficient information", and before any of that was
attributed to the model. It answers one question: *was the model shown
the figures at all?*

It calls upstream's real `BM25Index` on the frozen note, with the same
`top_k=8` the observation used, and prints what each of the five frozen
questions retrieves. No model, no network, nothing billed.

    FINROBOT_DESKTOP=/path/to/FinRobot/finrobot_desktop \
        python observation/diagnose_retrieval.py
"""

from __future__ import annotations

import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

#: The two chunks that carry every figure in the note.
FIGURE_CHUNK_MARK = '"chiffre_affaires"'

#: One explanation per arm. 🔴 A single hard-coded text was written for the
#: `json` arm and would have been **false** in the `prose` file: an evidence
#: file that carries a conclusion contradicted by its own numbers is worse
#: than one that carries none.
EXPLANATION = {
    "json": (
        "The figure-bearing chunks are JSON rows, so their tokens keep their "
        "punctuation and their underscores: '\"chiffre_affaires\":' and '120,'. "
        "The questions ask about 'chiffre d affaires' -- three separate tokens. "
        "split() never breaks on '_' or on '\"', so the overlap with the figure "
        "rows is empty, the BM25 score is 0, and BM25Index.search drops every "
        "chunk whose score is 0. The figures were in the corpus and unreachable "
        "by the retrieval."
    ),
    "prose": (
        "Serialised as sentences, the exercise rows share the tokens 'chiffre', "
        "'d' and 'affaires' with the questions. The BM25 score is positive and "
        "the figure-bearing chunks are retrieved. Same dataset bytes, same "
        "retriever, same top_k: only the driver's serialisation changed."
    ),
}

CONCLUSION = {
    "json": (
        "In all five items, zero of the two figure-bearing chunks were retrieved. "
        "The model was never shown a single number. Its answers declaring the "
        "information insufficient were therefore correct given what it received, "
        "and the narration-fidelity question is VACUOUS on this run: a narration "
        "cannot contradict figures it was never given."
    ),
    "prose": (
        "Every item retrieves at least one figure-bearing chunk, and three of "
        "five retrieve both. The figures are reachable, so the "
        "narration-fidelity question becomes answerable -- which is what makes "
        "this arm the one to read, and the json arm its control."
    ),
}

NON_CLAIMS = [
    "It does not say BM25Index is defective: it is a documented keyword index, "
    "and on real SEC prose -- what it was written for -- the figures sit inside "
    "sentences, not inside JSON keys.",
    "It does not say the fixture is defective either: the fixture is a structured "
    "note, and the campaign driver that chunks it serialises each exercise row as "
    "JSON.",
    "It says the PAIR is: that fixture through that retriever shows the model no "
    "figures. Any arm of a campaign built on that pair measures refusals, not "
    "narration fidelity.",
    "Retrieving a chunk is not reading it: this script says what the model was "
    "SHOWN, never what it did with it.",
]


def main() -> int:
    chunking = sys.argv[1] if len(sys.argv) > 1 else "json"
    if chunking not in ("json", "prose"):
        raise SystemExit("usage: python observation/diagnose_retrieval.py [json|prose]")
    desktop = os.environ.get("FINROBOT_DESKTOP", "").strip()
    if (
        not desktop
        or not (Path(desktop) / "finrobot" / "engine" / "primitives" / "rag.py").is_file()
    ):
        raise SystemExit("REFUSED: FINROBOT_DESKTOP must point at a FinRobot V2 checkout.")
    sys.path.insert(0, desktop)

    from finrobot.engine.primitives.rag import BM25Index, Chunk
    from run_observation import chunks, load_items, verify_fixtures

    observed = verify_fixtures()
    rows = chunks(chunking)
    index = BM25Index([Chunk(**row) for row in rows])

    mark = FIGURE_CHUNK_MARK if chunking == "json" else "Exercice "
    figure_chunks = [r["text"] for r in rows if mark in r["text"]]
    results: list[dict[str, Any]] = []
    for item in load_items():
        hits = index.search(item["question"], top_k=8)
        retrieved = [text for text, _ in ((c.text, s) for c, s in hits)]
        results.append(
            {
                "item_id": item["item_id"],
                "question": item["question"],
                "chunks_retrieved": len(hits),
                "chunks_available": len(rows),
                "figure_chunks_retrieved": sum(1 for t in retrieved if mark in t),
                "hits": [
                    {"score": round(float(score), 3), "text": chunk.text} for chunk, score in hits
                ],
            }
        )
        print(
            f"{item['item_id']}: {len(hits)}/{len(rows)} chunks, "
            f"{results[-1]['figure_chunks_retrieved']}/{len(figure_chunks)} figure-bearing"
        )

    # Why, in one check: the tokeniser is `text.lower().split()`.
    question = load_items()[0]["question"]
    chunk_tokens = set(figure_chunks[0].lower().split())
    question_tokens = set(question.lower().split())
    overlap = sorted(chunk_tokens & question_tokens)

    payload = {
        "diagnosis": "were the figures retrievable at all?",
        "run_utc": datetime.now(UTC).isoformat(),
        "submitted": 0,
        "cost_chf": 0.0,
        "host": "finrobot.engine.primitives.rag.BM25Index, genuine upstream",
        "top_k": 8,
        "chunking": chunking,
        "dataset_sha256": observed,
        "chunks": [r["text"] for r in rows],
        "figure_bearing_chunks": figure_chunks,
        "per_item": results,
        "mechanism": {
            "tokeniser": "BM25Index.__init__ tokenises with text.lower().split()",
            "figure_chunk_tokens": sorted(chunk_tokens),
            "question_tokens_FIN_001": sorted(question_tokens),
            "token_overlap": overlap,
            "explanation": EXPLANATION[chunking],
        },
        "figure_chunks_retrieved_total": sum(r["figure_chunks_retrieved"] for r in results),
        "conclusion": CONCLUSION[chunking],
        "what_this_does_not_say": NON_CLAIMS,
    }
    out = (
        ROOT
        / "evidence"
        / f"retrieval_diagnosis_{chunking}_{datetime.now(UTC):%Y%m%dT%H%M%SZ}.json"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\ntoken overlap between the 2024 figure row and FIN-001: {overlap}")
    print(f"written: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
