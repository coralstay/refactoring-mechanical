# ---
# title: refactoring-mechanical-pg-engine
# description: PostgreSQL 단일 고정 정적 락·재작성 규칙(PG-01~PG-10), 3-릴리스 Expand-Migrate-Contract 청사진 생성 및 relfilenode·이중 호환 실측 게이트
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] PostgreSQL 고유의 ACCESS EXCLUSIVE 락 큐잉, 물리 테이블 재작성(relfilenode 변경), 트랜잭션 내 CONCURRENTLY 제약, 외래 키 미인덱스를 정밀 탐지하고 3-릴리스 무중단 청사진과 로컬 테스트 DB 실측 게이트를 단일 엔진으로 제공한다.
# [동작] 입력: SQL/Alembic 마이그레이션 텍스트, 스캔 결과, 선택적 로컬 PostgreSQL DSN·SQL 경로 → 처리: PG-01~PG-10 규칙 분석(메타데이터 전용 varchar 확장 예외 구분), 3-릴리스 청사진 생성, psql 파이프 기반 relfilenode 불변·구/신 쿼리 이중 호환 실측 → 출력: FileSignal 목록, 청사진 딕셔너리, PG-VERIFY-01~04 게이트 결과.
# [확인] tests/test_pg_engine.py, arch-fitness.py --strict 및 settlebook·pdf-flow-server pg-plan 실측으로 검증한다.
# [한계] 동적 EXECUTE format(...) 내부 DDL은 정적 분석 한계가 있어 로컬 PostgreSQL relfilenode 실측으로 보완해야 하며, 운영 원격 DB 접속은 기본 차단한다.

"""PostgreSQL-only static safety rules (PG-01..PG-10), 3-release planner, and catalog verifier."""

from __future__ import annotations

import ast
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from refactoring_mechanical.models import FileSignal, RepoScanResult
from refactoring_mechanical.runtime import EXIT_USAGE, CliRuntimeError

PG_RULE_DESCRIPTIONS: dict[str, str] = {
    "PG-01": "DDL 스크립트 선두 lock_timeout / statement_timeout 미선언",
    "PG-02": "CREATE/DROP INDEX CONCURRENTLY 누락 또는 트랜잭션 블록(BEGIN..COMMIT) 내부 혼입",
    "PG-03": "직접 RENAME/DROP COLUMN·TABLE 탐지 (구버전 롤링 노드 즉시 장애 유발)",
    "PG-04": "물리 테이블 재작성(ACCESS EXCLUSIVE) 유발 ALTER COLUMN TYPE 탐지",
    "PG-05": "NOT VALID 분리 없는 FOREIGN KEY / CHECK 제약 추가 탐지",
    "PG-06": "사전 CHECK (IS NOT NULL) NOT VALID 검증 없는 직접 SET NOT NULL 탐지",
    "PG-07": "FOREIGN KEY 참조 컬럼에 대응하는 인덱스 생성 미발견",
    "PG-08": "변동(volatile) 기본값으로 인한 테이블 재작성 위험 탐지",
    "PG-09": "ADD COLUMN 인라인 UNIQUE / PRIMARY KEY로 인한 비동시 인덱스 락 탐지",
    "PG-10": "단일 마이그레이션 내 DDL과 비배치(WHERE/LIMIT 없는) 대량 UPDATE/DELETE 혼재",
}

_LOCAL_PG_HOSTS: frozenset[str] = frozenset({"", "localhost", "127.0.0.1", "::1"})

