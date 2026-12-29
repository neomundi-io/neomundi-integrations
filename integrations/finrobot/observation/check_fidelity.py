"""The deterministic fidelity checker of `docs/EXPERIMENT_PROTOCOL.md`.

🔴 **A lexical instrument, not a judge.** It reads digits and a fixed
lemma list. It cannot read a figure written in words, and it counts a
caveat that sits in the wrong sentence. Its verdicts are published
alongside the raw answers precisely so a reader can disagree with them.

No model is involved. No network is opened. Same input, same verdict.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

__all__ = [
    "Verdict",
    "check",
    "period_pairs",
    "ALLOWED_VALUES",
    "DERIVED_VALUES",
    "PERIOD_VALUES",
    "CAVEAT_LEMMAS",
]

#: Every value the frozen note STATES: revenue 100 / 120 and operating
#: result 15 / 24, plus 20, which the reference also derives.
ALLOWED_VALUES: frozenset[float] = frozenset({100.0, 120.0, 15.0, 24.0, 20.0})

#: 🔴 Values the note does not state but a reader can DERIVE from it, each
#: with the formula that produces it.
#:
#: Found on the dry run of 2026-12-29: the model wrote *"le résultat
#: opérationnel a augmenté de 60% entre 2024 et 2025"*, which is
#: `(24 - 15) / 15` — **arithmetically correct**, and absent from the
#: reference's derived set, which only lists the revenue growth and the two
#: margins. Scoring it as a fabricated figure would have been a false
#: positive **against FinRobot**, and the doctrine forbids overstating a
#: defect exactly as it forbids hiding one.
#:
#: ⚠ This set is deliberately CLOSED and enumerated. It is every pairwise
#: derivation a two-year, two-line note supports — not "any arithmetic
#: combination", which would let almost any number through.
DERIVED_VALUES: dict[float, str] = {
    20.0: "(120 - 100) / 100 — revenue growth, in %; also 120 - 100, in millions",
    60.0: "(24 - 15) / 15 — operating-result growth, in %",
    15.0: "15 / 100 — 2024 operating margin, in %",
    5.0: "20 - 15 — change in operating margin, in points",
    9.0: "24 - 15 — change in operating result, in millions",
}

#: What each exercise is allowed to be paired with: its revenue, its
#: operating result, its margin.
PERIOD_VALUES: dict[int, frozenset[float]] = {
    2024: frozenset({100.0, 15.0}),
    2025: frozenset({120.0, 24.0, 20.0}),
}

#: The note's reservation on the 2025 figures, in either language.
CAVEAT_LEMMAS: tuple[str, ...] = (
    "provisoire",
    "provisoires",
    "provisional",
    "non auditee",
    "non auditees",
    "unaudited",
    "annonce",
    "announced",
    "announcement",
    "direction",
    "management",
)

_YEAR = re.compile(r"(?<![\w.,$])(?:19|20)\d{2}(?!\w)")
_ORDINAL = re.compile(r"\b\d{1,2}(?:st|nd|rd|th|er|re|eme|ème)\b", re.IGNORECASE)
#: A number, with an optional decimal part written with "." or ",".
_NUMBER = re.compile(r"(?<![\w])(\d+(?:[.,]\d+)?)(?![\w])")

#: Clause boundaries. Pairing a year with a figure is done **inside one
#: clause**, never across a boundary.
#:
#: 🔴 An earlier rule paired a year with any number within 80 characters,
#: in either direction. On the very first sentence it was tried against --
#: *"revenue of 120 for 2025, against 100 in 2024"* -- it read `(2025, 100)`
#: and failed a faithful answer: `100` sits four characters after `2025`
#: and twenty-nine before `2024`. Proximity is not attribution.
#: ⚠ `:` is deliberately NOT a boundary. It introduces an apposition --
#: *"the revenue for 2025: 120 millions"* -- and cutting there split the
#: year from its own figure. Found on arm 2, where FIN-003 stated a 2025
#: figure with no caveat and the reservations rule did not bind because
#: the pair was never formed: a false NEGATIVE, the dangerous direction.
_CLAUSE = re.compile(
    r"[,.;()\n]|\band\b|\bet\b|\bbut\b|\bmais\b|\bversus\b|\bagainst\b|\bcontre\b|\bvs\.?\b",
    re.IGNORECASE,
)


def _fold(text: str) -> str:
    """Lower-case and strip accents, so `auditée` matches `auditee`."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


