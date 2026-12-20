# ---
# title: refactor-selector-catalog
# description: 독트리(freeride) + 실전 배포 서비스 전수 13개 언어군·8개 프레임워크·DB 테이블 리팩토링 26종 전략 단일 정본 카탈로그
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 도서 코퍼스(freeride)와 실제 배포 서비스(settlebook·pdf-flow 시리즈·enclave-ssh-queue·infra-cost-radar·cli-showcase·Blazor)에서 사용하는 모든 언어·프레임워크·DB 스키마의 기계적 리팩토링 전략을 단일 정본으로 고정한다.
# [동작] 13개 언어군 확장자 매핑, 프레임워크 메타데이터, 26종 기계적 리팩토링 전략(SAFE/HYG/STR/DB)을 결정론적으로 조회·필터링한다.
# [확인] tests/test_catalog_and_selector.py에서 13개 언어군 커버리지, 26종 전략 ID 유일성, 프레임워크·DB 전략 매핑을 검증한다.
# [한계] 카탈로그는 행위 보존이 검증 가능한 기계적 전략만 수록하며 비즈니스 도메인 재설계 전략은 의도적으로 제외한다.

"""Canonical catalog of 13 language families, 8 frameworks, and 26 mechanical refactoring strategies."""

from __future__ import annotations

from refactor_selector.models import StrategySpec

SUPPORTED_LANGUAGES: tuple[str, ...] = (
    "python",
    "c",
    "cpp",
    "java",
    "kotlin",
    "javascript",
    "typescript",
    "html-css",
    "csharp-blazor",
    "swift",
    "sql-database",
    "shell",
    "iac-config",
)

SUPPORTED_FRAMEWORKS: tuple[str, ...] = (
    "react",
    "nextjs",
    "fastapi",
    "blazor",
    "spring-boot",
    "swift-spm",
    "alembic-sqlalchemy",
    "frontend-static",
)

EXTENSION_TO_LANGUAGE: dict[str, str] = {
    ".py": "python",
    ".pyi": "python",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".hpp": "cpp",
    ".hh": "cpp",
    ".hxx": "cpp",
    ".java": "java",
    ".kt": "kotlin",
    ".kts": "kotlin",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".mts": "typescript",
    ".cts": "typescript",
    ".html": "html-css",
    ".htm": "html-css",
    ".css": "html-css",
    ".scss": "html-css",
    ".sass": "html-css",
    ".less": "html-css",
    ".cs": "csharp-blazor",
    ".razor": "csharp-blazor",
    ".cshtml": "csharp-blazor",
    ".swift": "swift",
    ".sql": "sql-database",
    ".sh": "shell",
    ".bash": "shell",
    ".zsh": "shell",
    ".tf": "iac-config",
    ".tfvars": "iac-config",
    ".hcl": "iac-config",
}

LANGUAGE_METADATA: dict[str, dict[str, object]] = {
    "python": {
        "display_name": "Python (Core · FastAPI · Alembic)",
        "sources": ["freeride/handcrafted-python", "toy-project/pdf-flow-server", "toy-project/pdf-flow-markdown"],
        "default_tools": ["ruff", "vulture", "pytest", "unittest"],
    },
    "c": {
        "display_name": "C",
        "sources": ["freeride/handcrafted-cpp", "freeride/networking", "dev-tools/ebpf-wire-to-code-tracer"],
        "default_tools": ["clang-tidy", "clang-format", "cppcheck"],
    },
    "cpp": {
        "display_name": "C++",
        "sources": ["freeride/handcrafted-cpp", "freeride/coding-style-refactoring-principles"],
        "default_tools": ["clang-tidy", "clang-format", "googletest"],
    },
    "java": {
        "display_name": "Java (Core · Spring Boot · JPA)",
        "sources": ["freeride/handcrafted-java", "toy-project/settlebook", "pg-orm-boundary-lab"],
        "default_tools": ["openrewrite", "spotless", "checkstyle", "junit5"],
    },
    "kotlin": {
        "display_name": "Kotlin (JVM · Gradle Kotlin DSL)",
        "sources": ["freeride/handcrafted-java", "toy-project/settlebook", "pg-orm-boundary-lab"],
        "default_tools": ["ktlint", "detekt", "gradle"],
    },
    "javascript": {
        "display_name": "JavaScript (ES · React JSX · Browser)",
        "sources": ["freeride/handcrafted-ts", "cli-showcase", "toy-project/settlebook"],
        "default_tools": ["eslint", "biome", "vitest", "jscodeshift"],
    },
    "typescript": {
        "display_name": "TypeScript (React TSX · Next.js · Vite)",
        "sources": ["freeride/handcrafted-ts", "toy-project/settlebook", "toy-project/pdf-flow-server"],
        "default_tools": ["tsc", "eslint", "biome", "vitest", "jscodeshift"],
    },
    "html-css": {
        "display_name": "HTML / CSS / SCSS (Frontend Markup · Tailwind)",
        "sources": ["cli-showcase", "toy-project/settlebook", "toy-project/pdf-flow-server"],
        "default_tools": ["stylelint", "prettier", "htmlhint", "playwright"],
    },
    "csharp-blazor": {
        "display_name": "C# / Blazor (.razor · .cshtml · .NET)",
        "sources": ["user-target/blazor", "dotnet-ecosystem"],
        "default_tools": ["dotnet-format", "roslyn-analyzers", "bunit", "xunit"],
    },
    "swift": {
        "display_name": "Swift (SwiftPM · Swift 6 · macOS/AppKit/SwiftUI)",
        "sources": ["enclave-ssh-queue", "infra-cost-radar"],
        "default_tools": ["swiftformat", "swiftlint", "swift-test"],
    },
    "sql-database": {
        "display_name": "PostgreSQL SQL & Table/Schema Migrations (PG-Only Fixed)",
        "sources": ["freeride/databases", "toy-project/settlebook", "toy-project/pdf-flow-server", "pg-orm-boundary-lab"],
        "default_tools": ["sqlfluff", "squawk", "pgroll", "pg_repack", "flyway", "alembic", "psql"],
    },
    "shell": {
        "display_name": "POSIX Shell / Bash",
        "sources": ["freeride/cloud-devops", "freeride/handcrafted-cpp", "freeride/networking"],
        "default_tools": ["shellcheck", "shfmt", "bats", "shellspec"],
    },
    "iac-config": {
        "display_name": "HCL (Terraform) / YAML (Kubernetes · CI) / Dockerfile",
        "sources": ["freeride/cloud-devops", "toy-project/settlebook", "toy-project/pdf-flow-server"],
        "default_tools": ["terraform", "tflint", "actionlint", "kubeconform", "checkov"],
    },
}

