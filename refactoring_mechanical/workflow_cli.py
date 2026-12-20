# ---
# title: refactoring-mechanical-workflow-cli
# description: session status/reset 핸들러와 순서 강제 verify 실행 모드를 분리해 명령줄 복잡도를 제어하는 어댑터 모듈
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] cli.py에 세션 조회·초기화 및 상태 기반 verify·PostgreSQL 릴리스 순서 강제 로직이 집중되면 함수 길이와 순환 복잡도 한계(FF-01~FF-03)를 초과하므로 전용 워크플로 어댑터 모듈로 분리한다.
# [동작] 입력: CLI 파싱 인자 및 출력 형식 → 처리: session status/reset 실행, 상태 기반 verify(봉인 before.json 무결성 검증·전 스택 기준선 명령 재실행·PG 릴리스 순서 강제) 또는 --stateless 읽기 전용 verify 실행 → 출력: 평문·JSON·NDJSON 및 POSIX 종료 코드.
# [확인] tests/test_session_workflow.py, arch-fitness.py --strict 및 cli-audit --strict 통과로 검증한다.
# [한계] 실제 코드 편집은 수행하지 않으며 세션 상태 원장(.refactoring-mechanical/session.json)과 검증 게이트 판정만 담당한다.

"""Session subcommand and order-enforced verify helpers for refactoring-mechanical CLI."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from refactoring_mechanical import TOOL_NAME
from refactoring_mechanical.pg_engine import run_pg_catalog_verification
from refactoring_mechanical.runtime import (
    EXIT_FAIL,
    EXIT_OK,
    EXIT_USAGE,
    CliRuntimeError,
    safe_write_line,
    stream_ndjson_records,
    write_json_envelope,
)
from refactoring_mechanical.scanner import scan_repository
from refactoring_mechanical.selector import scan_result_from_dict
from refactoring_mechanical.session import (
    canonical_json_bytes,
    enforce_pg_release_order,
    inspect_session_status,
    record_verify_step,
    require_select_sealed,
    reset_session,
    resolve_session_dir,
    sha256_bytes,
)
from refactoring_mechanical.verifier import load_scan_snapshot, verify_refactoring


def _ensure_repo_dir(target: str) -> Path:
    path = Path(target).expanduser().resolve()
    if not path.is_dir():
        raise CliRuntimeError(
            "REPO_NOT_FOUND",
            f"대상 저장소 디렉터리가 존재하지 않습니다: {target}",
            f"실존하는 디렉터리 경로로 '{TOOL_NAME} session status <경로>'를 실행하십시오.",
            target=target,
            exit_code=EXIT_USAGE,
        )
    return path


def _render_session_status_text(status: dict[str, Any]) -> None:
    safe_write_line(
        f"[{TOOL_NAME} session status] active={status['active']} "
        f"step={status['current_step']} repo={status['repo_path']}"
    )
    if status["active"]:
        completed = ", ".join(status["completed_steps"]) or "none"
        safe_write_line(f"  session_id : {status['session_id']} (head={status['start_head_commit']})")
        safe_write_line(f"  completed  : {completed} (baseline_verified={status['baseline_verified']})")
        if status["pg_releases"]:
            rel_text = ", ".join(f"{key}={value}" for key, value in status["pg_releases"].items())
            safe_write_line(f"  pg_releases: {rel_text}")
        for entry in status["artifact_integrity"]:
            safe_write_line(f"  artifact   : [{entry['status']}] {entry['artifact']}")
    safe_write_line(f"  next_step  : {status['next_command']}")


def handle_session_command(args: Any, output_format: str) -> int:
    """Handle 'session status' and 'session reset' subcommands."""
    repo_dir = _ensure_repo_dir(args.target)
    session_dir = resolve_session_dir(repo_dir, args.session_dir)
    action = str(args.session_action)
    if action == "reset":
        result = reset_session(session_dir, dry_run=bool(args.dry_run))
        summary = {"repo_name": repo_dir.name, "status": result["status"], "dry_run": result["dry_run"]}
        if output_format == "json":
            write_json_envelope("session", "PASS", summary, [result])
        elif output_format == "ndjson":
            stream_ndjson_records("session", "PASS", [result])
        else:
            safe_write_line(
                f"[{TOOL_NAME} session reset] status={result['status']} dir={result['session_dir']}"
            )
        return EXIT_OK

    status = inspect_session_status(repo_dir, session_dir)
    has_tamper = any(item["status"] != "INTACT" for item in status["artifact_integrity"])
    verdict = "FAIL" if has_tamper else ("PASS" if status["active"] else "WARN")
    summary = {
        "repo_name": repo_dir.name,
        "active": status["active"],
        "current_step": status["current_step"],
        "completed_count": len(status["completed_steps"]),
    }
    if output_format == "json":
        write_json_envelope("session", verdict, summary, [status])
    elif output_format == "ndjson":
        stream_ndjson_records("session", verdict, [status])
    else:
        _render_session_status_text(status)
    return EXIT_FAIL if (verdict == "FAIL" or (args.strict and verdict != "PASS")) else EXIT_OK


def _validate_stateless_verify_args(args: Any) -> tuple[bool, bool]:
    has_snapshots = bool(args.before or args.after)
    has_pg = bool(args.pg_dsn or args.pg_sql)
    if not has_snapshots and not has_pg:
        raise CliRuntimeError(
            "VERIFY_INPUT_REQUIRED",
            "--before/--after 또는 --pg-dsn/--pg-sql 중 하나 이상을 지정해야 합니다.",
            f"예: '{TOOL_NAME} verify --before before.json --after after.json --stateless --json'",
            exit_code=EXIT_USAGE,
        )
    if has_snapshots and (not args.before or not args.after):
        raise CliRuntimeError(
            "VERIFY_SNAPSHOT_PAIR_REQUIRED",
            "--before와 --after는 함께 지정해야 합니다.",
            "리팩토링 전후 scan --json 스냅샷 두 파일을 모두 전달하십시오.",
            exit_code=EXIT_USAGE,
        )
    if has_pg and (not args.pg_dsn or not args.pg_sql):
        raise CliRuntimeError(
            "PG_VERIFY_ARGS_REQUIRED",
            "--pg-dsn과 --pg-sql은 함께 지정해야 합니다.",
            "로컬 테스트 PostgreSQL DSN과 검증 대상 마이그레이션 SQL 경로를 함께 전달하십시오.",
            exit_code=EXIT_USAGE,
        )
    return has_snapshots, has_pg


def _summarize_checks(checks: list[dict[str, Any]], repo_label: str) -> tuple[str, dict[str, Any]]:
    fail_count = sum(1 for item in checks if item["status"] == "FAIL")
    warn_count = sum(1 for item in checks if item["status"] == "WARN")
    pass_count = sum(1 for item in checks if item["status"] == "PASS")
    verdict = "FAIL" if fail_count > 0 else ("WARN" if warn_count > 0 else "PASS")
    summary = {
        "repo_name": repo_label,
        "checks": len(checks),
        "pass": pass_count,
        "warn": warn_count,
        "fail": fail_count,
    }
    return verdict, summary


def _run_optional_pg_verify(args: Any) -> list[dict[str, Any]]:
    if not (args.pg_dsn or args.pg_sql):
        return []
    if not args.pg_dsn or not args.pg_sql:
        raise CliRuntimeError(
            "PG_VERIFY_ARGS_REQUIRED",
            "--pg-dsn과 --pg-sql은 함께 지정해야 합니다.",
            "로컬 테스트 PostgreSQL DSN과 검증 대상 마이그레이션 SQL 경로를 함께 전달하십시오.",
            exit_code=EXIT_USAGE,
        )
    _, _, pg_checks = run_pg_catalog_verification(
        args.pg_dsn,
        args.pg_sql,
        compat_old_sql=args.pg_compat_old,
        compat_new_sql=args.pg_compat_new,
        allow_nonlocal=args.pg_allow_nonlocal,
        timeout=args.timeout,
    )
    return pg_checks


def _execute_stateless_verify(args: Any) -> tuple[str, dict[str, Any], list[dict[str, Any]], str]:
    has_snapshots, _ = _validate_stateless_verify_args(args)
    checks: list[dict[str, Any]] = []
    repo_label = "postgresql"
    if has_snapshots:
        before = load_scan_snapshot(args.before)
        after = load_scan_snapshot(args.after)
        repo_label = after.repo_name
        _, _, snapshot_checks = verify_refactoring(
            before, after, test_commands=list(args.test_cmd or ()), cwd=args.cwd, timeout=args.timeout
        )
        checks.extend(snapshot_checks)
    checks.extend(_run_optional_pg_verify(args))
    verdict, summary = _summarize_checks(checks, repo_label)
    return verdict, summary, checks, repo_label


def _resolve_stateful_verify_repo(args: Any) -> Path:
    if args.target:
        return _ensure_repo_dir(args.target)
    if args.after:
        return _ensure_repo_dir(load_scan_snapshot(args.after).repo_path)
    return _ensure_repo_dir(".")


def _load_verified_before_after(
    args: Any,
    repo_dir: Path,
    sealed_before_dict: dict[str, Any],
) -> tuple[Any, Any]:
    if args.before or args.after:
        if not args.before or not args.after:
            raise CliRuntimeError(
                "VERIFY_SNAPSHOT_PAIR_REQUIRED",
                "--before와 --after는 함께 지정해야 합니다.",
                "둘 다 생략하면 세션에 봉인된 before.json과 현재 저장소 재스캔을 자동 비교합니다.",
                exit_code=EXIT_USAGE,
            )
        before = load_scan_snapshot(args.before)
        expected_hash = sha256_bytes(canonical_json_bytes(sealed_before_dict))
        provided_hash = sha256_bytes(canonical_json_bytes(before.to_dict()))
        if provided_hash != expected_hash:
            raise CliRuntimeError(
                "SESSION_ARTIFACT_TAMPERED",
                "전달된 --before 스냅샷이 1단계(scan)에서 봉인된 before.json과 일치하지 않습니다.",
                "봉인된 세션의 before.json을 사용하거나 --before/--after를 생략해 자동 검증하십시오.",
                target=str(args.before),
                exit_code=EXIT_FAIL,
            )
        return before, load_scan_snapshot(args.after)
    return scan_result_from_dict(sealed_before_dict), scan_repository(repo_dir)


def _execute_stateful_verify(args: Any) -> tuple[str, dict[str, Any], list[dict[str, Any]], str]:
    repo_dir = _resolve_stateful_verify_repo(args)
    session_dir = resolve_session_dir(repo_dir, args.session_dir)
    state, sealed_before_dict = require_select_sealed(repo_dir, session_dir)
    if args.pg_release:
        enforce_pg_release_order(state, args.pg_release)

    checks: list[dict[str, Any]] = []
    after_payload: dict[str, Any] | None = None
    pg_only = bool(args.pg_dsn or args.pg_sql) and not (args.before or args.after) and bool(args.pg_release)
    if not pg_only:
        before, after = _load_verified_before_after(args, repo_dir, sealed_before_dict)
        after_payload = after.to_dict()
        recorded_commands = list(state.get("steps", {}).get("preflight", {}).get("baseline_commands", []))
        commands = list(args.test_cmd) if args.test_cmd else recorded_commands
        _, _, snapshot_checks = verify_refactoring(
            before, after, test_commands=commands, cwd=args.cwd or str(repo_dir), timeout=args.timeout
        )
        checks.extend(snapshot_checks)

    checks.extend(_run_optional_pg_verify(args))
    verdict, summary = _summarize_checks(checks, repo_dir.name)
    record_verify_step(
        repo_dir,
        session_dir,
        verdict=verdict,
        checks=checks,
        after_payload=after_payload,
        pg_release=args.pg_release,
    )
    return verdict, summary, checks, repo_dir.name


def execute_verify_command(args: Any) -> tuple[str, dict[str, Any], list[dict[str, Any]], str]:
    """Execute verify either under strict session order or explicit stateless preview mode."""
    if args.stateless or args.dry_run:
        return _execute_stateless_verify(args)
    return _execute_stateful_verify(args)