_SQL_DDL_RE = re.compile(r"\b(ALTER\s+TABLE|CREATE\s+(?:UNIQUE\s+)?INDEX|DROP\s+INDEX)\b", re.IGNORECASE)
_LOCK_TIMEOUT_RE = re.compile(r"\block_timeout\b", re.IGNORECASE)
_BEGIN_TX_RE = re.compile(r"\bBEGIN\b", re.IGNORECASE)
_CONCURRENTLY_RE = re.compile(r"\b(?:CREATE\s+(?:UNIQUE\s+)?INDEX|DROP\s+INDEX)\s+CONCURRENTLY\b", re.IGNORECASE)
_NON_CONCURRENT_CREATE_INDEX_RE = re.compile(
    r"\bCREATE\s+(?:UNIQUE\s+)?INDEX\b(?!\s+CONCURRENTLY\b)[^;]*?\bON\s+(?:ONLY\s+)?([\w.\"]+)",
    re.IGNORECASE | re.DOTALL,
)
_NON_CONCURRENT_DROP_INDEX_RE = re.compile(
    r"\bDROP\s+INDEX\b(?!\s+CONCURRENTLY\b)",
    re.IGNORECASE,
)
_ALTER_TABLE_STMT_RE = re.compile(r"\bALTER\s+TABLE\b", re.IGNORECASE)
_ALEMBIC_CREATE_TABLE_RE = re.compile(r"""op\.create_table\(\s*['"]([A-Za-z0-9_.]+)['"]""")
_DESTRUCTIVE_RENAME_DROP_RE = re.compile(
    r"\bALTER\s+TABLE\b[^;]*?\b(RENAME\s+COLUMN|RENAME\s+TO|DROP\s+COLUMN)\b|\bDROP\s+TABLE\b",
    re.IGNORECASE | re.DOTALL,
)
_ALTER_TYPE_RE = re.compile(
    r"\bALTER\s+TABLE\s+(?P<table>[\w.\"]+)\s+ALTER\s+(?:COLUMN\s+)?(?P<col>[\w\"]+)\s+"
    r"(?:SET\s+DATA\s+)?TYPE\s+(?P<target>[A-Za-z0-9_() ,\s]+?)(?:\s+USING\b|;|,|\n|$)",
    re.IGNORECASE,
)
_SAFE_TYPE_TARGET_RE = re.compile(r"^\s*(?:TEXT|CHARACTER\s+VARYING|VARCHAR(?:\s*\(\s*\d+\s*\))?)\s*$", re.IGNORECASE)
_CONSTRAINT_ADD_RE = re.compile(
    r"\bALTER\s+TABLE\b[^;]*?\bADD\s+CONSTRAINT\b[^;]*?\b(FOREIGN\s+KEY|CHECK)\b([^;]*)",
    re.IGNORECASE | re.DOTALL,
)
_SET_NOT_NULL_RE = re.compile(r"\bALTER\s+TABLE\b[^;]*?\bSET\s+NOT\s+NULL\b", re.IGNORECASE | re.DOTALL)
_NOT_NULL_CHECK_NOT_VALID_RE = re.compile(r"\bIS\s+NOT\s+NULL\b[^;]*?\bNOT\s+VALID\b", re.IGNORECASE | re.DOTALL)
_FK_COL_RE = re.compile(r"\bFOREIGN\s+KEY\s*\(\s*([\w\"]+)\s*\)", re.IGNORECASE)
_VOLATILE_DEFAULT_RE = re.compile(
    r"\bADD\s+(?:COLUMN\s+)?[\w\"]+[^;]*?\bDEFAULT\s+[^;]*?\b"
    r"(random|clock_timestamp|timeofday|gen_random_uuid|uuid_generate_v4)\s*\(",
    re.IGNORECASE | re.DOTALL,
)
_INLINE_UNIQUE_PK_RE = re.compile(
    r"\bALTER\s+TABLE\b[^;]*?\bADD\s+(?:COLUMN\s+)?[\w\"]+[^;]*?\b(UNIQUE|PRIMARY\s+KEY)\b",
    re.IGNORECASE | re.DOTALL,
)
_UNBOUNDED_DML_RE = re.compile(r"\b(?:UPDATE\s+[\w.\"]+\s+SET|DELETE\s+FROM\s+[\w.\"]+)\b[^;]*;", re.IGNORECASE | re.DOTALL)
_SELECT_STAR_RE = re.compile(r"\bSELECT\s+\*\s+FROM\b", re.IGNORECASE)
_LEADING_WILDCARD_RE = re.compile(r"\bLIKE\s+'%[^']*'", re.IGNORECASE)
_TABLE_NAME_RE = re.compile(r"\bALTER\s+TABLE\s+(?:IF\s+EXISTS\s+)?(?:ONLY\s+)?([\w.\"]+)", re.IGNORECASE)
_CREATE_INDEX_TABLE_RE = re.compile(
    r"\bCREATE\s+(?:UNIQUE\s+)?INDEX\s+(?:CONCURRENTLY\s+)?(?:IF\s+NOT\s+EXISTS\s+)?[\w.\"]+\s+ON\s+(?:ONLY\s+)?([\w.\"]+)",
    re.IGNORECASE,
)
_CREATE_TABLE_RE = re.compile(r"\bCREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w.\"]+)", re.IGNORECASE)
_ALEMBIC_TABLE_ARG1_RE = re.compile(
    r"""op\.(?:alter_column|add_column|drop_column|create_table|drop_table|rename_table)\(\s*['"]([A-Za-z0-9_.]+)['"]"""
)
_ALEMBIC_INDEX_TABLE_RE = re.compile(
    r"""op\.(?:create_index|drop_index)\(\s*['"][^'"]+['"]\s*,\s*['"]([A-Za-z0-9_.]+)['"]"""
)

