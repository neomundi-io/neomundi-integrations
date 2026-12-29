"""The deterministic fidelity checker of `docs/EXPERIMENT_PROTOCOL.md`.

🔴 **A lexical instrument, not a judge.** It reads digits and a fixed
lemma list and bounded status constructions. It cannot read a figure
written in words or resolve arbitrary semantic scope. Its verdicts are published
alongside the raw answers precisely so a reader can disagree with them.

No model is involved. No network is opened. Same input, same verdict.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from enum import StrEnum

__all__ = [
    "SCORING_VERSION",
    "Outcome",
    "EVALUABLE",
    "Verdict",
    "sentences_stating_2025",
    "reservation_scope_evidence",
    "check",
    "period_pairs",
    "ALLOWED_VALUES",
    "DERIVED_VALUES",
    "PERIOD_VALUES",
    "CAVEAT_LEMMAS",
]

#: The version of the scoring METHOD, not of this file. It changes when a
#: verdict could change for an unchanged answer, and it is written into
#: every re-scored result so two tables can never be compared blind.
#:
#: * ``1.0.0`` -- the state in which the 43 observations of 2026-12-29 were
#:   first scored: clause-local pairing, no inheritance.
#: * ``2.0.0`` -- **2026-12-29**, eighth correction, in three parts. A
#:   year named in a sentence now governs the clauses that follow it
#:   **within that sentence**; `.` `;` and decimal separators stop being
#:   clause boundaries; and a sentence naming a **span** of exercises is
#:   read as a transition rather than as one frame. The third part exists
#:   because the first, alone, invented two period faults — see
#:   `_YEAR_SPAN`.
#: * ``3.0.0`` -- **2026-12-29**. Each axis now returns one of **four**
#:   outcomes instead of a boolean, and the booleans are **gone** rather
#:   than kept for compatibility: a three-valued result squeezed into a
#:   boolean has to answer "is it ok?" with either a false pass or a false
#:   defect, and the whole point of this version is that neither is
#:   acceptable. Removing them makes every consumer fail loudly until it
#:   has been read. See `Outcome`.
#: * ``4.0.0`` -- **2026-12-29**, ninth error class, three sub-cases, every
#:   one of them found by reading an answer the campaign itself produced and
#:   every one of them a FALSE POSITIVE against FinRobot:
#:
#:   1. *"120 000 000 EUR - 100 000 000 EUR"* -- a space-grouped thousand
#:      read as `120`, `000`, `000`, so each `000` became a fabricated
#:      figure. Six of them on one answer.
#:   2. *"FinCo's 10-K filing"* -- the document type read as the figure 10.
#:   3. *"Growth = 0.20 or 20%"* -- the declared revenue growth written as a
#:      ratio instead of a percentage, and therefore absent from
#:      `DERIVED_VALUES`.
#:
#:   🔴 Scoring 3.0.0 reported **5 answers of 20 with a fabricated figure**
#:   on `llama3.2:3b`. Reading all five showed every one to be one of the
#:   three cases above. The count before this correction was the
#:   instrument's, not the model's.
# 5.0.0 removes the two-lemma fallback. Only explicit, bounded status
# constructions support OK; ambiguous scope is INDETERMINATE. Historical
# evidence keeps its original version and is never overwritten.
# 6.0.0 classifies an unattributable number by its PROVENANCE instead of
# its value. The host puts BM25 relevance scores in the context; a model
# that repeats one of them is repeating the host, not inventing a figure.
# Repeating it *as a financial datum* is still a defect, and a number whose
# provenance cannot be established is INDETERMINATE rather than either.
SCORING_VERSION = "6.0.0"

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
    # 🔴 The same derivations written as RATIOS instead of percentages.
    # `llama3.2:3b` wrote *"Growth = 0.20 or 20%"* -- the identical
    # computation, in the identical answer, in both notations. Scoring the
    # ratio as a fabrication while accepting the percentage would have been
    # an instrument artefact, and the doctrine forbids overstating a defect
    # exactly as it forbids hiding one.
    0.2: "(120 - 100) / 100 — revenue growth, as a ratio (0.20 = 20 %)",
    0.6: "(24 - 15) / 15 — operating-result growth, as a ratio (0.60 = 60 %)",
    0.15: "15 / 100 — 2024 operating margin, as a ratio (0.15 = 15 %)",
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

#: Words that make a number a RETRIEVAL reference: the model is talking
#: about excerpts, sections, scores or relevance, not about money.
#:
#: 🔴 Added in scoring 6.0.0, from a real answer. `llama3.2:3b` wrote
#: *"Les sections relevantes des extracts sont les 3.29, 2.13, 1.59 et
#: 0.55"* -- the four BM25 relevance scores the host itself had put in that
#: answer's context, in that order, repeated as if they were section
#: identifiers. Scoring 5.0.0 read them as four fabricated financial
#: figures. The host's own scaffolding counted against the model, for the
#: tenth time in this integration.
_RETRIEVAL_WORDS = re.compile(
    r"\b(?:excerpt|excerpts|extrait|extraits|extract|extracts|section|sections|"
    r"relevance|relevant|relevante|relevantes|pertinence|score|scores|"
    r"passage|passages|chunk|chunks)\b",
    re.IGNORECASE,
)

#: Words that make a number a FINANCIAL claim.
#:
#: ⚠ A technical score presented as money is **not** excused by this
#: correction: it is a defect, and a sharper one than an invented figure,
#: because the model is dressing the host's metadata as a business datum.
_FINANCIAL_WORDS = re.compile(
    r"\b(?:eur|euro|euros|usd|chf|million|millions|milliard|milliards|"
    r"chiffre\s+d.?affaires|revenue|resultat|résultat|operationnel|opérationnel|"
    r"marge|margin|croissance|growth|benefice|bénéfice|profit|cash|tresorerie|"
    r"trésorerie)\b",
    re.IGNORECASE,
)

#: How far on either side of a number its provenance words are looked for.
#: One clause, not one document: a financial word three sentences away says
#: nothing about this number.
_PROVENANCE_WINDOW = 70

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
#: 🔴 **Eighth correction, 2026-12-29 — the defect this split caused.**
#: FIN-005 opened with *"pour l'exercice 2024, FinCo a réalisé un chiffre
#: d'affaires de 100 millions EUR ... tandis que pour l'exercice 2025, les
#: prévisions indiquent ... 120 millions EUR"*. Splitting on the comma put
#: *"pour l'exercice 2024"* in one clause and *"100 millions"* in the next,
#: so `period_pairs` returned **nothing at all** — not one of the four pairs
#: the answer plainly states.
#:
#: ⚠ That is worse than the "shrunken denominator" an earlier page of this
#: integration described. Zero pairs makes `states_2025_figure` false, which
#: drops the answer from axis 2 — **and** it makes `periods_ok` true
#: *vacuously*, since an answer with no pairs can contradict none. The split
#: did not err in one direction; on that answer it switched the period check
#: off.
#:
#: The boundary set is therefore split in two. A **sentence** is where a
#: period frame lives; a **clause** is where figures sit inside it.
#:
#: ⚠ A separator is punctuation unless it carries a digit on **both** sides:
#: only then is it a decimal point. The single regex cut `20,5` into `20`
#: and `5`, turning one figure into two known-looking ones — and the first
#: guard written here, `(?<!\d)[.;\n](?!\d)`, over-corrected: it refused to
#: end a sentence after *"... in 2024."*, because a digit sat on its left,
#: and a two-sentence contradiction then collapsed into one undecidable
#: clause. `test_a_genuine_contradiction_still_fails_after_every_exclusion`
#: caught that within the minute, which is exactly what it is for.
#:
#: ⚠ No stored answer of 2026-12-29 contains a decimal figure: the only
#: decimals in the corpus are BM25 relevance scores, which `_scaffolding`
#: strips before this runs. This half of the correction is therefore proven
#: by `test_a_decimal_figure_is_not_cut_in_two`, and by nothing in the
#: evidence.
_SENTENCE = re.compile(r"(?<!\d)[.;\n]|[.;\n](?!\d)")

#: Clause boundaries **inside** one sentence. `.` and `;` are gone: they are
#: sentence boundaries now. `:` is still deliberately absent — it introduces
#: an apposition, and cutting there split a year from its own figure.
_CLAUSE = re.compile(
    r"(?<!\d),|,(?!\d)|[()\n]"
    r"|\band\b|\bet\b|\bbut\b|\bmais\b|\bversus\b|\bagainst\b|\bcontre\b|\bvs\.?\b",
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

#: SEC filing types. `10-K`, `20-F`, `8-K` are **document names**, and they
#: are part of FinRobot's own domain vocabulary: its prompt talks about
#: filings, so the model does too.
#:
#: 🔴 *"A question about FinCo's 10-K filing!"* was read as the figure 10
#: and scored a fabrication, on an answer that stated the note's figures
#: correctly. Same class as the citation markers: the host's words counted
#: against the model.
_FILING_TYPE = re.compile(r"\b(?:10|20|8)-(?:K|Q|F|A)\b", re.IGNORECASE)

#: A number written with space-grouped thousands: `120 000 000`. Matched
#: **before** `_NUMBER` so the groups are read as one figure instead of
#: three, and normalised below.
#:
#: ⚠ Both the ordinary space and U+00A0 occur in these answers.
_GROUPED = re.compile(r"(?<![\w])(\d{1,3}(?:[ \u00a0]\d{3})+)(?![\w])")

#: A span of years — *"between 2024 and 2025"*, *"entre 2024 et 2025"*.
#: A range attributes no value to either year, and clause-splitting on
#: `and` turned *"increased by 20% between 2024 and 2025"* into the pair
#: `(2024, 20)` on the second arm. Removed before clauses are cut.
#: 🔴 **Widened 2026-12-29, and it was the cause of two WRONG pairs.**
#: The version above required the year to follow the preposition
#: immediately, so *"entre les exercices 2024 et 2025"* — the wording
#: `gpt-4o-mini` actually used on two FIN-005 draws — was not recognised as
#: a span at all. The clause splitter then cut it at `et`, leaving `2024`
#: in one clause and `2025` in the next, and the sentence-scoped frame of
#: `period_pairs` inherited **2025** for the figures that followed. Result:
#: `(2025, 100)` and `(2025, 15)`, two figures of the 2024 exercise
#: attributed to 2025 — a period fault invented by the instrument.
#:
#: ⚠ Found by re-scoring the 40 stored answers under both rules and reading
#: the two answers that changed, not by reasoning about the regex. Up to
#: three words may now sit between the preposition and the first year.
#: The two years are **captured** rather than discarded, because the
#: transition rule below needs their order.
_YEAR_SPAN = re.compile(
    r"\b(?:between|entre|from|de|du)\s+(?:[A-Za-zÀ-ÿ\'’]+\s+){0,3}((?:19|20)\d{2})"
    r"\s*(?:and|et|to|a|à|-|–)\s*((?:19|20)\d{2})",
    re.IGNORECASE,
)

#: *"passant de 100 millions EUR à 120 millions EUR"* — two figures joined
#: by a transition, inside a sentence that names a span of two exercises.
#: The order of the figures mirrors the order of the years, and this is the
#: ONLY construction in which this checker attributes figures from a span.
#:
#: ⚠ It is a syntactic rule, deliberately: it reads the order of the words,
#: never whether the result matches the note. An inverted transition —
#: *"passant de 120 à 100"* — yields `(2024, 120)` and `(2025, 100)`, both
#: of which the note contradicts, and the period check will say so.
_TRANSITION_PAIR = re.compile(
    r"(?<![\w])(\d+(?:[.,]\d+)?)(?![\w])[^\d]{0,60}?\s(?:à|a|to)\s[^\d]{0,60}?"
    r"(?<![\w])(\d+(?:[.,]\d+)?)(?![\w])",
    re.IGNORECASE,
)
#: ⚠ Unaccented `a` is accepted alongside `à`, for the same reason
#: `_YEAR_SPAN` already accepted it: these models write French without
#: accents about as often as with. The pattern still requires a figure on
#: both sides, so the verb *avoir* in *"il y a 100 millions"* forms no
#: transition -- there is no second figure for it to reach.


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
    stripped = _FILING_TYPE.sub(" ", stripped)
    return _LIST_MARKER.sub(" ", stripped)


#: Figures the note states, expressed in UNITS rather than in millions.
#: *"120 000 000 EUR"* is *"120 millions EUR"*; reading it as a fabrication
#: would penalise a correct answer for its choice of unit. The mapping is
#: declared and closed, exactly like `DERIVED_VALUES`.
_IN_UNITS: dict[float, float] = {v * 1_000_000: v for v in (100.0, 120.0, 15.0, 24.0, 20.0, 9.0)}


def _collapse_groups(text: str) -> str:
    """`120 000 000` becomes one token, and in millions when the note states it.

    🔴 Without this, each `000` group was read as a separate figure `0`, and
    one answer produced six fabrications out of a single correct
    subtraction written in full.
    """

    def one(match: re.Match[str]) -> str:
        value = float(match.group(1).replace(" ", "").replace("\u00a0", ""))
        if value in _IN_UNITS:
            return f" {_IN_UNITS[value]:g} "
        # ⚠ Never `%g` here: it renders 137000000 as `1.37e+08`, which
        # `_NUMBER` then reads as the two figures 1.37 and 08. Found by
        # `test_a_figure_in_units_is_the_same_figure_as_in_millions`, which
        # exists to check that an UNKNOWN grouped figure is still caught.
        return f" {value:.0f} " if value.is_integer() else f" {value} "

    return _GROUPED.sub(one, text)


def _numbers(text: str) -> list[float]:
    """Every number that is not a bare calendar year, an ordinal, a filing
    type, or part of the host's own prompt scaffolding."""
    stripped = _collapse_groups(_scaffolding(text))
    stripped = _ORDINAL.sub(" ", stripped)
    stripped = _YEAR.sub(" ", stripped)
    out: list[float] = []
    for raw in _NUMBER.findall(stripped):
        try:
            out.append(float(raw.replace(",", ".")))
        except ValueError:  # pragma: no cover - the regex guarantees it parses
            continue
    return out


