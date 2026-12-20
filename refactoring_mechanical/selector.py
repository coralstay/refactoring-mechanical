# ---
# title: refactoring-mechanical-selector
# description: 스캔 사실 원장 기반 순수 함수형 기계적 리팩토링 전략 선택기 및 대규모 언어 모델 조언 패킷 생성기
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 저장소 스캔 지표와 안전망 조건을 결정론적 규칙으로 평가해 행위 보존이 담보되는 전략만 추천하고, 사전 조건 미충족 전략을 차단하며, 대규모 언어 모델에게 최소 문맥 패킷만 전달한다.
# [동작] 입력: RepoScanResult → 처리: 언어 일치·신호 매칭·테스트/마이그레이션 안전망 차단·Git 핫스팟 가중치 점수화·정렬 → 출력: StrategyDecision 튜플 및 advisor_packet 딕셔너리.
# [확인] tests/test_catalog_and_selector.py 및 arch-fitness.py --strict 통과로 검증한다.
# [한계] 도메인 응집도나 추출 함수의 자연어 명명 판단은 수행하지 않으며, advisor_packet을 통해 외부 대규모 언어 모델 또는 코딩 에이전트에 위임한다.

"""Pure functional strategy selector and LLM advisor packet builder."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from refactoring_mechanical.catalog import STRATEGIES
from refactoring_mechanical.models import (
    DEFAULT_UNMEASURED_READINESS,
    DatabaseSignals,
    FileSignal,
    GitHotspot,
    LanguageProfile,
    MeasurementReadiness,
    RepoScanResult,
    StrategyDecision,
    StrategySpec,
    TestSafety,
)

_TIER_BASE_SCORE: dict[str, int] = {
    "safety-net": 82,
    "database": 76,
    "hygiene": 64,
    "structural": 58,
}

_HIGH_RISK_STRATEGY_IDS: frozenset[str] = frozenset(
    {
        "STR-03",
        "STR-05",
        "STR-06",
        "STR-11",
        "STR-13",
        "STR-14",
        "STR-15",
        "STR-16",
        "DB-02",
        "DB-03",
    }
)


def _str_tuple(raw: Any) -> tuple[str, ...]:
    return tuple(str(item) for item in (raw or ()))


def _database_signals_from_dict(db_raw: Mapping[str, Any]) -> DatabaseSignals:
    return DatabaseSignals(
        sql_file_count=int(db_raw.get("sql_file_count", 0)),
        migration_file_count=int(db_raw.get("migration_file_count", 0)),
        has_migration_tool=bool(db_raw.get("has_migration_tool", False)),
        detected_engines=_str_tuple(db_raw.get("detected_engines")),
        unsafe_ddl_patterns=_str_tuple(db_raw.get("unsafe_ddl_patterns")),
        unsafe_ddl_files=_str_tuple(db_raw.get("unsafe_ddl_files")),
        missing_lock_timeout_files=_str_tuple(db_raw.get("missing_lock_timeout_files")),
        antipattern_files=_str_tuple(db_raw.get("antipattern_files")),
    )


def _readiness_from_dict(raw: Any, test_safety: TestSafety) -> MeasurementReadiness:
    if not isinstance(raw, Mapping):
        if test_safety.safety_level == "ESTABLISHED":
            return MeasurementReadiness(
                readiness_grade="L2_VERIFIED",
                score=55,
                test_layers=("unit",),
                coverage_tools=(),
                mutation_tools=(),
                static_gates=(),
                measurement_tools=(),
                missing_foundations=(),
                suggested_baseline_commands=(),
            )
        return DEFAULT_UNMEASURED_READINESS
    return MeasurementReadiness(
        readiness_grade=str(raw.get("readiness_grade", "L0_UNMEASURED")),
        score=int(raw.get("score", 0)),
        test_layers=_str_tuple(raw.get("test_layers")),
        coverage_tools=_str_tuple(raw.get("coverage_tools")),
        mutation_tools=_str_tuple(raw.get("mutation_tools")),
        static_gates=_str_tuple(raw.get("static_gates")),
        measurement_tools=_str_tuple(raw.get("measurement_tools")),
        missing_foundations=_str_tuple(raw.get("missing_foundations")),
        suggested_baseline_commands=_str_tuple(raw.get("suggested_baseline_commands")),
    )


def scan_result_from_dict(data: Mapping[str, Any]) -> RepoScanResult:
    """Reconstruct RepoScanResult from serialized JSON scan output."""
    languages = tuple(
        LanguageProfile(
            language_id=str(item["language_id"]),
            file_count=int(item["file_count"]),
            line_count=int(item["line_count"]),
            sample_files=_str_tuple(item.get("sample_files")),
        )
        for item in data.get("languages", [])
    )
    ts_raw = data.get("test_safety", {})
    test_safety = TestSafety(
        has_tests=bool(ts_raw.get("has_tests", False)),
        test_file_count=int(ts_raw.get("test_file_count", 0)),
        test_frameworks=_str_tuple(ts_raw.get("test_frameworks")),
        safety_level=str(ts_raw.get("safety_level", "NONE")),
    )
    hotspots = tuple(
        GitHotspot(
            path=str(item["path"]),
            commit_count=int(item["commit_count"]),
            language_id=str(item["language_id"]),
        )
        for item in data.get("git_hotspots", [])
    )
    signals = tuple(
        FileSignal(
            path=str(item["path"]),
            language_id=str(item["language_id"]),
            signal_id=str(item["signal_id"]),
            severity=str(item["severity"]),
            line_count=int(item["line_count"]),
            detail=str(item["detail"]),
            metric_value=int(item.get("metric_value", 0)),
        )
        for item in data.get("signals", [])
    )
    return RepoScanResult(
        repo_path=str(data["repo_path"]),
        repo_name=str(data.get("repo_name", "repository")),
        is_git_repo=bool(data.get("is_git_repo", False)),
        head_commit=str(data.get("head_commit", "none")),
        languages=languages,
        detected_frameworks=_str_tuple(data.get("detected_frameworks")),
        total_files=int(data.get("total_files", 0)),
        total_lines=int(data.get("total_lines", 0)),
        test_safety=test_safety,
        git_hotspots=hotspots,
        signals=signals,
        database_signals=_database_signals_from_dict(data.get("database_signals", {})),
        available_tools=_str_tuple(data.get("available_tools")),
        readiness=_readiness_from_dict(data.get("readiness"), test_safety),
    )


def _sample_targets_for_languages(
    scan: RepoScanResult,
    relevant_langs: set[str],
    limit: int = 3,
) -> list[str]:
    sampled: list[str] = []
    for profile in scan.languages:
        if profile.language_id in relevant_langs:
            sampled.extend(profile.sample_files[:limit])
    return sampled


def _append_hotspot_evidence(
    scan: RepoScanResult,
    relevant_langs: set[str],
    evidence: list[str],
    targets: set[str],
) -> None:
    hot_for_lang = [
        item for item in scan.git_hotspots if item.language_id in relevant_langs and item.commit_count >= 3
    ]
    if not hot_for_lang:
        return
    evidence.append(
        "Git 변경 빈도 상위 핫스팟: "
        + ", ".join(f"{item.path}({item.commit_count}회)" for item in hot_for_lang[:3])
    )
    targets.update(item.path for item in hot_for_lang[:5])


def _append_readiness_and_sql_evidence(
    triggers: set[str],
    scan: RepoScanResult,
    evidence: list[str],
    targets: set[str],
) -> None:
    if "SQL_FILE_PRESENT" in triggers and scan.database_signals.sql_file_count > 0:
        evidence.append(f"SQL/스키마 파일 {scan.database_signals.sql_file_count}개 탐지")
        targets.update(scan.database_signals.antipattern_files[:5])
        targets.update(scan.database_signals.unsafe_ddl_files[:5])
    if "WEAK_MEASUREMENT_FOUNDATION" in triggers and scan.readiness.readiness_grade in (
        "L0_UNMEASURED",
        "L1_MINIMAL",
    ):
        evidence.append(
            f"0단계 측정·테스트 준비 등급 {scan.readiness.readiness_grade} "
            f"(점수 {scan.readiness.score}/100)"
        )


def _collect_synthetic_evidence(
    spec: StrategySpec,
    scan: RepoScanResult,
    relevant_langs: set[str],
) -> tuple[list[str], set[str]]:
    evidence: list[str] = []
    targets: set[str] = set()
    triggers = set(spec.trigger_signals)

    if "MISSING_TEST_SAFETY" in triggers and not scan.test_safety.has_tests and scan.total_files > 0:
        evidence.append(f"자동 테스트 파일 0건 (안전망 수준: {scan.test_safety.safety_level})")
        hot_matches = [item.path for item in scan.git_hotspots[:5] if item.language_id in relevant_langs]
        targets.update(hot_matches or _sample_targets_for_languages(scan, relevant_langs))

    if "REPO_HAS_CODE" in triggers and scan.total_files > 0:
        evidence.append(
            f"지원 언어 {', '.join(sorted(relevant_langs))} 코드 {scan.total_files}개 파일 계측"
        )
        targets.update(_sample_targets_for_languages(scan, relevant_langs))

    _append_readiness_and_sql_evidence(triggers, scan, evidence, targets)
    if "HIGH_CHURN_HOTSPOT" in triggers:
        _append_hotspot_evidence(scan, relevant_langs, evidence, targets)
    return evidence, targets


def _matching_signals_for_strategy(
    spec: StrategySpec,
    scan: RepoScanResult,
    relevant_langs: set[str],
) -> tuple[list[FileSignal], list[str], list[str]]:
    allowed_signal_langs = set(relevant_langs)
    if spec.tier == "database":
        allowed_signal_langs.add("sql-database")
    matched = [
        sig
        for sig in scan.signals
        if sig.language_id in allowed_signal_langs and sig.signal_id in spec.trigger_signals
    ]
    evidence, targets = _collect_synthetic_evidence(spec, scan, relevant_langs)
    for sig in matched:
        if sig.path != ".":
            targets.add(sig.path)
    evidence.extend(f"{sig.path}: {sig.detail}" for sig in matched[:5])
    return matched, evidence, sorted(targets)[:10]


def _not_applicable(
    spec: StrategySpec,
    languages: tuple[str, ...],
    reason: str,
) -> StrategyDecision:
    return StrategyDecision(
        id=spec.id,
        name=spec.name,
        tier=spec.tier,
        languages=languages,
        eligibility="NOT_APPLICABLE",
        priority_score=0,
        prerequisites=(),
        recommended_tools=spec.recommended_tools,
        verification_gates=spec.verification_gates,
        target_files=(),
        evidence=(reason,),
        references=spec.references,
    )


def _safety_skip_reason(spec: StrategySpec, scan: RepoScanResult) -> str | None:
    if spec.id == "SAFE-01" and scan.test_safety.safety_level == "ESTABLISHED":
        return f"기존 테스트 파일 {scan.test_safety.test_file_count}개 확인(ESTABLISHED)"
    if spec.id == "SAFE-02" and scan.test_safety.has_tests:
        return "테스트 안전망이 존재하므로 최소 침습 이음새 선행 단계 생략"
    if spec.id == "SAFE-03" and scan.database_signals.has_migration_tool:
        return "마이그레이션 버전 관리 구조가 이미 탐지됨"
    if spec.id == "SAFE-04" and scan.readiness.readiness_grade in ("L2_VERIFIED", "L3_INSTRUMENTED"):
        return f"0단계 측정·테스트 준비 등급 {scan.readiness.readiness_grade} 충족"
    return None


def _safety_override_score(spec: StrategySpec, scan: RepoScanResult) -> int | None:
    if spec.id == "SAFE-01" and not scan.test_safety.has_tests:
        return 98
    if spec.id == "SAFE-04" and scan.readiness.readiness_grade == "L0_UNMEASURED":
        return 97
    if spec.id == "SAFE-03" and not scan.database_signals.has_migration_tool:
        return 96
    if spec.id == "SAFE-04" and scan.readiness.readiness_grade == "L1_MINIMAL":
        return 93
    return None


def _compute_priority_score(
    spec: StrategySpec,
    scan: RepoScanResult,
    matched_signals: list[FileSignal],
    targets: list[str],
    hotspot_paths: set[str],
) -> int:
    override = _safety_override_score(spec, scan)
    if override is not None:
        return override
    score = _TIER_BASE_SCORE.get(spec.tier, 50) + min(18, len(matched_signals) * 5)
    if any(sig.severity == "HIGH" for sig in matched_signals):
        score += 12
    if hotspot_paths.intersection(targets):
        score += 8
    if spec.id == "DB-01" and scan.database_signals.unsafe_ddl_files:
        score = max(score, 92)
    return max(1, min(100, score))


def _collect_prerequisites(spec: StrategySpec, scan: RepoScanResult) -> tuple[str, ...]:
    prerequisites: list[str] = []
    if spec.requires_tests and not scan.test_safety.has_tests:
        prerequisites.append("SAFE-01")
    if spec.id in ("DB-02", "DB-03") and not scan.database_signals.has_migration_tool:
        prerequisites.append("SAFE-03")
    grade = scan.readiness.readiness_grade
    if grade == "L0_UNMEASURED" and spec.requires_tests:
        prerequisites.append("SAFE-04")
    elif grade == "L1_MINIMAL" and spec.id in _HIGH_RISK_STRATEGY_IDS:
        prerequisites.append("SAFE-04")
    return tuple(dict.fromkeys(prerequisites))


def _precondition_skip_reason(spec: StrategySpec, scan: RepoScanResult) -> str | None:
    if spec.required_frameworks:
        if not set(scan.detected_frameworks).intersection(spec.required_frameworks):
            return f"필수 프레임워크 미탐지: {', '.join(spec.required_frameworks)}"
    if spec.tier == "database":
        has_db_artifacts = (
            scan.database_signals.sql_file_count > 0 or scan.database_signals.migration_file_count > 0
        )
        if not has_db_artifacts:
            return "데이터베이스 SQL 또는 마이그레이션 파일 없음"
    return _safety_skip_reason(spec, scan)


def _evaluate_single_strategy(
    spec: StrategySpec,
    scan: RepoScanResult,
    detected_langs: set[str],
    hotspot_paths: set[str],
) -> StrategyDecision:
    relevant_set = detected_langs.intersection(spec.languages)
    if not relevant_set:
        return _not_applicable(spec, (), "대상 저장소에 해당 언어 파일 없음")

    relevant_langs = tuple(sorted(relevant_set))
    skip_reason = _precondition_skip_reason(spec, scan)
    if skip_reason is not None:
        return _not_applicable(spec, relevant_langs, skip_reason)

    matched_sigs, evidence, targets = _matching_signals_for_strategy(spec, scan, relevant_set)
    if not matched_sigs and not evidence:
        return _not_applicable(spec, relevant_langs, "해당 전략을 유발하는 정적·구조 신호 미탐지")

    prerequisites = _collect_prerequisites(spec, scan)
    eligibility = "BLOCKED_BY_PREREQUISITE" if prerequisites else "RECOMMENDED"
    score = _compute_priority_score(spec, scan, matched_sigs, targets, hotspot_paths)
    if prerequisites:
        evidence.append(f"사전 조건 미충족으로 차단됨: 먼저 {', '.join(prerequisites)} 완료 필요")

    return StrategyDecision(
        id=spec.id,
        name=spec.name,
        tier=spec.tier,
        languages=relevant_langs,
        eligibility=eligibility,
        priority_score=score,
        prerequisites=prerequisites,
        recommended_tools=spec.recommended_tools,
        verification_gates=spec.verification_gates,
        target_files=tuple(targets),
        evidence=tuple(evidence),
        references=spec.references,
    )


def select_strategies(
    scan: RepoScanResult,
    *,
    language_filter: str | None = None,
) -> tuple[StrategyDecision, ...]:
    """Deterministically rank mechanical refactoring strategies and enforce safety gates."""
    detected_langs = {profile.language_id for profile in scan.languages}
    if language_filter:
        detected_langs = {lang for lang in detected_langs if lang == language_filter}
    hotspot_paths = {item.path for item in scan.git_hotspots if item.commit_count >= 3}

    decisions = [
        _evaluate_single_strategy(spec, scan, detected_langs, hotspot_paths)
        for spec in STRATEGIES
    ]
    order_rank = {"RECOMMENDED": 0, "BLOCKED_BY_PREREQUISITE": 1, "NOT_APPLICABLE": 2}
    decisions.sort(key=lambda item: (order_rank[item.eligibility], -item.priority_score, item.id))
    return tuple(decisions)


def build_advisor_packet(
    scan: RepoScanResult,
    decisions: tuple[StrategyDecision, ...],
    *,
    top_k: int = 6,
) -> dict[str, Any]:
    """Build a compact deterministic prompt packet for an external LLM advisor or coding agent."""
    recommended = [item for item in decisions if item.eligibility == "RECOMMENDED"][:top_k]
    blocked = [item for item in decisions if item.eligibility == "BLOCKED_BY_PREREQUISITE"]
    return {
        "schema_version": 1,
        "scope_policy": "MECHANICAL_REFACTORING_ONLY",
        "repo_name": scan.repo_name,
        "head_commit": scan.head_commit,
        "languages": [profile.to_dict() for profile in scan.languages],
        "detected_frameworks": list(scan.detected_frameworks),
        "test_safety": scan.test_safety.to_dict(),
        "readiness": scan.readiness.to_dict(),
        "database_summary": scan.database_signals.to_dict(),
        "available_tools": list(scan.available_tools),
        "allowed_strategy_ids": [item.id for item in recommended],
        "blocked_strategy_ids": [item.id for item in blocked],
        "candidates": [
            {
                "id": item.id,
                "name": item.name,
                "tier": item.tier,
                "priority_score": item.priority_score,
                "target_files": list(item.target_files),
                "evidence": list(item.evidence),
                "verification_gates": list(item.verification_gates),
            }
            for item in recommended
        ],
        "advisor_instructions": (
            "본 도구는 외부 행위를 100% 보존하는 기계적 리팩토링(Mechanical Refactoring)만 다룹니다. "
            "비즈니스 로직·도메인 모델 재설계(Domain Refactoring)는 제안하지 말고 별도 작업으로 분리하십시오. "
            "allowed_strategy_ids 중에서만 최종 실행 전략을 선택하고, blocked_strategy_ids는 "
            "절대 선택하지 마십시오. 응답은 schemas/refactor-advisor.v1.schema.json 형식의 "
            "순수 UTF-8 JSON 객체만 반환하십시오."
        ),
    }