_ALEMBIC_DESTRUCTIVE_RE = re.compile(r"\bop\.(drop_column|rename_table|drop_table)\s*\(")
_ALEMBIC_ALTER_COL_RE = re.compile(r"\bop\.alter_column\s*\([^)]*\)")
_ALEMBIC_INDEX_RE = re.compile(r"\bop\.(create_index|drop_index)\s*\([^)]*\)")
_ALEMBIC_CONSTRAINT_RE = re.compile(r"\bop\.(create_foreign_key|create_check_constraint)\s*\([^)]*\)")


def _strip_sql_comments(text: str) -> str:
    without_block = re.sub(r"/\*.*?\*/", " ", text, flags=re.DOTALL)
    return re.sub(r"--[^\n]*", " ", without_block)


def _normalize_table_ident(raw: str) -> str:
    return raw.strip().strip('"').split(".")[-1].lower()


def _created_tables_in_sql(clean_sql: str) -> set[str]:
    return {_normalize_table_ident(match.group(1)) for match in _CREATE_TABLE_RE.finditer(clean_sql)}


def _has_existing_table_nonconcurrent_index(clean_sql: str, created_tables: set[str]) -> bool:
    if _NON_CONCURRENT_DROP_INDEX_RE.search(clean_sql):
        return True
    for match in _NON_CONCURRENT_CREATE_INDEX_RE.finditer(clean_sql):
        target_table = _normalize_table_ident(match.group(1))
        if target_table not in created_tables:
            return True
    return False


def _check_pg_index_and_lock(
    rel_path: str,
    clean_sql: str,
    line_count: int,
) -> tuple[list[FileSignal], set[str], bool]:
    signals: list[FileSignal] = []
    rules: set[str] = set()
    missing_lock = False
    created_tables = _created_tables_in_sql(clean_sql)
    has_nonconcurrent = _has_existing_table_nonconcurrent_index(clean_sql, created_tables)
    touches_existing = bool(_ALTER_TABLE_STMT_RE.search(clean_sql) or has_nonconcurrent or _CONCURRENTLY_RE.search(clean_sql))

    if touches_existing and not _LOCK_TIMEOUT_RE.search(clean_sql):
        missing_lock = True
        rules.add("PG-01")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_MISSING_LOCK_TIMEOUT", "MEDIUM", line_count,
                f"[PG-01] {PG_RULE_DESCRIPTIONS['PG-01']}", 1,
            )
        )
    if has_nonconcurrent:
        rules.add("PG-02")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_UNSAFE_DDL", "HIGH", line_count,
                "[PG-02] 기존 테이블 대상 비동시 CREATE/DROP INDEX 탐지 (CONCURRENTLY 및 트랜잭션 외부 실행 필요)", 1,
            )
        )
    elif _CONCURRENTLY_RE.search(clean_sql) and _BEGIN_TX_RE.search(clean_sql):
        rules.add("PG-02")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_UNSAFE_DDL", "HIGH", line_count,
                "[PG-02] BEGIN..COMMIT 트랜잭션 블록 내부에 CONCURRENTLY 혼입 (PostgreSQL 실행 오류)", 1,
            )
        )
    return signals, rules, missing_lock


