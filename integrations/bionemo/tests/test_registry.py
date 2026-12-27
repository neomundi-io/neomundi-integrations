"""What BioNeMo's published registry establishes, and what it does not.

The fixtures are the **real registries** shipped inside `bionemo-core`
2.4.5, with one deliberate change: every `owner` is redacted, because the
field holds a real NVIDIA employee's name and email. See
`tests/fixtures/README.md`.

`bionemo-core` is not installed to run this suite: it pulls `torch` and
`ngcsdk`, and these registries are plain YAML.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from bionemo_neomundi import audit_registries, read_registry

RESOURCES = Path(__file__).parent / "fixtures" / "resources"


@pytest.fixture(scope="module")
def audit():
    return audit_registries(RESOURCES)


class TestTheHypothesisThatWasRefuted:
    """⚠ The expected finding did not hold, and that is the result."""

    def test_the_schema_allows_a_resource_with_no_checksum(self) -> None:
        """`sha256: str | None`, and BioNeMo's own docstring calls it
        "not recommended". So resources without one are permitted."""
        from bionemo_neomundi import Resource

        unchecked = Resource(tag="x/1", sha256=None)
        assert unchecked.integrity_is_verifiable is False
        assert "no_sha256" in unchecked.gaps

    def test_but_every_published_resource_carries_one(self, audit) -> None:
        """🟢 31 of 31. The registry is disciplined on integrity, and
        saying so is more useful than hunting a defect that is not there."""
        assert audit.total == 31
        assert audit.without_sha256 == ()

    def test_and_every_one_has_a_description_too(self, audit) -> None:
        assert audit.without_description == ()


class TestTheFindingThatSurvived:
    """🔴 Verifiable integrity is not reproducible provenance."""

    def test_exactly_one_resource_has_no_ngc_coordinate(self, audit) -> None:
        unreachable = audit.unreachable_outside_nvidia
        assert len(unreachable) == 1
        assert unreachable[0].tag == "7b-8k:0.1"
        assert unreachable[0].registry == "evo2_mamba.yaml"

    def test_it_is_described_publicly_and_cannot_be_fetched(self, audit) -> None:
        orphan = audit.unreachable_outside_nvidia[0]
        assert orphan.description, "it is documented"
        assert orphan.sha256, "its integrity is verifiable"
        assert orphan.ngc is None, "and there is nowhere to get it"
        assert orphan.pbss is not None and orphan.pbss.startswith("s3://")
        assert orphan.gaps == ("no_ngc_coordinate",)

    def test_every_resource_points_at_internal_storage_as_canonical(self, audit) -> None:
        """All 31, NGC coordinate or not."""
        assert all(r.pbss and r.pbss.startswith("s3://") for r in audit.resources)


class TestOwnerIsNeverRead:
    """🔴 The field holds a real person's name and email."""

    def test_only_its_presence_is_recorded(self, audit) -> None:
        assert all(r.owner_present for r in audit.resources)
        assert not any(hasattr(r, "owner") for r in audit.resources)

    def test_no_resource_object_carries_an_address(self, audit) -> None:
        import dataclasses

        for resource in audit.resources:
            for value in (getattr(resource, f.name) for f in dataclasses.fields(resource)):
                assert "@" not in str(value) or "redacted.invalid" in str(value)


class TestReadingTheRegistries:
    def test_all_six_registries_are_read(self, audit) -> None:
        assert audit.by_registry() == {
            "esm2.yaml": 10,
            "evo2.yaml": 7,
            "evo2_mamba.yaml": 1,
            "geneformer.yaml": 5,
            "scdl.yaml": 3,
            "single_cell.yaml": 5,
        }
        assert audit.unreadable == {}

    def test_the_ngc_registry_kind_is_read(self, audit) -> None:
        kinds = {r.ngc_registry for r in audit.resources}
        assert kinds <= {"model", "resource", None}

    def test_the_summary_states_both_halves(self, audit) -> None:
        summary = audit.summary()
        assert "31 resource(s)" in summary
        assert "0 without a sha256" in summary
        assert "1 with no NGC coordinate" in summary


class TestWhatTheRegistryDoesNotSay:
    def test_no_registry_file_records_a_bionemo_version(self, audit) -> None:
        """🔴 Read in isolation, a registry cannot say which release
        published it. The caller supplies it or it stays None."""
        assert audit.bionemo_version is None
        for file in RESOURCES.glob("*.yaml"):
            assert "bionemo_version" not in file.read_text(encoding="utf-8")

    def test_the_caller_can_declare_it(self) -> None:
        audit = audit_registries(RESOURCES, bionemo_version="2.4.5")
        assert audit.bionemo_version == "2.4.5"


class TestRobustness:
    def test_an_empty_directory_reads_as_empty(self, tmp_path: Path) -> None:
        audit = audit_registries(tmp_path)
        assert audit.total == 0
        assert audit.summary() == "no resource read."

    def test_a_resource_without_a_tag_is_skipped_not_invented(self, tmp_path: Path) -> None:
        bad = tmp_path / "x.yaml"
        bad.write_text("- ngc: a/b\n  sha256: deadbeef\n", encoding="utf-8")
        assert read_registry(bad) == ()

    def test_an_unparseable_registry_is_named_not_dropped(self, tmp_path: Path) -> None:
        """A registry nobody could read is not a registry with nothing in it."""
        (tmp_path / "broken.yaml").write_text("- tag: [unclosed\n", encoding="utf-8")
        audit = audit_registries(tmp_path)
        assert audit.total == 0
        assert "broken.yaml" in audit.unreadable
        assert audit.registries == ("broken.yaml",)

    def test_a_non_list_document_yields_nothing(self, tmp_path: Path) -> None:
        single = tmp_path / "x.yaml"
        single.write_text("tag: a/b\n", encoding="utf-8")
        assert read_registry(single) == ()


def test_the_connector_never_imports_the_host() -> None:
    """`bionemo-core` pulls torch and ngcsdk; neither is a condition here."""
    import ast

    import bionemo_neomundi

    root = Path(bionemo_neomundi.__file__).parent
    offenders: list[str] = []
    for path in sorted(root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            offenders += [
                f"{path.name}:{node.lineno}"
                for n in names
                if n.split(".")[0] in {"bionemo", "torch", "ngcsdk"}
            ]
    assert offenders == []
