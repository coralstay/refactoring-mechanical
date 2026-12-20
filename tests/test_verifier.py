# ---
# title: test-verifier
# description: 리팩토링 전후 스캔 스냅샷 차분 및 테스트 명령 행위 보존 게이트 검증 테스트
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 기계적 리팩토링 사후 게이트가 테스트 감소·고위험 신호 증가·테스트 명령 실패를 정확히 FAIL로 판정하고 개선 시 PASS를 반환하는지 검증한다.
# [동작] before/after RepoScanResult 스냅샷과 --test-cmd 성공/실패 시나리오로 verify_refactoring 및 load_scan_snapshot을 검증한다.
# [확인] python3 -B -m unittest tests/test_verifier.py -v 통과.
# [한계] 로컬 프로세스 종료 코드 기반 검증이며 외부 원격 CI 시스템은 포함하지 않는다.

"""Unit tests for post-refactoring verification gate."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from mechanical_refactor.models import (
    DatabaseSignals,
    FileSignal,
    LanguageProfile,
    RepoScanResult,
    TestSafety,
)
from mechanical_refactor.verifier import load_scan_snapshot, verify_refactoring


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
        self.assertEqual(summary["fail"], 0)
        self.assertEqual(len(checks), 5)

    def test_verify_fails_on_test_regression_or_new_high_risk_or_failed_cmd(self) -> None:
        before = _make_scan(test_count=4, signals=(), unsafe_ddl_files=())
        after = _make_scan(
            test_count=3,
            signals=(
                FileSignal("migrations/V2.sql", "sql-database", "DB_DESTRUCTIVE_ALTER", "HIGH", 20, "drop", 1),
            ),
            unsafe_ddl_files=("migrations/V2.sql",),
        )
        verdict, summary, _ = verify_refactoring(
            before,
            after,
            test_command=f"{sys.executable} -c 'raise SystemExit(1)'",
        )
        self.assertEqual(verdict, "FAIL")
        self.assertEqual(summary["fail"], 4)

    def test_load_scan_snapshot_supports_cli_envelope(self) -> None:
        sample = _make_scan(test_count=2, signals=())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "before.json"
            envelope = {
                "schema_version": 1,
                "tool": "mechanical-refactor",
                "command": "scan",
                "verdict": "PASS",
                "summary": {"repositories": 1},
                "items": [sample.to_dict()],
            }
            path.write_text(json.dumps(envelope), encoding="utf-8")
            loaded = load_scan_snapshot(path)
            self.assertEqual(loaded.repo_name, "sample")
            self.assertEqual(loaded.test_safety.test_file_count, 2)


if __name__ == "__main__":
    unittest.main()