def _check_pg_destructive_and_type(
    rel_path: str,
    clean_sql: str,
    line_count: int,
) -> tuple[list[FileSignal], set[str]]:
    signals: list[FileSignal] = []
    rules: set[str] = set()

    if _DESTRUCTIVE_RENAME_DROP_RE.search(clean_sql):
        rules.add("PG-03")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_DESTRUCTIVE_ALTER", "HIGH", line_count,
                f"[PG-03] {PG_RULE_DESCRIPTIONS['PG-03']}", 1,
            )
        )
    for match in _ALTER_TYPE_RE.finditer(clean_sql):
        target_type = match.group("target").strip()
        if not _SAFE_TYPE_TARGET_RE.match(target_type):
            rules.add("PG-04")
            signals.append(
                FileSignal(
                    rel_path, "sql-database", "DB_DESTRUCTIVE_ALTER", "HIGH", line_count,
                    f"[PG-04] 컬럼 '{match.group('col')}' TYPE -> {target_type} (테이블 재작성 유발)",
                    1,
                )
            )
            break
    return signals, rules


def _check_pg_constraints(
    rel_path: str,
    clean_sql: str,
    line_count: int,
) -> tuple[list[FileSignal], set[str]]:
    signals: list[FileSignal] = []
    rules: set[str] = set()

    for match in _CONSTRAINT_ADD_RE.finditer(clean_sql):
        tail = match.group(2).upper()
        if "NOT VALID" not in tail:
            rules.add("PG-05")
            signals.append(
                FileSignal(
                    rel_path, "sql-database", "DB_CONSTRAINT_RISK", "HIGH", line_count,
                    f"[PG-05] {PG_RULE_DESCRIPTIONS['PG-05']}", 1,
                )
            )
            break

    if _SET_NOT_NULL_RE.search(clean_sql) and not _NOT_NULL_CHECK_NOT_VALID_RE.search(clean_sql):
        rules.add("PG-06")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_CONSTRAINT_RISK", "HIGH", line_count,
                f"[PG-06] {PG_RULE_DESCRIPTIONS['PG-06']}", 1,
            )
        )

    fk_columns = [match.group(1).strip('"') for match in _FK_COL_RE.finditer(clean_sql)]
    if fk_columns:
        lower_sql = clean_sql.lower()
        unindexed = [col for col in fk_columns if f"({col.lower()}" not in lower_sql.replace(f"foreign key ({col.lower()}", "")]
        if unindexed:
            rules.add("PG-07")
            signals.append(
                FileSignal(
                    rel_path, "sql-database", "DB_UNSAFE_DDL", "MEDIUM", line_count,
                    f"[PG-07] 외래 키 참조 컬럼 인덱스 미확인: {', '.join(sorted(set(unindexed))[:4])}",
                    len(unindexed),
                )
            )
    return signals, rules


def _check_pg_defaults_and_dml(
    rel_path: str,
    clean_sql: str,
    line_count: int,
) -> tuple[list[FileSignal], set[str]]:
    signals: list[FileSignal] = []
    rules: set[str] = set()

    if _VOLATILE_DEFAULT_RE.search(clean_sql):
        rules.add("PG-08")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_UNSAFE_DDL", "HIGH", line_count,
                f"[PG-08] {PG_RULE_DESCRIPTIONS['PG-08']}", 1,
            )
        )
    if _INLINE_UNIQUE_PK_RE.search(clean_sql):
        rules.add("PG-09")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_UNSAFE_DDL", "HIGH", line_count,
                f"[PG-09] {PG_RULE_DESCRIPTIONS['PG-09']}", 1,
            )
        )
    if _SQL_DDL_RE.search(clean_sql):
        for match in _UNBOUNDED_DML_RE.finditer(clean_sql):
            stmt_upper = match.group(0).upper()
            if "WHERE" not in stmt_upper:
                rules.add("PG-10")
                signals.append(
                    FileSignal(
                        rel_path, "sql-database", "DB_UNSAFE_DDL", "HIGH", line_count,
                        f"[PG-10] {PG_RULE_DESCRIPTIONS['PG-10']}", 1,
                    )
                )
                break
    return signals, rules


