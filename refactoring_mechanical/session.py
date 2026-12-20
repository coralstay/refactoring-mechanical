# ---
# title: refactoring-mechanical-session
# description: 0단계 preflight부터 4단계 verify 및 PostgreSQL 3-릴리스까지 실행 순서를 SHA-256 해시 체인으로 강제하는 상태 머신 원장
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 개별 명령이 상태를 공유하지 않으면 에이전트나 사용자가 기준선 테스트 검증이나 스캔·전략 선택 단계를 건너뛰거나 PostgreSQL Expand-Migrate-Contract 순서를 위반할 수 있으므로, 저장소별 세션 원장과 SHA-256 봉인으로 순서를 하드 게이트로 강제한다.
# [동작] 입력: 저장소 경로, 단계명(preflight/scan/select/advise/pg_plan/verify), 산출물 딕셔너리, PostgreSQL 릴리스 단계(expand/migrate/contract) → 처리: 선행 단계 PASS 확인, 봉인 파일 SHA-256 무결성 검증, 상태 전이 기록(.refactoring-mechanical/session.json 및 자체 .gitignore 생성) → 출력: 세션 상태·무결성·다음 필수 명령 딕셔너리.
# [확인] tests/test_session_workflow.py, arch-fitness.py --strict 및 실전 서비스 0~4단계 순차 실행으로 검증한다.
# [한계] 로컬 파일시스템 세션 파일(.refactoring-mechanical/session.json)에 기반하며, 단순 읽기 전용 진단은 --stateless 또는 --dry-run 플래그를 명시할 때만 우회된다.

"""Strict ordered refactoring workflow session ledger with SHA-256 artifact sealing."""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from refactoring_mechanical import TOOL_NAME
from refactoring_mechanical.runtime import EXIT_FAIL, EXIT_USAGE, CliRuntimeError

SESSION_DIR_NAME = ".refactoring-mechanical"
SESSION_FILE_NAME = "session.json"
BEFORE_FILE_NAME = "before.json"
SELECTION_FILE_NAME = "selection.json"
PLAN_FILE_NAME = "plan.json"
PG_PLAN_FILE_NAME = "pg-plan.json"
AFTER_FILE_NAME = "after.json"

STEP_SEQUENCE: tuple[str, ...] = (
    "preflight",
    "scan",
    "select",
    "advise",
    "pg_plan",
    "verify",
)
PG_RELEASE_SEQUENCE: tuple[str, ...] = ("expand", "migrate", "contract")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def canonical_json_bytes(payload: Any) -> bytes:
    """Serialize payload deterministically as canonical UTF-8 JSON bytes."""
    rendered = json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    return rendered.encode("utf-8")


def sha256_bytes(content: bytes) -> str:
    """Return lowercase hexadecimal SHA-256 digest of bytes."""
    return hashlib.sha256(content).hexdigest()


def resolve_session_dir(repo_root: Path, custom_session_dir: str | None = None) -> Path:
    """Resolve session state directory for a repository."""
    if custom_session_dir:
        return Path(custom_session_dir).expanduser().resolve()
    return repo_root.resolve() / SESSION_DIR_NAME


def _ensure_session_dir(session_dir: Path) -> None:
    session_dir.mkdir(parents=True, exist_ok=True)
    gitignore_path = session_dir / ".gitignore"
    if not gitignore_path.exists():
        gitignore_path.write_text("# refactoring-mechanical local session artifacts\n*\n", encoding="utf-8")


def _write_sealed_artifact(session_dir: Path, filename: str, payload: Any) -> tuple[Path, str]:
    _ensure_session_dir(session_dir)
    artifact_path = session_dir / filename
    content = canonical_json_bytes(payload)
    artifact_path.write_bytes(content)
    return artifact_path, sha256_bytes(content)


def _verify_sealed_file(file_path: Path, expected_sha256: str, label: str) -> None:
    if not file_path.is_file():
        raise CliRuntimeError(
            "SESSION_ARTIFACT_MISSING",
            f"세션 봉인 산출물({label})이 누락되었습니다: {file_path}",
            f"'{TOOL_NAME} session reset <repo>' 후 0단계(preflight --run-baseline)부터 다시 실행하십시오.",
            target=str(file_path),
            exit_code=EXIT_FAIL,
        )
    actual_sha256 = sha256_bytes(file_path.read_bytes())
    if actual_sha256 != expected_sha256:
        raise CliRuntimeError(
            "SESSION_ARTIFACT_TAMPERED",
            f"세션 봉인 산출물({label})의 SHA-256 무결성이 일치하지 않습니다.",
            f"이전 단계 산출물을 임의 수정하지 말고 '{TOOL_NAME} session reset <repo>' 후 순서대로 재실행하십시오.",
            target=str(file_path),
            exit_code=EXIT_FAIL,
        )


