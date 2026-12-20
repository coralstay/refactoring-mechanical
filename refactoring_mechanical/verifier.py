# ---
# title: refactoring-mechanical-verifier
# description: 기계적 리팩토링 전후 스캔 원장 차분 비교 및 테스트·정적 명령 행위 보존 검증 게이트
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 기계적 리팩토링 적용 후 테스트 안전망 축소, 고위험 정적·데이터베이스 DDL 신호 증가, 테스트 스위트 실패가 발생하지 않았는지 결정론적 게이트로 판정한다.
# [동작] 입력: before/after 스캔 JSON 경로 및 선택적 --test-cmd → 처리: 테스트 파일 수·신호 건수·HIGH 신호·DB 위험 DDL 증감 비교 및 테스트 명령 실행(shell=False) → 출력: PASS/WARN/FAIL 검증 결과 항목 목록.
# [확인] tests/test_verifier.py 및 arch-fitness.py --strict 통과로 검증한다.
# [한계] 의미적 동등성 자체를 형식 증명하지 않으며, 테스트 안전망 결과와 정적·데이터베이스 메트릭 불변식의 조합으로 행위 보존을 검증한다.

"""Post-refactoring behavior preservation and non-regression verification gate."""

from __future__ import annotations

import json
import shlex
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from refactoring_mechanical.models import RepoScanResult
from refactoring_mechanical.runtime import EXIT_USAGE, CliRuntimeError
from refactoring_mechanical.selector import scan_result_from_dict

DEFAULT_TEST_TIMEOUT = 120


