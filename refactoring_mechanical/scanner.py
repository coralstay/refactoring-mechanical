# ---
# title: refactoring-mechanical-scanner
# description: 13개 언어군·8개 프레임워크·DB 마이그레이션(SQL/Alembic) 결정론적 저장소 프로파일러 및 Git 핫스팟 계측기
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 도서 코퍼스와 실전 배포 서비스(settlebook·pdf-flow 시리즈·enclave-ssh-queue·infra-cost-radar·cli-showcase·Blazor)의 언어·프레임워크·테스트 안전망·DB DDL 위험을 외부 참조 소스(oss-src/ref) 오염 없이 결정론적으로 계측한다.
# [동작] 입력: 저장소 경로(읽기 전용) → 처리: 벤더·산출물·oss-src·*.bak 경로 제외 순회, analyzers.py 위임 정적·프레임워크·Alembic/SQL 분석, git log 핫스팟 집계 → 출력: 정렬된 RepoScanResult.
# [확인] tests/test_scanner_and_advisor.py, arch-fitness.py --strict 및 실제 워크스페이스 저장소 도그푸딩으로 검증한다.
# [한계] 외부 참조 디렉터리(oss-src, ref, .opensource 등)는 의도적으로 배제하며, 2 MiB 초과 파일과 심볼릭 링크는 건너뛴다.

"""Deterministic read-only repository scanner across 13 language families and 8 frameworks."""

from __future__ import annotations

import os
import shutil
import subprocess
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from refactoring_mechanical.analyzers import (
    analyze_alembic_python_file,
    analyze_brace_language,
    analyze_html_css_file,
    analyze_iac_file,
    analyze_python_file,
    analyze_shell_file,
    analyze_sql_file,
    detect_frameworks_from_manifest,
)
from refactoring_mechanical.catalog import EXTENSION_TO_LANGUAGE
from refactoring_mechanical.models import (
    DatabaseSignals,
    FileSignal,
    GitHotspot,
    LanguageProfile,
    RepoScanResult,
    TestSafety,
)
from refactoring_mechanical.preflight import assess_readiness, is_readiness_config_file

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
        ".next",
        ".nuxt",
        ".svelte-kit",
        ".turbo",
        ".build",
        "dist",
        "build",
        "target",
        "out",
        "obj",
        "coverage",
        "playwright-report",
        "test-results",
        ".gradle",
        ".idea",
        ".vscode",
        ".opensource",
        ".book-sources",
        ".worktrees",
        ".refactoring-mechanical",
        "contents",
        "content_data",
        "oss-src",
        "official-docs",
        "ref",
        "references",
        "third_party",
        "third-party",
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
    "eslint",
    "tsc",
    "vitest",
    "stylelint",
    "dotnet",
    "swift",
    "swiftformat",
    "swiftlint",
    "shellcheck",
    "shfmt",
    "bats",
    "shellspec",
    "sqlfluff",
    "squawk",
    "pgroll",
    "pg_repack",
    "psql",
    "flyway",
    "alembic",
    "terraform",
    "tflint",
    "actionlint",
    "kubeconform",
    "checkov",
    "tokei",
    "rg",
)

_MAX_FILE_BYTES = 2 * 1024 * 1024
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
_MANIFEST_NAMES = frozenset(
    {
        "package.json",
        "next.config.js",
        "next.config.mjs",
        "next.config.ts",
        "next.config.mts",
        "pyproject.toml",
        "requirements.txt",
        "alembic.ini",
        "package.swift",
        "build.gradle",
        "build.gradle.kts",
        "pom.xml",
    }
)
_TEST_FRAMEWORK_SUFFIXES: tuple[tuple[str, str], ...] = (
    (".py", "python-unittest-or-pytest"),
    (".java", "junit"),
    (".kt", "kotlin-test"),
    (".ts", "js-ts-test"),
    (".tsx", "react-vitest-or-jest"),
    (".js", "js-ts-test"),
    (".jsx", "react-vitest-or-jest"),
    (".cs", "dotnet-xunit-or-bunit"),
    (".swift", "swift-test"),
    (".cpp", "c-cpp-test"),
    (".cc", "c-cpp-test"),
    (".c", "c-cpp-test"),
    (".bats", "bats"),
    ("_spec.sh", "shellspec"),
)
_BRACE_LANGUAGES = frozenset(
    {"c", "cpp", "java", "kotlin", "javascript", "typescript", "csharp-blazor", "swift"}
)


