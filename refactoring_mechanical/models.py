# ---
# title: refactoring-mechanical-models
# description: 저장소 스캔, 전략 카탈로그, 선택 판정, 대규모 언어 모델 조언, 행위 보존 검증용 불변 도메인 모델
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 스캔·전략 선택·대규모 언어 모델 파이프 조언·검증 단계 사이의 데이터 경계를 불변 dataclass와 결정론적 직렬화 메서드로 고정한다.
# [동작] LanguageProfile, FileSignal, GitHotspot, DatabaseSignals, TestSafety, RepoScanResult, StrategySpec, StrategyDecision, AdvisorPlan, VerifyResult 모델을 정의하고 dict 변환을 제공한다.
# [확인] tests/test_catalog_and_selector.py 및 tests/test_scanner_and_advisor.py 직렬화·불변성 단위 테스트로 확인한다.
# [한계] Python 3.9 표준 라이브러리 호환을 위해 dataclass(frozen=True)만 사용하며 외부 검증 프레임워크에 의존하지 않는다.

"""Immutable domain models for deterministic mechanical refactoring strategy selection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class LanguageProfile:
    """Detected language volume within a scanned repository."""

    language_id: str
    file_count: int
    line_count: int
    sample_files: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        """Serialize to deterministic dictionary."""
        return {
            "language_id": self.language_id,
            "file_count": self.file_count,
            "line_count": self.line_count,
            "sample_files": list(self.sample_files),
        }


@dataclass(frozen=True)
class FileSignal:
    """Deterministic static code smell or mechanical refactoring trigger for a file."""

    path: str
    language_id: str
    signal_id: str
    severity: str
    line_count: int
    detail: str
    metric_value: int = 0

    def to_dict(self) -> dict[str, Any]:
        """Serialize to deterministic dictionary."""
        return {
            "path": self.path,
            "language_id": self.language_id,
            "signal_id": self.signal_id,
            "severity": self.severity,
            "line_count": self.line_count,
            "detail": self.detail,
            "metric_value": self.metric_value,
        }


@dataclass(frozen=True)
class GitHotspot:
    """Git churn hotspot entry ranked by commit touch count."""

    path: str
    commit_count: int
    language_id: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize to deterministic dictionary."""
        return {
            "path": self.path,
            "commit_count": self.commit_count,
            "language_id": self.language_id,
        }


@dataclass(frozen=True)
class TestSafety:
    """Observed automated test safety net level of a repository."""

    has_tests: bool
    test_file_count: int
    test_frameworks: tuple[str, ...]
    safety_level: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize to deterministic dictionary."""
        return {
            "has_tests": self.has_tests,
            "test_file_count": self.test_file_count,
            "test_frameworks": list(self.test_frameworks),
            "safety_level": self.safety_level,
        }


@dataclass(frozen=True)
class DatabaseSignals:
    """Observed SQL and database schema/table refactoring indicators."""

    sql_file_count: int
    migration_file_count: int
    has_migration_tool: bool
    detected_engines: tuple[str, ...]
    unsafe_ddl_patterns: tuple[str, ...]
    unsafe_ddl_files: tuple[str, ...]
    missing_lock_timeout_files: tuple[str, ...]
    antipattern_files: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Serialize to deterministic dictionary."""
        return {
            "sql_file_count": self.sql_file_count,
            "migration_file_count": self.migration_file_count,
            "has_migration_tool": self.has_migration_tool,
            "detected_engines": list(self.detected_engines),
            "unsafe_ddl_patterns": list(self.unsafe_ddl_patterns),
            "unsafe_ddl_files": list(self.unsafe_ddl_files),
            "missing_lock_timeout_files": list(self.missing_lock_timeout_files),
            "antipattern_files": list(self.antipattern_files),
        }