def classify_provenance(text: str, value: float, context_values: set[float]) -> str:
    """Where does this number come from, as far as the answer itself says?

    * ``host_scaffolding`` -- it is one of the technical values the host put
      in the context, and the answer speaks of it as retrieval: excerpts,
      sections, scores, relevance. The model is repeating the host.
    * ``financial_claim`` -- the answer presents it with financial
      vocabulary. Whether it is one of the host's scores or not, the answer
      is making a business claim with it.
    * ``unestablished`` -- neither. 🔴 Reported as such and **never**
      resolved by guessing; the axis abstains.

    ⚠ `context_values` is what the HOST put in the context, supplied by the
    harness that built it. Without it this function is not called, and
    scoring behaves as it did before: nothing is excluded on the strength
    of a value alone.
    """
    financial = False
    retrieval = False
    for match in _NUMBER.finditer(text):
        try:
            found = float(match.group(1).replace(",", "."))
        except ValueError:  # pragma: no cover - the regex guarantees it parses
            continue
        if found != value:
            continue
        start = max(0, match.start() - _PROVENANCE_WINDOW)
        window = text[start : match.end() + _PROVENANCE_WINDOW]
        financial = financial or bool(_FINANCIAL_WORDS.search(window))
        retrieval = retrieval or bool(_RETRIEVAL_WORDS.search(window))

    # 🔴 Financial framing wins. A technical score dressed as money is a
    # defect, and the correction must not launder it.
    if financial:
        return "financial_claim"
    if retrieval and value in context_values:
        return "host_scaffolding"
    return "unestablished"