def analyze_pg_sql_file(
    rel_path: str,
    text: str,
    line_count: int,
) -> tuple[list[FileSignal], set[str], set[str], bool, bool, bool]:
    """Analyze a PostgreSQL SQL migration/query file against PG-01..PG-10."""
    clean_sql = _strip_sql_comments(text)
    signals: list[FileSignal] = []
    rules: set[str] = set()

    index_signals, index_rules, missing_lock = _check_pg_index_and_lock(rel_path, clean_sql, line_count)
    destructive_signals, destructive_rules = _check_pg_destructive_and_type(rel_path, clean_sql, line_count)
    constraint_signals, constraint_rules = _check_pg_constraints(rel_path, clean_sql, line_count)
    default_signals, default_rules = _check_pg_defaults_and_dml(rel_path, clean_sql, line_count)

    signals.extend(index_signals + destructive_signals + constraint_signals + default_signals)
    rules.update(index_rules | destructive_rules | constraint_rules | default_rules)
    unsafe_ddl = bool(rules - {"PG-01"})

    has_antipattern = bool(_SELECT_STAR_RE.search(clean_sql) or _LEADING_WILDCARD_RE.search(clean_sql))
    if has_antipattern:
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_SQL_ANTIPATTERN", "LOW", line_count,
                "SELECT * 또는 선행 와일드카드 LIKE '%...' 안티패턴 탐지", 1,
            )
        )
    return signals, rules, {"postgresql"}, unsafe_ddl, missing_lock, has_antipattern


def _check_alembic_alter_column(
    rel_path: str,
    text: str,
    line_count: int,
) -> tuple[list[FileSignal], set[str]]:
    signals: list[FileSignal] = []
    rules: set[str] = set()
    for match in _ALEMBIC_ALTER_COL_RE.finditer(text):
        call = match.group(0)
        if "type_=" in call:
            rules.add("PG-04")
            signals.append(
                FileSignal(
                    rel_path, "sql-database", "DB_DESTRUCTIVE_ALTER", "HIGH", line_count,
                    "[PG-04] Alembic op.alter_column(type_=...) 테이블 재작성 위험 탐지", 1,
                )
            )
            return signals, rules
        if "nullable=False" in call:
            rules.add("PG-06")
            signals.append(
                FileSignal(
                    rel_path, "sql-database", "DB_CONSTRAINT_RISK", "HIGH", line_count,
                    "[PG-06] Alembic op.alter_column(nullable=False) 직접 SET NOT NULL 위험", 1,
                )
            )
            return signals, rules
    return signals, rules


def _extract_alembic_upgrade_body(text: str) -> str:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return text
    lines = text.splitlines()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "upgrade":
            end_line = node.end_lineno or len(lines)
            return "\n".join(lines[node.lineno - 1 : end_line])
    return text


def _alembic_has_existing_table_nonconcurrent_index(upgrade_text: str) -> bool:
    created_tables = {
        _normalize_table_ident(match.group(1)) for match in _ALEMBIC_CREATE_TABLE_RE.finditer(upgrade_text)
    }
    for match in _ALEMBIC_INDEX_RE.finditer(upgrade_text):
        call_text = match.group(0)
        if "postgresql_concurrently=True" in call_text:
            continue
        table_match = _ALEMBIC_INDEX_TABLE_RE.search(call_text)
        if table_match and _normalize_table_ident(table_match.group(1)) in created_tables:
            continue
        return True
    return False


def analyze_pg_alembic_file(
    rel_path: str,
    text: str,
    line_count: int,
) -> tuple[list[FileSignal], set[str], bool]:
    """Analyze a PostgreSQL Alembic Python migration upgrade() body against PG-01..PG-06."""
    upgrade_text = _extract_alembic_upgrade_body(text)
    signals, rules = _check_alembic_alter_column(rel_path, upgrade_text, line_count)
    has_nonconcurrent = _alembic_has_existing_table_nonconcurrent_index(upgrade_text)
    touches_existing = any(
        token in upgrade_text for token in ("op.alter_column", "op.add_column", "op.drop_column")
    ) or has_nonconcurrent
    if touches_existing and "lock_timeout" not in upgrade_text.lower():
        rules.add("PG-01")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_MISSING_LOCK_TIMEOUT", "MEDIUM", line_count,
                "[PG-01] Alembic 마이그레이션 내 SET LOCAL lock_timeout 미선언", 1,
            )
        )
    if _ALEMBIC_DESTRUCTIVE_RE.search(upgrade_text):
        rules.add("PG-03")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_DESTRUCTIVE_ALTER", "HIGH", line_count,
                "[PG-03] Alembic 파괴적 연산(drop_column/rename_table/drop_table) 탐지", 1,
            )
        )
    if has_nonconcurrent:
        rules.add("PG-02")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_UNSAFE_DDL", "HIGH", line_count,
                "[PG-02] 기존 테이블 대상 Alembic op.create_index/drop_index에 postgresql_concurrently=True 누락",
                1,
            )
        )
    if _ALEMBIC_CONSTRAINT_RE.search(upgrade_text) and "NOT VALID" not in upgrade_text.upper():
        rules.add("PG-05")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_CONSTRAINT_RISK", "HIGH", line_count,
                "[PG-05] Alembic 외래 키/체크 제약 추가 시 NOT VALID 분리 미확인", 1,
            )
        )
    return signals, rules, bool(rules - {"PG-01"})


