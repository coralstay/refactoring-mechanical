# ---
# title: refactoring-mechanical-advisor
# description: 외부 대규모 언어 모델·코딩 에이전트 파이프 조언(JSON) 스키마 검증 및 안전 가드레일 병합기 (네트워크/API 비의존)
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 확률적인 대규모 언어 모델의 의미론적 판단(전략 선별·추출 함수 명명·단계 계획)을 수용하되, 환각 전략이나 사전 안전망이 차단한 위험 리팩토링 강행을 결정론적 스키마·정책 가드레일로 100% 차단한다.
# [동작] 입력: advisor_packet, StrategyDecision 목록, 외부 JSON 조언(파일/stdin 또는 --advisor-cmd 파이프) → 처리: 스키마 검증, 미등록 ID 및 BLOCKED_BY_PREREQUISITE 강행 거부, 결정론적 검증 게이트 병합 → 출력: 승인된 최종 실행 계획 딕셔너리.
# [확인] tests/test_scanner_and_advisor.py 및 arch-fitness.py --strict 통과로 검증한다.
# [한계] 내부에 모델 HTTP API 호출이나 인증 키를 두지 않으며(AE-09), 외부 파이프 명령 실행 시 셸 인젝션 방지를 위해 shell=False(shlex.split)만 허용한다.

"""Pipe-only external LLM advisor adapter and deterministic safety guardrail validator."""

from __future__ import annotations

import json
import shlex
import subprocess
from collections.abc import Mapping
from typing import Any

from refactoring_mechanical.catalog import strategy_map
from refactoring_mechanical.models import StrategyDecision, StrategySpec
from refactoring_mechanical.runtime import EXIT_FAIL, EXIT_USAGE, CliRuntimeError

DEFAULT_ADVISOR_TIMEOUT = 60


