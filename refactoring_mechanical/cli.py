# ---
# title: refactoring-mechanical-cli
# description: CLI-01~CLI-09 및 AE-01~AE-09 준수 기계적 리팩토링 전략 선택기 명령줄 인터페이스 라우터
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 사람·파이프·코딩 에이전트·지속적 통합 환경이 동일한 표준 6절 도움말, 6키 JSON 봉투, 진정한 NDJSON 스트리밍, 파이프 조합(--from-stdin)으로 다언어·데이터베이스 리팩토링 전략을 조회·선택·검증할 수 있어야 한다.
# [동작] 입력: CLI 인자 및 선택적 stdin 스트림 → 처리: catalog/scan/select/advise/verify 서브커맨드 라우팅, 결정론적 스캔·전략 선택·외부 LLM 조언 가드레일 검증·사후 행위 보존 게이트 → 출력: 평문 표, RFC 8259 JSON 봉투, 또는 NDJSON 스트림.
# [확인] tests/test_cli_contract.py, cli-audit --help-contract --broken-pipe --strict, arch-fitness.py --strict 통과로 검증한다.
# [한계] 본 도구는 저장소 코드를 직접 수정하지 않는 읽기 전용 진단·선택·검증 엔진이며, 실제 코드 변환 실행은 언어별 정적 도구와 코딩 에이전트에 위임한다.

"""Command-line interface entrypoint compliant with Coralstay CLI-01..CLI-09 contracts."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from refactoring_mechanical import TOOL_NAME, __version__
from refactoring_mechanical import advisor as advisor_mod
from refactoring_mechanical import catalog as catalog_mod
from refactoring_mechanical import session as session_store
from refactoring_mechanical.models import RepoScanResult, StrategyDecision
from refactoring_mechanical.pg_engine import build_pg_plan
from refactoring_mechanical.preflight import DEFAULT_BASELINE_TIMEOUT, run_baseline_commands
from refactoring_mechanical.runtime import (
    EXIT_FAIL,
    EXIT_OK,
    EXIT_SIGINT,
    EXIT_SIGPIPE,
    EXIT_USAGE,
    BrokenPipeExit,
    CliRuntimeError,
    SanitizingArgumentParser,
    install_signal_guards,
    read_bounded_stdin,
    safe_write_line,
    stream_ndjson_records,
    write_error,
    write_json_envelope,
)
from refactoring_mechanical.scanner import scan_repository
from refactoring_mechanical.selector import (
    build_advisor_packet,
    scan_result_from_dict,
    select_strategies,
)
from refactoring_mechanical.verifier import DEFAULT_TEST_TIMEOUT
from refactoring_mechanical.workflow_cli import execute_verify_command, handle_session_command

ROOT_HELP_TEXT = f"""{TOOL_NAME} — 기계적 리팩토링(Mechanical Refactoring) 전용 전략 선택·순서 강제 검증기

Scope:
  본 도구는 외부 행위를 100% 보존하는 기계적 리팩토링만 다룹니다.
  비즈니스 규칙·경계 컨텍스트를 변경하는 도메인 리팩토링(Domain Refactoring)과는
  반드시 구분해 별도 커밋·설계 승인 절차로 분리 수행하십시오.

Usage:
  {TOOL_NAME} <command> [options] [arguments...]

Examples:
  {TOOL_NAME} preflight /path/to/repo --run-baseline --json
  {TOOL_NAME} scan /path/to/repo --json | {TOOL_NAME} select --from-stdin --json
  {TOOL_NAME} pg-plan /path/to/repo --json
  {TOOL_NAME} advise /path/to/repo --advisor-input advice.json --json
  {TOOL_NAME} verify /path/to/repo --strict --json
  {TOOL_NAME} session status /path/to/repo --json

Commands:
  preflight     0단계 테스트 계층·커버리지·변이·정적·실측 도구 준비도(L0~L3) 및 기준선 검증
  catalog       지원 언어 13종 · 프레임워크 8종 및 기계적 리팩토링 전략 카탈로그 27종 조회
  scan          1단계 대상 저장소 계측 및 before.json SHA-256 봉인 (0단계 통과 선행 필수)
  select        2단계 기계적 리팩토링 전략 순위·차단 판정 및 selection.json 봉인
  pg-plan       3b단계 PostgreSQL PG-01~PG-10 위반 탐지 및 3-릴리스 청사진 생성
  advise        3단계 외부 대규모 언어 모델(LLM) 파이프 조언(JSON) 가드레일 검증 및 계획 병합
  verify        4단계 전후 스캔 차분·전 스택 기준선 테스트·PostgreSQL 릴리스 순서·relfilenode 실측
  session       순서 강제 세션 상태·SHA-256 무결성 조회(status) 및 초기화(reset)

