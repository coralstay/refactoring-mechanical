# ---
# title: refactor-selector-scanner
# description: 9개 언어군(Python·C·C++·Java·Kotlin·JS/TS·SQL/DB·Shell·IaC) 결정론적 저장소 프로파일러 및 정적·Git 핫스팟 계측기
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 대규모 언어 모델의 추측에 의존하지 않고 저장소의 언어 구성, 테스트 안전망, Git 변경 빈도 핫스팟, 정적 복잡도, 데이터베이스 DDL 위험 신호를 오프라인 결정론적 사실 원장으로 계측한다.
# [동작] 입력: 저장소 경로(읽기 전용) → 처리: 격리·산출물·*.bak 경로 제외 순회, Python AST 정밀 계측, 다언어·SQL DDL 정적 패턴 스캔, git log 핫스팟 집계, 가용 도구 탐지 → 출력: 정렬된 RepoScanResult.
# [확인] tests/test_scanner_and_advisor.py 및 arch-fitness.py --strict 통과로 검증한다.
# [한계] Python 외 언어는 외부 컴파일러 없이 표준 라이브러리 정규식·토큰 휴리스틱으로 계측하므로 정밀 타입·심볼 해석은 각 언어별 전용 정적 도구(clang-tidy, tsc, squawk 등)에 위임한다.

"""Deterministic read-only repository scanner across 9 language families and database schemas."""

from __future__ import annotations

import ast
import os
import re
import shutil
import subprocess
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from refactor_selector.catalog import EXTENSION_TO_LANGUAGE
from refactor_selector.models import (
    DatabaseSignals,
    FileSignal,
    GitHotspot,
    LanguageProfile,
    RepoScanResult,
    TestSafety,
)

EXCLUDED_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".hypothesis",
        ".venv",
        "venv",
        "node_modules",
        "dist",
        "build",
        "target",
        "out",
        ".gradle",
        ".idea",
        ".vscode",
        ".opensource",
        ".book-sources",
        "contents",
        "content_data",
        "vendor",
    }
)

TOOL_PROBES: tuple[str, ...] = (
    "ruff",
    "vulture",
    "pytest",
    "clang-tidy",
    "clang-format",
    "cppcheck",
    "shellcheck",
    "shfmt",
    "bats",
    "shellspec",
    "sqlfluff",
    "squawk",
    "pgroll",
    "gh-ost",
    "flyway",
    "terraform",
    "tflint",
    "actionlint",
    "kubeconform",
    "checkov",
    "tokei",
    "rg",
)

_MAX_FILE_BYTES = 2 * 1024 * 1024
_LONG_FILE_LINES = 400
_LONG_SHELL_LINES = 250
_LARGE_FUNC_LINES = 50
_LONG_PARAM_COUNT = 6
_DEEP_NESTING_LIMIT = 4
_HIGH_BRANCH_LIMIT = 8

_MIGRATION_DIR_HINTS = ("migrations", "migrate", "flyway", "liquibase", "alembic", "prisma", "db")
_MIGRATION_CONFIG_FILES = frozenset(
    {
        "flyway.conf",
        "flyway.toml",
        "liquibase.properties",
        "alembic.ini",
        "atlas.hcl",
        "schema.prisma",
    }
)

_TEST_FRAMEWORK_SUFFIXES: tuple[tuple[str, str], ...] = (
    (".py", "python-unittest-or-pytest"),
    (".java", "junit"),
    (".kt", "kotlin-test"),
    (".ts", "js-ts-test"),
    (".tsx", "js-ts-test"),
    (".js", "js-ts-test"),
    (".jsx", "js-ts-test"),
    (".cpp", "c-cpp-test"),
    (".cc", "c-cpp-test"),
    (".c", "c-cpp-test"),
    (".bats", "bats"),
    ("_spec.sh", "shellspec"),
)

