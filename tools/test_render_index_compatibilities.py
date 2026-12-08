"""Every qualified compatibility must be nominatively visible in README.md
AND README_FR.md -- not only in CATALOG.md.

**Why this suite exists.** On 2026-12-08, README.md and README_FR.md stated
"14 qualified compatibilities" in their own tagline while naming none of the
four obtained by reuse (Fiddler, ValidMind, Credo AI, OVHcloud AI Endpoints):
`render_readme()` rendered the connector table (`_table`) but never called
`_compat_table`, so the count and the names drifted apart on the home page of
the repository -- the first thing a visitor reads -- while CATALOG.md was
already correct. Caught by an independent audit, not by this suite, because
this suite did not exist yet.

🔴 This guards the SURFACE, not the data: `registry.py` already refuses a
compatibility missing a required field or a duplicate slug. What was missing
was a check that the data a reader can SEE matches the data the registry
HOLDS, on the page most readers never leave.
"""

from __future__ import annotations

import importlib

registry = importlib.import_module("registry")
render_index = importlib.import_module("render_index")


def _registry_compatibilities():
    active, _archived = registry.load_all()
    return active, [(host, c) for host in active for c in host.compatibilities]


def test_registry_declares_compatibilities_to_guard():
    """A suite that passes vacuously proves nothing. Fails loudly if the
    registry is ever emptied of compatibilities, rather than silently
    reporting every other assertion here as trivially green."""
    _active, pairs = _registry_compatibilities()
    assert pairs, "registry.py declares no compatibilities -- nothing for this suite to guard"


def test_every_compatibility_name_is_visible_in_both_readmes():
    active, pairs = _registry_compatibilities()
    archived = []
    readmes = {
        "README.md (en)": render_index.render_readme(active, archived, fr=False),
        "README_FR.md (fr)": render_index.render_readme(active, archived, fr=True),
    }
    for _host, compat in pairs:
        name = compat["name"]
        for label, text in readmes.items():
            assert name in text, f"{name!r} is not nominatively visible in {label}"


def test_every_compatibility_states_its_real_evidence_level_in_both_readmes():
    active, pairs = _registry_compatibilities()
    archived = []
    readmes = {
        "README.md (en)": render_index.render_readme(active, archived, fr=False),
        "README_FR.md (fr)": render_index.render_readme(active, archived, fr=True),
    }
    for _host, compat in pairs:
        level = compat["evidence_level"].upper()
        for label, text in readmes.items():
            assert f"**{level}**" in text, (
                f"{compat['name']!r} does not state its real evidence level ({level}) in {label}"
            )


def test_readme_compatibility_links_cross_into_the_generated_catalogue():
    """A bare `#anchor` in README would resolve against README's OWN (empty)
    anchors, not CATALOG.md's -- a dead link that looks fine in a diff and
    only fails for a human clicking it. Each row must name the catalogue
    file it is borrowing anchors from."""
    active, pairs = _registry_compatibilities()
    archived = []
    cases = [
        ("README.md (en)", render_index.render_readme(active, archived, fr=False), "CATALOG.md"),
        (
            "README_FR.md (fr)",
            render_index.render_readme(active, archived, fr=True),
            "CATALOG_FR.md",
        ),
    ]
    for label, text, catalogue in cases:
        for _host, compat in pairs:
            assert f"]({catalogue}#" in text, (
                f"{compat['name']!r}'s link in {label} does not cross into {catalogue}"
            )


def test_readme_distinguishes_autonomous_connectors_from_reuse_compatibilities():
    """The two populations must never read as one undifferentiated list: a
    compatibility obtained by reuse is not a dedicated package, and the
    README must say so, not just enumerate names."""
    active = registry.load_all()[0]
    for fr, needle in (
        (False, "obtained by reuse"),
        (True, "réutilisation"),
    ):
        text = render_index.render_readme(active, [], fr=fr)
        assert needle in text