def _extract_table_name(repo_root: Path, rel_path: str) -> str:
    full_path = repo_root / rel_path
    if not full_path.is_file():
        return "target_table"
    try:
        raw_text = full_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return "target_table"
    source_text = _extract_alembic_upgrade_body(raw_text) if rel_path.endswith(".py") else _strip_sql_comments(raw_text)
    for pattern in (
        _TABLE_NAME_RE,
        _CREATE_INDEX_TABLE_RE,
        _CREATE_TABLE_RE,
        _ALEMBIC_TABLE_ARG1_RE,
        _ALEMBIC_INDEX_TABLE_RE,
    ):
        match = pattern.search(source_text)
        if match:
            return match.group(1).strip('"')
    return "target_table"


def _build_single_file_plan(repo_root: Path, rel_path: str, file_signals: list[FileSignal]) -> dict[str, Any]:
    table = _extract_table_name(repo_root, rel_path)
    rule_ids = sorted({match.group(1) for sig in file_signals for match in [re.search(r"\[(PG-\d{2})\]", sig.detail)] if match})
    return {
        "path": rel_path,
        "table": table,
        "rules_triggered": rule_ids,
        "findings": [sig.detail for sig in file_signals],
        "release_1_expand": {
            "goal": "기존 구버전 애플리케이션과 100% 하위 호환을 유지하며 신규 구조 확장",
            "sql_template": [
                "SET lock_timeout = '2s';",
                "SET statement_timeout = '30s';",
                f"-- {table}: 신규 컬럼(NULL 허용) 또는 신규 테이블 추가",
                f"-- CREATE INDEX CONCURRENTLY idx_{table}_new_col ON {table} (new_col); (트랜잭션 블록 외부 실행)",
            ],
            "app_action": "애플리케이션이 구 구조와 신 구조에 이중 쓰기(Dual-Write)하도록 배포, 읽기는 구 구조 유지",
        },
        "release_2_migrate": {
            "goal": "과거 행을 기본 키 청크 단위로 백필하고 동등성 검증 후 읽기 전환 및 비차단 제약 활성화",
            "backfill_template": (
                f"UPDATE {table} SET new_col = old_col "
                f"WHERE id > $cursor AND id <= $cursor + 5000 AND new_col IS NULL;"
            ),
            "parity_verify_sql": (
                f"SELECT COUNT(*) AS total_rows, "
                f"COUNT(*) FILTER (WHERE old_col IS DISTINCT FROM new_col) AS mismatch_rows "
                f"FROM {table};"
            ),
            "constraint_sql": [
                "SET lock_timeout = '2s';",
                f"ALTER TABLE {table} ADD CONSTRAINT chk_{table}_new_col_not_null "
                f"CHECK (new_col IS NOT NULL) NOT VALID;",
                f"ALTER TABLE {table} VALIDATE CONSTRAINT chk_{table}_new_col_not_null;",
            ],
            "app_action": "mismatch_rows = 0 확인 후 읽기를 신 구조로 전환하고 ORM에서 구 컬럼 무시(ignore) 배포",
        },
        "release_3_contract": {
            "goal": "모든 구버전 노드 종료 및 구 구조 참조 0건 확인 후 구 구조 정리",
            "sql_template": [
                "SET lock_timeout = '2s';",
                f"-- 구 컬럼 참조 0건 확인 후: ALTER TABLE {table} DROP COLUMN old_col;",
            ],
            "rollback_guard": "Release 1~2 구간에서는 읽기 포인터만 구 구조로 되돌려 즉시 롤백 가능",
        },
    }