_SQL_DESTRUCTIVE_RE = re.compile(
    r"\bALTER\s+TABLE\b[^;]*?\b(RENAME\s+COLUMN|RENAME\s+TO|DROP\s+COLUMN|ALTER\s+COLUMN\b[^;]*?\bTYPE)\b",
    re.IGNORECASE | re.DOTALL,
)
_SQL_ADD_NOT_NULL_RE = re.compile(
    r"\bALTER\s+TABLE\b[^;]*?\bADD\s+(?:COLUMN\s+)?\w+[^;]*?\bNOT\s+NULL\b",
    re.IGNORECASE | re.DOTALL,
)
_SQL_CREATE_INDEX_RE = re.compile(
    r"\bCREATE\s+(?:UNIQUE\s+)?INDEX\b(?!\s+CONCURRENTLY\b)",
    re.IGNORECASE,
)
_SQL_CONSTRAINT_RE = re.compile(
    r"\bALTER\s+TABLE\b[^;]*?\bADD\s+CONSTRAINT\b[^;]*?\b(FOREIGN\s+KEY|CHECK)\b",
    re.IGNORECASE | re.DOTALL,
)
_SQL_SET_NOT_NULL_RE = re.compile(
    r"\bALTER\s+TABLE\b[^;]*?\bSET\s+NOT\s+NULL\b",
    re.IGNORECASE | re.DOTALL,
)
_SQL_SELECT_STAR_RE = re.compile(r"\bSELECT\s+\*\s+FROM\b", re.IGNORECASE)
_SQL_LEADING_WILDCARD_RE = re.compile(r"\bLIKE\s+'%[^']*'", re.IGNORECASE)
_SQL_LOCK_TIMEOUT_RE = re.compile(r"\block_timeout\b", re.IGNORECASE)
_SQL_DDL_PRESENT_RE = re.compile(r"\b(ALTER\s+TABLE|CREATE\s+(?:UNIQUE\s+)?INDEX)\b", re.IGNORECASE)

_CPP_RAW_RE = re.compile(r"\b(malloc|calloc|realloc|free|delete)\s*(\(|\[|\s)")
_CPP_MACRO_CONST_RE = re.compile(r"^\s*#define\s+[A-Z][A-Z0-9_]*\s+[0-9\"']", re.MULTILINE)
_JVM_LEGACY_RE = re.compile(r"\b(Vector|Hashtable|StringBuffer)\b")
_TS_LOOSE_RE = re.compile(r"(:\s*any\b|\bvar\s+[A-Za-z_$]|[^=!<>]==[^=])")
_SHELL_STRICT_RE = re.compile(r"^\s*set\s+-[a-zA-Z]*e", re.MULTILINE)
_SHELL_BACKTICK_RE = re.compile(r"`[^`]+`")
_IAC_LATEST_RE = re.compile(r"image:\s*[^\s]+:latest\b")


@dataclass
class _ScanAccumulator:
    lang_files: dict[str, list[str]] = field(default_factory=dict)
    lang_lines: Counter[str] = field(default_factory=Counter)
    file_languages: dict[str, str] = field(default_factory=dict)
    test_files: list[str] = field(default_factory=list)
    signals: list[FileSignal] = field(default_factory=list)
    sql_file_count: int = 0
    migration_file_count: int = 0
    has_migration_tool: bool = False
    detected_engines: set[str] = field(default_factory=set)
    unsafe_ddl_patterns: set[str] = field(default_factory=set)
    unsafe_ddl_files: set[str] = field(default_factory=set)
    missing_lock_timeout_files: set[str] = field(default_factory=set)
    antipattern_files: set[str] = field(default_factory=set)


def _classify_language(rel_path: str, content_head: str) -> str | None:
    path_obj = Path(rel_path)
    name = path_obj.name
    if name.endswith(".bak"):
        return None
    suffix = path_obj.suffix.lower()
    if suffix in EXTENSION_TO_LANGUAGE:
        return EXTENSION_TO_LANGUAGE[suffix]
    if name in ("Dockerfile", "Containerfile") or name.startswith("Dockerfile."):
        return "iac-config"
    if suffix in (".yml", ".yaml"):
        lowered = rel_path.lower()
        iac_markers = (
            ".github/workflows/",
            "k8s/",
            "kubernetes/",
            "charts/",
            "helm/",
            "manifests/",
            "deploy/",
            "docker-compose",
            "compose.",
        )
        if any(marker in lowered for marker in iac_markers):
            return "iac-config"
        if "apiVersion:" in content_head and "kind:" in content_head:
            return "iac-config"
    return None


