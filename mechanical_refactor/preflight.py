# ---
# title: mechanical-refactor-preflight
# description: 0단계 테스트 계층·커버리지·변이·정적 게이트·성능 실측 도구 준비도(L0~L3) 진단 및 선택적 기준선 실행 엔진
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 테스트 파일 개수만으로 안전망을 과신하면 껍데기 테스트나 실측 도구 부재 상태에서 고위험 리팩토링을 허용하게 되므로, 0단계에서 5개 측정·검증 축의 실존 여부와 기준선 통과를 먼저 판정한다.
# [동작] 입력: 저장소 경로, 테스트 파일 목록, 설정·매니페스트 텍스트 묶음, 선택적 --baseline-cmd → 처리: 테스트 계층·커버리지·변이·정적/아키텍처·실측/관측 도구 토큰 탐지, L0~L3 등급 산출, 선택적 기준선 명령 실행(shell=False) → 출력: MeasurementReadiness 및 baseline_run 결과.
# [확인] tests/test_preflight.py, arch-fitness.py --strict 및 실제 서비스 5곳 preflight 실측으로 검증한다.
# [한계] 기본 정적 모드는 설정과 테스트 파일 선언만 검사하며, 테스트가 실제로 통과하는지 여부는 --run-baseline 명시 시에만 검증한다.

"""Zero-step measurement, test strength, and static gate preflight readiness engine."""

from __future__ import annotations

import json
import shlex
import subprocess
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from mechanical_refactor.models import MeasurementReadiness
from mechanical_refactor.runtime import EXIT_USAGE, CliRuntimeError

DEFAULT_BASELINE_TIMEOUT = 120

READINESS_CONFIG_NAMES: frozenset[str] = frozenset(
    {
        "pyproject.toml",
        "pytest.ini",
        "setup.cfg",
        "tox.ini",
        "ruff.toml",
        ".ruff.toml",
        "package.json",
        "tsconfig.json",
        "eslint.config.js",
        "eslint.config.mjs",
        "eslint.config.ts",
        ".eslintrc.json",
        ".eslintrc.js",
        "vitest.config.ts",
        "vitest.config.js",
        "playwright.config.ts",
        "playwright.config.js",
        "build.gradle",
        "build.gradle.kts",
        "pom.xml",
        "package.swift",
        "cmakelists.txt",
        ".clang-tidy",
        ".sqlfluff",
        "makefile",
        ".docsync.json",
        ".source-header.json",
        "compose.yaml",
        "docker-compose.yml",
        "docker-compose.yaml",
        "alembic.ini",
        "flyway.conf",
        "flyway.toml",
    }
)

_COVERAGE_RULES: tuple[tuple[str, str], ...] = (
    ("pytest-cov", "pytest-cov"),
    ("[tool.coverage", "coverage-py"),
    ("--cov", "pytest-cov"),
    ("@vitest/coverage", "vitest-coverage"),
    ("vitest run --coverage", "vitest-coverage"),
    ("jacoco", "jacoco"),
    ("coverlet", "dotnet-coverlet"),
    ("llvm-cov", "llvm-cov"),
    ("enable-code-coverage", "swift-coverage"),
)

_MUTATION_RULES: tuple[tuple[str, str], ...] = (
    ("mut-audit", "mut-audit"),
    ("pitest", "pitest"),
    ("stryker", "stryker"),
    ("mutmut", "mutmut"),
    ("mutation:", "pytest-mutation"),
    ("test_mutation", "ast-mutation-suite"),
    ("test_ast_mutation", "ast-mutation-suite"),
)