def run_advisor_command(
    advisor_command: str,
    packet: Mapping[str, Any],
    *,
    timeout: int = DEFAULT_ADVISOR_TIMEOUT,
) -> dict[str, Any]:
    """Invoke an external advisor CLI over stdin/stdout JSON pipe without shell=True."""
    try:
        argv = shlex.split(advisor_command)
    except ValueError as exc:
        raise CliRuntimeError(
            "INVALID_ADVISOR_CMD",
            f"--advisor-cmd 구문을 해석할 수 없습니다: {exc}",
            "따옴표 짝이 맞는 실행 명령 문자열을 전달하십시오.",
            target=advisor_command,
            exit_code=EXIT_USAGE,
        ) from exc
    if not argv:
        raise CliRuntimeError(
            "EMPTY_ADVISOR_CMD",
            "--advisor-cmd가 비어 있습니다.",
            "표준 입력으로 advisor_packet JSON을 받아 JSON을 출력하는 명령을 지정하십시오.",
            exit_code=EXIT_USAGE,
        )

    stdin_payload = json.dumps(packet, ensure_ascii=False)
    try:
        process = subprocess.run(
            argv,
            input=stdin_payload,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
            check=False,
        )
    except OSError as exc:
        raise CliRuntimeError(
            "ADVISOR_CMD_NOT_FOUND",
            f"조언자 명령을 실행할 수 없습니다: {argv[0]} ({exc})",
            "PATH에 존재하고 실행 권한이 있는 파일 경로를 --advisor-cmd에 지정하십시오.",
            target=argv[0],
            exit_code=EXIT_USAGE,
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise CliRuntimeError(
            "ADVISOR_TIMEOUT",
            f"조언자 명령이 제한 시간({timeout}초)을 초과했습니다.",
            "--timeout 값을 늘리거나 조언자 응답 크기를 줄이십시오.",
            target=argv[0],
            exit_code=EXIT_FAIL,
        ) from exc

    if process.returncode != 0:
        detail = process.stderr.strip()[:200] or f"exit={process.returncode}"
        raise CliRuntimeError(
            "ADVISOR_CMD_FAILED",
            f"조언자 명령이 비정상 종료했습니다({process.returncode}): {detail}",
            "조언자 명령이 schemas/refactor-advisor.v1.schema.json 형식 JSON을 stdout으로 출력하는지 확인하십시오.",
            target=argv[0],
            exit_code=EXIT_FAIL,
        )
    return parse_advisor_json(process.stdout, source=argv[0])


def parse_advisor_json(raw_text: str, *, source: str = "advisor-input") -> dict[str, Any]:
    """Parse raw UTF-8 JSON returned by an external LLM advisor."""
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise CliRuntimeError(
            "ADVISOR_INVALID_JSON",
            f"조언자 출력이 유효한 RFC 8259 JSON이 아닙니다: {exc.msg}",
            "마크다운 코드 펜스 없이 순수 JSON 객체만 전달하십시오.",
            target=source,
            exit_code=EXIT_USAGE,
        ) from exc
    if not isinstance(data, dict):
        raise CliRuntimeError(
            "ADVISOR_SCHEMA_INVALID",
            "조언자 응답 최상위는 JSON 객체여야 합니다.",
            "schemas/refactor-advisor.v1.schema.json 형식의 JSON 객체를 전달하십시오.",
            target=source,
            exit_code=EXIT_USAGE,
        )
    return data


def _validate_selected_payload(
    strategy_id: str,
    entry: Mapping[str, Any],
) -> tuple[str, list[str], list[str], str | None]:
    rationale = entry.get("rationale")
    steps = entry.get("proposed_steps")
    names = entry.get("proposed_names", [])
    if not isinstance(rationale, str) or not rationale.strip():
        return "", [], [], f"{strategy_id}: rationale이 비어 있습니다"
    if not isinstance(steps, list) or not steps:
        return "", [], [], f"{strategy_id}: proposed_steps는 비어 있지 않은 문자열 배열이어야 합니다"
    if not all(isinstance(step, str) and step.strip() for step in steps):
        return "", [], [], f"{strategy_id}: proposed_steps는 비어 있지 않은 문자열 배열이어야 합니다"
    if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
        return "", [], [], f"{strategy_id}: proposed_names는 문자열 배열이어야 합니다"
    return rationale.strip(), list(names), [step.strip() for step in steps], None


def _validate_selected_entry(
    position: int,
    entry: Any,
    seen_ids: set[str],
    known_ids: Mapping[str, StrategySpec],
    decision_by_id: Mapping[str, StrategyDecision],
) -> tuple[dict[str, Any] | None, str | None]:
    if not isinstance(entry, Mapping):
        return None, f"selected_strategies[{position}]: 객체가 아닙니다"
    strategy_id = entry.get("id")
    if not isinstance(strategy_id, str) or strategy_id not in known_ids:
        return None, f"미등록 또는 환각 전략 ID 거부: {strategy_id!r}"
    if strategy_id in seen_ids:
        return None, f"중복 전략 ID 거부: {strategy_id}"
    seen_ids.add(strategy_id)

    decision = decision_by_id.get(strategy_id)
    if decision is None or decision.eligibility != "RECOMMENDED":
        status = decision.eligibility if decision else "UNKNOWN"
        prereqs = ", ".join(decision.prerequisites) if decision and decision.prerequisites else "없음"
        return None, (
            f"안전 가드레일 위반: 조언자가 {status} 상태 전략({strategy_id}, 선행조건: {prereqs})을 선택함"
        )

    rationale, names, steps, field_error = _validate_selected_payload(strategy_id, entry)
    if field_error is not None:
        return None, field_error

    return {
        "id": strategy_id,
        "name": decision.name,
        "tier": decision.tier,
        "priority_score": decision.priority_score,
        "languages": list(decision.languages),
        "target_files": list(decision.target_files),
        "recommended_tools": list(decision.recommended_tools),
        "verification_gates": list(decision.verification_gates),
        "advisor_rationale": rationale,
        "proposed_names": names,
        "proposed_steps": steps,
    }, None


def _validate_rejected_entry(
    position: int,
    entry: Any,
    known_ids: Mapping[str, StrategySpec],
) -> tuple[dict[str, Any] | None, str | None]:
    if not isinstance(entry, Mapping):
        return None, f"rejected_strategies[{position}]: 객체가 아닙니다"
    strategy_id = entry.get("id")
    reason = entry.get("reason")
    if not isinstance(strategy_id, str) or strategy_id not in known_ids:
        return None, f"rejected_strategies[{position}]: 알 수 없는 전략 ID {strategy_id!r}"
    if not isinstance(reason, str) or not reason.strip():
        return None, f"rejected_strategies[{position}]: reason이 비어 있습니다"
    return {"id": strategy_id, "reason": reason.strip()}, None


def validate_and_merge_advice(
    decisions: tuple[StrategyDecision, ...],
    advice: Mapping[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """Validate advisor JSON against deterministic eligibility guardrails and merge plan."""
    if advice.get("schema_version") != 1:
        raise CliRuntimeError(
            "ADVISOR_SCHEMA_INVALID",
            "조언자 응답의 schema_version은 정수 1이어야 합니다.",
            '{"schema_version": 1, "selected_strategies": [...], "rejected_strategies": [...]} 형식을 사용하십시오.',
            exit_code=EXIT_USAGE,
        )

    selected_raw = advice.get("selected_strategies")
    rejected_raw = advice.get("rejected_strategies")
    if not isinstance(selected_raw, list) or not isinstance(rejected_raw, list):
        raise CliRuntimeError(
            "ADVISOR_SCHEMA_INVALID",
            "selected_strategies 및 rejected_strategies는 JSON 배열이어야 합니다.",
            "schemas/refactor-advisor.v1.schema.json 필수 필드를 확인하십시오.",
            exit_code=EXIT_USAGE,
        )

    decision_by_id = {decision.id: decision for decision in decisions}
    known_ids = strategy_map()
    violations: list[str] = []
    merged_selected: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for position, entry in enumerate(selected_raw):
        merged_item, violation = _validate_selected_entry(
            position, entry, seen_ids, known_ids, decision_by_id
        )
        if violation is not None:
            violations.append(violation)
        elif merged_item is not None:
            merged_selected.append(merged_item)

    merged_rejected: list[dict[str, Any]] = []
    for position, entry in enumerate(rejected_raw):
        rejected_item, violation = _validate_rejected_entry(position, entry, known_ids)
        if violation is not None:
            violations.append(violation)
        elif rejected_item is not None:
            merged_rejected.append(rejected_item)

    return merged_selected, merged_rejected, violations