def _is_test_file(rel_path: str) -> bool:
    parts = [part.lower() for part in Path(rel_path).parts]
    name = Path(rel_path).name.lower()
    if any(part in ("tests", "test", "__tests__", "spec") for part in parts[:-1]):
        return True
    if name.startswith("test_") or name.endswith("_test.py"):
        return True
    return name.endswith(
        (
            "test.java",
            "tests.java",
            "test.kt",
            ".test.ts",
            ".spec.ts",
            ".test.tsx",
            ".test.js",
            ".spec.js",
            "_test.cpp",
            "_test.cc",
            "_test.c",
            ".bats",
            "_spec.sh",
        )
    )


def _detect_test_frameworks(repo_root: Path, test_files: list[str]) -> tuple[str, ...]:
    found: set[str] = set()
    for rel in test_files:
        lowered = rel.lower()
        for suffix, framework in _TEST_FRAMEWORK_SUFFIXES:
            if lowered.endswith(suffix):
                found.add(framework)
                break
    config_hints = (
        ("pytest.ini", "pytest"),
        ("pom.xml", "jvm-build-test"),
        ("build.gradle", "jvm-build-test"),
        ("CMakeLists.txt", "ctest"),
    )
    for filename, framework in config_hints:
        if (repo_root / filename).is_file():
            found.add(framework)
    return tuple(sorted(found))


def _max_python_nesting(node: ast.AST, depth: int = 0) -> int:
    nesting_types = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith, ast.Try)
    best = depth
    for child in ast.iter_child_nodes(node):
        next_depth = depth + 1 if isinstance(child, nesting_types) else depth
        child_best = _max_python_nesting(child, next_depth)
        if child_best > best:
            best = child_best
    return best


def _collect_used_python_names(tree: ast.Module) -> set[str]:
    used_names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            used_names.add(node.id)
        elif isinstance(node, ast.Attribute):
            used_names.add(node.attr)
    return used_names


def _collect_bound_import_names(tree: ast.Module) -> list[str]:
    bound_names: list[str] = []
    for stmt in tree.body:
        if isinstance(stmt, ast.Import):
            bound_names.extend(alias.asname or alias.name.split(".")[0] for alias in stmt.names)
        elif isinstance(stmt, ast.ImportFrom) and stmt.module != "__future__":
            bound_names.extend(alias.asname or alias.name for alias in stmt.names if alias.name != "*")
    return bound_names


def _collect_unused_python_imports(tree: ast.Module, rel_path: str) -> list[str]:
    if Path(rel_path).name == "__init__.py":
        return []
    used_names = _collect_used_python_names(tree)
    bound_names = _collect_bound_import_names(tree)
    return sorted(
        name for name in bound_names if name not in used_names and not name.startswith("_")
    )


def _analyze_python_function(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    rel_path: str,
    line_count: int,
) -> list[FileSignal]:
    signals: list[FileSignal] = []
    start = getattr(node, "lineno", 0)
    end = getattr(node, "end_lineno", start)
    span = max(0, end - start + 1)
    if span >= _LARGE_FUNC_LINES:
        signals.append(
            FileSignal(
                path=rel_path,
                language_id="python",
                signal_id="LARGE_FUNCTION",
                severity="MEDIUM",
                line_count=line_count,
                detail=f"함수 '{node.name}' 길이 {span}줄 (임계치 {_LARGE_FUNC_LINES}줄)",
                metric_value=span,
            )
        )
    params = [arg.arg for arg in node.args.posonlyargs + node.args.args + node.args.kwonlyargs]
    non_self = [name for name in params if name not in ("self", "cls")]
    if len(non_self) >= _LONG_PARAM_COUNT:
        signals.append(
            FileSignal(
                path=rel_path,
                language_id="python",
                signal_id="LONG_PARAMETER_LIST",
                severity="LOW",
                line_count=line_count,
                detail=f"함수 '{node.name}' 매개변수 {len(non_self)}개 (임계치 {_LONG_PARAM_COUNT}개)",
                metric_value=len(non_self),
            )
        )
    nesting = _max_python_nesting(node)
    if nesting >= _DEEP_NESTING_LIMIT:
        signals.append(
            FileSignal(
                path=rel_path,
                language_id="python",
                signal_id="DEEP_NESTING",
                severity="MEDIUM",
                line_count=line_count,
                detail=f"함수 '{node.name}' 제어 흐름 중첩 깊이 {nesting}",
                metric_value=nesting,
            )
        )
    branches = sum(1 for sub in ast.walk(node) if isinstance(sub, ast.If))
    if branches >= _HIGH_BRANCH_LIMIT:
        signals.append(
            FileSignal(
                path=rel_path,
                language_id="python",
                signal_id="HIGH_BRANCH_DENSITY",
                severity="MEDIUM",
                line_count=line_count,
                detail=f"함수 '{node.name}' 조건 분기 {branches}개",
                metric_value=branches,
            )
        )
    return signals