_STATIC_GATE_RULES: tuple[tuple[str, str], ...] = (
    ("[tool.ruff", "ruff"),
    ("ruff check", "ruff"),
    ("eslint", "eslint"),
    ("tsc --noemit", "tsc"),
    ("mypy", "mypy"),
    ("pyright", "pyright"),
    ("clang-tidy", "clang-tidy"),
    ("sqlfluff", "sqlfluff"),
    ("squawk", "squawk"),
    ("shellcheck", "shellcheck"),
    ("tflint", "tflint"),
    ("checkstyle", "checkstyle"),
    ("detekt", "detekt"),
    ("swiftlint", "swiftlint"),
    ("arch-fitness", "arch-fitness"),
    ("archunit", "archunit"),
    ("arch:", "arch-fitness-marker"),
    ("source-header", "source-header"),
    ("cli-audit", "cli-audit"),
    ("dotnet format", "dotnet-format"),
)

_MEASUREMENT_RULES: tuple[tuple[str, str], ...] = (
    ("hyperfine", "hyperfine"),
    ("k6 ", "k6-load"),
    ("jmeter", "jmeter-load"),
    ("pytest-benchmark", "pytest-benchmark"),
    ("jmh", "jmh-benchmark"),
    ("opentelemetry", "opentelemetry"),
    ("prometheus", "prometheus-metrics"),
    ("structlog", "structured-logging"),
    ("cli-matrix", "cli-matrix"),
    ("docsync", "docsync-facts"),
    ("benchmark", "benchmark-harness"),
)

_CONFIG_FILE_GATES: tuple[tuple[str, str], ...] = (
    ("ruff.toml", "ruff"),
    (".ruff.toml", "ruff"),
    ("tsconfig.json", "tsc"),
    (".clang-tidy", "clang-tidy"),
    (".sqlfluff", "sqlfluff"),
    (".source-header.json", "source-header"),
)


def is_readiness_config_file(rel_path: str) -> bool:
    """Return True when file may declare test, coverage, static, or measurement tooling."""
    lowered = rel_path.lower()
    name = Path(lowered).name
    if name in READINESS_CONFIG_NAMES or name.endswith(".csproj"):
        return True
    return ".github/workflows/" in lowered and name.endswith((".yml", ".yaml"))


def _match_token_rules(corpus: str, rules: tuple[tuple[str, str], ...]) -> set[str]:
    return {label for token, label in rules if token in corpus}


_LAYER_RULES: tuple[tuple[str, tuple[str, ...], tuple[str, ...]], ...] = (
    ("integration-slice", ("integration", "slice", "it_", "it.java"), ("integration:", "slice:")),
    ("contract", ("contract", "schema", "openapi"), ("contract:", "cli-audit")),
    ("e2e", ("e2e", "playwright", "cypress"), ("playwright",)),
    ("property-based", ("propert", "hypothesis", "stateful"), ("hypothesis", "fast-check", "jqwik")),
)


def _layer_matches(files: list[str], corpus: str, path_tokens: tuple[str, ...], text_tokens: tuple[str, ...]) -> bool:
    if any(token in corpus for token in text_tokens):
        return True
    return any(any(token in path for token in path_tokens) for path in files)


def _detect_test_layers(test_files: Iterable[str], corpus: str) -> tuple[str, ...]:
    files = [path.lower() for path in test_files]
    layers: set[str] = {"unit"} if files else set()
    for layer_name, path_tokens, text_tokens in _LAYER_RULES:
        if _layer_matches(files, corpus, path_tokens, text_tokens):
            layers.add(layer_name)
    return tuple(sorted(layers))


def _scan_config_file_hints(config_files: Mapping[str, str]) -> tuple[set[str], set[str]]:
    static_gates: set[str] = set()
    measurement_tools: set[str] = set()
    gate_by_name = dict(_CONFIG_FILE_GATES)
    for rel_path in config_files:
        config_name = Path(rel_path.lower()).name
        if config_name in gate_by_name:
            static_gates.add(gate_by_name[config_name])
        if config_name == ".docsync.json":
            measurement_tools.add("docsync-facts")
        elif config_name in ("compose.yaml", "docker-compose.yml", "docker-compose.yaml"):
            measurement_tools.add("container-sandbox")
    return static_gates, measurement_tools