@dataclass(frozen=True)
class MeasurementReadiness:
    """Zero-step test strength, static gate, and empirical measurement readiness."""

    readiness_grade: str
    score: int
    test_layers: tuple[str, ...]
    coverage_tools: tuple[str, ...]
    mutation_tools: tuple[str, ...]
    static_gates: tuple[str, ...]
    measurement_tools: tuple[str, ...]
    missing_foundations: tuple[str, ...]
    suggested_baseline_commands: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Serialize to deterministic dictionary."""
        return {
            "readiness_grade": self.readiness_grade,
            "score": self.score,
            "test_layers": list(self.test_layers),
            "coverage_tools": list(self.coverage_tools),
            "mutation_tools": list(self.mutation_tools),
            "static_gates": list(self.static_gates),
            "measurement_tools": list(self.measurement_tools),
            "missing_foundations": list(self.missing_foundations),
            "suggested_baseline_commands": list(self.suggested_baseline_commands),
        }


DEFAULT_UNMEASURED_READINESS = MeasurementReadiness(
    readiness_grade="L0_UNMEASURED",
    score=0,
    test_layers=(),
    coverage_tools=(),
    mutation_tools=(),
    static_gates=(),
    measurement_tools=(),
    missing_foundations=("테스트·커버리지·정적·실측 기반 미계측",),
    suggested_baseline_commands=(),
)


@dataclass(frozen=True)
class RepoScanResult:
    """Complete deterministic repository scan ledger."""

    repo_path: str
    repo_name: str
    is_git_repo: bool
    head_commit: str
    languages: tuple[LanguageProfile, ...]
    detected_frameworks: tuple[str, ...]
    total_files: int
    total_lines: int
    test_safety: TestSafety
    git_hotspots: tuple[GitHotspot, ...]
    signals: tuple[FileSignal, ...]
    database_signals: DatabaseSignals
    available_tools: tuple[str, ...]
    readiness: MeasurementReadiness = DEFAULT_UNMEASURED_READINESS

    def to_dict(self) -> dict[str, Any]:
        """Serialize to deterministic dictionary."""
        return {
            "repo_path": self.repo_path,
            "repo_name": self.repo_name,
            "is_git_repo": self.is_git_repo,
            "head_commit": self.head_commit,
            "languages": [item.to_dict() for item in self.languages],
            "detected_frameworks": list(self.detected_frameworks),
            "total_files": self.total_files,
            "total_lines": self.total_lines,
            "test_safety": self.test_safety.to_dict(),
            "readiness": self.readiness.to_dict(),
            "git_hotspots": [item.to_dict() for item in self.git_hotspots],
            "signals": [item.to_dict() for item in self.signals],
            "database_signals": self.database_signals.to_dict(),
            "available_tools": list(self.available_tools),
        }


@dataclass(frozen=True)
class StrategySpec:
    """Canonical mechanical refactoring strategy catalog entry."""

    id: str
    name: str
    tier: str
    languages: tuple[str, ...]
    requires_tests: bool
    behavior_preservation: str
    summary: str
    trigger_signals: tuple[str, ...]
    recommended_tools: tuple[str, ...]
    verification_gates: tuple[str, ...]
    references: tuple[str, ...]
    required_frameworks: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        """Serialize to deterministic dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "tier": self.tier,
            "languages": list(self.languages),
            "required_frameworks": list(self.required_frameworks),
            "requires_tests": self.requires_tests,
            "behavior_preservation": self.behavior_preservation,
            "summary": self.summary,
            "trigger_signals": list(self.trigger_signals),
            "recommended_tools": list(self.recommended_tools),
            "verification_gates": list(self.verification_gates),
            "references": list(self.references),
        }


@dataclass(frozen=True)
class StrategyDecision:
    """Evaluated strategy recommendation or prerequisite block for a repository."""

    id: str
    name: str
    tier: str
    languages: tuple[str, ...]
    eligibility: str
    priority_score: int
    prerequisites: tuple[str, ...]
    recommended_tools: tuple[str, ...]
    verification_gates: tuple[str, ...]
    target_files: tuple[str, ...]
    evidence: tuple[str, ...]
    references: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Serialize to deterministic dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "tier": self.tier,
            "languages": list(self.languages),
            "eligibility": self.eligibility,
            "priority_score": self.priority_score,
            "prerequisites": list(self.prerequisites),
            "recommended_tools": list(self.recommended_tools),
            "verification_gates": list(self.verification_gates),
            "target_files": list(self.target_files),
            "evidence": list(self.evidence),
            "references": list(self.references),
        }