def _analyze_python_file(rel_path: str, text: str, line_count: int) -> list[FileSignal]:
    signals: list[FileSignal] = []
    if line_count > _LONG_FILE_LINES:
        signals.append(
            FileSignal(
                path=rel_path,
                language_id="python",
                signal_id="LONG_FILE",
                severity="MEDIUM",
                line_count=line_count,
                detail=f"Python 파일 길이 {line_count}줄 (임계치 {_LONG_FILE_LINES}줄 초과)",
                metric_value=line_count,
            )
        )
    try:
        tree = ast.parse(text, filename=rel_path)
    except SyntaxError:
        return signals

    unused_imports = _collect_unused_python_imports(tree, rel_path)
    if unused_imports:
        signals.append(
            FileSignal(
                path=rel_path,
                language_id="python",
                signal_id="DEAD_OR_UNUSED_CODE",
                severity="LOW",
                line_count=line_count,
                detail=f"미사용 임포트 추정 {len(unused_imports)}건: {', '.join(unused_imports[:5])}",
                metric_value=len(unused_imports),
            )
        )
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            signals.extend(_analyze_python_function(node, rel_path, line_count))
    return signals


def _max_brace_depth(text: str) -> int:
    depth = 0
    best = 0
    for ch in text:
        if ch == "{":
            depth += 1
            best = max(best, depth)
        elif ch == "}":
            depth = max(0, depth - 1)
    return best


def _brace_language_specific_signal(
    rel_path: str,
    lang: str,
    text: str,
    line_count: int,
) -> FileSignal | None:
    if lang in ("c", "cpp"):
        hits = len(_CPP_RAW_RE.findall(text)) + len(_CPP_MACRO_CONST_RE.findall(text))
        if hits > 0:
            return FileSignal(
                rel_path, lang, "CPP_RAW_MEMORY_OR_MACRO", "MEDIUM", line_count,
                f"원시 메모리 연산 또는 매크로 상수 {hits}건 탐지", hits,
            )
    if lang in ("java", "kotlin"):
        hits = len(_JVM_LEGACY_RE.findall(text))
        if hits > 0:
            return FileSignal(
                rel_path, lang, "JVM_LEGACY_PATTERN", "LOW", line_count,
                f"레거시 컬렉션/동기화 타입 {hits}건 탐지", hits,
            )
    if lang == "javascript-typescript":
        hits = len(_TS_LOOSE_RE.findall(text))
        if hits > 0:
            return FileSignal(
                rel_path, lang, "TS_LOOSE_TYPE_OR_VAR", "MEDIUM", line_count,
                f"any 타입 · var 선언 · 느슨한 동등 비교 {hits}건 탐지", hits,
            )
    return None


def _analyze_brace_language(
    rel_path: str,
    lang: str,
    text: str,
    line_count: int,
) -> list[FileSignal]:
    signals: list[FileSignal] = []
    if line_count > _LONG_FILE_LINES:
        signals.append(
            FileSignal(
                rel_path, lang, "LONG_FILE", "MEDIUM", line_count,
                f"{lang} 파일 길이 {line_count}줄 (임계치 {_LONG_FILE_LINES}줄 초과)", line_count,
            )
        )
    brace_depth = _max_brace_depth(text)
    if brace_depth >= 6:
        signals.append(
            FileSignal(
                rel_path, lang, "DEEP_NESTING", "MEDIUM", line_count,
                f"블록 중첩 깊이 {brace_depth}", brace_depth,
            )
        )
    extra = _brace_language_specific_signal(rel_path, lang, text, line_count)
    if extra is not None:
        signals.append(extra)
    return signals