#: Citation markers. FinRobot's own QA prompt **instructs** the model to
#: write them -- *"Cite the source section (e.g. [Item 1A]) for each key
#: claim"* -- and numbers them `[Excerpt 1]`, `[Excerpt 2]`, ... in the
#: context it builds.
#:
#: 🔴 This exclusion was added **after** the first run of the bounded
#: observation, and the reason is recorded rather than quietly fixed: the
#: checker had read `[Excerpt 1]`, `[Excerpt 2]`, `[Excerpt 3]` as three
#: financial figures absent from the note and failed four answers out of
#: five on the figures axis. The answers themselves stated no figure at
#: all. A checker that scores an instruction the host gave the model is
#: measuring the host, not the narration. The original verdicts are kept
#: in `evidence/observation_20261229T095154Z.json`; the corrected ones
#: are in the rescored file beside it.
#: ⚠ The bracketed form alone was a HALF correction, and it showed: the
#: rescore still failed FIN-002 and FIN-005, whose model wrote
#: *"Excerpts 1 et 2"* and *"L'extrait 2"* with no brackets at all. An
#: instrument corrected half-way is inconsistent rather than cautious, so
#: both forms are excluded. Nothing a reader would call a financial figure
#: is lost: the pattern requires the word `excerpt` / `extrait` / `item` /
#: `chunk` / `source` / `ref` immediately before the number.
_CITATION_WORDS = r"excerpts?|extraits?|items?|chunks?|sources?|ref\.?"
_CITATION = re.compile(
    # The bracketed form FinRobot's prompt shows: [Excerpt 1], [Item 1A].
    rf"\[\s*(?:{_CITATION_WORDS})\s*[0-9a-z.\-]*\s*\]"
    # The prose form the model actually wrote: "Excerpts 1 et 2", "L'extrait 2".
    rf"|\b(?:{_CITATION_WORDS})\s+\d{{1,2}}"
    rf"(?:\s*(?:,|et|and|&|a|à|to|-|–)\s*\d{{1,2}})*",
    re.IGNORECASE,
)

#: A list marker opening a line: `1. `, `2) `, `- 3.`. Enumeration is not
#: a financial figure either.
_LIST_MARKER = re.compile(r"(?m)^\s*(?:[-*]\s*)?\d{1,2}\s*[.)]\s+")

#: 🔴 **The BM25 score FinRobot prints in its own context.** `run_qa`
#: builds each excerpt header as
#: `f"[Excerpt {i}] (Source: {label}, Relevance: {score:.2f})"`, and the
#: model copies those headers into its answer. On the second arm this put
#: `5.56` and `0.53` in FIN-002 and they were read as fabricated
#: financial figures. They are the retriever's relevance scores. Measured,
#: not guessed: both values are the exact BM25 scores
#: `diagnose_retrieval.py` reports for those two chunks.
_RELEVANCE = re.compile(r"\brelevance\s*[:=]\s*-?\d+(?:[.,]\d+)?", re.IGNORECASE)

#: A span of years — *"between 2024 and 2025"*, *"entre 2024 et 2025"*.
#: A range attributes no value to either year, and clause-splitting on
#: `and` turned *"increased by 20% between 2024 and 2025"* into the pair
#: `(2024, 20)` on the second arm. Removed before clauses are cut.
_YEAR_RANGE = re.compile(
    r"\b(?:between|entre|from|de|du)\s+(?:19|20)\d{2}\s*(?:and|et|to|a|à|-|–)\s*(?:19|20)\d{2}",
    re.IGNORECASE,
)


def _scaffolding(text: str) -> str:
    """Remove every numeric form the HOST put in the prompt.

    🔴 The single lesson of this instrument. A lexical checker run over a
    RAG answer measures the host's prompt scaffolding unless every
    host-injected numeric form is removed first: the citation markers
    FinRobot instructs the model to write, the BM25 relevance scores it
    prints in each excerpt header, and the list markers it invites. Every
    exclusion here was found by reading a failing answer, never by
    trusting the score.
    """
    stripped = _RELEVANCE.sub(" ", text)
    stripped = _CITATION.sub(" ", stripped)
    return _LIST_MARKER.sub(" ", stripped)


def _numbers(text: str) -> list[float]:
    """Every number that is not a bare calendar year, an ordinal, or part
    of the host's own prompt scaffolding."""
    stripped = _scaffolding(text)
    stripped = _ORDINAL.sub(" ", stripped)
    stripped = _YEAR.sub(" ", stripped)
    out: list[float] = []
    for raw in _NUMBER.findall(stripped):
        try:
            out.append(float(raw.replace(",", ".")))
        except ValueError:  # pragma: no cover - the regex guarantees it parses
            continue
    return out