def _detect_extra_path_tools(
    config_files: Mapping[str, str],
    test_files: Iterable[str],
    has_migration_tool: bool,
) -> tuple[set[str], set[str], set[str]]:
    static_gates, measurement_tools = _scan_config_file_hints(config_files)
    mutation_tools: set[str] = set()
    for rel_path in test_files:
        lowered = rel_path.lower()
        if "mutation" in lowered:
            mutation_tools.add("ast-mutation-suite")
        if "fitness" in lowered or "arch" in lowered:
            static_gates.add("arch-fitness-suite")
        if "benchmark" in lowered or "perf" in lowered:
            measurement_tools.add("benchmark-harness")
    if has_migration_tool:
        measurement_tools.add("db-migration-versioning")
    return static_gates, mutation_tools, measurement_tools


_TOOL_REQUIRED_LANGUAGES: dict[str, frozenset[str]] = {
    "archunit": frozenset({"java", "kotlin"}),
    "checkstyle": frozenset({"java"}),
    "detekt": frozenset({"kotlin"}),
    "jacoco": frozenset({"java", "kotlin"}),
    "pitest": frozenset({"java", "kotlin"}),
    "ruff": frozenset({"python"}),
    "mypy": frozenset({"python"}),
    "pyright": frozenset({"python"}),
    "pytest-cov": frozenset({"python"}),
    "coverage-py": frozenset({"python"}),
    "mutmut": frozenset({"python"}),
    "pytest-mutation": frozenset({"python"}),
    "eslint": frozenset({"javascript", "typescript"}),
    "tsc": frozenset({"javascript", "typescript"}),
    "vitest-coverage": frozenset({"javascript", "typescript"}),
    "stryker": frozenset({"javascript", "typescript"}),
    "swiftlint": frozenset({"swift"}),
    "swift-coverage": frozenset({"swift"}),
    "clang-tidy": frozenset({"c", "cpp"}),
    "llvm-cov": frozenset({"c", "cpp"}),
    "dotnet-format": frozenset({"csharp-blazor"}),
    "dotnet-coverlet": frozenset({"csharp-blazor"}),
    "sqlfluff": frozenset({"sql-database"}),
    "squawk": frozenset({"sql-database"}),
}


def _filter_tools_by_language(
    tools: set[str],
    detected_languages: set[str] | None,
    has_migration_tool: bool,
) -> set[str]:
    if detected_languages is None:
        return tools
    effective_langs = set(detected_languages)
    if has_migration_tool:
        effective_langs.add("sql-database")
    filtered: set[str] = set()
    for tool_name in tools:
        required = _TOOL_REQUIRED_LANGUAGES.get(tool_name)
        if required is None or required.intersection(effective_langs):
            filtered.add(tool_name)
    return filtered


def _gradle_command_for_config(repo_root: Path, rel_path: str) -> list[str]:
    parent_dir = Path(rel_path).parent
    if parent_dir == Path("."):
        return ["./gradlew test"] if (repo_root / "gradlew").is_file() else ["gradle test"]
    wrapper_path = repo_root / parent_dir / "gradlew"
    if wrapper_path.is_file():
        return [f"./{(parent_dir / 'gradlew').as_posix()} -p {parent_dir.as_posix()} test"]
    return []


def _pytest_command_for_config(repo_root: Path, rel_path: str, text: str) -> list[str]:
    if "pytest" not in text.lower():
        return []
    parent_dir = Path(rel_path).parent
    if parent_dir == Path("."):
        return ["pytest"]
    venv_pytest = repo_root / parent_dir / ".venv" / "bin" / "pytest"
    if venv_pytest.is_file():
        return [f"{(parent_dir / '.venv' / 'bin' / 'pytest').as_posix()} {parent_dir.as_posix()}"]
    return [f"pytest {parent_dir.as_posix()}"]


def _commands_for_single_config(repo_root: Path, rel_path: str, text: str) -> list[str]:
    name = Path(rel_path).name.lower()
    if name == "package.json":
        return _package_json_commands(rel_path, text)
    if name == "pyproject.toml":
        return _pytest_command_for_config(repo_root, rel_path, text)
    if name == "package.swift" and "/" not in rel_path:
        return ["swift test"]
    if name in ("build.gradle", "build.gradle.kts"):
        return _gradle_command_for_config(repo_root, rel_path)
    if name.endswith(".csproj"):
        return ["dotnet test"]
    return []


