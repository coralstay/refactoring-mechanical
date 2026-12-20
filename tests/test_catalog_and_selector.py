# ---
# title: test-catalog-and-selector
# description: 9개 언어군 카탈로그 완결성, 안전망 선행 차단, DB 테이블 리팩토링 전략 우선순위, 결정론성 단위 테스트
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 규칙 기반 전략 선택기가 테스트·마이그레이션 안전망 부재 시 위험 리팩토링을 확실히 차단하고, 동일 입력에 항상 바이트 단위로 같은 전략 순위를 산출함을 보장한다.
# [동작] 카탈로그 9개 언어군·20종 전략 불변식, 무테스트 Python+SQL 저장소 차단 시나리오, 테스트+마이그레이션 완비 SQL 저장소 추천 시나리오, 결정론 직렬화 일치를 검증한다.
# [확인] python3 -B -m unittest tests/test_catalog_and_selector.py -v 통과.
# [한계] 합성 모델 입력 기반 순수 단위 테스트이며 파일시스템 스캔은 test_scanner_and_advisor.py에서 별도 검증한다.

"""Unit tests for canonical catalog and deterministic strategy selection."""

from __future__ import annotations

import json
import unittest

from mechanical_refactor.catalog import (
    STRATEGIES,
    SUPPORTED_FRAMEWORKS,
    SUPPORTED_LANGUAGES,
    list_strategies,
    strategy_map,
)
from mechanical_refactor.models import (
    DatabaseSignals,
    FileSignal,
    GitHotspot,
    LanguageProfile,
    MeasurementReadiness,
    RepoScanResult,
    TestSafety,
)
from mechanical_refactor.selector import build_advisor_packet, select_strategies