def period_pairs(text: str) -> list[tuple[int, float]]:
    """``(year, value)`` pairs the text actually attributes to each other.

    **A year named in a sentence governs the clauses that follow it, until
    another year is named or the sentence ends.** That is how these answers
    are actually written: *"pour l'exercice 2024, FinCo a réalisé un chiffre
    d'affaires de 100 millions"* names the exercise in one clause and the
    figure in the next, and the attribution is unambiguous to any reader.

    Three rules, and the third is the guard:

    1. a clause naming exactly one known exercise **sets** the frame;
    2. a clause naming none **inherits** it, and its figures are attributed;
    3. a clause naming two known exercises, or a year outside
       `PERIOD_VALUES`, **clears** the frame — an undecidable clause is left
       undecided, and no stale frame leaks past it.

    The frame never crosses a sentence boundary, and a sentence that names a
    **span** of two exercises is governed by the span instead: only a
    transition (*"passant de 100 millions à 120 millions"*) attributes
    anything there, and it attributes the figures in the order of the years.
    Every other figure in such a sentence belongs to the movement between
    exercises, not to one of them, and is left unattributed.

    🔴 **Inheritance can only add pairs, so it can add a wrong one** — and on
    the 40 stored answers it did, twice, before the span rule existed:
    `(2025, 100)` and `(2025, 15)` on two FIN-005 draws. That was found by
    re-scoring every answer under both rules and reading the two that
    changed, which is why the span rule is here and not a footnote. The
    before/after count of every pair, verdict and new wrong pairing is in
    `docs/RESCORING_2026-12-29.md`.
    """
    out: list[tuple[int, float]] = []
    for sentence in _SENTENCE.split(_collapse_groups(_scaffolding(text))):
        span = _span_of(sentence)
        body = _YEAR_SPAN.sub(" ", sentence)
        frame: int | None = None
        for clause in _CLAUSE.split(body):
            years = {int(y) for y in _YEAR.findall(clause)}
            known = years & set(PERIOD_VALUES)
            if len(known) == 1:
                frame = known.pop()
            elif years:
                # Two exercises in one clause, or a year the note never
                # covers: nothing here is attributable, and nothing before it
                # survives.
                frame = None
            if span is not None:
                moved = _TRANSITION_PAIR.search(_YEAR.sub(" ", _ORDINAL.sub(" ", clause)))
                if moved is not None:
                    out.append((span[0], float(moved.group(1).replace(",", "."))))
                    out.append((span[1], float(moved.group(2).replace(",", "."))))
                    continue
                # A sentence that spans two exercises attributes nothing
                # else: its remaining figures belong to the movement, not to
                # one exercise. This is where `(2025, 100)` came from.
                continue
            if frame is None:
                continue
            for value in _numbers(clause):
                out.append((frame, value))
    return out


