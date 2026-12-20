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

from refactoring_mechanical.catalog import (
    STRATEGIES,
    SUPPORTED_FRAMEWORKS,
    SUPPORTED_LANGUAGES,
    list_strategies,
    strategy_map,
)
from refactoring_mechanical.models import (
    DatabaseSignals,
    FileSignal,
    GitHotspot,
    LanguageProfile,
    MeasurementReadiness,
    RepoScanResult,
    TestSafety,
)
from refactoring_mechanical.selector import (
    build_advisor_packet,
    scan_result_from_dict,
    select_strategies,
)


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

    def test_selector_ranking_scores_readiness_reconstruction_and_filters(self) -> None:
        # 1. Missing readiness defaults: ESTABLISHED -> L2_VERIFIED, NONE -> L0_UNMEASURED
        established = scan_result_from_dict(
            {
                "repo_path": "/tmp/a",
                "languages": [{"language_id": "python", "file_count": 2, "line_count": 200}],
                "detected_frameworks": None,
                "test_safety": {"has_tests": True, "test_file_count": 5, "safety_level": "ESTABLISHED"},
                "total_files": 2,
                "total_lines": 200,
            }
        )
        self.assertEqual(established.readiness.readiness_grade, "L2_VERIFIED")
        self.assertEqual(established.readiness.score, 55)
        self.assertEqual(established.detected_frameworks, ())
        self.assertEqual(established.total_lines, 200)

        empty_repo = scan_result_from_dict(
            {
                "repo_path": "/tmp/empty",
                "languages": [{"language_id": "python", "file_count": 0, "line_count": 0}],
                "test_safety": {"has_tests": False, "test_file_count": 0, "safety_level": "NONE"},
                "total_files": 0,
            }
        )
        self.assertEqual(empty_repo.readiness.readiness_grade, "L0_UNMEASURED")
        self.assertEqual(empty_repo.total_lines, 0)
        empty_by_id = {d.id: d for d in select_strategies(empty_repo)}
        self.assertEqual(empty_by_id["SAFE-01"].eligibility, "NOT_APPLICABLE")

        # 2. Exact score overrides, SAFE-02 skip, hotspot evidence top-3, ordering, and filter
        hotspots = tuple(GitHotspot(f"m{idx}.py", 10 - idx, "python") for idx in range(5))
        many_sql = tuple(f"V{idx}.sql" for idx in range(7))
        rich_scan = RepoScanResult(
            repo_path="/tmp/rich",
            repo_name="rich",
            is_git_repo=True,
            head_commit="deadbeef1234",
            languages=(
                LanguageProfile("python", 5, 900, ("m0.py",)),
                LanguageProfile("sql-database", 7, 300, many_sql[:5]),
            ),
            detected_frameworks=(),
            total_files=12,
            total_lines=1200,
            test_safety=TestSafety(True, 2, ("pytest",), "BASIC"),
            git_hotspots=hotspots,
            signals=(
                FileSignal("m0.py", "python", "LARGE_FUNCTION", "MEDIUM", 200, "fn1", 70),
                FileSignal("m0.py", "python", "LONG_FILE", "MEDIUM", 450, "long", 450),
                FileSignal("V0.sql", "sql-database", "DB_MISSING_LOCK_TIMEOUT", "MEDIUM", 20, "lock", 1),
            ),
            database_signals=DatabaseSignals(
                sql_file_count=7,
                migration_file_count=7,
                has_migration_tool=True,
                detected_engines=("postgresql",),
                unsafe_ddl_patterns=("PG-01",),
                unsafe_ddl_files=many_sql,
                missing_lock_timeout_files=("V0.sql",),
                antipattern_files=(),
            ),
            available_tools=("ruff",),
            readiness=MeasurementReadiness(
                readiness_grade="L1_MINIMAL",
                score=20,
                test_layers=("unit",),
                coverage_tools=(),
                mutation_tools=(),
                static_gates=(),
                measurement_tools=(),
                missing_foundations=("커버리지 미설정",),
                suggested_baseline_commands=("pytest",),
            ),
        )
        decisions = select_strategies(rich_scan)
        rank_map = {"RECOMMENDED": 0, "BLOCKED_BY_PREREQUISITE": 1, "NOT_APPLICABLE": 2}
        ranks = [rank_map[d.eligibility] for d in decisions]
        self.assertEqual(ranks, sorted(ranks))
        self.assertIn(0, ranks)
        self.assertIn(1, ranks)
        self.assertIn(2, ranks)

        by_id = {d.id: d for d in decisions}
        self.assertEqual(by_id["SAFE-02"].eligibility, "NOT_APPLICABLE")
        self.assertIn("최소 침습 이음새", by_id["SAFE-02"].evidence[0])
        self.assertEqual(by_id["SAFE-03"].eligibility, "NOT_APPLICABLE")
        self.assertEqual(by_id["SAFE-03"].evidence, ("마이그레이션 버전 관리 구조가 이미 탐지됨",))
        self.assertEqual(by_id["SAFE-04"].priority_score, 93)
        self.assertEqual(by_id["DB-01"].priority_score, 92)
        self.assertEqual(by_id["STR-02"].priority_score, 71)
        self.assertIn("m0.py(10회), m1.py(9회), m2.py(8회)", by_id["STR-02"].evidence[0])
        self.assertNotIn("m3.py", by_id["STR-02"].evidence[0])
        self.assertEqual(by_id["STR-03"].eligibility, "BLOCKED_BY_PREREQUISITE")
        self.assertTrue(any("사전 조건 미충족으로 차단됨" in ev for ev in by_id["STR-03"].evidence))
        self.assertFalse(any("사전 조건 미충족으로 차단됨" in ev for ev in by_id["STR-02"].evidence))
        # HYG-01 includes SQL_FILE_PRESENT: unsafe_ddl_files sliced to exact top 5
        self.assertIn("V4.sql", by_id["HYG-01"].target_files)
        self.assertNotIn("V5.sql", by_id["HYG-01"].target_files)

        # L0_UNMEASURED score override checks + 7 hotspots sliced to 5 + no DB artifacts -> DB-01 NOT_APPLICABLE
        seven_hotspots = tuple(GitHotspot(f"h{idx}.py", 20 - idx, "python") for idx in range(7))
        no_test_scan = RepoScanResult(
            repo_path="/tmp/notest",
            repo_name="notest",
            is_git_repo=False,
            head_commit="none",
            languages=(LanguageProfile("python", 7, 100, ("a.py",)),),
            detected_frameworks=(),
            total_files=7,
            total_lines=100,
            test_safety=TestSafety(False, 0, (), "NONE"),
            git_hotspots=seven_hotspots,
            signals=(FileSignal("a.py", "python", "LARGE_FUNCTION", "MEDIUM", 100, "fn", 60),),
            database_signals=DatabaseSignals(0, 0, False, (), (), (), (), ()),
            available_tools=(),
        )
        no_test_by_id = {d.id: d for d in select_strategies(no_test_scan)}
        self.assertEqual(no_test_by_id["SAFE-01"].priority_score, 98)
        self.assertEqual(len(no_test_by_id["SAFE-01"].target_files), 5)
        self.assertEqual(no_test_by_id["SAFE-04"].priority_score, 97)
        self.assertEqual(no_test_by_id["SAFE-02"].eligibility, "RECOMMENDED")
        self.assertEqual(no_test_by_id["DB-01"].eligibility, "NOT_APPLICABLE")
        self.assertEqual(no_test_by_id["DB-01"].evidence, ("데이터베이스 SQL 또는 마이그레이션 파일 없음",))

        # SAFE-03 exact score override (96) when SQL exists without migration tool
        raw_sql_scan = RepoScanResult(
            repo_path="/tmp/rawsql",
            repo_name="rawsql",
            is_git_repo=False,
            head_commit="none",
            languages=(LanguageProfile("sql-database", 1, 10, ("s.sql",)),),
            detected_frameworks=(),
            total_files=1,
            total_lines=10,
            test_safety=TestSafety(True, 5, ("pytest",), "ESTABLISHED"),
            git_hotspots=(),
            signals=(FileSignal(".", "sql-database", "DB_NO_MIGRATION_TOOL", "HIGH", 0, "no mig", 1),),
            database_signals=DatabaseSignals(1, 0, False, ("postgresql",), (), (), (), ()),
            available_tools=(),
        )
        self.assertEqual({d.id: d for d in select_strategies(raw_sql_scan)}["SAFE-03"].priority_score, 96)

        # Language filter + advisor packet scope policy & top_k
        py_only = select_strategies(rich_scan, language_filter="python")
        self.assertTrue(all("sql-database" not in d.languages for d in py_only))
        packet = build_advisor_packet(rich_scan, decisions, top_k=2)
        self.assertEqual(packet["scope_policy"], "MECHANICAL_REFACTORING_ONLY")
        self.assertLessEqual(len(packet["allowed_strategy_ids"]), 2)


if __name__ == "__main__":
    unittest.main()