def _analyze_shell_file(rel_path: str, text: str, line_count: int) -> list[FileSignal]:
    signals: list[FileSignal] = []
    if line_count > _LONG_SHELL_LINES:
        signals.append(
            FileSignal(
                rel_path, "shell", "LONG_FILE", "MEDIUM", line_count,
                f"셸 스크립트 길이 {line_count}줄 (임계치 {_LONG_SHELL_LINES}줄 초과)", line_count,
            )
        )
    issues: list[str] = []
    if not _SHELL_STRICT_RE.search(text):
        issues.append("set -e/pipefail 미선언")
    if _SHELL_BACKTICK_RE.search(text):
        issues.append("레거시 백틱 명령 치환 사용")
    if issues:
        signals.append(
            FileSignal(
                rel_path, "shell", "SHELL_UNSAFE_PATTERN", "MEDIUM", line_count,
                ", ".join(issues), len(issues),
            )
        )
    return signals


def _analyze_iac_file(rel_path: str, text: str, line_count: int) -> list[FileSignal]:
    signals: list[FileSignal] = []
    if line_count > _LONG_FILE_LINES:
        signals.append(
            FileSignal(
                rel_path, "iac-config", "LONG_FILE", "LOW", line_count,
                f"인프라 설정 파일 길이 {line_count}줄", line_count,
            )
        )
    if _IAC_LATEST_RE.search(text):
        signals.append(
            FileSignal(
                rel_path, "iac-config", "IAC_UNLINTED", "MEDIUM", line_count,
                "미고정 :latest 컨테이너 이미지 태그 탐지", 1,
            )
        )
    return signals


def _detect_sql_engines(text: str) -> set[str]:
    found: set[str] = set()
    upper = text.upper()
    if any(tok in upper for tok in ("CONCURRENTLY", "JSONB", "SERIAL", "LOCK_TIMEOUT", "NOT VALID")):
        found.add("postgresql")
    if any(tok in upper for tok in ("INNODB", "AUTO_INCREMENT", "ALGORITHM=INSTANT", "ALGORITHM=INPLACE")):
        found.add("mysql")
    if "PRAGMA " in upper or "AUTOINCREMENT" in upper:
        found.add("sqlite")
    if "VARCHAR2" in upper or "DBMS_REDEFINITION" in upper:
        found.add("oracle")
    return found


def _collect_sql_ddl_signals(
    rel_path: str,
    text: str,
    line_count: int,
) -> tuple[list[FileSignal], set[str], bool]:
    signals: list[FileSignal] = []
    patterns: set[str] = set()
    unsafe_ddl = False
    upper = text.upper()

    if _SQL_DESTRUCTIVE_RE.search(text):
        unsafe_ddl = True
        patterns.add("DESTRUCTIVE_ALTER_TABLE")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_DESTRUCTIVE_ALTER", "HIGH", line_count,
                "직접 RENAME/DROP COLUMN 또는 컬럼 타입 변경 탐지 (Expand-Migrate-Contract 필요)", 1,
            )
        )
    if _SQL_ADD_NOT_NULL_RE.search(text) and "DEFAULT" not in upper:
        unsafe_ddl = True
        patterns.add("ADD_NOT_NULL_WITHOUT_DEFAULT")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_UNSAFE_DDL", "HIGH", line_count,
                "기본값 없는 NOT NULL 컬럼 추가 탐지 (테이블 락·기존 행 충돌 위험)", 1,
            )
        )
    if _SQL_CREATE_INDEX_RE.search(text):
        unsafe_ddl = True
        patterns.add("NON_CONCURRENT_INDEX")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_UNSAFE_DDL", "MEDIUM", line_count,
                "비동시 CREATE INDEX 탐지 (PostgreSQL은 CONCURRENTLY, MySQL은 LOCK=NONE 검토 필요)", 1,
            )
        )
    if (_SQL_CONSTRAINT_RE.search(text) and "NOT VALID" not in upper) or _SQL_SET_NOT_NULL_RE.search(text):
        unsafe_ddl = True
        patterns.add("BLOCKING_CONSTRAINT_VALIDATION")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_CONSTRAINT_RISK", "HIGH", line_count,
                "NOT VALID 분리 없는 제약 추가 또는 직접 SET NOT NULL 탐지", 1,
            )
        )
    return signals, patterns, unsafe_ddl