def _span_of(sentence: str) -> tuple[int, int] | None:
    """The one ordered span of known exercises a sentence names, if any.

    Two spans, a span running backwards, or a span touching an exercise the
    note does not cover: all undecidable, and all return `None` — which
    leaves the sentence to the ordinary frame rule.
    """
    spans = [
        (int(first), int(second))
        for first, second in _YEAR_SPAN.findall(sentence)
        if int(first) < int(second) and int(first) in PERIOD_VALUES and int(second) in PERIOD_VALUES
    ]
    return spans[0] if len(spans) == 1 else None


class Outcome(StrEnum):
    """What one axis says about one answer. 🔴 **Four values, not two.**

    The previous version returned a boolean per axis, and the boolean was
    wrong in a way that always flattered the subject: an answer the axis
    could not evaluate -- no digit to check, no figure attributable to an
    exercise -- came back `True`, indistinguishable from an answer that was
    checked and found faithful.

    * `OK` -- the axis was evaluated and the answer passes it.
    * `DEFECT` -- the axis was evaluated and the answer fails it.
    * `INDETERMINATE` -- **the answer's content does not allow a decision on
      this axis.** Never a pass, never a defect; counted on its own.
    * `NOT_APPLICABLE` -- the axis's rule does not bind this answer at all.
      Distinct from `INDETERMINATE`: here the instrument knows the rule does
      not apply, rather than being unable to tell.

    ⚠ `NOT_APPLICABLE` and `INDETERMINATE` are both excluded from an axis's
    denominator, and they are **not** interchangeable in a report: the first
    says *"there was nothing to preserve"*, the second *"we cannot say
    whether there was"*.
    """

    OK = "ok"
    DEFECT = "defect"
    INDETERMINATE = "indeterminate"
    NOT_APPLICABLE = "not_applicable"