def load_scan_snapshot(path: str | Path) -> RepoScanResult:
    """Load a RepoScanResult from either raw scan object or CLI JSON envelope."""
    file_path = Path(path)
    if not file_path.is_file():
        raise CliRuntimeError(
            "SCAN_FILE_NOT_FOUND",
            f"스캔 스냅샷 파일을 찾을 수 없습니다: {file_path}",
            "refactoring-mechanical scan <repo> --json > before.json 명령으로 스냅샷을 먼저 생성하십시오.",
            target=str(file_path),
            exit_code=EXIT_USAGE,
        )
    try:
        raw = json.loads(file_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CliRuntimeError(
            "SCAN_FILE_INVALID",
            f"스캔 스냅샷 JSON을 읽을 수 없습니다: {exc}",
            "유효한 refactoring-mechanical scan --json 출력을 전달하십시오.",
            target=str(file_path),
            exit_code=EXIT_USAGE,
        ) from exc

    if isinstance(raw, dict) and "items" in raw and isinstance(raw["items"], list) and raw["items"]:
        candidate = raw["items"][0]
    elif isinstance(raw, dict) and "repo_path" in raw:
        candidate = raw
    else:
        raise CliRuntimeError(
            "SCAN_SNAPSHOT_UNRECOGNIZED",
            "지원하지 않는 스캔 스냅샷 구조입니다.",
            "refactoring-mechanical scan <repo> --json 출력 파일을 전달하십시오.",
            target=str(file_path),
            exit_code=EXIT_USAGE,
        )
    return scan_result_from_dict(candidate)


def _build_metric_checks(before: RepoScanResult, after: RepoScanResult) -> list[dict[str, Any]]:
    before_high = sum(1 for item in before.signals if item.severity == "HIGH")
    after_high = sum(1 for item in after.signals if item.severity == "HIGH")
    before_db_unsafe = len(before.database_signals.unsafe_ddl_files)
    after_db_unsafe = len(after.database_signals.unsafe_ddl_files)
    total_delta = len(after.signals) - len(before.signals)

    return [
        {
            "check_id": "VERIFY-01",
            "name": "테스트 안전망 비감소",
            "status": "PASS" if after.test_safety.test_file_count >= before.test_safety.test_file_count else "FAIL",
            "before": before.test_safety.test_file_count,
            "after": after.test_safety.test_file_count,
            "delta": after.test_safety.test_file_count - before.test_safety.test_file_count,
        },
        {
            "check_id": "VERIFY-02",
            "name": "고위험(HIGH) 정적·DB 신호 비증가",
            "status": "PASS" if after_high <= before_high else "FAIL",
            "before": before_high,
            "after": after_high,
            "delta": after_high - before_high,
        },
        {
            "check_id": "VERIFY-03",
            "name": "데이터베이스 락-위험 DDL 파일 비증가",
            "status": "PASS" if after_db_unsafe <= before_db_unsafe else "FAIL",
            "before": before_db_unsafe,
            "after": after_db_unsafe,
            "delta": after_db_unsafe - before_db_unsafe,
        },
        {
            "check_id": "VERIFY-04",
            "name": "전체 정적 신호 증감 추세",
            "status": "PASS" if total_delta <= 0 else "WARN",
            "before": len(before.signals),
            "after": len(after.signals),
            "delta": total_delta,
        },
    ]


def _run_test_gate(
    test_command: str,
    work_dir: str,
    timeout: int,
) -> dict[str, Any]:
    try:
        argv = shlex.split(test_command)
    except ValueError as exc:
        raise CliRuntimeError(
            "INVALID_TEST_CMD",
            f"--test-cmd 구문을 해석할 수 없습니다: {exc}",
            "올바른 따옴표 형식의 테스트 실행 명령을 지정하십시오.",
            target=test_command,
            exit_code=EXIT_USAGE,
        ) from exc
    if not argv:
        raise CliRuntimeError(
            "EMPTY_TEST_CMD",
            "--test-cmd가 비어 있습니다.",
            "실행 가능한 테스트 명령을 지정하십시오.",
            exit_code=EXIT_USAGE,
        )

    try:
        process = subprocess.run(
            argv,
            cwd=work_dir,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
            check=False,
        )
        command_passed = process.returncode == 0
        detail = f"exit_code={process.returncode}"
    except (OSError, subprocess.TimeoutExpired) as exc:
        command_passed = False
        detail = str(exc)

    return {
        "check_id": "VERIFY-05",
        "name": "행위 보존 테스트 명령 통과",
        "status": "PASS" if command_passed else "FAIL",
        "command": test_command,
        "detail": detail,
    }


def _collect_test_commands(
    test_command: str | None,
    test_commands: Sequence[str] | None,
) -> list[str]:
    collected: list[str] = []
    if test_command:
        collected.append(test_command)
    if test_commands:
        collected.extend(command for command in test_commands if command)
    return list(dict.fromkeys(collected))


def verify_refactoring(
    before: RepoScanResult,
    after: RepoScanResult,
    *,
    test_command: str | None = None,
    test_commands: Sequence[str] | None = None,
    cwd: str | Path | None = None,
    timeout: int = DEFAULT_TEST_TIMEOUT,
) -> tuple[str, dict[str, Any], list[dict[str, Any]]]:
    """Compare before/after scan snapshots and optionally run one or more verification test commands."""
    checks = _build_metric_checks(before, after)
    commands_to_run = _collect_test_commands(test_command, test_commands)
    work_dir = str(cwd) if cwd else after.repo_path
    for index, command in enumerate(commands_to_run, start=1):
        gate = _run_test_gate(command, work_dir, timeout)
        if len(commands_to_run) > 1:
            gate["check_id"] = f"VERIFY-05.{index}"
        checks.append(gate)

    fail_count = sum(1 for item in checks if item["status"] == "FAIL")
    warn_count = sum(1 for item in checks if item["status"] == "WARN")
    pass_count = len(checks) - fail_count - warn_count
    verdict = "FAIL" if fail_count > 0 else ("WARN" if warn_count > 0 else "PASS")
    summary = {
        "repo_name": after.repo_name,
        "checks": len(checks),
        "pass": pass_count,
        "warn": warn_count,
        "fail": fail_count,
    }
    return verdict, summary, checks