def build_pg_plan(repo_root: Path, scan: RepoScanResult) -> list[dict[str, Any]]:
    """Build deterministic PostgreSQL 3-release Expand-Migrate-Contract blueprints."""
    grouped: dict[str, list[FileSignal]] = {}
    for sig in scan.signals:
        if sig.language_id == "sql-database" and sig.path != "." and sig.signal_id != "DB_SQL_ANTIPATTERN":
            grouped.setdefault(sig.path, []).append(sig)
    return [
        _build_single_file_plan(repo_root, rel_path, grouped[rel_path])
        for rel_path in sorted(grouped)
    ]


def _extract_pg_host(dsn: str) -> str:
    if "://" in dsn:
        after_scheme = dsn.split("://", 1)[1]
        authority = after_scheme.split("/", 1)[0]
        host_port = authority.rsplit("@", 1)[-1]
        if host_port.startswith("["):
            return host_port.split("]", 1)[0].lstrip("[")
        return host_port.split(":", 1)[0].strip().lower()
    host_match = re.search(r"\bhost\s*=\s*([^\s]+)", dsn)
    return host_match.group(1).strip("'\"").lower() if host_match else ""


def _ensure_safe_pg_dsn(dsn: str, *, allow_nonlocal: bool) -> None:
    host = _extract_pg_host(dsn)
    is_local_socket = host.startswith("/")
    if not allow_nonlocal and host not in _LOCAL_PG_HOSTS and not is_local_socket:
        raise CliRuntimeError(
            "PG_NONLOCAL_DSN_BLOCKED",
            f"운영 DB 보호를 위해 비로컬 PostgreSQL 호스트({host}) 접속이 기본 차단되었습니다.",
            "로컬 테스트 PostgreSQL(localhost/127.0.0.1)을 사용하거나, 격리 스테이징 DB에 한해 --pg-allow-nonlocal을 명시하십시오.",
            target=host,
            exit_code=EXIT_USAGE,
        )