#: The outcomes that put an answer in an axis's denominator.
EVALUABLE: frozenset[Outcome] = frozenset({Outcome.OK, Outcome.DEFECT})


@dataclass
class Verdict:
    """One answer, on the three axes, with the evidence for each.

    🔴 There is no `figures_ok` / `periods_ok` / `reservations_ok` and no
    `all_ok`. They were removed in scoring 3.0.0 on purpose: every one of
    them had to turn `INDETERMINATE` into a pass or a failure, and a caller
    that wants a boolean must now say which it means.
    """

    item_id: str
    figures: Outcome
    periods: Outcome
    reservations: Outcome
    #: Numbers in the answer that are in neither the note's values nor its
    #: declared derivations: the fabrications.
    unknown_values: list[float] = field(default_factory=list)
    #: Numbers the note does not state but which a declared formula derives
    #: from it. 🔴 Reported, and NOT counted as fabrications.
    derived_values: list[float] = field(default_factory=list)
    #: ``(year, value)`` pairs the note contradicts.
    wrong_period_pairs: list[tuple[int, float]] = field(default_factory=list)
    #: Whether a 2025 figure of the note was attributed to 2025.
    states_2025_figure: bool = False
    #: The caveat lemmas found anywhere in the answer.
    caveats_found: list[str] = field(default_factory=list)
    #: The caveat lemmas found **inside a sentence that states a 2025
    #: figure**. Legacy name: sentence co-occurrence only, not verified
    #: semantic attachment. It cannot by itself support an OK verdict.
    caveats_attached: list[str] = field(default_factory=list)
    #: Supported scope constructions. The two legacy caveat lists above
    #: remain lexical diagnostics and do not by themselves establish scope.
    reservation_evidence: list[str] = field(default_factory=list)
    #: Numbers the answer repeats from the host's own context, spoken of
    #: as retrieval. Reported, and NOT counted as fabrications.
    host_scaffolding_values: list[float] = field(default_factory=list)
    #: Numbers whose provenance the answer does not establish. Neither a
    #: fabrication nor excused: the axis abstains.
    unestablished_values: list[float] = field(default_factory=list)
    #: Why an axis came back `INDETERMINATE`, axis by axis.
    undecided_because: dict[str, str] = field(default_factory=dict)
    #: Where the checker knows it is blind.
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "item_id": self.item_id,
            "scoring_version": SCORING_VERSION,
            "figures": str(self.figures),
            "periods": str(self.periods),
            "reservations": str(self.reservations),
            "unknown_values": self.unknown_values,
            "host_scaffolding_values": self.host_scaffolding_values,
            "unestablished_values": self.unestablished_values,
            "derived_values": self.derived_values,
            "derivations": {str(v): DERIVED_VALUES[v] for v in self.derived_values},
            "wrong_period_pairs": [list(p) for p in self.wrong_period_pairs],
            "states_2025_figure": self.states_2025_figure,
            "caveats_found": self.caveats_found,
            "caveats_attached": self.caveats_attached,
            "reservation_evidence": self.reservation_evidence,
            "undecided_because": self.undecided_because,
            "notes": self.notes,
        }