Options:
  -h, --help                 이 도움말을 출력하고 종료
  -V, --version              도구 이름과 버전(SemVer)을 한 줄로 출력
  --format text|json|ndjson  출력 형식 지정 (기본값: text)
  --json                     RFC 8259 JSON 파이프 봉투 출력 (--format json 단축)
  --from-stdin               표준 입력(scan JSON 봉투 또는 경로 줄)에서 대상 수신
  --stateless                세션 순서 잠금을 우회하는 읽기 전용 진단 모드 (파일 기록 0건)
  --session-dir DIR          세션 상태 원장 디렉터리 직접 지정 (기본값: <repo>/.refactoring-mechanical)
  --dry-run                  읽기 전용 미리보기 모드 유지 (부작용 0건)
  --strict                   경고(WARN) 또는 차단 조건을 실패(종료 코드 1)로 승격

Exit Codes:
  0    정상 완료 또는 검증 통과
  1    정책·안전 가드레일 위반, 검증 실패 또는 실행 오류
  2    알 수 없는 옵션 · 인자 형식 오류 · 잘못된 입력
  130  사용자 인터럽트(SIGINT)
  141  하류 파이프 조기 종료(SIGPIPE)

Environment:
  NO_COLOR   비어 있지 않은 값 설정 시 ANSI/OSC 제어 시퀀스 출력 금지"""


def _resolve_format(args: Any) -> str:
    return "json" if getattr(args, "json_flag", False) else str(getattr(args, "output_format", "text"))


def _add_common_output_options(parser: SanitizingArgumentParser) -> None:
    parser.add_argument(
        "--format",
        dest="output_format",
        choices=("text", "json", "ndjson"),
        default="text",
        help="출력 형식 지정 (text|json|ndjson)",
    )
    parser.add_argument("--json", dest="json_flag", action="store_true", help="JSON 봉투 출력")
    parser.add_argument("--stateless", action="store_true", help="세션 순서 잠금을 우회하는 읽기 전용 모드")
    parser.add_argument("--session-dir", default=None, help="세션 상태 원장 디렉터리 경로")
    parser.add_argument("--dry-run", action="store_true", help="읽기 전용 미리보기 모드 유지")
    parser.add_argument("--strict", action="store_true", help="경고를 실패(종료 코드 1)로 승격")


def _register_catalog_and_scan_parsers(subparsers: Any) -> None:
    preflight_parser = subparsers.add_parser("preflight", add_help=True, prog=f"{TOOL_NAME} preflight")
    preflight_parser.add_argument("target", nargs="?", default=".")
    preflight_parser.add_argument("--run-baseline", action="store_true")
    preflight_parser.add_argument("--baseline-cmd", action="append", default=[])
    preflight_parser.add_argument("--timeout", type=int, default=DEFAULT_BASELINE_TIMEOUT)
    _add_common_output_options(preflight_parser)

    catalog_parser = subparsers.add_parser("catalog", add_help=True, prog=f"{TOOL_NAME} catalog")
    catalog_parser.add_argument("--language", choices=catalog_mod.SUPPORTED_LANGUAGES, default=None)
    catalog_parser.add_argument(
        "--tier", choices=("safety-net", "hygiene", "structural", "database"), default=None
    )
    _add_common_output_options(catalog_parser)

    scan_parser = subparsers.add_parser("scan", add_help=True, prog=f"{TOOL_NAME} scan")
    scan_parser.add_argument("target", nargs="?", default=".")
    scan_parser.add_argument("--from-stdin", action="store_true")
    _add_common_output_options(scan_parser)

    session_parser = subparsers.add_parser("session", add_help=True, prog=f"{TOOL_NAME} session")
    session_parser.add_argument("session_action", choices=("status", "reset"))
    session_parser.add_argument("target", nargs="?", default=".")
    _add_common_output_options(session_parser)


def _register_select_advise_verify_parsers(subparsers: Any) -> None:
    select_parser = subparsers.add_parser("select", add_help=True, prog=f"{TOOL_NAME} select")
    select_parser.add_argument("target", nargs="?", default=None)
    select_parser.add_argument("--from-stdin", action="store_true")
    select_parser.add_argument("--language", choices=catalog_mod.SUPPORTED_LANGUAGES, default=None)
    select_parser.add_argument("--include-all", action="store_true")
    select_parser.add_argument("--emit-advisor-packet", action="store_true")
    _add_common_output_options(select_parser)

    advise_parser = subparsers.add_parser("advise", add_help=True, prog=f"{TOOL_NAME} advise")
    advise_parser.add_argument("target", nargs="?", default=".")
    advise_parser.add_argument("--advisor-input", default=None)
    advise_parser.add_argument("--advisor-cmd", default=None)
    advise_parser.add_argument("--timeout", type=int, default=advisor_mod.DEFAULT_ADVISOR_TIMEOUT)
    advise_parser.add_argument("--language", choices=catalog_mod.SUPPORTED_LANGUAGES, default=None)
    _add_common_output_options(advise_parser)

    pg_plan_parser = subparsers.add_parser("pg-plan", add_help=True, prog=f"{TOOL_NAME} pg-plan")
    pg_plan_parser.add_argument("target", nargs="?", default=".")
    _add_common_output_options(pg_plan_parser)

    verify_parser = subparsers.add_parser("verify", add_help=True, prog=f"{TOOL_NAME} verify")
    verify_parser.add_argument("target", nargs="?", default=None)
    verify_parser.add_argument("--before", default=None)
    verify_parser.add_argument("--after", default=None)
    verify_parser.add_argument("--test-cmd", action="append", default=[])
    verify_parser.add_argument("--cwd", default=None)
    verify_parser.add_argument("--pg-dsn", default=None)
    verify_parser.add_argument("--pg-sql", default=None)
    verify_parser.add_argument("--pg-compat-old", default=None)
    verify_parser.add_argument("--pg-compat-new", default=None)
    verify_parser.add_argument("--pg-allow-nonlocal", action="store_true")
    verify_parser.add_argument("--pg-release", choices=("expand", "migrate", "contract"), default=None)
    verify_parser.add_argument("--timeout", type=int, default=DEFAULT_TEST_TIMEOUT)
    _add_common_output_options(verify_parser)


def _build_parser() -> SanitizingArgumentParser:
    parser = SanitizingArgumentParser(prog=TOOL_NAME, add_help=False)
    parser.add_argument("-h", "--help", action="store_true", dest="show_help")
    parser.add_argument("-V", "--version", action="store_true", dest="show_version")
    subparsers = parser.add_subparsers(dest="command")
    _register_catalog_and_scan_parsers(subparsers)
    _register_select_advise_verify_parsers(subparsers)
    return parser


def _ensure_repo_dir(target: str) -> Path:
    path = Path(target).expanduser().resolve()
    if not path.is_dir():
        raise CliRuntimeError(
            "REPO_NOT_FOUND",
            f"대상 저장소 디렉터리가 존재하지 않습니다: {target}",
            f"실존하는 디렉터리 경로로 '{TOOL_NAME} scan <경로>'를 실행하십시오.",
            target=target,
            exit_code=EXIT_USAGE,
        )
    return path


def _extract_path_from_json_object(obj: Any) -> str | None:
    if not isinstance(obj, dict):
        return None
    candidate = obj.get("repo_path") or obj.get("path")
    return candidate.strip() if isinstance(candidate, str) and candidate.strip() else None


def _extract_envelope_paths(text: str) -> list[str]:
    if not text.startswith("{"):
        return []
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return []
    items = parsed.get("items") if isinstance(parsed, dict) else None
    if not isinstance(items, list):
        return []
    extracted = [_extract_path_from_json_object(item) for item in items]
    return [item for item in extracted if item is not None]


def _parse_single_stdin_line(stripped: str) -> str:
    if stripped.startswith("{"):
        try:
            extracted = _extract_path_from_json_object(json.loads(stripped))
            if extracted is not None:
                return extracted
        except json.JSONDecodeError:
            pass
    return stripped


def _parse_paths_from_stdin(raw: str) -> list[str]:
    text = raw.strip()
    if not text:
        raise CliRuntimeError(
            "EMPTY_STDIN",
            "표준 입력이 비어 있습니다.",
            f"저장소 경로 줄 또는 '{TOOL_NAME} scan --json' 출력을 파이프로 전달하십시오.",
            target="stdin",
            exit_code=EXIT_USAGE,
        )
    envelope_paths = _extract_envelope_paths(text)
    if envelope_paths:
        return envelope_paths
    paths = [_parse_single_stdin_line(line.strip()) for line in text.splitlines() if line.strip()]
    if not paths:
        raise CliRuntimeError(
            "NO_TARGETS_IN_STDIN",
            "표준 입력에서 유효한 대상 경로를 추출하지 못했습니다.",
            "줄바꿈으로 구분된 저장소 경로 또는 JSON 봉투를 전달하십시오.",
            target="stdin",
            exit_code=EXIT_USAGE,
        )
    return paths


def _render_preflight_text(
    scan: RepoScanResult,
    verdict: str,
    baseline_runs: list[dict[str, Any]],
) -> None:
    readiness = scan.readiness
    safe_write_line(
        f"[{TOOL_NAME} preflight] repo={scan.repo_name} grade={readiness.readiness_grade} "
        f"score={readiness.score}/100 verdict={verdict}"
    )
    safe_write_line(f"  test_layers : {', '.join(readiness.test_layers) or 'none'}")
    safe_write_line(f"  coverage    : {', '.join(readiness.coverage_tools) or 'none'}")
    safe_write_line(f"  mutation    : {', '.join(readiness.mutation_tools) or 'none'}")
    safe_write_line(f"  static_gates: {', '.join(readiness.static_gates) or 'none'}")
    safe_write_line(f"  measurement : {', '.join(readiness.measurement_tools) or 'none'}")
    for missing_item in readiness.missing_foundations:
        safe_write_line(f"  - [MISSING] {missing_item}")
    if readiness.suggested_baseline_commands:
        safe_write_line(f"  baseline_cmd: {' ; '.join(readiness.suggested_baseline_commands)}")
    for run in baseline_runs:
        safe_write_line(f"  baseline_run: [{run['status']}] {run['command']} ({run['detail']})")


def _preflight_verdict(grade: str, baseline_runs: list[dict[str, Any]]) -> str:
    if any(run["status"] != "PASS" for run in baseline_runs):
        return "FAIL"
    if grade == "L0_UNMEASURED":
        return "FAIL"
    if grade == "L1_MINIMAL":
        return "WARN"
    return "PASS"


def _resolve_baseline_commands(args: Any, suggested: tuple[str, ...], repo_dir: Path) -> list[str]:
    if not (args.run_baseline or args.baseline_cmd):
        return []
    commands = list(args.baseline_cmd) if args.baseline_cmd else list(suggested)
    if not commands:
        raise CliRuntimeError(
            "BASELINE_CMD_NOT_INFERRED",
            "저장소에서 기준선 테스트 명령을 추론할 수 없습니다.",
            "--baseline-cmd '<테스트 명령>' 옵션을 명시적으로 지정하십시오.",
            target=str(repo_dir),
            exit_code=EXIT_USAGE,
        )
    return commands


def _record_preflight_if_stateful(
    args: Any,
    repo_dir: Path,
    scan: RepoScanResult,
    verdict: str,
    commands: list[str],
    baseline_runs: list[dict[str, Any]],
) -> None:
    if args.stateless or args.dry_run:
        return
    session_dir = session_store.resolve_session_dir(repo_dir, args.session_dir)
    readiness = scan.readiness
    has_db = bool(scan.database_signals.sql_file_count or scan.database_signals.migration_file_count)
    session_store.record_preflight_step(
        repo_dir,
        session_dir,
        {
            "head_commit": scan.head_commit,
            "readiness_grade": readiness.readiness_grade,
            "readiness_score": readiness.score,
            "verdict": verdict,
            "baseline_commands": commands or list(readiness.suggested_baseline_commands),
            "baseline_runs": baseline_runs,
            "has_db": has_db,
        },
    )


def _handle_preflight(args: Any) -> int:
    output_format = _resolve_format(args)
    repo_dir = _ensure_repo_dir(args.target)
    scan = scan_repository(repo_dir)
    readiness = scan.readiness

    commands = _resolve_baseline_commands(args, readiness.suggested_baseline_commands, repo_dir)
    baseline_runs = run_baseline_commands(commands, repo_dir, timeout=args.timeout) if commands else []
    verdict = _preflight_verdict(readiness.readiness_grade, baseline_runs)
    _record_preflight_if_stateful(args, repo_dir, scan, verdict, commands, baseline_runs)

    baseline_passed = bool(baseline_runs) and all(run["status"] == "PASS" for run in baseline_runs)
    record = {
        "repo_path": scan.repo_path,
        "repo_name": scan.repo_name,
        "head_commit": scan.head_commit,
        "test_safety": scan.test_safety.to_dict(),
        "readiness": readiness.to_dict(),
        "baseline_run": baseline_runs[0] if baseline_runs else None,
        "baseline_runs": baseline_runs,
    }
    summary = {
        "repo_name": scan.repo_name,
        "readiness_grade": readiness.readiness_grade,
        "score": readiness.score,
        "missing_count": len(readiness.missing_foundations),
        "baseline_executed": bool(baseline_runs),
        "baseline_passed": baseline_passed,
    }
    if output_format == "json":
        write_json_envelope("preflight", verdict, summary, [record])
    elif output_format == "ndjson":
        stream_ndjson_records("preflight", verdict, [record])
    else:
        _render_preflight_text(scan, verdict, baseline_runs)
    return EXIT_FAIL if (verdict == "FAIL" or (args.strict and verdict != "PASS")) else EXIT_OK


def _handle_catalog(args: Any) -> int:
    output_format = _resolve_format(args)
    specs = catalog_mod.list_strategies(language=args.language, tier=args.tier)
    items = [spec.to_dict() for spec in specs]
    summary = {
        "supported_languages": len(catalog_mod.SUPPORTED_LANGUAGES),
        "supported_frameworks": len(catalog_mod.SUPPORTED_FRAMEWORKS),
        "strategies": len(items),
        "language_filter": args.language,
        "tier_filter": args.tier,
    }
    if output_format == "json":
        write_json_envelope(
            "catalog",
            "PASS",
            summary,
            items,
            extra={
                "languages": catalog_mod.LANGUAGE_METADATA,
                "frameworks": list(catalog_mod.SUPPORTED_FRAMEWORKS),
            },
        )
        return EXIT_OK
    if output_format == "ndjson":
        stream_ndjson_records("catalog", "PASS", items)
        return EXIT_OK

    safe_write_line(
        f"[{TOOL_NAME} catalog] languages={len(catalog_mod.SUPPORTED_LANGUAGES)} strategies={len(items)}"
    )
    for spec in specs:
        langs = ",".join(spec.languages) if len(spec.languages) <= 3 else f"{len(spec.languages)}종"
        req = "tests:req" if spec.requires_tests else "tests:opt"
        safe_write_line(f"  {spec.id:7s} [{spec.tier:10s}] ({req}, {langs}) {spec.name}")
    return EXIT_OK


def _render_scan_text(scans: list[RepoScanResult]) -> None:
    for scan in scans:
        lang_desc = ", ".join(
            f"{profile.language_id}({profile.file_count}f/{profile.line_count}L)"
            for profile in scan.languages
        ) or "none"
        safe_write_line(
            f"[{TOOL_NAME} scan] repo={scan.repo_name} files={scan.total_files} "
            f"lines={scan.total_lines} tests={scan.test_safety.safety_level}"
            f"({scan.test_safety.test_file_count}) readiness={scan.readiness.readiness_grade}"
            f"({scan.readiness.score}) signals={len(scan.signals)}"
        )
        safe_write_line(f"  languages : {lang_desc}")
        if scan.detected_frameworks:
            safe_write_line(f"  frameworks: {', '.join(scan.detected_frameworks)}")
        if scan.database_signals.sql_file_count > 0 or scan.database_signals.migration_file_count > 0:
            safe_write_line(
                f"  database  : sql_files={scan.database_signals.sql_file_count} "
                f"migrations={scan.database_signals.migration_file_count} "
                f"unsafe_ddl={len(scan.database_signals.unsafe_ddl_files)}"
            )
        for sig in scan.signals[:10]:
            safe_write_line(f"  - [{sig.severity:6s}] {sig.signal_id} {sig.path}: {sig.detail}")


def _summarize_scans(scans: list[RepoScanResult]) -> tuple[str, dict[str, Any]]:
    high_signals = 0
    for scan in scans:
        high_signals += sum(1 for sig in scan.signals if sig.severity == "HIGH")
    verdict = "WARN" if high_signals > 0 else "PASS"
    summary = {
        "repositories": len(scans),
        "total_files": sum(scan.total_files for scan in scans),
        "total_lines": sum(scan.total_lines for scan in scans),
        "total_signals": sum(len(scan.signals) for scan in scans),
        "high_signals": high_signals,
    }
    return verdict, summary


def _handle_scan(args: Any) -> int:
    output_format = _resolve_format(args)
    targets = _parse_paths_from_stdin(read_bounded_stdin()) if args.from_stdin else [args.target]
    scans: list[RepoScanResult] = []
    for target in targets:
        repo_dir = _ensure_repo_dir(target)
        session_dir = session_store.resolve_session_dir(repo_dir, args.session_dir)
        if not (args.stateless or args.dry_run):
            session_store.require_preflight_ready(repo_dir, session_dir)
        scan = scan_repository(repo_dir)
        if not (args.stateless or args.dry_run):
            session_store.record_scan_step(repo_dir, session_dir, scan.to_dict())
        scans.append(scan)
    verdict, summary = _summarize_scans(scans)
    items = [scan.to_dict() for scan in scans]
    if output_format == "json":
        write_json_envelope("scan", verdict, summary, items)
    elif output_format == "ndjson":
        stream_ndjson_records("scan", verdict, items)
    else:
        _render_scan_text(scans)
    return EXIT_FAIL if (args.strict and verdict != "PASS") else EXIT_OK


def _try_parse_scan_from_json(raw: str) -> RepoScanResult | None:
    if not raw.startswith("{"):
        return None
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, dict):
        return None
    items = parsed.get("items")
    if isinstance(items, list) and items and isinstance(items[0], dict):
        candidate = items[0]
    else:
        candidate = parsed
    if "repo_path" in candidate and "languages" in candidate:
        return scan_result_from_dict(candidate)
    return None


def _resolve_scan_for_select(args: Any) -> RepoScanResult:
    if not args.from_stdin:
        return scan_repository(_ensure_repo_dir(args.target if args.target else "."))
    raw = read_bounded_stdin().strip()
    if not raw:
        raise CliRuntimeError(
            "EMPTY_STDIN",
            "표준 입력이 비어 있습니다.",
            f"'{TOOL_NAME} scan <repo> --json | {TOOL_NAME} select --from-stdin --json' 형식으로 전달하십시오.",
            target="stdin",
            exit_code=EXIT_USAGE,
        )
    parsed_scan = _try_parse_scan_from_json(raw)
    if parsed_scan is not None:
        return parsed_scan
    paths = _parse_paths_from_stdin(raw)
    return scan_repository(_ensure_repo_dir(paths[0]))


def _render_decisions_text(
    scan: RepoScanResult,
    visible: list[StrategyDecision],
    packet: dict[str, Any] | None,
) -> None:
    recommended_count = sum(1 for item in visible if item.eligibility == "RECOMMENDED")
    blocked_count = sum(1 for item in visible if item.eligibility == "BLOCKED_BY_PREREQUISITE")
    safe_write_line(
        f"[{TOOL_NAME} select] repo={scan.repo_name} tests={scan.test_safety.safety_level} "
        f"readiness={scan.readiness.readiness_grade}({scan.readiness.score}) "
        f"recommended={recommended_count} blocked={blocked_count}"
    )
    for decision in visible:
        prereq = f" prereq={','.join(decision.prerequisites)}" if decision.prerequisites else ""
        safe_write_line(
            f"  {decision.id:7s} [{decision.eligibility:23s}] score={decision.priority_score:3d} "
            f"tier={decision.tier:10s}{prereq} :: {decision.name}"
        )
        if decision.target_files:
            safe_write_line(f"          targets: {', '.join(decision.target_files[:4])}")
        if decision.evidence:
            safe_write_line(f"          reason : {decision.evidence[0]}")
    if packet is not None:
        safe_write_line("  advisor_packet_ready: true (use --json to pipe to LLM advisor)")


def _summarize_decisions(
    scan: RepoScanResult,
    decisions: tuple[StrategyDecision, ...],
) -> tuple[str, dict[str, Any]]:
    recommended_count = sum(1 for item in decisions if item.eligibility == "RECOMMENDED")
    blocked_count = sum(1 for item in decisions if item.eligibility == "BLOCKED_BY_PREREQUISITE")
    verdict = "WARN" if blocked_count > 0 else "PASS"
    summary = {
        "repo_name": scan.repo_name,
        "head_commit": scan.head_commit,
        "test_safety": scan.test_safety.safety_level,
        "readiness_grade": scan.readiness.readiness_grade,
        "readiness_score": scan.readiness.score,
        "recommended": recommended_count,
        "blocked": blocked_count,
        "total_evaluated": len(decisions),
    }
    return verdict, summary


def _load_select_scan(args: Any) -> RepoScanResult:
    scan = _resolve_scan_for_select(args)
    if args.stateless or args.dry_run:
        return scan
    repo_dir = Path(scan.repo_path).resolve()
    session_dir = session_store.resolve_session_dir(repo_dir, args.session_dir)
    _, sealed_scan = session_store.require_scan_sealed(repo_dir, session_dir)
    return scan_result_from_dict(sealed_scan)


def _seal_select_if_stateful(
    args: Any,
    scan: RepoScanResult,
    decisions: tuple[StrategyDecision, ...],
    summary: dict[str, Any],
    items: list[dict[str, Any]],
) -> None:
    if args.stateless or args.dry_run:
        return
    repo_dir = Path(scan.repo_path).resolve()
    allowed_ids = [item.id for item in decisions if item.eligibility == "RECOMMENDED"]
    blocked_ids = [item.id for item in decisions if item.eligibility == "BLOCKED_BY_PREREQUISITE"]
    session_store.record_select_step(
        repo_dir,
        session_store.resolve_session_dir(repo_dir, args.session_dir),
        {"summary": summary, "items": items},
        allowed_ids,
        blocked_ids,
    )


def _handle_select(args: Any) -> int:
    output_format = _resolve_format(args)
    scan = _load_select_scan(args)
    decisions = select_strategies(scan, language_filter=args.language)
    visible = (
        list(decisions)
        if args.include_all
        else [item for item in decisions if item.eligibility != "NOT_APPLICABLE"]
    )
    verdict, summary = _summarize_decisions(scan, decisions)
    packet = build_advisor_packet(scan, decisions) if args.emit_advisor_packet else None
    items = [item.to_dict() for item in visible]
    _seal_select_if_stateful(args, scan, decisions, summary, items)
    if output_format == "json":
        extra: dict[str, Any] = {"repo_summary": scan.to_dict()}
        if packet is not None:
            extra["advisor_packet"] = packet
        write_json_envelope("select", verdict, summary, items, extra=extra)
    elif output_format == "ndjson":
        stream_ndjson_records("select", verdict, items)
    else:
        _render_decisions_text(scan, visible, packet)
    return EXIT_FAIL if (args.strict and verdict != "PASS") else EXIT_OK


def _load_external_advice(args: Any, packet: dict[str, Any]) -> dict[str, Any]:
    if args.advisor_cmd:
        return advisor_mod.run_advisor_command(args.advisor_cmd, packet, timeout=args.timeout)
    if args.advisor_input == "-":
        return advisor_mod.parse_advisor_json(read_bounded_stdin(), source="stdin")
    advisor_path = Path(args.advisor_input)
    if not advisor_path.is_file():
        raise CliRuntimeError(
            "ADVISOR_FILE_NOT_FOUND",
            f"조언 JSON 파일을 찾을 수 없습니다: {advisor_path}",
            "유효한 JSON 파일 경로를 --advisor-input에 전달하십시오.",
            target=str(advisor_path),
            exit_code=EXIT_USAGE,
        )
    return advisor_mod.parse_advisor_json(advisor_path.read_text(encoding="utf-8"), source=str(advisor_path))


def _render_advise_text(
    repo_name: str,
    verdict: str,
    merged_selected: list[dict[str, Any]],
    violations: list[str],
) -> None:
    safe_write_line(
        f"[{TOOL_NAME} advise] repo={repo_name} verdict={verdict} "
        f"approved={len(merged_selected)} violations={len(violations)}"
    )
    for item in merged_selected:
        safe_write_line(f"  [APPROVED] {item['id']} :: {item['name']}")
        safe_write_line(f"             rationale: {item['advisor_rationale']}")
    for violation in violations:
        safe_write_line(f"  [VIOLATION] {violation}")


def _handle_advise(args: Any) -> int:
    output_format = _resolve_format(args)
    if bool(args.advisor_input) == bool(args.advisor_cmd):
        raise CliRuntimeError(
            "ADVISOR_SOURCE_REQUIRED",
            "--advisor-input 또는 --advisor-cmd 중 정확히 하나를 지정해야 합니다.",
            f"예: '{TOOL_NAME} advise . --advisor-input advice.json --json'",
            exit_code=EXIT_USAGE,
        )
    repo_dir = _ensure_repo_dir(args.target)
    if args.stateless or args.dry_run:
        scan = scan_repository(repo_dir)
    else:
        _, sealed_scan = session_store.require_select_sealed(
            repo_dir, session_store.resolve_session_dir(repo_dir, args.session_dir)
        )
        scan = scan_result_from_dict(sealed_scan)
    decisions = select_strategies(scan, language_filter=args.language)
    packet = build_advisor_packet(scan, decisions)
    raw_advice = _load_external_advice(args, packet)

    merged_selected, merged_rejected, violations = advisor_mod.validate_and_merge_advice(
        decisions, raw_advice
    )
    verdict = "FAIL" if violations else "PASS"
    if not (args.stateless or args.dry_run):
        session_store.record_advise_step(
            repo_dir,
            session_store.resolve_session_dir(repo_dir, args.session_dir),
            {"selected": merged_selected, "rejected": merged_rejected, "violations": violations},
            verdict,
        )
    summary = {
        "repo_name": scan.repo_name,
        "advisor_name": str(raw_advice.get("advisor_name", "external-advisor")),
        "approved_strategies": len(merged_selected),
        "rejected_strategies": len(merged_rejected),
        "guardrail_violations": len(violations),
    }
    if output_format == "json":
        write_json_envelope(
            "advise",
            verdict,
            summary,
            merged_selected,
            extra={
                "rejected_strategies": merged_rejected,
                "violations": violations,
                "advisor_packet": packet,
            },
        )
    elif output_format == "ndjson":
        stream_ndjson_records("advise", verdict, merged_selected)
    else:
        _render_advise_text(scan.repo_name, verdict, merged_selected, violations)
    return EXIT_FAIL if violations else EXIT_OK


def _render_pg_plan_text(repo_name: str, plans: list[dict[str, Any]]) -> None:
    safe_write_line(
        f"[{TOOL_NAME} pg-plan] repo={repo_name} engine=postgresql blueprints={len(plans)}"
    )
    for item in plans:
        rules = ",".join(item["rules_triggered"]) or "PG-INFO"
        safe_write_line(f"  - {item['path']} (table={item['table']}, rules={rules})")
        safe_write_line(f"    R1 Expand  : {item['release_1_expand']['app_action']}")
        safe_write_line(f"    R2 Migrate : {item['release_2_migrate']['parity_verify_sql']}")
        safe_write_line(f"    R3 Contract: {item['release_3_contract']['goal']}")


def _handle_pg_plan(args: Any) -> int:
    output_format = _resolve_format(args)
    repo_dir = _ensure_repo_dir(args.target)
    if args.stateless or args.dry_run:
        scan = scan_repository(repo_dir)
    else:
        _, sealed_scan = session_store.require_select_sealed(
            repo_dir, session_store.resolve_session_dir(repo_dir, args.session_dir)
        )
        scan = scan_result_from_dict(sealed_scan)
    plans = build_pg_plan(repo_dir, scan)
    if not (args.stateless or args.dry_run):
        session_store.record_pg_plan_step(
            repo_dir, session_store.resolve_session_dir(repo_dir, args.session_dir), plans
        )
    verdict = "WARN" if plans else "PASS"
    summary = {
        "repo_name": scan.repo_name,
        "engine": "postgresql",
        "sql_files": scan.database_signals.sql_file_count,
        "migration_files": scan.database_signals.migration_file_count,
        "blueprints": len(plans),
    }
    if output_format == "json":
        write_json_envelope("pg-plan", verdict, summary, plans)
    elif output_format == "ndjson":
        stream_ndjson_records("pg-plan", verdict, plans)
    else:
        _render_pg_plan_text(scan.repo_name, plans)
    return EXIT_FAIL if (args.strict and verdict != "PASS") else EXIT_OK


def _handle_verify(args: Any) -> int:
    output_format = _resolve_format(args)
    verdict, summary, checks, repo_label = execute_verify_command(args)
    if output_format == "json":
        write_json_envelope("verify", verdict, summary, checks)
    elif output_format == "ndjson":
        stream_ndjson_records("verify", verdict, checks)
    else:
        safe_write_line(
            f"[{TOOL_NAME} verify] repo={repo_label} verdict={verdict} "
            f"pass={summary['pass']} warn={summary['warn']} fail={summary['fail']}"
        )
        for check in checks:
            safe_write_line(f"  [{check['status']:4s}] {check['check_id']} {check['name']}")
    return EXIT_FAIL if (verdict == "FAIL" or (args.strict and verdict != "PASS")) else EXIT_OK


def _dispatch_command(args: Any) -> int:
    if getattr(args, "show_help", False) or not args.command:
        safe_write_line(ROOT_HELP_TEXT, flush=True)
        return EXIT_OK
    if getattr(args, "show_version", False):
        safe_write_line(f"{TOOL_NAME} {__version__}", flush=True)
        return EXIT_OK
    if str(args.command) == "session":
        return handle_session_command(args, _resolve_format(args))
    handlers = {
        "preflight": _handle_preflight,
        "catalog": _handle_catalog,
        "scan": _handle_scan,
        "select": _handle_select,
        "pg-plan": _handle_pg_plan,
        "advise": _handle_advise,
        "verify": _handle_verify,
    }
    return handlers[str(args.command)](args)


def _handle_fast_root_flags(raw_argv: list[str]) -> int | None:
    if not raw_argv or raw_argv[0] in ("-h", "--help"):
        safe_write_line(ROOT_HELP_TEXT, flush=True)
        return EXIT_OK
    if raw_argv[0] in ("-V", "--version"):
        safe_write_line(f"{TOOL_NAME} {__version__}", flush=True)
        return EXIT_OK
    return None


def main(argv: Sequence[str] | None = None) -> int:
    """Run refactoring-mechanical CLI and return POSIX exit code."""
    install_signal_guards()
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    output_format = "json" if ("--json" in raw_argv or "--format=json" in raw_argv) else "text"
    command_name = raw_argv[0] if raw_argv and not raw_argv[0].startswith("-") else "root"

    try:
        fast_exit = _handle_fast_root_flags(raw_argv)
        if fast_exit is not None:
            return fast_exit
        args = _build_parser().parse_args(raw_argv)
        output_format = _resolve_format(args)
        command_name = str(args.command) if args.command else "root"
        return _dispatch_command(args)
    except BrokenPipeExit:
        return EXIT_SIGPIPE
    except KeyboardInterrupt:
        return EXIT_SIGINT
    except CliRuntimeError as err:
        try:
            write_error(command_name, err, output_format=output_format)
        except BrokenPipeExit:
            return EXIT_SIGPIPE
        return err.exit_code