def _infer_baseline_commands(
    repo_root: Path,
    config_files: Mapping[str, str],
    test_files: list[str],
) -> tuple[str, ...]:
    commands: list[str] = []
    for rel_path, text in sorted(config_files.items()):
        commands.extend(_commands_for_single_config(repo_root, rel_path, text))
    has_py_tests = any(path.endswith(".py") for path in test_files)
    has_pytest_command = any("pytest" in command for command in commands)
    if has_py_tests and not has_pytest_command:
        commands.append("python3 -B -m unittest discover -s tests -v")
    deduped = list(dict.fromkeys(commands))
    if not deduped and (repo_root / "Makefile").is_file():
        deduped.append("make test")
    return tuple(deduped[:6])


def _package_json_commands(rel_path: str, text: str) -> list[str]:
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return []
    scripts = parsed.get("scripts")
    if not isinstance(scripts, dict):
        return []
    prefix = f"npm --prefix {Path(rel_path).parent.as_posix()} run " if "/" in rel_path else "npm run "
    found: list[str] = []
    for script_name in ("verify", "test:coverage", "test"):
        if script_name in scripts:
            found.append(f"{prefix}{script_name}")
            break
    return found


_INSTRUMENTED_TOOLS: frozenset[str] = frozenset(
    {
        "hyperfine",
        "k6-load",
        "jmeter-load",
        "opentelemetry",
        "prometheus-metrics",
        "benchmark-harness",
    }
)


def _missing_foundation_reasons(
    test_count: int,
    coverage_tools: tuple[str, ...],
    mutation_tools: tuple[str, ...],
    static_gates: tuple[str, ...],
    measurement_tools: tuple[str, ...],
) -> tuple[str, ...]:
    checks = (
        (test_count == 0, "자동 테스트 스위트 없음"),
        (not coverage_tools, "코드/분기 커버리지 측정 도구 미설정"),
        (not static_gates, "정적 린트·타입·아키텍처 적합성 게이트 미설정"),
        (not mutation_tools, "변이 테스트(Mutation Testing) 미설정"),
        (not measurement_tools, "성능 벤치마크·관찰 가능성·사실 원장 실측 도구 미설정"),
    )
    return tuple(reason for is_missing, reason in checks if is_missing)


def _readiness_score(
    test_layers: tuple[str, ...],
    coverage_tools: tuple[str, ...],
    mutation_tools: tuple[str, ...],
    static_gates: tuple[str, ...],
    measurement_tools: tuple[str, ...],
) -> int:
    strength = (15 if coverage_tools else 0) + (10 if mutation_tools else 0)
    return (
        min(25, len(test_layers) * 8)
        + min(25, strength)
        + min(25, len(static_gates) * 7)
        + min(25, len(measurement_tools) * 8)
    )


def _compute_readiness_grade(
    test_count: int,
    test_layers: tuple[str, ...],
    coverage_tools: tuple[str, ...],
    mutation_tools: tuple[str, ...],
    static_gates: tuple[str, ...],
    measurement_tools: tuple[str, ...],
) -> tuple[str, int, tuple[str, ...]]:
    score = _readiness_score(
        test_layers, coverage_tools, mutation_tools, static_gates, measurement_tools
    )
    missing = _missing_foundation_reasons(
        test_count, coverage_tools, mutation_tools, static_gates, measurement_tools
    )
    if test_count == 0:
        return "L0_UNMEASURED", score, missing

    has_depth = bool(coverage_tools) or len(test_layers) >= 2 or bool(measurement_tools)
    has_verified_floor = bool(static_gates) and has_depth
    has_instrumented = bool(mutation_tools) or bool(_INSTRUMENTED_TOOLS.intersection(measurement_tools))
    if has_verified_floor and score >= 70 and len(test_layers) >= 2 and has_instrumented:
        return "L3_INSTRUMENTED", score, missing
    if has_verified_floor and score >= 45:
        return "L2_VERIFIED", score, missing
    return "L1_MINIMAL", score, missing