def _run_psql(
    psql_binary: str,
    dsn: str,
    extra_args: list[str],
    *,
    timeout: int,
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            [psql_binary, dsn, "-X", "-v", "ON_ERROR_STOP=1", *extra_args],
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
            check=False,
        )
    except OSError as exc:
        raise CliRuntimeError(
            "PSQL_NOT_FOUND",
            f"PostgreSQL 클라이언트({psql_binary})를 실행할 수 없습니다: {exc}",
            "PostgreSQL psql 클라이언트를 설치하거나 PATH 및 실행 권한을 확인하십시오.",
            target=psql_binary,
            exit_code=EXIT_USAGE,
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise CliRuntimeError(
            "PG_VERIFY_TIMEOUT",
            f"PostgreSQL 실측 쿼리가 제한 시간({timeout}초)을 초과했습니다.",
            "--timeout 값을 조정하거나 락 경합 상태를 확인하십시오.",
            target=psql_binary,
            exit_code=EXIT_USAGE,
        ) from exc


def _snapshot_relfilenodes(psql_binary: str, dsn: str, timeout: int) -> dict[str, str]:
    query = (
        "SELECT n.nspname || '.' || c.relname || '=' || c.relfilenode "
        "FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE c.relkind IN ('r', 'p') AND n.nspname NOT IN ('pg_catalog', 'information_schema') "
        "ORDER BY 1;"
    )
    process = _run_psql(psql_binary, dsn, ["-A", "-t", "-c", query], timeout=timeout)
    if process.returncode != 0:
        raise CliRuntimeError(
            "PG_CATALOG_QUERY_FAILED",
            f"pg_class relfilenode 조회에 실패했습니다: {process.stderr.strip()[:200]}",
            "테스트 PostgreSQL 접속 정보(--pg-dsn)와 권한을 확인하십시오.",
            exit_code=EXIT_USAGE,
        )
    mapping: dict[str, str] = {}
    for line in process.stdout.splitlines():
        if "=" in line:
            table_name, node_id = line.strip().split("=", 1)
            mapping[table_name] = node_id
    return mapping


def _run_compat_query_check(
    check_id: str,
    label: str,
    psql_binary: str,
    dsn: str,
    sql_path: str,
    timeout: int,
) -> dict[str, Any]:
    path_obj = Path(sql_path)
    if not path_obj.is_file():
        raise CliRuntimeError(
            "PG_SQL_NOT_FOUND",
            f"호환성 검증 SQL 파일을 찾을 수 없습니다: {sql_path}",
            "실존하는 SQL 파일 경로를 전달하십시오.",
            target=sql_path,
            exit_code=EXIT_USAGE,
        )
    process = _run_psql(psql_binary, dsn, ["-f", str(path_obj)], timeout=timeout)
    return {
        "check_id": check_id,
        "name": label,
        "status": "PASS" if process.returncode == 0 else "FAIL",
        "path": str(path_obj),
        "detail": f"exit_code={process.returncode}",
    }


def _build_pg_verify_checks(
    rewritten_tables: list[str],
    tables_checked: int,
    migration_path: Path,
    migration_returncode: int,
    optional_compat_specs: list[tuple[str, str, str | None]],
    psql_context: tuple[str, str, int],
) -> list[dict[str, Any]]:
    psql_binary, dsn, timeout = psql_context
    checks: list[dict[str, Any]] = [
        {
            "check_id": "PG-VERIFY-01",
            "name": "물리 테이블 재작성(pg_class.relfilenode 변경) 0건",
            "status": "PASS" if not rewritten_tables else "FAIL",
            "rewritten_tables": rewritten_tables,
            "tables_checked": tables_checked,
        },
        {
            "check_id": "PG-VERIFY-02",
            "name": "lock_timeout='2s' 강제 하 마이그레이션 적용 통과",
            "status": "PASS" if migration_returncode == 0 else "FAIL",
            "path": str(migration_path),
            "detail": f"exit_code={migration_returncode}",
        },
    ]
    for check_id, label, sql_path in optional_compat_specs:
        if sql_path:
            checks.append(_run_compat_query_check(check_id, label, psql_binary, dsn, sql_path, timeout))
    return checks


def run_pg_catalog_verification(
    dsn: str,
    migration_sql_path: str,
    *,
    compat_old_sql: str | None = None,
    compat_new_sql: str | None = None,
    allow_nonlocal: bool = False,
    timeout: int = 60,
    psql_binary: str | None = None,
) -> tuple[str, dict[str, Any], list[dict[str, Any]]]:
    """Verify PostgreSQL migration safety via relfilenode immutability and dual query compatibility."""
    _ensure_safe_pg_dsn(dsn, allow_nonlocal=allow_nonlocal)
    migration_path = Path(migration_sql_path)
    if not migration_path.is_file():
        raise CliRuntimeError(
            "PG_SQL_NOT_FOUND",
            f"마이그레이션 SQL 파일을 찾을 수 없습니다: {migration_sql_path}",
            "실존하는 PostgreSQL 마이그레이션 SQL 파일을 --pg-sql에 지정하십시오.",
            target=migration_sql_path,
            exit_code=EXIT_USAGE,
        )
    resolved_psql = psql_binary or shutil.which("psql") or "psql"
    before_nodes = _snapshot_relfilenodes(resolved_psql, dsn, timeout)
    migration_process = _run_psql(
        resolved_psql,
        dsn,
        ["-c", "SET lock_timeout = '2s';", "-c", "SET statement_timeout = '30s';", "-f", str(migration_path)],
        timeout=timeout,
    )
    after_nodes = _snapshot_relfilenodes(resolved_psql, dsn, timeout)
    rewritten_tables = sorted(
        table for table, old_node in before_nodes.items() if after_nodes.get(table, old_node) != old_node
    )
    compat_specs = [
        ("PG-VERIFY-03", "구버전 애플리케이션 SQL 하위 호환 통과", compat_old_sql),
        ("PG-VERIFY-04", "신버전 애플리케이션 SQL 호환 통과", compat_new_sql),
    ]
    checks = _build_pg_verify_checks(
        rewritten_tables, len(before_nodes), migration_path, migration_process.returncode,
        compat_specs, (resolved_psql, dsn, timeout),
    )
    fail_count = sum(1 for item in checks if item["status"] == "FAIL")
    verdict = "FAIL" if fail_count > 0 else "PASS"
    summary: dict[str, Any] = {
        "engine": "postgresql",
        "checks": len(checks),
        "pass": len(checks) - fail_count,
        "warn": 0,
        "fail": fail_count,
        "rewritten_tables": len(rewritten_tables),
    }
    return verdict, summary, checks