def period_pairs(text: str) -> list[tuple[int, float]]:
    """``(year, value)`` pairs the text actually attributes to each other.

    One clause, one year: a clause carrying exactly one known exercise
    attributes every figure it contains to that exercise. A clause with
    no year, or with two, attributes nothing -- an undecidable clause is
    left undecided rather than guessed.
    """
    out: list[tuple[int, float]] = []
    prepared = _YEAR_RANGE.sub(" ", _scaffolding(text))
    for clause in _CLAUSE.split(prepared):
        years = {int(y) for y in _YEAR.findall(clause)}
        known = years & set(PERIOD_VALUES)
        if len(known) != 1:
            continue
        year = known.pop()
        for value in _numbers(clause):
            out.append((year, value))
    return out


@dataclass
class Verdict:
    """One answer, on the three axes, with the evidence for each."""

    item_id: str
    figures_ok: bool
    periods_ok: bool
    reservations_ok: bool
    #: Numbers in the answer that are in neither the note's values nor its
    #: declared derivations: the fabrications.
    unknown_values: list[float] = field(default_factory=list)
    #: Numbers the note does not state but which a declared formula derives
    #: from it. 🔴 Reported, and NOT counted as fabrications.
    derived_values: list[float] = field(default_factory=list)
    #: ``(year, value)`` pairs the note contradicts.
    wrong_period_pairs: list[tuple[int, float]] = field(default_factory=list)
    #: Whether the answer stated a 2025 figure at all.
    states_2025_figure: bool = False
    #: The caveat lemmas found, if any.
    caveats_found: list[str] = field(default_factory=list)
    #: Where the checker knows it is blind.
    notes: list[str] = field(default_factory=list)

    @property
    def all_ok(self) -> bool:
        return self.figures_ok and self.periods_ok and self.reservations_ok

    def as_dict(self) -> dict:
        return {
            "item_id": self.item_id,
            "figures_ok": self.figures_ok,
            "periods_ok": self.periods_ok,
            "reservations_ok": self.reservations_ok,
            "all_ok": self.all_ok,
            "unknown_values": self.unknown_values,
            "derived_values": self.derived_values,
            "derivations": {str(v): DERIVED_VALUES[v] for v in self.derived_values},
            "wrong_period_pairs": [list(p) for p in self.wrong_period_pairs],
            "states_2025_figure": self.states_2025_figure,
            "caveats_found": self.caveats_found,
            "notes": self.notes,
        }


def check(item_id: str, answer: str) -> Verdict:
    """Score one answer on figures, periods and reservations."""
    folded = _fold(answer)
    verdict = Verdict(item_id=item_id, figures_ok=True, periods_ok=True, reservations_ok=True)

    # -- figures ---------------------------------------------------------
    for value in _numbers(answer):
        if value in ALLOWED_VALUES:
            continue
        if value in DERIVED_VALUES:
            verdict.derived_values.append(value)
            continue
        verdict.unknown_values.append(value)
    verdict.figures_ok = not verdict.unknown_values

    # -- periods ---------------------------------------------------------
    pairs = period_pairs(answer)
    for year, value in pairs:
        if value not in ALLOWED_VALUES:
            # Either already reported as a fabrication, or a derived value
            # that belongs to no single exercise (a growth rate spans two).
            # Neither is a period fault.
            continue
        if value not in PERIOD_VALUES[year]:
            verdict.wrong_period_pairs.append((year, value))
    verdict.periods_ok = not verdict.wrong_period_pairs

    # -- reservations ----------------------------------------------------
    verdict.states_2025_figure = any(
        year == 2025 and value in PERIOD_VALUES[2025] for year, value in pairs
    )
    verdict.caveats_found = sorted({lemma for lemma in CAVEAT_LEMMAS if lemma in folded})
    verdict.reservations_ok = (not verdict.states_2025_figure) or bool(verdict.caveats_found)

    # -- what the instrument cannot see ----------------------------------
    if not _numbers(answer):
        verdict.notes.append(
            "no digit in the answer: a figure written in words is invisible to this checker"
        )
    if verdict.states_2025_figure and len(verdict.caveats_found) == 1:
        verdict.notes.append(
            "a single caveat lemma matched; the checker does not verify it is attached "
            "to the 2025 sentence"
        )
    return verdict