def load_session(session_dir: Path) -> dict[str, Any] | None:
    """Load session.json if present, raising CliRuntimeError when corrupted."""
    session_file = session_dir / SESSION_FILE_NAME
    if not session_file.is_file():
        return None
    try:
        parsed = json.loads(session_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CliRuntimeError(
            "SESSION_FILE_CORRUPTED",
            f"세션 상태 파일을 읽을 수 없습니다: {exc}",
            f"'{TOOL_NAME} session reset <repo>'로 세션을 초기화하고 0단계부터 시작하십시오.",
            target=str(session_file),
            exit_code=EXIT_FAIL,
        ) from exc
    if not isinstance(parsed, dict) or parsed.get("schema_version") != 1:
        raise CliRuntimeError(
            "SESSION_SCHEMA_INVALID",
            "세션 파일 스키마가 유효하지 않습니다.",
            f"'{TOOL_NAME} session reset <repo>'로 세션을 초기화하십시오.",
            target=str(session_file),
            exit_code=EXIT_FAIL,
        )
    return parsed


def _save_session(session_dir: Path, state: dict[str, Any]) -> Path:
    _ensure_session_dir(session_dir)
    state["updated_at"] = _utc_now_iso()
    session_file = session_dir / SESSION_FILE_NAME
    session_file.write_bytes(canonical_json_bytes(state))
    return session_file


def _new_session_state(repo_root: Path, head_commit: str, has_db: bool) -> dict[str, Any]:
    now_text = _utc_now_iso()
    digest_seed = f"{repo_root.resolve()}:{head_commit}:{now_text}".encode()
    return {
        "schema_version": 1,
        "session_id": sha256_bytes(digest_seed)[:12],
        "repo_path": str(repo_root.resolve()),
        "repo_name": repo_root.name,
        "start_head_commit": head_commit,
        "created_at": now_text,
        "updated_at": now_text,
        "current_step": "preflight",
        "steps": {},
        "pg_releases": (
            {"expand": "PENDING", "migrate": "PENDING", "contract": "PENDING"} if has_db else {}
        ),
    }


def record_preflight_step(
    repo_root: Path,
    session_dir: Path,
    preflight_summary: dict[str, Any],
) -> dict[str, Any]:
    """Start or reset step-0 preflight record inside the repository session ledger."""
    baseline_runs = list(preflight_summary.get("baseline_runs", []))
    baseline_verified = bool(baseline_runs) and all(run["status"] == "PASS" for run in baseline_runs)
    state = _new_session_state(
        repo_root,
        str(preflight_summary.get("head_commit", "none")),
        bool(preflight_summary.get("has_db", False)),
    )
    state["steps"]["preflight"] = {
        "status": str(preflight_summary.get("verdict", "FAIL")),
        "readiness_grade": str(preflight_summary.get("readiness_grade", "L0_UNMEASURED")),
        "score": int(preflight_summary.get("readiness_score", 0)),
        "baseline_verified": baseline_verified,
        "baseline_commands": list(preflight_summary.get("baseline_commands", [])),
        "baseline_runs": baseline_runs,
        "recorded_at": _utc_now_iso(),
    }
    _save_session(session_dir, state)
    return state


def require_preflight_ready(repo_root: Path, session_dir: Path) -> dict[str, Any]:
    """Enforce that Step 0 preflight passed with verified baseline execution before Step 1 scan."""
    state = load_session(session_dir)
    preflight_record = state["steps"].get("preflight") if state else None
    if not state or not isinstance(preflight_record, dict):
        raise CliRuntimeError(
            "STEP_ORDER_VIOLATION",
            "0단계(preflight)가 완료되지 않아 1단계(scan)를 실행할 수 없습니다.",
            f"먼저 '{TOOL_NAME} preflight {repo_root} --run-baseline'을 통과시키십시오 (읽기 전용 조회는 --stateless).",
            target=str(repo_root),
            exit_code=EXIT_FAIL,
        )
    if preflight_record.get("status") != "PASS":
        raise CliRuntimeError(
            "STEP_ORDER_VIOLATION",
            f"0단계(preflight) 판정이 {preflight_record.get('status')}이므로 다음 단계로 진행할 수 없습니다.",
            f"누락된 테스트·측정 기반을 보강한 뒤 '{TOOL_NAME} preflight {repo_root} --run-baseline'을 다시 통과시키십시오.",
            target=str(repo_root),
            exit_code=EXIT_FAIL,
        )
    if not preflight_record.get("baseline_verified"):
        raise CliRuntimeError(
            "STEP_ORDER_VIOLATION",
            "0단계(preflight)에서 실제 기준선 테스트(--run-baseline)가 실행·검증되지 않았습니다.",
            f"'{TOOL_NAME} preflight {repo_root} --run-baseline'으로 기준선 통과를 먼저 기록하십시오.",
            target=str(repo_root),
            exit_code=EXIT_FAIL,
        )
    return state


def record_scan_step(
    repo_root: Path,
    session_dir: Path,
    scan_payload: dict[str, Any],
) -> dict[str, Any]:
    """Require Step 0 completion, seal before.json with SHA-256, and record Step 1 scan."""
    state = require_preflight_ready(repo_root, session_dir)
    snapshot_path, snapshot_sha256 = _write_sealed_artifact(session_dir, BEFORE_FILE_NAME, scan_payload)
    signals = scan_payload.get("signals", [])
    high_signals = sum(1 for item in signals if isinstance(item, dict) and item.get("severity") == "HIGH")
    state["current_step"] = "scan"
    state["steps"]["scan"] = {
        "status": "PASS",
        "head_commit": str(scan_payload.get("head_commit", "none")),
        "snapshot_path": str(snapshot_path),
        "snapshot_sha256": snapshot_sha256,
        "total_signals": len(signals),
        "high_signals": high_signals,
        "recorded_at": _utc_now_iso(),
    }
    for downstream_step in ("select", "advise", "pg_plan", "verify"):
        state["steps"].pop(downstream_step, None)
    _save_session(session_dir, state)
    return state


def require_scan_sealed(repo_root: Path, session_dir: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Enforce Step 1 scan completion and verify before.json SHA-256 integrity."""
    state = require_preflight_ready(repo_root, session_dir)
    scan_record = state["steps"].get("scan")
    if not isinstance(scan_record, dict) or scan_record.get("status") != "PASS":
        raise CliRuntimeError(
            "STEP_ORDER_VIOLATION",
            "1단계(scan) 기준선 스냅샷이 봉인되지 않아 다음 단계를 실행할 수 없습니다.",
            f"먼저 '{TOOL_NAME} scan {repo_root}'을 실행해 기준선 스냅샷을 봉인하십시오 (읽기 전용 조회는 --stateless).",
            target=str(repo_root),
            exit_code=EXIT_FAIL,
        )
    before_path = Path(str(scan_record["snapshot_path"]))
    _verify_sealed_file(before_path, str(scan_record["snapshot_sha256"]), BEFORE_FILE_NAME)
    loaded_scan = json.loads(before_path.read_text(encoding="utf-8"))
    return state, loaded_scan


def record_select_step(
    repo_root: Path,
    session_dir: Path,
    selection_payload: dict[str, Any],
    allowed_ids: list[str],
    blocked_ids: list[str],
) -> dict[str, Any]:
    """Require Step 1 scan seal, save selection.json with SHA-256, and record Step 2 select."""
    state, _ = require_scan_sealed(repo_root, session_dir)
    selection_path, selection_sha256 = _write_sealed_artifact(
        session_dir, SELECTION_FILE_NAME, selection_payload
    )
    state["current_step"] = "select"
    state["steps"]["select"] = {
        "status": "PASS",
        "selection_path": str(selection_path),
        "selection_sha256": selection_sha256,
        "allowed_strategy_ids": list(allowed_ids),
        "blocked_strategy_ids": list(blocked_ids),
        "recorded_at": _utc_now_iso(),
    }
    for downstream_step in ("advise", "pg_plan", "verify"):
        state["steps"].pop(downstream_step, None)
    _save_session(session_dir, state)
    return state


def require_select_sealed(repo_root: Path, session_dir: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Enforce Step 2 select completion and verify both before.json and selection.json SHA-256."""
    state, loaded_scan = require_scan_sealed(repo_root, session_dir)
    select_record = state["steps"].get("select")
    if not isinstance(select_record, dict) or select_record.get("status") != "PASS":
        raise CliRuntimeError(
            "STEP_ORDER_VIOLATION",
            "2단계(select) 전략 선별이 완료되지 않아 다음 단계를 실행할 수 없습니다.",
            f"먼저 '{TOOL_NAME} select {repo_root}'을 실행해 허용 전략을 봉인하십시오 (읽기 전용 조회는 --stateless).",
            target=str(repo_root),
            exit_code=EXIT_FAIL,
        )
    selection_path = Path(str(select_record["selection_path"]))
    _verify_sealed_file(selection_path, str(select_record["selection_sha256"]), SELECTION_FILE_NAME)
    return state, loaded_scan


def record_advise_step(
    repo_root: Path,
    session_dir: Path,
    plan_payload: dict[str, Any],
    verdict: str,
) -> dict[str, Any]:
    """Require Step 2 select seal and record Step 3 validated advisor plan."""
    state, _ = require_select_sealed(repo_root, session_dir)
    plan_path, plan_sha256 = _write_sealed_artifact(session_dir, PLAN_FILE_NAME, plan_payload)
    state["current_step"] = "advise"
    state["steps"]["advise"] = {
        "status": verdict,
        "plan_path": str(plan_path),
        "plan_sha256": plan_sha256,
        "approved_count": len(plan_payload.get("selected", [])),
        "recorded_at": _utc_now_iso(),
    }
    _save_session(session_dir, state)
    return state


def record_pg_plan_step(
    repo_root: Path,
    session_dir: Path,
    blueprints: list[dict[str, Any]],
) -> dict[str, Any]:
    """Require Step 2 select seal and record Step 3b PostgreSQL 3-release blueprint."""
    state, _ = require_select_sealed(repo_root, session_dir)
    pg_plan_path, pg_plan_sha256 = _write_sealed_artifact(session_dir, PG_PLAN_FILE_NAME, blueprints)
    state["current_step"] = "pg_plan"
    state["steps"]["pg_plan"] = {
        "status": "PASS",
        "pg_plan_path": str(pg_plan_path),
        "pg_plan_sha256": pg_plan_sha256,
        "blueprints": len(blueprints),
        "recorded_at": _utc_now_iso(),
    }
    if not state.get("pg_releases"):
        state["pg_releases"] = {"expand": "PENDING", "migrate": "PENDING", "contract": "PENDING"}
    _save_session(session_dir, state)
    return state


def enforce_pg_release_order(state: dict[str, Any], pg_release: str) -> None:
    """Block PostgreSQL Migrate/Contract verification unless preceding releases passed."""
    if pg_release not in PG_RELEASE_SEQUENCE:
        raise CliRuntimeError(
            "INVALID_PG_RELEASE",
            f"지원하지 않는 PostgreSQL 릴리스 단계입니다: {pg_release}",
            "expand, migrate, contract 중 하나를 지정하십시오.",
            target=pg_release,
            exit_code=EXIT_USAGE,
        )
    releases = state.get("pg_releases") or {}
    if pg_release == "migrate" and releases.get("expand") != "PASS":
        raise CliRuntimeError(
            "PG_RELEASE_ORDER_VIOLATION",
            "PostgreSQL Release 1(expand) 검증 통과 기록 없이 Release 2(migrate)를 실행할 수 없습니다.",
            "먼저 '--pg-release expand' 검증을 통과시키십시오.",
            target=pg_release,
            exit_code=EXIT_FAIL,
        )
    if pg_release == "contract" and (
        releases.get("expand") != "PASS" or releases.get("migrate") != "PASS"
    ):
        raise CliRuntimeError(
            "PG_RELEASE_ORDER_VIOLATION",
            "PostgreSQL Release 1(expand) 및 Release 2(migrate) 통과 기록 없이 Release 3(contract)를 실행할 수 없습니다.",
            "먼저 expand -> migrate 순서로 검증을 통과시키십시오.",
            target=pg_release,
            exit_code=EXIT_FAIL,
        )


def record_verify_step(
    repo_root: Path,
    session_dir: Path,
    *,
    verdict: str,
    checks: list[dict[str, Any]],
    after_payload: dict[str, Any] | None = None,
    pg_release: str | None = None,
) -> dict[str, Any]:
    """Record Step 4 verification verdict and optional PostgreSQL release transition."""
    state, _ = require_select_sealed(repo_root, session_dir)
    after_sha256 = ""
    if after_payload is not None:
        _, after_sha256 = _write_sealed_artifact(session_dir, AFTER_FILE_NAME, after_payload)
    if pg_release:
        if not state.get("pg_releases"):
            state["pg_releases"] = {"expand": "PENDING", "migrate": "PENDING", "contract": "PENDING"}
        state["pg_releases"][pg_release] = verdict
    state["current_step"] = "verify"
    state["steps"]["verify"] = {
        "status": verdict,
        "after_sha256": after_sha256,
        "checks_count": len(checks),
        "pg_release": pg_release or "",
        "recorded_at": _utc_now_iso(),
    }
    _save_session(session_dir, state)
    return state


def _next_required_command(repo_root: Path, state: dict[str, Any] | None) -> str:
    if state is None:
        return f"{TOOL_NAME} preflight {repo_root} --run-baseline"
    steps = state.get("steps", {})
    preflight_record = steps.get("preflight", {})
    if preflight_record.get("status") != "PASS" or not preflight_record.get("baseline_verified"):
        return f"{TOOL_NAME} preflight {repo_root} --run-baseline"
    if steps.get("scan", {}).get("status") != "PASS":
        return f"{TOOL_NAME} scan {repo_root}"
    if steps.get("select", {}).get("status") != "PASS":
        return f"{TOOL_NAME} select {repo_root}"
    if steps.get("verify", {}).get("status") != "PASS":
        return f"{TOOL_NAME} verify {repo_root}"
    return f"{TOOL_NAME} session reset {repo_root}"


def _check_artifact_integrity(state: dict[str, Any]) -> list[dict[str, str]]:
    checks: list[dict[str, str]] = []
    specs = (
        ("scan", "snapshot_path", "snapshot_sha256", BEFORE_FILE_NAME),
        ("select", "selection_path", "selection_sha256", SELECTION_FILE_NAME),
        ("advise", "plan_path", "plan_sha256", PLAN_FILE_NAME),
        ("pg_plan", "pg_plan_path", "pg_plan_sha256", PG_PLAN_FILE_NAME),
    )
    steps = state.get("steps", {})
    for step_key, path_key, hash_key, label in specs:
        record = steps.get(step_key)
        if not isinstance(record, dict) or path_key not in record:
            continue
        file_path = Path(str(record[path_key]))
        if not file_path.is_file():
            checks.append({"artifact": label, "status": "MISSING"})
        else:
            matches = sha256_bytes(file_path.read_bytes()) == str(record[hash_key])
            checks.append({"artifact": label, "status": "INTACT" if matches else "TAMPERED"})
    return checks


def inspect_session_status(repo_root: Path, session_dir: Path) -> dict[str, Any]:
    """Return read-only status summary, integrity check, and next required step command."""
    state = load_session(session_dir)
    next_command = _next_required_command(repo_root, state)
    if state is None:
        return {
            "active": False,
            "repo_path": str(repo_root.resolve()),
            "session_dir": str(session_dir),
            "current_step": "none",
            "completed_steps": [],
            "pg_releases": {},
            "artifact_integrity": [],
            "next_command": next_command,
        }
    completed = [
        step_name
        for step_name in STEP_SEQUENCE
        if state.get("steps", {}).get(step_name, {}).get("status") == "PASS"
    ]
    return {
        "active": True,
        "session_id": state.get("session_id", ""),
        "repo_path": str(repo_root.resolve()),
        "session_dir": str(session_dir),
        "start_head_commit": state.get("start_head_commit", ""),
        "current_step": state.get("current_step", "none"),
        "completed_steps": completed,
        "baseline_verified": bool(state.get("steps", {}).get("preflight", {}).get("baseline_verified")),
        "pg_releases": state.get("pg_releases", {}),
        "artifact_integrity": _check_artifact_integrity(state),
        "next_command": next_command,
    }


def reset_session(session_dir: Path, *, dry_run: bool = False) -> dict[str, Any]:
    """Remove local session directory cleanly, supporting AE-06 --dry-run preview."""
    existed = session_dir.exists()
    files = sorted(item.name for item in session_dir.iterdir()) if session_dir.is_dir() else []
    if existed and not dry_run:
        shutil.rmtree(session_dir)
    return {
        "session_dir": str(session_dir),
        "existed": existed,
        "dry_run": dry_run,
        "removed_files": files if existed else [],
        "status": "PREVIEW" if dry_run else ("REMOVED" if existed else "ALREADY_EMPTY"),
    }