@dataclass
class _ScanAccumulator:
    lang_files: dict[str, list[str]] = field(default_factory=dict)
    lang_lines: Counter[str] = field(default_factory=Counter)
    file_languages: dict[str, str] = field(default_factory=dict)
    detected_frameworks: set[str] = field(default_factory=set)
    readiness_configs: dict[str, str] = field(default_factory=dict)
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
    if any(part in ("tests", "test", "__tests__", "spec", "e2e", "playwright") for part in parts[:-1]):
        return True
    if name.startswith("test_") or name.endswith("_test.py"):
        return True
    return name.endswith(
        (
            "test.java",
            "tests.java",
            "test.kt",
            "test.cs",
            "tests.cs",
            "test.swift",
            "tests.swift",
            ".test.ts",
            ".spec.ts",
            ".test.tsx",
            ".spec.tsx",
            ".test.js",
            ".spec.js",
            ".test.jsx",
            ".spec.jsx",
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
        ("Package.swift", "swift-test"),
        ("pom.xml", "jvm-build-test"),
        ("build.gradle", "jvm-build-test"),
        ("CMakeLists.txt", "ctest"),
    )
    for filename, framework in config_hints:
        if (repo_root / filename).is_file():
            found.add(framework)
    return tuple(sorted(found))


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
    sql_sigs, patterns, engines, unsafe_ddl, no_lock, anti = analyze_sql_file(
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


def _record_python_or_alembic(state: _ScanAccumulator, rel_path: str, text: str, line_count: int) -> None:
    if "alembic/versions/" in rel_path.lower():
        state.migration_file_count += 1
        state.has_migration_tool = True
        state.detected_frameworks.add("alembic-sqlalchemy")
        alembic_sigs, patterns, unsafe_ddl = analyze_alembic_python_file(rel_path, text, line_count)
        state.signals.extend(alembic_sigs)
        state.unsafe_ddl_patterns.update(patterns)
        if unsafe_ddl:
            state.unsafe_ddl_files.add(rel_path)
        return
    py_sigs, py_fw = analyze_python_file(rel_path, text, line_count)
    state.signals.extend(py_sigs)
    state.detected_frameworks.update(py_fw)


def _record_code_file(state: _ScanAccumulator, rel_path: str, lang: str, text: str, line_count: int) -> None:
    if lang == "python":
        _record_python_or_alembic(state, rel_path, text, line_count)
    elif lang in _BRACE_LANGUAGES:
        brace_sigs, brace_fw = analyze_brace_language(rel_path, lang, text, line_count)
        state.signals.extend(brace_sigs)
        state.detected_frameworks.update(brace_fw)
    elif lang == "html-css":
        web_sigs, web_fw = analyze_html_css_file(rel_path, text, line_count)
        state.signals.extend(web_sigs)
        state.detected_frameworks.update(web_fw)
    elif lang == "shell":
        state.signals.extend(analyze_shell_file(rel_path, text, line_count))
    elif lang == "iac-config":
        state.signals.extend(analyze_iac_file(rel_path, text, line_count))


def _read_bounded_file(full_path: Path) -> str | None:
    try:
        if full_path.stat().st_size > _MAX_FILE_BYTES:
            return None
        return full_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None


def _capture_metadata_file(full_path: Path, rel_path: str, text: str, state: _ScanAccumulator) -> None:
    name_lower = full_path.name.lower()
    if full_path.name in _MIGRATION_CONFIG_FILES:
        state.has_migration_tool = True
    if name_lower in _MANIFEST_NAMES or name_lower.endswith(".csproj"):
        state.detected_frameworks.update(detect_frameworks_from_manifest(full_path.name, rel_path, text))
    if is_readiness_config_file(rel_path):
        state.readiness_configs[rel_path] = text[:32768]


def _scan_single_file(root: Path, full_path: Path, state: _ScanAccumulator) -> None:
    if full_path.is_symlink():
        return
    text = _read_bounded_file(full_path)
    if text is None:
        return
    rel_path = full_path.relative_to(root).as_posix()
    _capture_metadata_file(full_path, rel_path, text, state)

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
    elif not is_test:
        _record_code_file(state, rel_path, lang, text, line_count)


def _walk_repository_files(root: Path, state: _ScanAccumulator) -> None:
    for current_dir, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            name
            for name in dirnames
            if name not in EXCLUDED_DIRS and not name.endswith(".bak")
        )
        for filename in sorted(filenames):
            if not filename.endswith(".bak"):
                _scan_single_file(root, Path(current_dir) / filename, state)


def _build_database_signals(state: _ScanAccumulator) -> DatabaseSignals:
    if state.sql_file_count > 0 and not state.has_migration_tool:
        state.signals.append(
            FileSignal(
                ".", "sql-database", "DB_NO_MIGRATION_TOOL", "HIGH", 0,
                f"SQL 파일 {state.sql_file_count}개 탐지되었으나 마이그레이션 버전 관리 구조가 없음",
                state.sql_file_count,
            )
        )
    return DatabaseSignals(
        sql_file_count=state.sql_file_count,
        migration_file_count=state.migration_file_count,
        has_migration_tool=state.has_migration_tool,
        detected_engines=tuple(sorted(state.detected_engines)),
        unsafe_ddl_patterns=tuple(sorted(state.unsafe_ddl_patterns)),
        unsafe_ddl_files=tuple(sorted(state.unsafe_ddl_files)),
        missing_lock_timeout_files=tuple(sorted(state.missing_lock_timeout_files)),
        antipattern_files=tuple(sorted(state.antipattern_files)),
    )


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
    database_signals = _build_database_signals(state)
    readiness = assess_readiness(
        root,
        state.test_files,
        state.readiness_configs,
        has_migration_tool=state.has_migration_tool,
        detected_languages=set(state.lang_files),
    )
    if readiness.readiness_grade in ("L0_UNMEASURED", "L1_MINIMAL"):
        state.signals.append(
            FileSignal(
                ".",
                languages[0].language_id if languages else "python",
                "WEAK_MEASUREMENT_FOUNDATION",
                "HIGH" if readiness.readiness_grade == "L0_UNMEASURED" else "MEDIUM",
                0,
                f"0단계 측정·테스트 준비 등급 {readiness.readiness_grade} "
                f"(점수 {readiness.score}/100, 누락: {', '.join(readiness.missing_foundations[:3])})",
                readiness.score,
            )
        )
    return RepoScanResult(
        repo_path=str(root),
        repo_name=root.name,
        is_git_repo=is_git_repo,
        head_commit=head_commit,
        languages=languages,
        detected_frameworks=tuple(sorted(state.detected_frameworks)),
        total_files=len(state.file_languages),
        total_lines=sum(state.lang_lines.values()),
        test_safety=test_safety,
        git_hotspots=git_hotspots,
        signals=tuple(sorted(state.signals, key=lambda sig: (sig.path, sig.signal_id, sig.detail))),
        database_signals=database_signals,
        available_tools=tuple(sorted(tool for tool in TOOL_PROBES if shutil.which(tool))),
        readiness=readiness,
    )


def scan_repository(repo_path: str | Path) -> RepoScanResult:
    """Deterministically scan a repository without mutating any disk state."""
    root = Path(repo_path).resolve()
    state = _ScanAccumulator()
    _walk_repository_files(root, state)
    return _finalize_scan_result(root, state)