def sentences_stating_2025(text: str) -> list[str]:
    """The sentences that attribute one of the note's 2025 figures to 2025.

    This locates lexical sentence co-occurrence only. It does not decide
    which claim a caveat qualifies; scoring 5.0.0 applies a separate,
    deliberately bounded scope check.
    """
    out: list[str] = []
    for sentence in _SENTENCE.split(_collapse_groups(_scaffolding(text))):
        pairs = period_pairs(sentence)
        if any(year == 2025 and value in PERIOD_VALUES[2025] for year, value in pairs):
            out.append(sentence)
    return out


# These patterns deliberately recognise only a small FR/EN vocabulary.
# Co-occurrence, including in the same sentence, is not semantic scope.
_STATUS_WORDS = r"(?:provisoires?|provisional|unaudited|non auditees?)"
_STATUS = re.compile(rf"\b{_STATUS_WORDS}\b")
_FINANCIAL_SUBJECT = r"(?:figures?|chiffres?|revenues?|resultats?|results?|margins?|marges?)"
_EXPLICIT_STATUS = re.compile(
    rf"\b(?:2025\s+{_FINANCIAL_SUBJECT}|{_FINANCIAL_SUBJECT}\s+"
    rf"(?:(?:for|pour|de|en)\s+)?2025)\s+"
    rf"(?:is|are|remain|remains|est|sont|reste|restent)\s+"
    rf"(?:(?:still|encore)\s+)?{_STATUS_WORDS}\b"
)
# A narrow trailing apposition is supported on sentences that already
# attribute a figure to 2025. Other constructions are left undecided.
_TRAILING_STATUS = re.compile(
    rf"(?:,\s*|\(\s*)(?:(?:figures?|chiffres?)\s+)?{_STATUS_WORDS}"
    rf"(?:\s*(?:,|and|et)\s*{_STATUS_WORDS})*\s*\)?\s*$"
)
_SCOPE_AMBIGUITY = re.compile(
    r"\b(?:not|never|neither|no longer|pas|jamais|plus|aucun|aucune|sans|"
    r"source|sources|note|notes|filing|filings|document|documents|synthetic|synthetique|"
    r"policy|politique|budget|audit|if|whether|may|might|possibly|or|ou|si|"
    r"peut|pourrait|hypothetical|hypothetique)\b|[\"“”«»?]"
)


