# ---
# title: test-verifier
# description: 리팩토링 전후 스캔 스냅샷 차분, 경계값(delta=0/WARN), 다중 테스트 명령 및 오류 분기 행위 보존 게이트 테스트
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 기계적 리팩토링 사후 게이트가 테스트 감소·고위험 신호 증가·신호 0차분·경고 승격·다중 테스트 명령·손상 스냅샷 오류를 경계값까지 정확히 판정하는지 보증한다.
# [동작] before/after RepoScanResult 스냅샷, 다중 test_commands, 손상/누락 스냅샷, 잘못된 명령 구문 및 타임아웃 시나리오로 verify_refactoring 및 load_scan_snapshot을 검증한다.
# [확인] python3 -B -m unittest tests/test_verifier.py -v 및 mut-audit.py 검증 통과.
# [한계] 로컬 프로세스 종료 코드 기반 검증이며 외부 원격 CI 시스템은 포함하지 않는다.

"""Comprehensive unit tests for post-refactoring verification gate."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from refactoring_mechanical.models import (
    DatabaseSignals,
    FileSignal,
    LanguageProfile,
    RepoScanResult,
    TestSafety,
)
from refactoring_mechanical.runtime import EXIT_USAGE, CliRuntimeError
from refactoring_mechanical.verifier import load_scan_snapshot, verify_refactoring


def _make_scan(
    *,
    test_count: int,
    signals: tuple[FileSignal, ...],
    unsafe_ddl_files: tuple[str, ...] = (),
) -> RepoScanResult:
    return RepoScanResult(
        repo_path=".",
        repo_name="sample",
        is_git_repo=False,
        head_commit="none",
        languages=(LanguageProfile("sql-database", 1, 50, ("migrations/V1.sql",)),),
        detected_frameworks=(),
        total_files=1,
        total_lines=50,
        test_safety=TestSafety(test_count > 0, test_count, ("unittest",) if test_count else (), "ESTABLISHED"),
        git_hotspots=(),
        signals=signals,
        database_signals=DatabaseSignals(
            sql_file_count=1,
            migration_file_count=1,
            has_migration_tool=True,
            detected_engines=("postgresql",),
            unsafe_ddl_patterns=("DESTRUCTIVE_ALTER_TABLE",) if unsafe_ddl_files else (),
            unsafe_ddl_files=unsafe_ddl_files,
            missing_lock_timeout_files=(),
            antipattern_files=(),
        ),
        available_tools=(),
    )


class TestVerifier(unittest.TestCase):
    def test_verify_passes_when_db_risk_reduced_and_test_cmd_passes(self) -> None:
        before = _make_scan(
            test_count=4,
            signals=(
                FileSignal("migrations/V1.sql", "sql-database", "DB_DESTRUCTIVE_ALTER", "HIGH", 50, "rename", 1),
            ),
            unsafe_ddl_files=("migrations/V1.sql",),
        )
        after = _make_scan(test_count=5, signals=(), unsafe_ddl_files=())

        verdict, summary, checks = verify_refactoring(
            before,
            after,
            test_command=f"{sys.executable} -c 'print(1)'",
        )
        self.assertEqual(verdict, "PASS")
        self.assertEqual(summary["pass"], 5)
        self.assertEqual(summary["warn"], 0)
        self.assertEqual(summary["fail"], 0)
        self.assertEqual(checks[0]["delta"], 1)
        self.assertEqual(checks[3]["status"], "PASS")
        self.assertEqual(checks[4]["check_id"], "VERIFY-05")
        self.assertEqual(checks[4]["detail"], "exit_code=0")

    def test_verify_zero_delta_passes_and_positive_low_signal_warns(self) -> None:
        low_sig = FileSignal("a.sql", "sql-database", "DB_SQL_ANTIPATTERN", "LOW", 10, "select *", 1)
        same_before = _make_scan(test_count=3, signals=(low_sig,))
        same_after = _make_scan(test_count=3, signals=(low_sig,))
        verdict_eq, summary_eq, checks_eq = verify_refactoring(same_before, same_after)
        self.assertEqual(verdict_eq, "PASS")
        self.assertEqual(checks_eq[3]["delta"], 0)
        self.assertEqual(checks_eq[3]["status"], "PASS")
        self.assertEqual(summary_eq["warn"], 0)

        extra_after = _make_scan(test_count=3, signals=(low_sig, low_sig))
        verdict_warn, summary_warn, checks_warn = verify_refactoring(same_before, extra_after)
        self.assertEqual(verdict_warn, "WARN")
        self.assertEqual(checks_warn[3]["delta"], 1)
        self.assertEqual(checks_warn[3]["status"], "WARN")
        self.assertEqual(summary_warn["pass"], 3)
        self.assertEqual(summary_warn["warn"], 1)
        self.assertEqual(summary_warn["fail"], 0)

    def test_verify_multiple_test_commands_numbered_and_deduplicated(self) -> None:
        snap = _make_scan(test_count=2, signals=())
        cmd_a = f"{sys.executable} -c 'print(1)'"
        cmd_b = f"{sys.executable} -c 'print(2)'"
        verdict, summary, checks = verify_refactoring(
            snap,
            snap,
            test_command=cmd_a,
            test_commands=[cmd_a, cmd_b, ""],
        )
        self.assertEqual(verdict, "PASS")
        self.assertEqual(summary["checks"], 6)
        self.assertEqual([c["check_id"] for c in checks[4:]], ["VERIFY-05.1", "VERIFY-05.2"])

    def test_verify_fails_on_test_regression_or_new_high_risk_or_failed_cmd(self) -> None:
        before = _make_scan(test_count=4, signals=(), unsafe_ddl_files=())
        after = _make_scan(
            test_count=3,
            signals=(
                FileSignal("migrations/V2.sql", "sql-database", "DB_DESTRUCTIVE_ALTER", "HIGH", 20, "drop", 1),
            ),
            unsafe_ddl_files=("migrations/V2.sql",),
        )
        verdict, summary, checks = verify_refactoring(
            before,
            after,
            test_command=f"{sys.executable} -c 'raise SystemExit(1)'",
        )
        self.assertEqual(verdict, "FAIL")
        self.assertEqual(summary["fail"], 4)
        self.assertEqual(summary["warn"], 1)
        self.assertEqual(checks[4]["status"], "FAIL")

    def test_verify_command_errors_missing_binary_and_timeout(self) -> None:
        snap = _make_scan(test_count=2, signals=())
        with self.assertRaises(CliRuntimeError) as bad_quote:
            verify_refactoring(snap, snap, test_command="python3 -c 'unclosed")
        self.assertEqual(bad_quote.exception.code, "INVALID_TEST_CMD")
        self.assertEqual(bad_quote.exception.exit_code, EXIT_USAGE)

        with self.assertRaises(CliRuntimeError) as empty_cmd:
            verify_refactoring(snap, snap, test_command="   ")
        self.assertEqual(empty_cmd.exception.code, "EMPTY_TEST_CMD")

        verdict_missing, _, checks_missing = verify_refactoring(
            snap, snap, test_command="__definitely_missing_binary_for_test__"
        )
        self.assertEqual(verdict_missing, "FAIL")
        self.assertEqual(checks_missing[4]["status"], "FAIL")

        verdict_to, _, checks_to = verify_refactoring(
            snap, snap, test_command=f"{sys.executable} -c 'import time; time.sleep(3)'", timeout=1
        )
        self.assertEqual(verdict_to, "FAIL")
        self.assertEqual(checks_to[4]["status"], "FAIL")

    def test_load_scan_snapshot_envelope_raw_and_error_paths(self) -> None:
        sample = _make_scan(test_count=2, signals=())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env_path = root / "before.json"
            envelope = {
                "schema_version": 1,
                "tool": "refactoring-mechanical",
                "command": "scan",
                "verdict": "PASS",
                "summary": {"repositories": 1},
                "items": [sample.to_dict()],
            }
            env_path.write_text(json.dumps(envelope), encoding="utf-8")
            loaded = load_scan_snapshot(env_path)
            self.assertEqual(loaded.repo_name, "sample")
            self.assertEqual(loaded.test_safety.test_file_count, 2)

            raw_path = root / "raw.json"
            raw_path.write_text(json.dumps(sample.to_dict()), encoding="utf-8")
            self.assertEqual(load_scan_snapshot(raw_path).repo_name, "sample")

            with self.assertRaises(CliRuntimeError) as not_found:
                load_scan_snapshot(root / "missing.json")
            self.assertEqual(not_found.exception.code, "SCAN_FILE_NOT_FOUND")

            bad_json = root / "bad.json"
            bad_json.write_text("{not-json", encoding="utf-8")
            with self.assertRaises(CliRuntimeError) as invalid:
                load_scan_snapshot(bad_json)
            self.assertEqual(invalid.exception.code, "SCAN_FILE_INVALID")

            unknown_shape = root / "unknown.json"
            unknown_shape.write_text('{"foo": "bar"}', encoding="utf-8")
            with self.assertRaises(CliRuntimeError) as unrec:
                load_scan_snapshot(unknown_shape)
            self.assertEqual(unrec.exception.code, "SCAN_SNAPSHOT_UNRECOGNIZED")


if __name__ == "__main__":
    unittest.main()
