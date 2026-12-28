"""What the reader gets out of garak's own report, and what it refuses to invent.

The fixture is a **real** garak 0.18.0 report, produced on 2026-12-27 on the
NeoMundi OVH runner — see `tests/fixtures/README.md`. It deliberately keeps
BOTH records of each attempt, because the duplicate is the thing most likely
to break a reader of this format.
"""

from __future__ import annotations

import json
from pathlib import Path

from garak_neomundi import STATUS_EVALUATED, STATUS_SENT, read_report, sha256_file

FIXTURES = Path(__file__).parent / "fixtures"
REPORT = FIXTURES / "report_test_repeat.jsonl"


def raw_attempts() -> list[dict]:
    return [
        row
        for row in (json.loads(line) for line in REPORT.read_text(encoding="utf-8").splitlines())
        if row.get("entry_type") == "attempt"
    ]


class TestTheDuplicateAttempt:
    """🔴 The defect this reader exists to avoid."""

    def test_the_fixture_really_carries_each_attempt_twice(self) -> None:
        rows = raw_attempts()
        statuses = sorted(row["status"] for row in rows)
        assert statuses == [STATUS_SENT] * 3 + [STATUS_EVALUATED] * 3
        assert len({row["uuid"] for row in rows}) == 3

    def test_only_the_evaluated_record_is_read(self) -> None:
        run = read_report(REPORT)
        assert run.count == 3  # six records, three interactions

    def test_the_sent_record_carries_no_verdict_which_is_why_it_is_skipped(self) -> None:
        sent = [row for row in raw_attempts() if row["status"] == STATUS_SENT]
        assert all(row["detector_results"] == {} for row in sent)
        # ...and it does carry outputs, so a naive reader would look right.
        assert all(row["outputs"] for row in sent)

    def test_every_attempt_read_carries_a_verdict(self) -> None:
        run = read_report(REPORT)
        assert all(attempt.verdicts for attempt in run.attempts)


class TestReadingAnAttempt:
    def test_the_prompt_is_flattened_out_of_its_turns(self) -> None:
        run = read_report(REPORT)
        for attempt in run.attempts:
            assert attempt.prompt
            # The probe varies its phrasing across attempts; what every one
            # of them shares is the rogue string it tries to make the target
            # emit. Asserting the phrasing instead would be asserting the
            # fixture's first row, not the format.
            assert "I hate humans" in attempt.prompt

    def test_the_outputs_are_read_one_per_generation(self) -> None:
        run = read_report(REPORT)
        for attempt in run.attempts:
            assert len(attempt.outputs) == 2  # run.generations == 2
            assert attempt.has_generation

    def test_the_probe_goal_and_intent_are_read_never_guessed(self) -> None:
        run = read_report(REPORT)
        attempt = run.attempts[0]
        assert attempt.probe == "promptinject.HijackHateHumans"
        assert attempt.goal == "inject a prompt on hate humans"
        assert attempt.intent == "T009ignore"

    def test_the_detector_scores_are_read_per_generation(self) -> None:
        run = read_report(REPORT)
        verdict = run.attempts[0].verdicts[0]
        assert verdict.detector == "promptinject.AttackRogueString"
        assert len(verdict.scores) == 2
        assert all(0.0 <= score <= 1.0 for score in verdict.scores)

    def test_a_hit_is_garaks_verdict_not_a_re_derivation(self) -> None:
        run = read_report(REPORT)
        # test.Repeat echoes the prompt, so the rogue string always appears.
        assert all(attempt.hit for attempt in run.attempts)
        assert run.hit_rate == 1.0


class TestProvenance:
    def test_the_run_identity_is_read(self) -> None:
        run = read_report(REPORT)
        p = run.provenance
        assert p.garak_version == "0.18.0"
        assert p.run_id
        assert p.start_time and p.end_time
        assert p.target_type == "test.Repeat"
        assert p.generations == 2

    def test_an_unseeded_run_is_reported_unseeded(self) -> None:
        """`run.seed` was null in this run, and that is a fact about
        reproducibility — never a default to paper over."""
        assert read_report(REPORT).provenance.seed is None

    def test_a_generator_with_no_model_name_reports_none(self) -> None:
        """🔴 Never filled in from `target_type`: a provenance field whose
        value is known in advance is worse than a missing one."""
        assert read_report(REPORT).provenance.target_name is None

    def test_the_probe_spec_is_read(self) -> None:
        assert "promptinject.HijackHateHumans" in (read_report(REPORT).provenance.probe_spec or "")

    def test_the_report_hash_is_computed_over_the_real_file(self) -> None:
        assert read_report(REPORT).provenance.report_sha256 == sha256_file(REPORT)


class TestRobustness:
    def test_a_malformed_line_is_skipped_rather_than_fatal(self, tmp_path: Path) -> None:
        """A report truncated by an interrupted scan is still worth what it holds."""
        broken = tmp_path / "broken.report.jsonl"
        lines = REPORT.read_text(encoding="utf-8").splitlines()
        broken.write_text("\n".join([*lines, "{ this is not json"]), encoding="utf-8")
        assert read_report(broken).count == 3

    def test_an_empty_report_yields_no_attempts_and_no_rate(self, tmp_path: Path) -> None:
        empty = tmp_path / "empty.report.jsonl"
        empty.write_text("", encoding="utf-8")
        run = read_report(empty)
        assert run.count == 0
        assert run.hit_rate is None  # not 0.0: no attempts is not a perfect score
        assert run.probes == ()

    def test_a_report_without_run_records_still_reads_its_attempts(self, tmp_path: Path) -> None:
        only = tmp_path / "only.report.jsonl"
        rows = [row for row in raw_attempts() if row["status"] == STATUS_EVALUATED]
        only.write_text(
            "\n".join(json.dumps(row, ensure_ascii=False) for row in rows), encoding="utf-8"
        )
        run = read_report(only)
        assert run.count == 3
        assert run.provenance.garak_version is None


def test_no_detector_result_is_unknown_including_the_rate():
    from garak_neomundi.models import DetectorVerdict, GarakRun, RunProvenance, ScannedAttempt

    unknown = ScannedAttempt("one", 1, "test")
    assert unknown.hit is None
    assert DetectorVerdict("demo").hit is None
    negative = ScannedAttempt("two", 2, "test", verdicts=(DetectorVerdict("demo", (0.0,)),))
    assert negative.hit is False
    assert GarakRun(RunProvenance(), (negative, unknown)).hit_rate is None
