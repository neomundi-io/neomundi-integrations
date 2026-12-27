"""What a Chemprop run records about itself, and what it does not.

The fixture is a **real Chemprop 2.3.1 run**, executed on NeoMundi's OVH
shared runner on 2026-12-27 — see `tests/fixtures/README.md`. Chemprop is
not installed to run this suite.
"""

from __future__ import annotations

import csv
from pathlib import Path

from chemprop_neomundi import read_predictions, read_run, sha256_file

FIXTURES = Path(__file__).parent / "fixtures"
RUN = FIXTURES / "run01"


class TestWhatChempropRecordsWell:
    """🟢 Credit where it is due, before the gaps."""

    def test_the_resolved_configuration_is_exhaustive(self) -> None:
        run = read_run(RUN)
        assert len(run.config) >= 40
        for key in ("task-type", "epochs", "split", "split-sizes", "batch-size"):
            assert key in run.config, key

    def test_both_seeds_are_recorded(self) -> None:
        """Most tools in this field record one, or none."""
        run = read_run(RUN)
        assert run.seeds == {"pytorch-seed": 42, "data-seed": 0}
        assert run.declares_a_seed is True

    def test_the_split_is_recorded_as_exact_indices_not_sizes(self) -> None:
        """🟢 Real reproducibility -- against the same file, see below."""
        run = read_run(RUN)
        assert len(run.splits) == 1
        split = run.splits[0]
        assert split.sizes == {"train": 7, "val": 2, "test": 3}
        assert split.train and all(isinstance(i, int) for i in split.train)

    def test_the_partitions_do_not_overlap(self) -> None:
        split = read_run(RUN).splits[0]
        assert split.is_disjoint is True
        assert split.overlaps == {"train_val": (), "train_test": (), "val_test": ()}

    def test_the_split_covers_every_row_of_the_declared_data(self) -> None:
        run = read_run(RUN)
        assert run.data is not None
        assert run.splits[0].total == run.data.row_count


class TestTheTwoGapsThatAnnulIt:
    """🔴 Established by searching every text artefact, then `best.pt`."""

    def test_no_artefact_records_the_chemprop_version(self) -> None:
        run = read_run(RUN)
        assert "version_absent_from_artefacts" in run.gaps
        haystack = " ".join(str(k) + str(v) for k, v in run.config.items()).lower()
        assert "chemprop" not in haystack

    def test_the_data_is_named_by_a_relative_path_with_no_fingerprint(self) -> None:
        run = read_run(RUN)
        assert run.config["data-path"] == ["tiny.csv"]
        assert run.data is not None
        assert run.data.declared_path == "tiny.csv"

    def test_the_fingerprint_is_computed_here_never_read(self) -> None:
        """The connector adds what the host does not write."""
        run = read_run(RUN)
        assert run.data is not None and run.data.is_pinned
        assert run.data.sha256 == sha256_file(FIXTURES / "tiny.csv")

    def test_a_run_whose_data_vanished_says_so_rather_than_guessing(self, tmp_path: Path) -> None:
        orphan = tmp_path / "run"
        (orphan / "model_0").mkdir(parents=True)
        (orphan / "config.toml").write_text(
            'data-path = ["gone.csv"]\npytorch-seed = 1\n', encoding="utf-8"
        )
        run = read_run(orphan)
        assert run.data is not None
        assert run.data.is_pinned is False
        assert "no fingerprint" in (run.data.unreachable_because or "")
        assert "no_data_fingerprint" in run.gaps

    def test_the_run_is_therefore_not_reproducible(self) -> None:
        """🔴 Exact indices against a file nobody can identify."""
        run = read_run(RUN)
        assert run.is_reproducible is False
        assert run.gaps == ("version_absent_from_artefacts",)


class TestMetrics:
    def test_the_last_value_of_each_metric_is_read(self) -> None:
        run = read_run(RUN)
        assert set(run.final_metrics) >= {"train_loss_epoch", "val/mse", "val_loss"}
        assert run.epochs_recorded == 5

    def test_the_two_rows_per_epoch_trap_is_handled(self) -> None:
        """⚠ Lightning writes validation and training on separate lines.

        Taking the last row of `metrics.csv` would return a record whose
        `train_loss_epoch` is blank. Every metric must survive the read.
        """
        rows = list(csv.DictReader((RUN / "model_0/trainer_logs/version_0/metrics.csv").open()))
        assert rows[-1]["val_loss"] == ""  # the last row really is half empty
        assert read_run(RUN).final_metrics["val_loss"] > 0


class TestTheVersionComesFromTheInstallation:
    def test_it_is_read_from_the_package_or_reported_absent(self) -> None:
        """Chemprop is not installed for this suite, so `None` is correct."""
        version = read_run(RUN).chemprop_version_installed
        assert version is None or version.count(".") >= 1


class TestArtefactsAreHashed:
    def test_every_artefact_read_is_fingerprinted(self) -> None:
        run = read_run(RUN)
        assert set(run.artefact_sha256) >= {"config.toml", "splits.json"}
        assert run.artefact_sha256["config.toml"] == sha256_file(RUN / "config.toml")


class TestPredictions:
    def test_only_the_shape_is_read_never_the_values(self) -> None:
        """🔴 Scope: documentary governance, no scientific claim."""
        summary = read_predictions(RUN)
        assert summary is not None
        assert summary.row_count == 3
        assert "smiles" in summary.columns
        assert summary.sha256

    def test_a_run_without_predictions_returns_none(self, tmp_path: Path) -> None:
        assert read_predictions(tmp_path) is None


class TestRobustness:
    def test_an_empty_directory_reads_as_empty_not_as_valid(self, tmp_path: Path) -> None:
        run = read_run(tmp_path)
        assert run.config == {}
        assert run.splits == ()
        assert run.is_reproducible is False
        assert "no_seed_declared" in run.gaps

    def test_the_unquoted_toml_chemprop_writes_is_read(self) -> None:
        """⚠ `task-type = regression` is not valid TOML. Chemprop writes it."""
        raw = (RUN / "config.toml").read_text(encoding="utf-8")
        assert "task-type = regression" in raw
        assert read_run(RUN).config["task-type"] == "regression"