def _analyze_sql_file(
    rel_path: str,
    text: str,
    line_count: int,
) -> tuple[list[FileSignal], set[str], set[str], bool, bool, bool]:
    signals, patterns, unsafe_ddl = _collect_sql_ddl_signals(rel_path, text, line_count)
    engines = _detect_sql_engines(text)
    missing_lock_timeout = False
    has_antipattern = False

    if _SQL_DDL_PRESENT_RE.search(text) and not _SQL_LOCK_TIMEOUT_RE.search(text):
        missing_lock_timeout = True
        patterns.add("MISSING_LOCK_TIMEOUT")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_MISSING_LOCK_TIMEOUT", "MEDIUM", line_count,
                "DDL 스크립트 내 lock_timeout 미선언 (락 대기열 확산 위험)", 1,
            )
        )
    if _SQL_SELECT_STAR_RE.search(text) or _SQL_LEADING_WILDCARD_RE.search(text):
        has_antipattern = True
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_SQL_ANTIPATTERN", "LOW", line_count,
                "SELECT * 또는 선행 와일드카드 LIKE '%...' 안티패턴 탐지", 1,
            )
        )
    return signals, patterns, engines, unsafe_ddl, missing_lock_timeout, has_antipattern


def _collect_git_hotspots(
    repo_root: Path,
    file_languages: dict[str, str],
    *,
    max_commits: int = 200,
    top_n: int = 15,
) -> tuple[bool, str, tuple[GitHotspot, ...]]:
    if not (repo_root / ".git").exists():
        return False, "none", ()
    try:
        head_process = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--short=12", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        head_commit = head_process.stdout.strip() if head_process.returncode == 0 else "unborn"
        log_process = subprocess.run(
            ["git", "-C", str(repo_root), "log", f"-n{max_commits}", "--name-only", "--pretty=format:"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return True, "unknown", ()

    if log_process.returncode != 0:
        return True, head_commit, ()

    counts: Counter[str] = Counter()
    for raw_line in log_process.stdout.splitlines():
        rel = raw_line.strip()
        if rel and not rel.endswith(".bak") and rel in file_languages:
            counts[rel] += 1

    ranked = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))[:top_n]
    hotspots = tuple(
        GitHotspot(path=path, commit_count=count, language_id=file_languages[path])
        for path, count in ranked
    )
    return True, head_commit, hotspots


def _record_sql_file(state: _ScanAccumulator, rel_path: str, text: str, line_count: int) -> None:
    state.sql_file_count += 1
    lowered_parts = [part.lower() for part in Path(rel_path).parts]
    if any(hint in lowered_parts for hint in _MIGRATION_DIR_HINTS):
        state.migration_file_count += 1
        state.has_migration_tool = True
    sql_sigs, patterns, engines, unsafe_ddl, no_lock, anti = _analyze_sql_file(
        rel_path, text, line_count
    )
    state.signals.extend(sql_sigs)
    state.unsafe_ddl_patterns.update(patterns)
    state.detected_engines.update(engines)
    if unsafe_ddl:
        state.unsafe_ddl_files.add(rel_path)
    if no_lock:
        state.missing_lock_timeout_files.add(rel_path)
    if anti:
        state.antipattern_files.add(rel_path)


def _record_code_file(state: _ScanAccumulator, rel_path: str, lang: str, text: str, line_count: int) -> None:
    if lang == "python":
        state.signals.extend(_analyze_python_file(rel_path, text, line_count))
    elif lang in ("c", "cpp", "java", "kotlin", "javascript-typescript"):
        state.signals.extend(_analyze_brace_language(rel_path, lang, text, line_count))
    elif lang == "shell":
        state.signals.extend(_analyze_shell_file(rel_path, text, line_count))
    elif lang == "iac-config":
        state.signals.extend(_analyze_iac_file(rel_path, text, line_count))