class TestCatalogAndSelector(unittest.TestCase):
    def test_catalog_covers_all_thirteen_languages_and_twenty_seven_strategies(self) -> None:
        self.assertEqual(len(SUPPORTED_LANGUAGES), 13)
        self.assertEqual(len(SUPPORTED_FRAMEWORKS), 8)
        self.assertEqual(len(STRATEGIES), 27)
        mapping = strategy_map()
        self.assertEqual(len(mapping), len(STRATEGIES))

        for lang in SUPPORTED_LANGUAGES:
            matching = list_strategies(language=lang)
            self.assertGreaterEqual(len(matching), 1, f"missing strategy for {lang}")

        db_strategies = list_strategies(tier="database")
        self.assertEqual([s.id for s in db_strategies], ["DB-01", "DB-02", "DB-03", "DB-04"])
        for spec in STRATEGIES:
            self.assertTrue(spec.references, f"missing references for {spec.id}")
            self.assertTrue(spec.verification_gates, f"missing gates for {spec.id}")

    def test_missing_tests_blocks_structural_and_destructive_db_strategies(self) -> None:
        scan = RepoScanResult(
            repo_path="/tmp/legacy-repo",
            repo_name="legacy-repo",
            is_git_repo=True,
            head_commit="abc123def456",
            languages=(
                LanguageProfile("python", 3, 720, ("app.py",)),
                LanguageProfile("sql-database", 2, 120, ("schema.sql",)),
            ),
            detected_frameworks=(),
            total_files=5,
            total_lines=840,
            test_safety=TestSafety(False, 0, (), "NONE"),
            git_hotspots=(GitHotspot("app.py", 12, "python"),),
            signals=(
                FileSignal("app.py", "python", "LARGE_FUNCTION", "MEDIUM", 520, "긴 함수", 95),
                FileSignal("app.py", "python", "DEEP_NESTING", "MEDIUM", 520, "중첩 깊이 5", 5),
                FileSignal("schema.sql", "sql-database", "DB_DESTRUCTIVE_ALTER", "HIGH", 80, "RENAME", 1),
                FileSignal("schema.sql", "sql-database", "DB_MISSING_LOCK_TIMEOUT", "MEDIUM", 80, "lock_timeout", 1),
                FileSignal(".", "sql-database", "DB_NO_MIGRATION_TOOL", "HIGH", 0, "no tool", 2),
            ),
            database_signals=DatabaseSignals(
                sql_file_count=2,
                migration_file_count=0,
                has_migration_tool=False,
                detected_engines=("postgresql",),
                unsafe_ddl_patterns=("DESTRUCTIVE_ALTER_TABLE", "MISSING_LOCK_TIMEOUT"),
                unsafe_ddl_files=("schema.sql",),
                missing_lock_timeout_files=("schema.sql",),
                antipattern_files=(),
            ),
            available_tools=("ruff", "sqlfluff"),
        )

        decisions = select_strategies(scan)
        by_id = {d.id: d for d in decisions}

        self.assertEqual(by_id["SAFE-01"].eligibility, "RECOMMENDED")
        self.assertEqual(by_id["SAFE-03"].eligibility, "RECOMMENDED")
        self.assertEqual(by_id["DB-01"].eligibility, "RECOMMENDED")
        self.assertEqual(by_id["STR-01"].eligibility, "BLOCKED_BY_PREREQUISITE")
        self.assertIn("SAFE-01", by_id["STR-01"].prerequisites)
        self.assertEqual(by_id["STR-02"].eligibility, "BLOCKED_BY_PREREQUISITE")
        self.assertEqual(by_id["DB-02"].eligibility, "BLOCKED_BY_PREREQUISITE")
        self.assertEqual(by_id["DB-02"].prerequisites, ("SAFE-01", "SAFE-03", "SAFE-04"))

        packet = build_advisor_packet(scan, decisions)
        self.assertIn("SAFE-01", packet["allowed_strategy_ids"])
        self.assertIn("DB-02", packet["blocked_strategy_ids"])
        self.assertNotIn("DB-02", packet["allowed_strategy_ids"])

    def test_established_tests_and_migrations_enable_db_table_refactoring_deterministically(self) -> None:
        scan = RepoScanResult(
            repo_path="/tmp/db-service",
            repo_name="db-service",
            is_git_repo=True,
            head_commit="111222333444",
            languages=(LanguageProfile("sql-database", 4, 240, ("migrations/V2__rename.sql",)),),
            detected_frameworks=(),
            total_files=4,
            total_lines=240,
            test_safety=TestSafety(True, 6, ("pytest",), "ESTABLISHED"),
            git_hotspots=(GitHotspot("migrations/V2__rename.sql", 4, "sql-database"),),
            signals=(
                FileSignal(
                    "migrations/V2__rename.sql",
                    "sql-database",
                    "DB_DESTRUCTIVE_ALTER",
                    "HIGH",
                    60,
                    "직접 RENAME COLUMN",
                    1,
                ),
                FileSignal(
                    "migrations/V2__rename.sql",
                    "sql-database",
                    "DB_CONSTRAINT_RISK",
                    "HIGH",
                    60,
                    "NOT VALID 미사용",
                    1,
                ),
                FileSignal(
                    "migrations/V2__rename.sql",
                    "sql-database",
                    "DB_MISSING_LOCK_TIMEOUT",
                    "MEDIUM",
                    60,
                    "lock_timeout 미선언",
                    1,
                ),
                FileSignal(
                    "migrations/V2__rename.sql",
                    "sql-database",
                    "DB_SQL_ANTIPATTERN",
                    "LOW",
                    60,
                    "SELECT *",
                    1,
                ),
            ),
            database_signals=DatabaseSignals(
                sql_file_count=4,
                migration_file_count=4,
                has_migration_tool=True,
                detected_engines=("postgresql",),
                unsafe_ddl_patterns=(
                    "BLOCKING_CONSTRAINT_VALIDATION",
                    "DESTRUCTIVE_ALTER_TABLE",
                    "MISSING_LOCK_TIMEOUT",
                ),
                unsafe_ddl_files=("migrations/V2__rename.sql",),
                missing_lock_timeout_files=("migrations/V2__rename.sql",),
                antipattern_files=("migrations/V2__rename.sql",),
            ),
            available_tools=("sqlfluff",),
            readiness=MeasurementReadiness(
                readiness_grade="L2_VERIFIED",
                score=65,
                test_layers=("unit", "integration-slice"),
                coverage_tools=("pytest-cov",),
                mutation_tools=(),
                static_gates=("sqlfluff",),
                measurement_tools=("db-migration-versioning",),
                missing_foundations=(),
                suggested_baseline_commands=("pytest",),
            ),
        )

        first = select_strategies(scan)
        second = select_strategies(scan)
        self.assertEqual(
            json.dumps([d.to_dict() for d in first], ensure_ascii=False),
            json.dumps([d.to_dict() for d in second], ensure_ascii=False),
        )
        by_id = {d.id: d for d in first}
        for db_id in ("DB-01", "DB-02", "DB-03", "DB-04"):
            self.assertEqual(by_id[db_id].eligibility, "RECOMMENDED")
        self.assertEqual(by_id["SAFE-01"].eligibility, "NOT_APPLICABLE")
        self.assertEqual(by_id["SAFE-03"].eligibility, "NOT_APPLICABLE")


if __name__ == "__main__":
    unittest.main()