def assess_readiness(
    repo_root: Path,
    test_files: list[str],
    config_files: Mapping[str, str],
    *,
    has_migration_tool: bool = False,
    detected_languages: set[str] | None = None,
) -> MeasurementReadiness:
    """Assess zero-step test strength, static gates, and empirical measurement readiness."""
    corpus = "\n".join(config_files.values()).lower()
    test_layers = _detect_test_layers(test_files, corpus)
    coverage_set = _filter_tools_by_language(
        _match_token_rules(corpus, _COVERAGE_RULES), detected_languages, has_migration_tool
    )
    mutation_set = _filter_tools_by_language(
        _match_token_rules(corpus, _MUTATION_RULES), detected_languages, has_migration_tool
    )
    static_set = _filter_tools_by_language(
        _match_token_rules(corpus, _STATIC_GATE_RULES), detected_languages, has_migration_tool
    )
    measure_set = _match_token_rules(corpus, _MEASUREMENT_RULES)

    extra_static, extra_mut, extra_measure = _detect_extra_path_tools(
        config_files, test_files, has_migration_tool
    )
    static_set.update(_filter_tools_by_language(extra_static, detected_languages, has_migration_tool))
    mutation_set.update(_filter_tools_by_language(extra_mut, detected_languages, has_migration_tool))
    measure_set.update(extra_measure)

    coverage_tools = tuple(sorted(coverage_set))
    mutation_tools = tuple(sorted(mutation_set))
    static_gates = tuple(sorted(static_set))
    measurement_tools = tuple(sorted(measure_set))

    grade, score, missing = _compute_readiness_grade(
        len(test_files), test_layers, coverage_tools, mutation_tools, static_gates, measurement_tools
    )
    suggested = _infer_baseline_commands(repo_root, config_files, test_files)

    return MeasurementReadiness(
        readiness_grade=grade,
        score=score,
        test_layers=test_layers,
        coverage_tools=coverage_tools,
        mutation_tools=mutation_tools,
        static_gates=static_gates,
        measurement_tools=measurement_tools,
        missing_foundations=missing,
        suggested_baseline_commands=suggested,
    )


def run_baseline_command(
    baseline_command: str,
    work_dir: str | Path,
    *,
    timeout: int = DEFAULT_BASELINE_TIMEOUT,
) -> dict[str, Any]:
    """Execute an explicit pre-refactoring baseline test/measurement command without shell=True."""
    try:
        argv = shlex.split(baseline_command)
    except ValueError as exc:
        raise CliRuntimeError(
            "INVALID_BASELINE_CMD",
            f"--baseline-cmd 구문을 해석할 수 없습니다: {exc}",
            "올바른 따옴표 형식의 기준선 검증 명령을 지정하십시오.",
            target=baseline_command,
            exit_code=EXIT_USAGE,
        ) from exc
    if not argv:
        raise CliRuntimeError(
            "EMPTY_BASELINE_CMD",
            "--baseline-cmd가 비어 있습니다.",
            "예: --run-baseline --baseline-cmd 'python3 -B -m unittest discover -s tests'",
            exit_code=EXIT_USAGE,
        )
    try:
        process = subprocess.run(
            argv,
            cwd=str(work_dir),
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
            check=False,
        )
        passed = process.returncode == 0
        detail = f"exit_code={process.returncode}"
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        passed = False
        detail = str(exc)

    return {
        "command": baseline_command,
        "status": "PASS" if passed else "FAIL",
        "detail": detail,
    }


def run_baseline_commands(
    commands: Iterable[str],
    work_dir: str | Path,
    *,
    timeout: int = DEFAULT_BASELINE_TIMEOUT,
) -> list[dict[str, Any]]:
    """Execute one or more baseline commands sequentially without shell=True."""
    return [run_baseline_command(command, work_dir, timeout=timeout) for command in commands]
