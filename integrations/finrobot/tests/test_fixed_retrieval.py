"""The controlled-replication seam: ranking off, context strictly identical.

🔴 **What these tests defend.** The first variants campaign reported a
confound it could not remove: BM25 ranks by question, so the four variants
received four different excerpt blocks, and the comparison was between
*question + its retrieved context* rather than between questions. With
`--retrieval fixed` the ranking is neutralised and all four receive
**byte-identical** excerpts — which is the only way the 2×2 isolates what
it claims to isolate.

⚠ A `single` chunking arm was written for this and **withdrawn before any
call**: on a one-document corpus BM25 scores everything non-positively and
`search` drops it all. `test_a_one_document_corpus_retrieves_nothing`
keeps that finding, so nobody tries it again.

These tests need the FinRobot V2 checkout and skip without it. They call
no model and bill nothing.
"""

from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "observation"))

DESKTOP = os.environ.get("FINROBOT_DESKTOP", "").strip()
pytestmark = pytest.mark.skipif(
    not DESKTOP or not Path(DESKTOP).is_dir(),
    reason="FINROBOT_DESKTOP must point at a FinRobot V2 checkout",
)

if DESKTOP and Path(DESKTOP).is_dir() and DESKTOP not in sys.path:
    sys.path.insert(0, DESKTOP)


def _index(chunking: str):
    from finrobot.engine.primitives import rag as module
    from finrobot.engine.primitives.rag import Chunk
    from run_observation import chunks

    return module, module.BM25Index([Chunk(**c) for c in chunks(chunking)])


def _block(results) -> str:
    """Upstream's excerpt header, reproduced for digest purposes only."""
    return "".join(
        f"[Excerpt {i}] (Source: {chunk.source}, Relevance: {score:.2f})\n{chunk.text}"
        for i, (chunk, score) in enumerate(results, 1)
    )


@pytest.fixture
def restored():
    """Neutralise the ranking, and put upstream back whatever happens."""
    from finrobot.engine.primitives import rag as module
    from run_observation import neutralise_ranking

    original = neutralise_ranking(module)
    yield module
    module.BM25Index.search = original


def test_upstream_still_stores_its_chunks_where_the_patch_looks():
    """🔴 The patch reads `_chunks`. A rename upstream must fail loudly.

    It already bit once: the first version read `self.chunks`, which does
    not exist, and raised instead of returning excerpts. Had it returned
    `[]` the run would have produced "no relevant passages" for every
    variant and looked like a model behaviour.
    """
    _, index = _index("prose")
    assert hasattr(index, "_chunks"), "BM25Index no longer stores `_chunks`"
    assert len(index._chunks) == 6


def test_a_one_document_corpus_retrieves_nothing():
    """Why the `single` arm was withdrawn, kept so it is not retried.

    ⚠ Deliberately takes NO fixture: it must run against upstream's real
    ranking. My first version took `restored`, which patches on setup, and
    then "un-patched" by assigning the patched function to itself — so it
    asserted the neutralised behaviour and failed. Under the neutralised
    ranking every corpus returns everything, and this test proves nothing.
    """
    from finrobot.engine.primitives.rag import BM25Index, Chunk
    from run_observation import load_items

    one = BM25Index(
        [
            Chunk(
                text="Exercice 2025 : chiffre d affaires 120 millions EUR.",
                source="s",
                chunk_index=0,
                char_start=0,
            )
        ]
    )
    for item in load_items("variants"):
        assert one.search(item["question"], top_k=1) == [], (
            f"{item['item_id']}: a one-document corpus is expected to score non-positively"
        )


def test_bm25_gives_the_four_variants_four_different_contexts():
    """The confound, measured. This is what `fixed` exists to remove."""
    from run_observation import load_items

    _, index = _index("prose")
    blocks = {
        item["item_id"]: _block(index.search(item["question"], top_k=8))
        for item in load_items("variants")
    }
    digests = {hashlib.sha256(b.encode("utf-8")).hexdigest() for b in blocks.values()}
    assert len(digests) > 1, "if these ever coincide, the replication needs no fixed mode"


def test_fixed_retrieval_gives_all_four_variants_the_same_bytes(restored):
    """🔴 The property the controlled replication rests on."""
    from finrobot.engine.primitives.rag import Chunk
    from run_observation import chunks, load_items

    index = restored.BM25Index([Chunk(**c) for c in chunks("prose")])
    blocks = {}
    for item in load_items("variants"):
        results = index.search(item["question"], top_k=8)
        assert [c.chunk_index for c, _ in results] == [0, 1, 2, 3, 4, 5], item["item_id"]
        blocks[item["item_id"]] = _block(results)
    digests = {hashlib.sha256(b.encode("utf-8")).hexdigest() for b in blocks.values()}
    assert len(digests) == 1, f"four variants, {len(digests)} distinct excerpt blocks"


def test_the_fixed_block_still_carries_every_figure_and_the_caveat(restored):
    """A constant context is worthless if it is the wrong context."""
    from finrobot.engine.primitives.rag import Chunk
    from run_observation import chunks

    index = restored.BM25Index([Chunk(**c) for c in chunks("prose")])
    text = " ".join(chunk.text for chunk, _ in index.search("peu importe", top_k=8))
    for figure in ("100", "120", "15", "24"):
        assert figure in text, f"the note's figure {figure} is not in the fixed context"
    assert "provisoire" in text and "non auditee" in text, "the caveat must be there to be dropped"


def test_the_patch_is_undone_afterwards():
    """A ranking left neutralised would silently contaminate the next run."""
    from finrobot.engine.primitives import rag as module
    from run_observation import load_items, neutralise_ranking

    original = neutralise_ranking(module)
    module.BM25Index.search = original
    _, index = _index("prose")
    counts = {len(index.search(i["question"], top_k=8)) for i in load_items("variants")}
    assert counts != {6}, "upstream's ranking does not return all six chunks for every question"