_APP_LANGUAGES: tuple[str, ...] = (
    "python",
    "c",
    "cpp",
    "java",
    "kotlin",
    "javascript",
    "typescript",
    "csharp-blazor",
    "swift",
)

_FLOW_LANGUAGES: tuple[str, ...] = _APP_LANGUAGES + ("shell",)

STRATEGIES: tuple[StrategySpec, ...] = (
    # Tier 0: Safety Net Prerequisites
    StrategySpec(
        id="SAFE-01",
        name="특성화 테스트(Characterization Test) 선행 확보",
        tier="safety-net",
        languages=SUPPORTED_LANGUAGES,
        requires_tests=False,
        behavior_preservation="ADDITIVE_ONLY",
        summary=(
            "자동 테스트가 없거나 부족한 저장소에서 구조 리팩토링 전에 변경 핫스팟의 현행 입출력을 "
            "고정하는 특성화 테스트를 먼저 추가합니다."
        ),
        trigger_signals=("MISSING_TEST_SAFETY", "LONG_FILE", "HIGH_CHURN_HOTSPOT"),
        recommended_tools=("pytest", "vitest", "junit5", "swift-test", "xunit", "googletest", "bats"),
        verification_gates=(
            "테스트 스위트 종료 코드 0",
            "대상 모듈 기존 입출력 골든 스냅샷 100% 일치",
        ),
        references=("Working Effectively with Legacy Code (ISBN 9791161752075)",),
    ),
    StrategySpec(
        id="SAFE-02",
        name="이음새(Seam) 추출 및 외부 입출력 경계 분리",
        tier="safety-net",
        languages=_APP_LANGUAGES,
        requires_tests=False,
        behavior_preservation="MINIMAL_SEAM_INJECTION",
        summary=(
            "시계·파일시스템·네트워크·전역 상태에 강결합된 모듈에 매개변수 주입 이음새(Seam)를 "
            "최소 침습으로 도입해 테스트 격리 기반을 만듭니다."
        ),
        trigger_signals=("MISSING_TEST_SAFETY", "LARGE_FUNCTION", "DEEP_NESTING"),
        recommended_tools=("ruff", "clang-tidy", "openrewrite", "tsc", "swiftlint", "dotnet-format"),
        verification_gates=(
            "외부 경계 목(Mock)/페이크 주입 테스트 통과",
            "기존 호출자 시그니처 기본값 하위 호환 유지",
        ),
        references=(
            "Working Effectively with Legacy Code (ISBN 9791161752075)",
            "Tidy First? (ISBN 9791169218139)",
        ),
    ),
    StrategySpec(
        id="SAFE-03",
        name="데이터베이스 스키마 버전 관리 및 격리 검증 샌드박스 확보",
        tier="safety-net",
        languages=("sql-database",),
        requires_tests=False,
        behavior_preservation="ADDITIVE_ONLY",
        summary=(
            "버전 관리 도구 없이 수동 SQL 파일만 존재하는 저장소에 결정론적 마이그레이션 이력 "
            "체계(Flyway/Alembic/pgroll)와 전/후 스키마·행 수·체크섬 검증 하네스를 선행 구축합니다."
        ),
        trigger_signals=("DB_NO_MIGRATION_TOOL", "DB_UNSAFE_DDL"),
        recommended_tools=("flyway", "alembic", "pgroll", "podman", "sqlfluff"),
        verification_gates=(
            "빈 데이터베이스 대상 순방향 마이그레이션 멱등 적용 통과",
            "샘플 데이터셋 행 수 및 외래 키 무결성 검증 통과",
        ),
        references=(
            "Refactoring Databases (ISBN 9780321293534)",
            "freeride/databases/docs/database-table-refactoring.md",
        ),
    ),
    StrategySpec(
        id="SAFE-04",
        name="0단계 테스트 강도·커버리지·정적·실측 도구 선행 구축",
        tier="safety-net",
        languages=SUPPORTED_LANGUAGES,
        requires_tests=False,
        behavior_preservation="ADDITIVE_ONLY",
        summary=(
            "테스트 파일 개수만 있고 커버리지·변이·정적 린트·계약·성능 실측 도구가 부족한 "
            "저장소(L0/L1)에 측정·검증 하네스를 먼저 구축해 행위 보존 판정력을 확보합니다."
        ),
        trigger_signals=("WEAK_MEASUREMENT_FOUNDATION", "MISSING_TEST_SAFETY"),
        recommended_tools=(
            "pytest-cov",
            "vitest",
            "mut-audit",
            "arch-fitness",
            "ruff",
            "eslint",
            "squawk",
            "hyperfine",
            "k6",
            "docsync",
        ),
        verification_gates=(
            "preflight 준비 등급 L2_VERIFIED 이상 달성",
            "선언된 기준선 테스트·정적 검증 명령 종료 코드 0",
        ),
        references=(
            "Unit Testing: Principles, Practices, and Patterns (ISBN 9791161755748)",
            "Building Evolutionary Architectures / Fitness Functions",
            "references/cli-standards/engineering-baselines-guide.md",
        ),
    ),
    # Tier 1: 100% Mechanical Hygiene
    StrategySpec(
        id="HYG-01",
        name="결정론적 포맷·임포트 정규화",
        tier="hygiene",
        languages=SUPPORTED_LANGUAGES,
        requires_tests=False,
        behavior_preservation="AST_EQUIVALENT",
        summary=(
            "언어별 공식 포매터로 공백·정렬·임포트 순서를 행위 변경 없이 기계적으로 정규화해 "
            "후속 구조 리팩토링의 차분(diff) 잡음을 제거합니다."
        ),
        trigger_signals=("REPO_HAS_CODE", "SQL_FILE_PRESENT"),
        recommended_tools=(
            "ruff",
            "prettier",
            "biome",
            "clang-format",
            "spotless",
            "swiftformat",
            "dotnet-format",
            "shfmt",
            "sqlfluff",
        ),
        verification_gates=(
            "포매터 재실행 시 차분 0건(멱등성)",
            "구문 컴파일 및 기존 테스트 종료 코드 0",
        ),
        references=("Tidy First? (ISBN 9791169218139)", "PEP 8"),
    ),
    StrategySpec(
        id="HYG-02",
        name="죽은 코드·미사용 심볼·불필요 분기 제거",
        tier="hygiene",
        languages=_FLOW_LANGUAGES,
        requires_tests=False,
        behavior_preservation="DEAD_CODE_REMOVAL",
        summary=(
            "정적 도달성 분석으로 미사용 임포트·미호출 지역 함수·도달 불가 분기를 탐지하고 "
            "제거해 인지 부하와 리팩토링 표면을 축소합니다."
        ),
        trigger_signals=("DEAD_OR_UNUSED_CODE", "LONG_FILE"),
        recommended_tools=("vulture", "ruff", "clang-tidy", "tsc", "eslint", "swiftlint", "shellcheck"),
        verification_gates=(
            "정적 분석 미사용 심볼 건수 감소",
            "공개 인터페이스 심볼 목록 불변 및 테스트 통과",
        ),
        references=("Tidy First? (ISBN 9791169218139)", "Refactoring 2nd Ed (ISBN 9791162242742)"),
    ),
    StrategySpec(
        id="HYG-03",
        name="정적 린터 안전 자동 수정 및 언어 관용구 현대화",
        tier="hygiene",
        languages=SUPPORTED_LANGUAGES,
        requires_tests=False,
        behavior_preservation="LINTER_SAFE_FIX",
        summary=(
            "행위 보존이 검증된 정적 린터의 안전 자동 수정(safe autofix) 규칙만 선별 적용해 "
            "노후 구문과 명백한 버그 유발 패턴을 기계적으로 정리합니다."
        ),
        trigger_signals=("REPO_HAS_CODE", "SHELL_UNSAFE_PATTERN", "IAC_UNLINTED", "HTML_CSS_SMELL"),
        recommended_tools=(
            "ruff",
            "eslint",
            "stylelint",
            "clang-tidy",
            "openrewrite",
            "swiftlint",
            "shellcheck",
            "tflint",
        ),
        verification_gates=(
            "정적 린트 위반 건수 감소 또는 0건",
            "기존 테스트 및 컴파일 게이트 통과",
        ),
        references=("Effective Java 3e", "Fluent Python", "Effective TypeScript"),
    ),
    # Tier 2: Structural & Framework-Aware Mechanical Refactorings
    StrategySpec(
        id="STR-01",
        name="보호 절(Guard Clause) 전환 및 깊은 중첩 평탄화",
        tier="structural",
        languages=_FLOW_LANGUAGES,
        requires_tests=True,
        behavior_preservation="CFG_EQUIVALENT",
        summary=(
            "깊이 4단계 이상 중첩된 조건문을 조기 반환 보호 절(Guard Clause)로 기계적 치환해 "
            "제어 흐름 가독성과 분기 추적성을 높입니다."
        ),
        trigger_signals=("DEEP_NESTING", "LARGE_FUNCTION"),
        recommended_tools=("ruff", "eslint", "clang-tidy", "openrewrite", "swiftlint"),
        verification_gates=(
            "최대 중첩 깊이 감소 계측",
            "기존 단위 테스트 및 분기 커버리지 동등 이상",
        ),
        references=("Tidy First? (ISBN 9791169218139)", "Refactoring 2nd Ed (ISBN 9791162242742)"),
    ),
    StrategySpec(
        id="STR-02",
        name="긴 함수 분리(Extract Function) 및 단일 책임 복구",
        tier="structural",
        languages=_FLOW_LANGUAGES,
        requires_tests=True,
        behavior_preservation="BEHAVIOR_PRESERVING",
        summary=(
            "길이 임계치를 초과하고 변경 빈도가 높은 긴 함수에서 응집된 하위 연산을 순수 헬퍼 "
            "함수로 추출합니다. 의미 기반 함수명 선정은 대규모 언어 모델 조언 경계에서 보강합니다."
        ),
        trigger_signals=("LARGE_FUNCTION", "HIGH_CHURN_HOTSPOT"),
        recommended_tools=("ruff", "clang-tidy", "openrewrite", "jscodeshift", "swiftlint"),
        verification_gates=(
            "대상 함수 길이 및 순환 복잡도 감소",
            "추출 전후 테스트 및 선택적 변이 점수 동등 유지",
        ),
        references=("Refactoring 2nd Ed (ISBN 9791162242742)", "Code Complete 2 (ISBN 9791158394035)"),
    ),
    StrategySpec(
        id="STR-03",
        name="비대 모듈·클래스 분할(Extract Module/Class) 및 결합도 축소",
        tier="structural",
        languages=_APP_LANGUAGES,
        requires_tests=True,
        behavior_preservation="FACADE_PRESERVING",
        summary=(
            "비대한 소스 파일(400줄 초과)을 함수형 코어와 명령형 셸 경계로 분할하고 기존 공개 "
            "진입점은 얇은 파사드(Facade)로 유지해 하위 호환을 보장합니다."
        ),
        trigger_signals=("LONG_FILE", "HIGH_CHURN_HOTSPOT"),
        recommended_tools=("arch-fitness", "ruff", "openrewrite", "tsc", "swift-test"),
        verification_gates=(
            "순환 의존성 0건 및 공개 심볼 재노출 호환 테스트 통과",
            "모듈 최대 줄 수 감소",
        ),
        references=(
            "Clean Software (ISBN 9791185890852)",
            "Software Architecture: The Hard Parts (ISBN 9791169216203)",
        ),
    ),
    StrategySpec(
        id="STR-04",
        name="매개변수 객체 도입(Introduce Parameter Object) 및 시그니처 단순화",
        tier="structural",
        languages=_APP_LANGUAGES,
        requires_tests=True,
        behavior_preservation="BEHAVIOR_PRESERVING",
        summary=(
            "5개 이상의 위치 인자를 반복 전달하는 함수 시그니처를 불변 값 객체(dataclass, record, "
            "struct, interface)로 묶어 인자 순서 오용을 차단합니다."
        ),
        trigger_signals=("LONG_PARAMETER_LIST", "LARGE_FUNCTION"),
        recommended_tools=("ruff", "clang-tidy", "openrewrite", "tsc", "swiftlint"),
        verification_gates=(
            "정적 타입 검사 및 컴파일 통과",
            "모든 호출부 회귀 테스트 통과",
        ),
        references=("Refactoring 2nd Ed (ISBN 9791162242742)", "Effective Java 3e"),
    ),
    StrategySpec(
        id="STR-05",
        name="조건부 분기 테이블·다형성 치환(Replace Conditional with Polymorphism)",
        tier="structural",
        languages=("python", "cpp", "java", "kotlin", "javascript", "typescript", "csharp-blazor", "swift"),
        requires_tests=True,
        behavior_preservation="BEHAVIOR_PRESERVING",
        summary=(
            "동일 판별자에 대한 반복적인 if/elif 또는 switch 분기를 선언적 디스패치 테이블 또는 "
            "다형성 전략 인터페이스로 치환합니다."
        ),
        trigger_signals=("HIGH_BRANCH_DENSITY", "LARGE_FUNCTION"),
        recommended_tools=("ruff", "openrewrite", "tsc", "clang-tidy", "swiftlint"),
        verification_gates=(
            "분기 매트릭스 단위 테스트 100% 일치",
            "순환 복잡도 감소 계측",
        ),
        references=("Refactoring to Patterns (ISBN 9788991268920)", "Refactoring 2nd Ed"),
    ),
    StrategySpec(
        id="STR-06",
        name="C/C++ 원시 자원·매크로의 RAII 및 타입 안전 상수 전환",
        tier="structural",
        languages=("c", "cpp"),
        requires_tests=True,
        behavior_preservation="ABI_OR_TEST_VERIFIED",
        summary=(
            "C/C++ 코드에서 수동 malloc/free·new/delete·전처리기 매크로 상수를 clang-tidy "
            "modernize 규칙과 RAII(스마트 포인터·std::span·constexpr/static const)로 기계적 전환합니다."
        ),
        trigger_signals=("CPP_RAW_MEMORY_OR_MACRO", "LONG_FILE"),
        recommended_tools=("clang-tidy", "clang-format", "cppcheck", "googletest"),
        verification_gates=(
            "컴파일 경고(-Wall -Wextra) 증가 0건",
            "AddressSanitizer/UndefinedBehaviorSanitizer 및 단위 테스트 통과",
        ),
        references=("A Tour of C++", "Professional C++", "ISO/IEC 14882", "ISO/IEC 9899"),
    ),
    StrategySpec(
        id="STR-07",
        name="Java/Kotlin 레거시 널·컬렉션·루프의 불변·스트림·안전 호출 전환",
        tier="structural",
        languages=("java", "kotlin"),
        requires_tests=True,
        behavior_preservation="BYTECODE_OR_TEST_VERIFIED",
        summary=(
            "Java/Kotlin 코드의 원시 타입 컬렉션, 장황한 익명 클래스, 방어 없는 null 역참조를 "
            "OpenRewrite/Detekt 레시피로 불변 컬렉션·Optional·널 안전 연산자로 기계적 변환합니다."
        ),
        trigger_signals=("JVM_LEGACY_PATTERN", "LARGE_FUNCTION"),
        recommended_tools=("openrewrite", "spotless", "detekt", "junit5"),
        verification_gates=(
            "Gradle/Maven 컴파일 및 JUnit 5 테스트 스위트 통과",
            "공개 메서드 시그니처 하위 호환 유지",
        ),
        references=("Effective Java 3e", "Modern Java in Action", "Effective Kotlin"),
    ),
    StrategySpec(
        id="STR-08",
        name="JavaScript/TypeScript 동적 any·var 축소 및 엄격 타입 경계화",
        tier="structural",
        languages=("javascript", "typescript"),
        requires_tests=True,
        behavior_preservation="TYPE_CHECK_VERIFIED",
        summary=(
            "TypeScript/JavaScript 코드의 암묵적 any, 느슨한 동등 비교(==), var 선언을 "
            "unknown·판별 유니온·const/let·===로 기계적 전환합니다."
        ),
        trigger_signals=("TS_LOOSE_TYPE_OR_VAR", "LARGE_FUNCTION"),
        recommended_tools=("tsc", "eslint", "biome", "jscodeshift", "vitest"),
        verification_gates=(
            "tsc --noEmit 엄격 모드 오류 증가 0건",
            "기존 단위/통합 테스트 통과",
        ),
        references=("Effective TypeScript", "Modern JavaScript Deep Dive", "ECMA-262"),
    ),
    StrategySpec(
        id="STR-09",
        name="POSIX 셸 엄격 모드·변수 인용·함수 분해 정제",
        tier="structural",
        languages=("shell",),
        requires_tests=True,
        behavior_preservation="SHELL_CONTRACT_VERIFIED",
        summary=(
            "셸 스크립트에 set -euo pipefail, 이중 따옴표 인용, 안전한 임시 파일 정리 트랩을 "
            "적용하고 비대한 셸 로직을 검증 가능한 함수 또는 Python 3.9 모듈 경계로 정리합니다."
        ),
        trigger_signals=("SHELL_UNSAFE_PATTERN", "LONG_FILE"),
        recommended_tools=("shellcheck", "shfmt", "bats", "shellspec"),
        verification_gates=(
            "shellcheck 경고 0건 및 shfmt -d 차분 0건",
            "bats/shellspec 또는 통합 CLI 계약 테스트 통과",
        ),
        references=("Efficient Linux at the Command Line", "POSIX.1-2024"),
    ),
    StrategySpec(
        id="STR-10",
        name="IaC(Terraform/YAML) 선언적 모듈 추출 및 정책 검증 정제",
        tier="structural",
        languages=("iac-config",),
        requires_tests=False,
        behavior_preservation="PLAN_DIFF_ZERO",
        summary=(
            "Terraform HCL과 Kubernetes/CI YAML의 중복 리소스 블록과 미고정 버전을 변수화·모듈화하고 "
            "plan 차분 0건(moved 블록 활용)으로 무중단 상태를 유지합니다."
        ),
        trigger_signals=("IAC_UNLINTED", "LONG_FILE"),
        recommended_tools=("terraform", "tflint", "actionlint", "kubeconform", "checkov"),
        verification_gates=(
            "terraform validate · tflint · actionlint · kubeconform 종료 코드 0",
            "리소스 재생성(destroy/replace) 0건(plan 검증)",
        ),
        references=("AWS Well-Architected", "Kubernetes API Reference", "cloud-devops track"),
    ),
    StrategySpec(
        id="STR-11",
        name="React/Next.js 비대 컴포넌트·클라이언트 경계 분리 및 커스텀 훅 추출",
        tier="structural",
        languages=("typescript", "javascript"),
        required_frameworks=("react", "nextjs"),
        requires_tests=True,
        behavior_preservation="UI_BEHAVIOR_VERIFIED",
        summary=(
            "비대한 React/Next.js 컴포넌트에서 상태·부작용 로직을 커스텀 훅으로 추출하고 "
            "'use client' 경계를 말단 인터랙티브 컴포넌트로 축소하며 위험한 DOM 주입을 제거합니다."
        ),
        trigger_signals=("REACT_NEXT_PATTERN", "LONG_FILE", "DEEP_NESTING"),
        recommended_tools=("tsc", "eslint", "vitest", "playwright", "jscodeshift"),
        verification_gates=(
            "eslint --max-warnings 0 · tsc --noEmit · next build 종료 코드 0",
            "React Testing Library / Vitest / Playwright 회귀 테스트 통과",
        ),
        references=("React Official Docs", "Next.js App Router Docs", "toy-project/settlebook"),
    ),
    StrategySpec(
        id="STR-12",
        name="HTML 시맨틱 정제 및 CSS 중복·!important·인라인 스타일 토큰화",
        tier="structural",
        languages=("html-css",),
        requires_tests=False,
        behavior_preservation="VISUAL_AND_DOM_VERIFIED",
        summary=(
            "HTML 인라인 스타일 과다와 CSS !important 남용·하드코딩 색상/간격 리터럴을 "
            "시맨틱 마크업과 CSS Custom Properties(디자인 토큰)·단일 책임 유틸리티 클래스로 정리합니다."
        ),
        trigger_signals=("HTML_CSS_SMELL", "LONG_FILE"),
        recommended_tools=("stylelint", "prettier", "htmlhint", "playwright"),
        verification_gates=(
            "stylelint 및 HTML 구문 검사 위반 감소",
            "프론트엔드 빌드 및 시각 스냅샷/DOM 접근성 테스트 통과",
        ),
        references=("W3C HTML Living Standard", "MDN CSS Custom Properties", "cli-showcase"),
    ),
    StrategySpec(
        id="STR-13",
        name="C#/Blazor @code 비대 블록의 코드비하인드(.razor.cs) 및 서비스 경계 분리",
        tier="structural",
        languages=("csharp-blazor",),
        requires_tests=True,
        behavior_preservation="COMPONENT_RENDER_VERIFIED",
        summary=(
            ".razor 컴포넌트 내부의 비대한 @code 블록과 직접 HttpClient/데이터 접근 로직을 "
            "partial class 코드비하인드(.razor.cs)와 주입 서비스 인터페이스로 기계적 분리합니다."
        ),
        trigger_signals=("BLAZOR_CODE_BEHIND_NEEDED", "LONG_FILE", "DEEP_NESTING"),
        recommended_tools=("dotnet-format", "roslyn-analyzers", "bunit", "xunit"),
        verification_gates=(
            "dotnet build /warnaserror 및 dotnet format --verify-no-changes 통과",
            "bUnit 컴포넌트 렌더링 및 xUnit 단위 테스트 통과",
        ),
        references=("ASP.NET Core Blazor Docs", ".NET Code Quality Analyzers"),
    ),
    StrategySpec(
        id="STR-14",
        name="Swift 강제 언래핑(!) 제거 · 비대 타입 분리 및 Swift 6 엄격 동시성 정제",
        tier="structural",
        languages=("swift",),
        requires_tests=True,
        behavior_preservation="STRICT_CONCURRENCY_VERIFIED",
        summary=(
            "Swift 코드의 강제 언래핑/캐스팅(as!/try!), @unchecked Sendable, 비대 타입을 "
            "guard let·타입 안전 오류 전파·Sendable 값 타입·순수 코어/CLI 경계로 기계적 전환합니다."
        ),
        trigger_signals=("SWIFT_UNSAFE_OR_CONCURRENCY", "LONG_FILE", "DEEP_NESTING"),
        recommended_tools=("swiftformat", "swiftlint", "swift-test"),
        verification_gates=(
            "swift build 엄격 동시성 경고 0건",
            "swift test 전수 통과",
        ),
        references=("Swift 6 Concurrency Specification", "enclave-ssh-queue", "infra-cost-radar"),
    ),
    StrategySpec(
        id="STR-15",
        name="FastAPI 비대 라우터의 서비스 계층 · Pydantic 스키마 · Depends 의존성 분리",
        tier="structural",
        languages=("python",),
        required_frameworks=("fastapi",),
        requires_tests=True,
        behavior_preservation="OPENAPI_CONTRACT_VERIFIED",
        summary=(
            "FastAPI 라우트 모듈에 혼재된 비즈니스 로직, 비동기 핸들러 내 동기 블로킹 호출, "
            "원시 dict 입출력을 Pydantic 모델·Depends 주입·순수 서비스 계층으로 기계적 분리합니다."
        ),
        trigger_signals=("FASTAPI_FAT_ROUTE", "LARGE_FUNCTION", "LONG_FILE"),
        recommended_tools=("ruff", "pytest", "vulture"),
        verification_gates=(
            "FastAPI TestClient 슬라이스 및 OpenAPI 스키마 계약 차분 0건",
            "ruff check 및 pytest 전수 통과",
        ),
        references=("FastAPI Official Docs", "Pydantic v2 Docs", "toy-project/pdf-flow-server"),
    ),
    StrategySpec(
        id="STR-16",
        name="Spring Boot 필드 주입(@Autowired) 제거 및 비대 컨트롤러/서비스 계층 정제",
        tier="structural",
        languages=("java", "kotlin"),
        required_frameworks=("spring-boot",),
        requires_tests=True,
        behavior_preservation="SPRING_SLICE_VERIFIED",
        summary=(
            "Spring Boot 컨트롤러/서비스의 @Autowired 필드 주입을 불변 생성자 주입으로 기계적 "
            "치환하고 비대 웹 컨트롤러에서 도메인 유스케이스와 영속성 경계를 분리합니다."
        ),
        trigger_signals=("SPRING_DI_OR_BOUNDARY", "LONG_FILE", "DEEP_NESTING"),
        recommended_tools=("openrewrite", "spotless", "junit5", "gradle"),
        verification_gates=(
            "Gradle/Maven 컴파일 및 Spring Slice/ArchUnit 테스트 통과",
            "HTTP/gRPC 계약 스키마 하위 호환 유지",
        ),
        references=("Spring Framework Reference", "toy-project/settlebook", "pg-orm-boundary-lab"),
    ),
    # Tier 3: PostgreSQL-Only Table/Schema Refactorings (PG-01..PG-10 + Flyway/Alembic)
    StrategySpec(
        id="DB-01",
        name="PostgreSQL 락-안전 DDL 정적 가드 도입 (PG-01~PG-10 · lock_timeout · CONCURRENTLY · squawk)",
        tier="database",
        languages=("sql-database", "python"),
        requires_tests=False,
        behavior_preservation="DDL_LOCK_SAFE",
        summary=(
            "PostgreSQL Flyway·Alembic 마이그레이션 선두에 lock_timeout/statement_timeout을 강제하고 "
            "비동시 인덱스, 트랜잭션 내 CONCURRENTLY, 변동 기본값, 미인덱스 외래 키를 정적 차단합니다."
        ),
        trigger_signals=("DB_MISSING_LOCK_TIMEOUT", "DB_UNSAFE_DDL"),
        recommended_tools=("squawk", "sqlfluff", "flyway", "alembic", "psql"),
        verification_gates=(
            "PG-01~PG-10 정적 위반 0건 및 squawk·sqlfluff lint 통과",
            "로컬 테스트 PostgreSQL verify --pg-dsn 기준 relfilenode 재작성 0건",
        ),
        references=(
            "PostgreSQL Explicit Locking & Online DDL",
            "references/doctree/database-table-refactoring.md",
            "references/doctree/rdb-refactoring-case-studies.md",
        ),
    ),
    StrategySpec(
        id="DB-02",
        name="PostgreSQL Expand-Migrate-Contract 3-릴리스 무중단 테이블·컬럼 리팩토링",
        tier="database",
        languages=("sql-database", "python"),
        requires_tests=True,
        behavior_preservation="ZERO_DOWNTIME_TRANSITION",
        summary=(
            "PostgreSQL 컬럼 이름 변경(RENAME), 타입 변경(재작성 유발 TYPE), 삭제(DROP)를 "
            "pg-plan 3-릴리스 청사진(Expand -> 기본 키 청크 백필 + 이중 쓰기 -> Contract)으로 분해합니다."
        ),
        trigger_signals=("DB_UNSAFE_DDL", "DB_DESTRUCTIVE_ALTER"),
        recommended_tools=("pgroll", "pg_repack", "flyway", "alembic", "squawk", "psql"),
        verification_gates=(
            "구·신 애플리케이션 SQL 과도기 이중 호환 실측 통과(PG-VERIFY-03/04)",
            "백필 전후 행 수·IS DISTINCT FROM 불일치 0건 및 relfilenode 재작성 0건",
        ),
        references=(
            "Refactoring Databases (ISBN 9780321293534)",
            "GitLab 3-Release Zero-Downtime PostgreSQL Migrations",
            "references/doctree/rdb-refactoring-case-studies.md",
        ),
    ),
    StrategySpec(
        id="DB-03",
        name="PostgreSQL 데이터 품질·참조 무결성 비차단 강화 (NOT VALID -> VALIDATE CONSTRAINT)",
        tier="database",
        languages=("sql-database", "python"),
        requires_tests=True,
        behavior_preservation="CONSTRAINT_PHASED",
        summary=(
            "PostgreSQL NOT NULL·CHECK·FOREIGN KEY 제약을 직접 전 테이블 스캔 락 대신 "
            "외래 키 인덱스 선행(CONCURRENTLY) + ADD CONSTRAINT NOT VALID -> VALIDATE CONSTRAINT로 강화합니다."
        ),
        trigger_signals=("DB_UNSAFE_DDL", "DB_CONSTRAINT_RISK"),
        recommended_tools=("squawk", "pgroll", "flyway", "alembic", "psql"),
        verification_gates=(
            "제약 위반 및 고아 레코드 0건 사전 계측",
            "VALIDATE CONSTRAINT 완료 및 외래 키 참조 컬럼 인덱스 존재 확인",
        ),
        references=(
            "Refactoring Databases (ISBN 9780321293534)",
            "PostgreSQL Explicit Locking & Online DDL",
            "references/doctree/database-table-refactoring.md",
        ),
    ),
    StrategySpec(
        id="DB-04",
        name="PostgreSQL 쿼리 안티패턴 및 정규화 기계적 치환",
        tier="database",
        languages=("sql-database",),
        requires_tests=True,
        behavior_preservation="QUERY_RESULT_EQUIVALENT",
        summary=(
            "SELECT * 확장, 쉼표 구분 목록(Jaywalking)의 교차 테이블 분리, 선행 와일드카드 LIKE 등 "
            "PostgreSQL 쿼리 안티패턴을 결정론적 SQL과 정규화 구조로 리팩토링합니다."
        ),
        trigger_signals=("DB_SQL_ANTIPATTERN", "SQL_FILE_PRESENT"),
        recommended_tools=("sqlfluff", "squawk", "flyway", "psql"),
        verification_gates=(
            "동일 테스트 픽스처 대상 PostgreSQL 쿼리 결과 집합 100% 일치",
            "sqlfluff 린트 및 EXPLAIN 실행 계획 회귀 없음 확인",
        ),
        references=(
            "SQL AntiPatterns (ISBN 9788966260041)",
            "SQL Cookbook (ISBN 9791162245125)",
            "ISO/IEC 9075 SQL",
        ),
    ),
)


def strategy_map() -> dict[str, StrategySpec]:
    """Return deterministic mapping of strategy ID to StrategySpec."""
    return {spec.id: spec for spec in STRATEGIES}


def list_strategies(
    *,
    language: str | None = None,
    tier: str | None = None,
) -> list[StrategySpec]:
    """Filter canonical strategies deterministically by language and/or tier."""
    results: list[StrategySpec] = []
    for spec in STRATEGIES:
        if language and language not in spec.languages:
            continue
        if tier and spec.tier != tier:
            continue
        results.append(spec)
    return results
