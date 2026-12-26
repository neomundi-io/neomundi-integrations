"""Assemble the library registry by scanning every integration.

There is no central registry file to edit. The source of truth is
``integrations/<slug>/INTEGRATION.yaml``, next to the code it describes, so
adding an integration touches no shared file and cannot conflict with
another integration's pull request.

Everything the library publishes -- the index, the catalogue, the badges,
``registry.json`` -- is derived from here.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
INTEGRATIONS_DIR = ROOT / "integrations"
ARCHIVED_DIR_NAME = "_archived"

#: Package lifecycle. Deliberately separate from evidence: a mature package
#: can be poorly evidenced, and a well-evidenced one can still be alpha.
MATURITY_ORDER = ("experimental", "beta", "stable", "maintained", "deprecated", "archived")

#: Evidence levels, reused verbatim from `neomundi-use-cases/CATALOG.md`
#: rather than redefined. Two competing maturity scales in one organisation
#: end up with both of them wrong.
EVIDENCE_LEVELS = {
    "e0": "nothing probative yet",
    "e1": "offline tests, green across platforms",
    "e2": "plus real execution against production, proof committed",
    "e3": "plus independently reproduced by a third party",
}

PUBLISH_TARGETS = ("pypi", "npm", "none")

#: A compatibility obtained by REUSING an existing connector, rather than by
#: a dedicated package. Declared under a host integration's
#: ``value.compatibilities``, never as a sibling registry: the host's own
#: ``INTEGRATION.yaml`` stays the single source of truth so a compatibility
#: cannot drift from the package it actually runs through.
#:
#: 🔴 Two axes, never mixed -- the same rule the organisation already keeps
#: for audits. ``evidence_level`` is the PROOF axis (E0-E3, reused verbatim
#: from above). ``status`` is the CYCLE axis: a compatibility can be
#: `qualified` at E1 and still be `qualified`, not `in_progress` -- E1 is a
#: truthful, bounded qualification, not a placeholder for E2.
COMPATIBILITY_STATUSES = ("qualified", "in_progress", "blocked")

#: What a commercial reader needs to judge a compatibility without opening
#: its host's README. ``demo`` and ``limits`` are deliberately optional: a
#: compatibility can be real before a runnable demo exists, and a one-line
#: caveat is not always warranted.
COMPATIBILITY_REQUIRED_FIELDS = (
    "slug",
    "name",
    "category",
    "benefit",
    "benefit_fr",
    "integration_type",
    "evidence_level",
    "status",
    "doc",
)

#: What a developer actually installs and runs. Declared, never guessed.
#:
#: 🔴 Added with the `n8n` integration, the first in this library that
#: cannot be Python: n8n's community nodes are npm packages and its
#: verification guidelines forbid run-time dependencies, so no Python SDK
#: can be involved. Everything Python-specific in the tooling is now
#: conditional on this field, and `python` stays the default so no existing
#: manifest changes.
RUNTIMES = ("python", "node")
DEFAULT_RUNTIME = "python"

#: Vertical categories, as a CLOSED domain.
#:
#: 🔴 Opened by the strategic roadmap decision of 2026-12-26
#: (``neomundi-io/neomundi-team``, ``ROADMAP.md``), which named two new
#: verticals and nothing else. A category is added here by a decision, not
#: by an author typing a new string into a manifest -- which is the whole
#: point of a closed list.
#:
#: The rule is the one ``signals_surfaced`` already follows: **absence is a
#: declaration, a misspelling is a refusal.** An integration with no
#: ``category`` declares that it belongs to no named vertical, which is true
#: of every connector built before this date -- a category invented
#: retroactively for them would be a claim nobody made. A name outside this
#: tuple fails the build instead of quietly creating a one-member vertical
#: that no roadmap ever opened.
CATEGORIES = (
    "AI Cybersecurity",
    "Molecular AI",
)

#: What an integration RESTITUTES to its host, out of what the API answered.
#:
#: 🔴 WHY THIS FIELD EXISTS, AND WHY IT IS LIBRARY-WIDE
#:
#: Measured on 2026-12-02 across all ten integrations: not one of them hands
#: the server's governance signal back to its host. The word `decision`
#: appears in several of them and means, every time, the LOCAL decision to
#: submit or refuse -- never `governance.decision`. The n8n connector goes
#: furthest: its transport PARSES `decision` and `measurement.status`, then
#: the node drops both. A host therefore learns THAT something was measured
#: and never WHAT was measured, so it cannot act on anything.
#:
#: That gap is a property of the library, not of one integration. It is
#: declared here, once, in the vocabulary of the served contract.
#:
#: 🔴 THE NAMES ARE NOT INVENTED HERE. Every one is a field of
#: `govern-rest-1.0` as the API serves it -- `governance.decision`,
#: `measurement.status`, the two signal lists, `quality.stability_score`.
#: `measurement_context_id` is the exception and it is named for what it is:
#: the API echoes it in the `X-Measurement-Context` RESPONSE HEADER, not in
#: the body. A third vocabulary, after the server's and the library's, would
#: be the worst option -- the rule `outcome.ts` already states.
#: 🔴 DEUX SURFACES, ET CHAQUE ENTREE DIT LAQUELLE LA SERT.
#:
#: Les huit premieres viennent de `POST /v1/govern` -- l agregat de CLOTURE.
#: Les cinq suivantes viennent de l evenement `governance_signal` du flux --
#: l etat PROVISOIRE a mi-generation. Les melanger sans le dire laisserait
#: lire un nombre provisoire comme un nombre publie, et ce sont deux echelles.
SIGNALS_SURFACED = {
    "decision": "governance.decision -- ALLOW or FLAG, the engine's verdict",
    "decision_basis": "governance.decision_basis -- measured thresholds, or an incomplete measurement",
    "reasons": "governance.reasons -- why, in the engine's own words",
    "measurement_status": "measurement.status -- how much of the expected measurement happened",
    "measured_signals": "the signals that came back usable",
    "unmeasured_signals": "the signals that did not, and the cause of each",
    "stability_score": "quality.stability_score -- null when the aggregate is withheld",
    "measurement_context_id": "the lane the observation landed in, read from the X-Measurement-Context response header",
    # --- `governance_signal`, le flux : etat PROVISOIRE a mi-generation ---
    "signal_freshness": (
        "governance_signal.measurement.signals_fresh / signals_stale -- which "
        "measured inputs are still within their freshness bound and which aged "
        "past it. A property of the INSTRUMENT, never of the content."
    ),
    "provisional_stability": (
        "governance_signal.measurement.stability_score, labelled by value_kind "
        "-- computed on a window, NOT comparable to the closing aggregate"
    ),
    "signal_temporality": (
        "governance_signal.sequence / emitted_at / at_token -- where in the "
        "generation the signal was emitted, so a consumer detects loss or "
        "disorder without a clock"
    ),
    "change_causes": (
        "governance_signal.changed -- what moved since the previous emission. "
        "The only basis on which a consumer branch usefully fires."
    ),
    "signal_request_id": (
        "governance_signal.request_id -- the same id the closing observation is "
        "persisted under, so an intra-generation signal names verifiable proof"
    ),
    # --- `done.runtime`, le flux : l'ETAT RESOLU de la mesure continue -------
    # 🔴 TROISIEME SURFACE, et elle ne mesure rien.
    #
    # Les huit premieres entrees portent l'agregat de CLOTURE, les cinq
    # suivantes l'etat PROVISOIRE d'une fenetre. Celles-ci ne portent ni l'un
    # ni l'autre : elles disent ce que le serveur a REELLEMENT applique a la
    # demande de mesure continue. Les ranger avec des mesures laisserait lire
    # un etat de canal comme un nombre mesure.
    #
    # ⚠ Les noms restent derives des champs SERVIS, comme `measurement_status`
    # l'est de `measurement.status`. Rien n'est invente ici.
    "runtime_state": (
        "done.runtime.enabled / resolved_from / requested / "
        "platform_and_account_allow -- what the server ACTUALLY applied to the "
        "continuous-measurement request, a refusal included and named. Not a "
        "measurement: the state of a channel."
    ),
    "runtime_silence_means": (
        "done.runtime.silence_means / windows_considered / signals_emitted / "
        "windows_suppressed -- why no signal was emitted. A signal is a CHANGE, "
        "so 'none' covered three incompatible cases; this says which one."
    ),
}

#: 🔴 CE QUE CE DOMAINE N'A PAS, ET C'EST UN ANGLE MORT ASSUME.
#:
#: Toutes les entrees ci-dessus sont des champs que le SERVEUR sert. Il n'y a
#: donc aucun emplacement pour declarer une capacite produite par le
#: CONSOMMATEUR -- typiquement la trace de sa propre decision
#: (`neomundi.consumer.decision/1.0`, `RUNTIME-EXT-41`), qui dit ce que le
#: connecteur a FAIT et non ce que l'API a servi.
#:
#: Elargir ce domaine pour l'y admettre melangerait deux provenances et
#: affaiblirait exactement la garantie qu'il existe pour tenir : « les noms ne
#: sont pas inventes ici ». Un champ DISTINCT est necessaire, et c'est une
#: decision de referentiel -- pas un effet de bord d'un lot produit.

#: 🔴 AN ABSENT DECLARATION IS A DECLARATION, NOT A DEFECT.
#:
#: `signals_surfaced` is deliberately NOT in `REQUIRED_FIELDS`. Nine of the
#: ten integrations surface nothing today, and that is the truth about them,
#: not a hole in their manifest. A field that refused them would make this
#: addition a migration of ten manifests instead of a capability one
#: integration can carry first.
#:
#: The pattern is taken from `launch.py`'s `PLAFOND_DE_LONGUEUR`, audited on
#: 2026-12-02: a provider absent from the table is NOT refused -- it passes,
#: and the summary DECLARES it. « Une table de commodité ne doit jamais
#: devenir un verrou. » So the conformance checker names who surfaces
#: nothing, and blocks nobody for it.
#:
#: ⚠ What IS refused is a name outside the closed domain above. A typo there
#: would publish a capability the API never serves, which is the opposite of
#: a convenience.


class RegistryError(Exception):
    """A registry defect that must fail CI rather than be rendered."""


#: 🔴 The three words a journey cell may carry, and what each ENGAGES.
#:
#: ``proven``     the behaviour was exercised against the PUBLISHED artefact,
#:                in a clean environment, on the date the block declares;
#: ``declared``   the author states it and the repository suite covers it, but
#:                it was not exercised from the published artefact;
#: ``to_qualify`` announced and not yet exercised. ⚠ Never an acquired fact.
#:
#: ⚠ The order matters: it is the order a reader should trust them in, and
#: `render_index.py` renders the marks in it.
JOURNEY_QUALIFICATIONS: tuple[str, ...] = ("proven", "declared", "to_qualify")

#: The six cells, in the order the catalogue renders them -- which is the
#: order a developer meets them in: what he connects, what he gets for free,
#: what he sees, what he obtains, what activation adds, and where to start.
JOURNEY_CELLS: tuple[tuple[str, str, str], ...] = (
    ("connect", "What you can connect", "Ce que vous pouvez connecter"),
    ("without_key", "What you can do with no API key", "Ce que vous pouvez faire sans clé API"),
    ("you_will_see", "What you will see", "Ce que vous allez voir"),
    ("you_will_get", "What you will get", "Ce que vous allez obtenir"),
    ("api_unlocks", "What the NeoMundi API unlocks", "Ce que l'API NeoMundi débloque"),
)


@dataclass
class Integration:
    slug: str
    path: Path
    data: dict[str, Any]
    archived: bool = False
    problems: list[str] = field(default_factory=list)

    # ---------------------------------------------------------------- views

    @property
    def name(self) -> str:
        return str(self.data.get("name") or self.slug)

    @property
    def runtime(self) -> str:
        return str(self.data.get("runtime", DEFAULT_RUNTIME)).lower()

    @property
    def is_python(self) -> bool:
        return self.runtime == "python"

    @property
    def category(self) -> str | None:
        """The named vertical this connector belongs to, or ``None``.

        ``None`` means "no named vertical", never "general" -- see
        ``CATEGORIES``.
        """
        value = self.data.get("category")
        return str(value) if value else None

    @property
    def maturity(self) -> str:
        return str(self.data.get("maturity", "experimental"))

    @property
    def evidence_level(self) -> str:
        return str((self.data.get("evidence") or {}).get("level", "e0")).lower()

    @property
    def package_name(self) -> str | None:
        return (self.data.get("package") or {}).get("name")

    @property
    def published_on(self) -> str:
        return str((self.data.get("package") or {}).get("published_on", "none"))

    @property
    def is_published(self) -> bool:
        return self.published_on in {"pypi", "npm"}

    @property
    def install_line(self) -> str:
        """Never claim an install command that does not work.

        The index renders this verbatim, so an unpublished package shows its
        repository path instead of a `pip install` that would fail.
        """
        if self.published_on == "pypi":
            return f"pip install {self.package_name}"
        if self.published_on == "npm":
            return f"npm install {self.package_name}"
        if not self.is_python:
            # 🔴 Never render a `pip install` for a package pip cannot
            # install. An unpublished node is built and packed from source.
            return (
                f"git clone https://github.com/neomundi-io/neomundi-integrations "
                f"&& cd neomundi-integrations/integrations/{self.slug} "
                f"&& npm install && npm run build && npm pack"
            )
        return f"pip install 'git+https://github.com/neomundi-io/neomundi-integrations.git#subdirectory=integrations/{self.slug}'"

    @property
    def signals_surfaced(self) -> tuple[str, ...]:
        """What this integration hands back to its host, in declared order.

        Empty when the manifest declares nothing -- which is the truth about
        nine of the ten integrations today, and not a defect. The order is
        the manifest's, not sorted: an author who lists `decision` first is
        saying which one a reader should look at first.
        """
        raw = self.data.get("signals_surfaced") or []
        if not isinstance(raw, (list, tuple)):
            return ()
        return tuple(str(item) for item in raw)

    @property
    def surfaces_signal(self) -> bool:
        """True when a host can read a measurement result from this integration."""
        return bool(self.signals_surfaced)

    @property
    def compatibilities(self) -> tuple[dict[str, Any], ...]:
        """Third-party tools made compatible by REUSING this connector.

        🔴 A compatibility obtained by reuse gets the same commercial
        visibility as a dedicated package -- it is rendered as its own
        catalogue entry by `render_index.py` -- without being presented as
        an independent package when it is not one. Empty is the truthful
        answer for every integration that reuses nothing yet.
        """
        raw = (self.data.get("value") or {}).get("compatibilities") or []
        if not isinstance(raw, list):
            return ()
        return tuple(dict(item) for item in raw if isinstance(item, dict))

    # ----------------------------------------------- le parcours developpeur

    @property
    def journey(self) -> dict[str, Any]:
        """The developer journey block, or an empty mapping.

        🔴 Empty is a truthful answer, not a defect: an integration that has
        not been qualified for the journey declares nothing rather than
        declaring a guess.
        """
        raw = self.data.get("developer_journey")
        return raw if isinstance(raw, dict) else {}

    def journey_cell(self, key: str, *, fr: bool = False) -> tuple[str, str]:
        """One cell of the journey, as ``(text, qualification)``.

        ⚠ An absent cell returns ``("", "to_qualify")``. Never ``proven`` by
        default -- a missing declaration must never read as a verified one.

        🔴 **Both languages, or the catalogue lies in one of them.** The
        French catalogue existed before this block did; a cell carrying only
        English made `CATALOG_FR.md` render English, and the reverse. When
        ``text_fr`` is missing the English text is returned rather than an
        empty cell -- a visible fallback beats a silent hole.
        """
        cell = self.journey.get(key)
        if not isinstance(cell, dict):
            return ("", "to_qualify")
        qualification = str(cell.get("qualification") or "to_qualify")
        if qualification not in JOURNEY_QUALIFICATIONS:
            qualification = "to_qualify"
        text = cell.get("text_fr") if fr else None
        return (str(text or cell.get("text") or "").strip(), qualification)

    @property
    def quickstart_runs_without_key(self) -> bool:
        """True only when the manifest says so. 🔴 Absence means no."""
        cell = self.journey.get("quickstart")
        return bool(isinstance(cell, dict) and cell.get("runs_without_key") is True)

    @property
    def quickstart_path(self) -> str | None:
        cell = self.journey.get("quickstart")
        if not isinstance(cell, dict):
            return None
        target = cell.get("path")
        return f"{self.rel_dir}/{target}" if target else None

    @property
    def rel_dir(self) -> str:
        prefix = f"integrations/{ARCHIVED_DIR_NAME}/" if self.archived else "integrations/"
        return f"{prefix}{self.slug}"

    def link(self, key: str) -> str | None:
        target = (self.data.get("links") or {}).get(key)
        return f"{self.rel_dir}/{target}" if target else None


def _require(data: dict[str, Any], dotted: str, problems: list[str]) -> Any:
    cursor: Any = data
    for part in dotted.split("."):
        if not isinstance(cursor, dict) or part not in cursor:
            problems.append(f"missing required field: {dotted}")
            return None
        cursor = cursor[part]
    if cursor in (None, "", [], {}):
        problems.append(f"required field is empty: {dotted}")
        return None
    return cursor


REQUIRED_FIELDS = (
    "slug",
    "name",
    "technology.name",
    "package.name",
    "package.version",
    "package.published_on",
    "maturity",
    "evidence.level",
    "value.host_keeps",
    "value.neomundi_adds",
    "entrypoint.snippet",
    "refusals",
    "links.readme",
    "links.limitations",
    "links.value",
)


def load_one(directory: Path, *, archived: bool = False) -> Integration:
    manifest = directory / "INTEGRATION.yaml"
    problems: list[str] = []
    if not manifest.is_file():
        raise RegistryError(f"{directory.name}: INTEGRATION.yaml is missing")

    data = yaml.safe_load(manifest.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise RegistryError(f"{directory.name}: INTEGRATION.yaml is not a mapping")

    for dotted in REQUIRED_FIELDS:
        _require(data, dotted, problems)

    if data.get("slug") != directory.name:
        problems.append(f"slug {data.get('slug')!r} does not match directory {directory.name!r}")
    if data.get("maturity") not in MATURITY_ORDER:
        problems.append(f"maturity {data.get('maturity')!r} is not one of {MATURITY_ORDER}")

    level = str((data.get("evidence") or {}).get("level", "")).lower()
    if level not in EVIDENCE_LEVELS:
        problems.append(f"evidence.level {level!r} is not one of {sorted(EVIDENCE_LEVELS)}")

    published = str((data.get("package") or {}).get("published_on", ""))
    if published not in PUBLISH_TARGETS:
        problems.append(f"package.published_on {published!r} is not one of {PUBLISH_TARGETS}")

    runtime = str(data.get("runtime", DEFAULT_RUNTIME)).lower()
    if runtime not in RUNTIMES:
        problems.append(f"runtime {runtime!r} is not one of {RUNTIMES}")

    # Absence is a declaration; a name outside the closed domain is a refusal.
    declared_category = data.get("category")
    if declared_category is not None and declared_category not in CATEGORIES:
        problems.append(
            f"category {declared_category!r} is not an opened vertical. "
            f"Opened: {', '.join(CATEGORIES)}. A new vertical is opened by a roadmap "
            f"decision in tools/registry.py, never by a manifest."
        )

    # 🔴 `signals_surfaced` : absente, c'est une declaration ; mal orthographiee,
    # c'est un refus.
    #
    # Une absence dit « cette integration ne restitue rien », ce qui est vrai de
    # neuf des dix aujourd'hui. Un NOM hors du domaine ferme, lui, publierait une
    # capacite que l'API ne sert pas -- et c'est exactement le refus
    # `engine_not_declared` du routeur d'evaluateurs : une faute de frappe dans
    # une declaration arrete la declaration, elle ne selectionne pas un voisin.
    declared_signals = data.get("signals_surfaced")
    if declared_signals is not None:
        if not isinstance(declared_signals, list):
            problems.append("signals_surfaced must be a list of signal names")
        else:
            unknown = [s for s in declared_signals if s not in SIGNALS_SURFACED]
            if unknown:
                problems.append(
                    f"signals_surfaced names {unknown!r}, which the served contract "
                    f"does not carry. Known: {', '.join(sorted(SIGNALS_SURFACED))}"
                )
            seen: set[str] = set()
            for s in declared_signals:
                if s in seen:
                    problems.append(f"signals_surfaced lists {s!r} twice")
                seen.add(s)

    # The interpreter matrix is per-runtime, and each runtime must declare
    # its own. A manifest that declares neither is not portable.
    version_field = "compatibility.python" if runtime == "python" else "compatibility.node"
    _require(data, version_field, problems)

    # 🔴 Same closed-domain discipline as `signals_surfaced` above: a
    # compatibility obtained by reuse must carry everything a commercial
    # reader needs, or it is refused rather than rendered half-filled.
    raw_compat = (data.get("value") or {}).get("compatibilities")
    if raw_compat is not None:
        if not isinstance(raw_compat, list):
            problems.append("value.compatibilities must be a list")
        else:
            for item in raw_compat:
                if not isinstance(item, dict):
                    problems.append("value.compatibilities entries must be mappings")
                    continue
                label = item.get("slug") or item.get("name") or "?"
                for field in COMPATIBILITY_REQUIRED_FIELDS:
                    if not item.get(field):
                        problems.append(f"compatibility {label!r} missing field: {field}")
                level = str(item.get("evidence_level", "")).lower()
                if level not in EVIDENCE_LEVELS:
                    problems.append(
                        f"compatibility {label!r} evidence_level {level!r} is not one of "
                        f"{sorted(EVIDENCE_LEVELS)}"
                    )
                status = item.get("status")
                if status not in COMPATIBILITY_STATUSES:
                    problems.append(
                        f"compatibility {label!r} status {status!r} is not one of "
                        f"{COMPATIBILITY_STATUSES}"
                    )

    return Integration(
        slug=directory.name, path=directory, data=data, archived=archived, problems=problems
    )


def load_all() -> tuple[list[Integration], list[Integration]]:
    """Return (active, archived), each sorted by name."""
    if not INTEGRATIONS_DIR.is_dir():
        raise RegistryError("integrations/ does not exist")

    active: list[Integration] = []
    archived: list[Integration] = []

    for child in sorted(INTEGRATIONS_DIR.iterdir()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        if child.name == ARCHIVED_DIR_NAME:
            for grandchild in sorted(child.iterdir()):
                if grandchild.is_dir() and not grandchild.name.startswith("."):
                    archived.append(load_one(grandchild, archived=True))
            continue
        active.append(load_one(child))

    active.sort(key=lambda i: i.name.lower())
    archived.sort(key=lambda i: i.name.lower())

    # 🔴 A compatibility slug is a catalogue ROW, not a detail of its host --
    # declaring it twice would either render the same row twice or let two
    # different write-ups fight over one entry. Checked here, across every
    # active integration, because `load_one` sees only its own manifest.
    seen: dict[str, str] = {}
    for integration in active:
        for compat in integration.compatibilities:
            slug = compat.get("slug")
            if not slug:
                continue
            if slug in seen:
                raise RegistryError(
                    f"compatibility slug {slug!r} is declared twice: "
                    f"{seen[slug]} and {integration.slug}"
                )
            seen[slug] = integration.slug

    return active, archived


def as_json(active: list[Integration], archived: list[Integration]) -> dict[str, Any]:
    """The machine-readable registry a website or a badge can consume."""

    def entry(integration: Integration) -> dict[str, Any]:
        payload = dict(integration.data)
        payload["directory"] = integration.rel_dir
        payload["archived"] = integration.archived
        payload["install"] = integration.install_line
        return payload

    def compat_entry(integration: Integration, compat: dict[str, Any]) -> dict[str, Any]:
        payload = dict(compat)
        payload["host_slug"] = integration.slug
        payload["host_name"] = integration.name
        payload["host_directory"] = integration.rel_dir
        return payload

    all_compat = [compat_entry(i, c) for i in active for c in i.compatibilities]

    # 🔴 Two populations counted on the SAME rule, so the headline number
    # never double-counts: a connector or a compatibility is "qualified"
    # once it carries more than E0 -- and, for a compatibility, once its
    # own cycle status says `qualified` rather than `in_progress`/`blocked`.
    qualified_connectors = sum(1 for i in active if i.evidence_level != "e0")
    qualified_compat = [
        c for c in all_compat if c["status"] == "qualified" and c["evidence_level"] != "e0"
    ]

    return {
        "library": "neomundi-integrations",
        "generated_by": "tools/build_registry.py",
        "counts": {
            "active": len(active),
            "archived": len(archived),
            "evidence_e2_or_better": sum(1 for i in active if i.evidence_level in {"e2", "e3"}),
            "published": sum(1 for i in active if i.is_published),
            # 🔴 Counted, never remembered: how many published integrations
            # offer a Quick Start a developer can run with NO key. It is the
            # single number that says whether the free door is actually open.
            "quickstart_without_key": sum(1 for i in active if i.quickstart_runs_without_key),
            # --- commercial visibility counters (2026-12-08 mission) -------
            # 🔴 The FIRST number a prospect should see. It is the union of
            # two populations that must never be presented as one package
            # count: autonomous connectors (their own distributed package)
            # and compatibilities obtained by reusing one of them.
            "total_qualified_compatibilities": qualified_connectors + len(qualified_compat),
            "autonomous_connectors": len(active),
            "compatibilities_via_reuse": len(all_compat),
            "compatibilities_qualified": len(qualified_compat),
            "compatibilities_in_progress": sum(
                1 for c in all_compat if c["status"] == "in_progress"
            ),
            "compatibilities_blocked": sum(1 for c in all_compat if c["status"] == "blocked"),
            "compatibilities_evidence_e2_or_better": sum(
                1 for c in all_compat if c["evidence_level"] in {"e2", "e3"}
            ),
        },
        "evidence_levels": EVIDENCE_LEVELS,
        "maturity_levels": list(MATURITY_ORDER),
        "compatibility_statuses": list(COMPATIBILITY_STATUSES),
        # The opened verticals, and what each actually holds today. Counted
        # from the manifests, never remembered: an opened category with zero
        # members is a visible, honest zero rather than an absent row.
        "categories": {
            name: sorted(i.slug for i in active if i.category == name) for name in CATEGORIES
        },
        "integrations": [entry(i) for i in active],
        "archived": [entry(i) for i in archived],
        "compatibilities": all_compat,
    }


def write_json(path: Path | None = None) -> Path:
    active, archived = load_all()
    target = path or (ROOT / "registry.json")
    payload = as_json(active, archived)
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target