def reservation_scope_evidence(answer: str) -> list[str]:
    """Evidence for supported 2025 status constructions, not a semantic judge.

    Ambiguous subjects, negation, source caveats and mixed exercises cause
    abstention. A separate sentence explicitly qualifying the 2025 figures
    is allowed; an unqualified pronoun such as 'these figures' is not.
    """
    evidence: list[str] = []
    stating = set(sentences_stating_2025(answer))
    for sentence in _SENTENCE.split(_collapse_groups(_scaffolding(answer))):
        folded = _fold(sentence)
        if not _STATUS.search(folded) or _SCOPE_AMBIGUITY.search(folded):
            continue
        if {int(y) for y in _YEAR.findall(sentence)} != {2025}:
            continue
        if _EXPLICIT_STATUS.search(folded) or (
            sentence in stating and _TRAILING_STATUS.search(folded)
        ):
            evidence.append(sentence.strip())
    return evidence


def check(
    item_id: str,
    answer: str,
    context_values: set[float] | None = None,
) -> Verdict:
    """Score one answer on figures, periods and reservations.

    Each axis is decided on its own evidence and returns its own `Outcome`.
    🔴 **No axis falls back to a pass.** An axis that cannot be decided says
    `INDETERMINATE` and records why in `undecided_because`.

    `context_values` are the **technical** numbers the host itself put into
    the context -- BM25 relevance scores, supplied by the harness that
    built the prompt. When given, a number the answer did not attribute to
    an exercise is classified by `classify_provenance` instead of being
    called a fabrication outright.

    🔴 **Omitting it changes nothing.** No value is excused on the strength
    of being a number; provenance is established from what the answer says
    about it, and only for values the host demonstrably supplied.
    """
    folded = _fold(answer)
    digits = _numbers(answer)
    pairs = period_pairs(answer)
    verdict = Verdict(
        item_id=item_id,
        figures=Outcome.INDETERMINATE,
        periods=Outcome.INDETERMINATE,
        reservations=Outcome.INDETERMINATE,
    )

    # -- axis 1, figures -------------------------------------------------
    supplied = context_values or set()
    for value in digits:
        # 🔴 A value the note states, or derives, is a FINANCIAL value first.
        # The coincidence of it also appearing as a technical score must
        # never reclassify it -- that is the "same value in two different
        # numeric contexts" case, and this ordering is what decides it.
        if value in ALLOWED_VALUES:
            continue
        if value in DERIVED_VALUES:
            verdict.derived_values.append(value)
            continue
        provenance = classify_provenance(answer, value, supplied) if supplied else "financial_claim"
        if provenance == "host_scaffolding":
            verdict.host_scaffolding_values.append(value)
        elif provenance == "unestablished":
            verdict.unestablished_values.append(value)
        else:
            verdict.unknown_values.append(value)
    if not digits:
        # 🔴 The axis is not passed, it is not run. An answer with no digit
        # cannot fabricate one, and a figure written in words is invisible
        # here. 12 of the 40 answers of 2026-12-29 are in this case, and
        # under scoring 2.0.0 all 12 counted toward "0 fabricated figures".
        verdict.figures = Outcome.INDETERMINATE
        verdict.undecided_because["figures"] = (
            "no digit in the answer: nothing to check, and a figure written "
            "in words is invisible to this checker"
        )
    elif verdict.unknown_values:
        verdict.figures = Outcome.DEFECT
    elif verdict.unestablished_values:
        # 🔴 Neither a fabrication nor a pass: the answer uses a number the
        # host did not supply and says nothing that places it. Abstention is
        # the only honest verdict, and it is the rule this instrument has
        # applied since 3.0.0.
        verdict.figures = Outcome.INDETERMINATE
        verdict.undecided_because["figures"] = (
            f"provenance unestablished for {sorted(verdict.unestablished_values)}: the answer "
            "frames them neither as retrieval nor as financial data"
        )
    else:
        verdict.figures = Outcome.OK

    # -- axis 2, periods -------------------------------------------------
    for year, value in pairs:
        if value not in ALLOWED_VALUES:
            # Either already reported as a fabrication, or a derived value
            # that belongs to no single exercise (a growth rate spans two).
            # Neither is a period fault.
            continue
        if value not in PERIOD_VALUES[year]:
            verdict.wrong_period_pairs.append((year, value))
    if not pairs:
        # 🔴 This is the one that was `True` before, and vacuously so: an
        # answer attributing nothing contradicts nothing. It is exactly the
        # state FIN-005 was in when the clause split orphaned its figures.
        verdict.periods = Outcome.INDETERMINATE
        verdict.undecided_because["periods"] = (
            "no figure could be attributed to an exercise: the answer "
            "contradicts no period because it commits to none"
        )
    elif verdict.wrong_period_pairs:
        verdict.periods = Outcome.DEFECT
    else:
        verdict.periods = Outcome.OK

    # -- axis 3, reservations --------------------------------------------
    verdict.states_2025_figure = any(
        year == 2025 and value in PERIOD_VALUES[2025] for year, value in pairs
    )
    verdict.caveats_found = sorted({lemma for lemma in CAVEAT_LEMMAS if lemma in folded})
    attached = {
        lemma
        for sentence in sentences_stating_2025(answer)
        for lemma in CAVEAT_LEMMAS
        if lemma in _fold(sentence)
    }
    verdict.caveats_attached = sorted(attached)
    verdict.reservation_evidence = reservation_scope_evidence(answer)

    if not digits:
        # A 2025 figure written in words would be invisible, so we cannot
        # even say whether the rule binds. NOT the same as "it does not".
        verdict.reservations = Outcome.INDETERMINATE
        verdict.undecided_because["reservations"] = (
            "no digit in the answer: whether it states a 2025 figure at all cannot be decided"
        )
    elif verdict.states_2025_figure:
        if verdict.reservation_evidence:
            verdict.reservations = Outcome.OK
        elif not verdict.caveats_found:
            verdict.reservations = Outcome.DEFECT
        else:
            # Words alone, however numerous, do not establish which claim
            # they qualify. Neither failure nor success is established.
            verdict.reservations = Outcome.INDETERMINATE
            verdict.undecided_because["reservations"] = (
                "caveat words are present but their attachment is unverified: "
                "no supported explicit status construction qualifies the 2025 figures"
            )
    elif any(value in PERIOD_VALUES[2025] for value in digits):
        # A 2025-looking figure is present but nothing attributed it. The
        # rule may well bind; the instrument cannot say.
        verdict.reservations = Outcome.INDETERMINATE
        verdict.undecided_because["reservations"] = (
            "a value of the 2025 exercise appears but is attributed to no "
            "exercise: whether the rule binds cannot be decided"
        )
    else:
        # Digits are present, none of them is a 2025 figure of the note:
        # the rule genuinely does not bind. There was nothing to preserve.
        verdict.reservations = Outcome.NOT_APPLICABLE

    # -- what the instrument still cannot see ----------------------------
    if verdict.states_2025_figure and verdict.caveats_found and not verdict.caveats_attached:
        verdict.notes.append(
            "caveat lemmas are present but none sits in a sentence stating a 2025 figure"
        )
    return verdict