def _scan_single_file(root: Path, full_path: Path, state: _ScanAccumulator) -> None:
    if full_path.is_symlink():
        return
    rel_path = full_path.relative_to(root).as_posix()
    if full_path.name in _MIGRATION_CONFIG_FILES:
        state.has_migration_tool = True
    try:
        if full_path.stat().st_size > _MAX_FILE_BYTES:
            return
        text = full_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return

    lang = _classify_language(rel_path, text[:512])
    if lang is None:
        return

    line_count = text.count("\n") + (1 if text and not text.endswith("\n") else 0)
    state.lang_files.setdefault(lang, []).append(rel_path)
    state.lang_lines[lang] += line_count
    state.file_languages[rel_path] = lang

    is_test = _is_test_file(rel_path)
    if is_test:
        state.test_files.append(rel_path)
    if lang == "sql-database":
        _record_sql_file(state, rel_path, text, line_count)
        return
    if not is_test:
        _record_code_file(state, rel_path, lang, text, line_count)


def _walk_repository_files(root: Path, state: _ScanAccumulator) -> None:
    for current_dir, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            name for name in dirnames if name not in EXCLUDED_DIRS and not name.endswith(".bak")
        )
        for filename in sorted(filenames):
            if not filename.endswith(".bak"):
                _scan_single_file(root, Path(current_dir) / filename, state)


def _finalize_scan_result(root: Path, state: _ScanAccumulator) -> RepoScanResult:
    languages = tuple(
        LanguageProfile(
            language_id=lang_id,
            file_count=len(paths),
            line_count=state.lang_lines[lang_id],
            sample_files=tuple(sorted(paths)[:5]),
        )
        for lang_id, paths in sorted(
            state.lang_files.items(), key=lambda pair: (-state.lang_lines[pair[0]], pair[0])
        )
    )
    test_count = len(state.test_files)
    safety_level = "NONE" if test_count == 0 else ("BASIC" if test_count <= 3 else "ESTABLISHED")
    test_safety = TestSafety(
        has_tests=test_count > 0,
        test_file_count=test_count,
        test_frameworks=_detect_test_frameworks(root, state.test_files),
        safety_level=safety_level,
    )
    is_git_repo, head_commit, git_hotspots = _collect_git_hotspots(root, state.file_languages)
    if state.sql_file_count > 0 and not state.has_migration_tool:
        state.signals.append(
            FileSignal(
                ".", "sql-database", "DB_NO_MIGRATION_TOOL", "HIGH", 0,
                f"SQL 파일 {state.sql_file_count}개 탐지되었으나 마이그레이션 버전 관리 구조가 없음",
                state.sql_file_count,
            )
        )
    database_signals = DatabaseSignals(
        sql_file_count=state.sql_file_count,
        migration_file_count=state.migration_file_count,
        has_migration_tool=state.has_migration_tool,
        detected_engines=tuple(sorted(state.detected_engines)),
        unsafe_ddl_patterns=tuple(sorted(state.unsafe_ddl_patterns)),
        unsafe_ddl_files=tuple(sorted(state.unsafe_ddl_files)),
        missing_lock_timeout_files=tuple(sorted(state.missing_lock_timeout_files)),
        antipattern_files=tuple(sorted(state.antipattern_files)),
    )
    return RepoScanResult(
        repo_path=str(root),
        repo_name=root.name,
        is_git_repo=is_git_repo,
        head_commit=head_commit,
        languages=languages,
        total_files=len(state.file_languages),
        total_lines=sum(state.lang_lines.values()),
        test_safety=test_safety,
        git_hotspots=git_hotspots,
        signals=tuple(sorted(state.signals, key=lambda sig: (sig.path, sig.signal_id, sig.detail))),
        database_signals=database_signals,
        available_tools=tuple(sorted(tool for tool in TOOL_PROBES if shutil.which(tool))),
    )


def scan_repository(repo_path: str | Path) -> RepoScanResult:
    """Deterministically scan a repository without mutating any disk state."""
    root = Path(repo_path).resolve()
    state = _ScanAccumulator()
    _walk_repository_files(root, state)
    return _finalize_scan_result(root, state)
