# ---
# title: refactor-selector-catalog
# description: 독트리(freeride) 전수 9개 언어군 및 데이터베이스 테이블 리팩토링 정본 기반 기계적 리팩토링 전략 단일 정본 카탈로그
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 언어별·계층별 기계적 리팩토링 전략과 사전 안전 조건·연계 검증 게이트·독트리 문헌 출처를 코드 내 결정론적 단일 정본으로 고정한다.
# [동작] 9개 언어군(python, c, cpp, java, kotlin, javascript-typescript, sql-database, shell, iac-config) 확장자 매핑과 20종 기계적 리팩토링 전략(SAFE/HYG/STR/DB)을 조회·필터링한다.
# [확인] tests/test_catalog_and_selector.py에서 전략 ID 유일성, 9개 언어군 커버리지, 데이터베이스 테이블 리팩토링 전략 존재를 검증한다.
# [한계] 카탈로그는 행위 보존이 검증 가능한 기계적 전략만 수록하며 비즈니스 도메인 재설계 전략은 의도적으로 제외한다.

"""Canonical catalog of languages and mechanical refactoring strategies derived from freeride."""

from __future__ import annotations

from refactor_selector.models import StrategySpec

SUPPORTED_LANGUAGES: tuple[str, ...] = (
    "python",
    "c",
    "cpp",
    "java",
    "kotlin",
    "javascript-typescript",
    "sql-database",
    "shell",
    "iac-config",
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
    ".ts": "javascript-typescript",
    ".tsx": "javascript-typescript",
    ".js": "javascript-typescript",
    ".jsx": "javascript-typescript",
    ".mjs": "javascript-typescript",
    ".cjs": "javascript-typescript",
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
        "display_name": "Python",
        "doctree_tracks": ["handcrafted-python", "coding-style-refactoring-principles"],
        "default_tools": ["ruff", "vulture", "pytest", "unittest"],
    },
    "c": {
        "display_name": "C",
        "doctree_tracks": ["handcrafted-cpp", "networking"],
        "default_tools": ["clang-tidy", "clang-format", "cppcheck"],
    },
    "cpp": {
        "display_name": "C++",
        "doctree_tracks": ["handcrafted-cpp", "coding-style-refactoring-principles"],
        "default_tools": ["clang-tidy", "clang-format", "googletest"],
    },
    "java": {
        "display_name": "Java",
        "doctree_tracks": ["handcrafted-java", "coding-style-refactoring-principles"],
        "default_tools": ["openrewrite", "spotless", "checkstyle", "junit5"],
    },
    "kotlin": {
        "display_name": "Kotlin",
        "doctree_tracks": ["handcrafted-java"],
        "default_tools": ["ktlint", "detekt", "gradle"],
    },
    "javascript-typescript": {
        "display_name": "JavaScript / TypeScript",
        "doctree_tracks": ["handcrafted-ts", "coding-style-refactoring-principles", "databases"],
        "default_tools": ["tsc", "eslint", "biome", "jscodeshift"],
    },
    "sql-database": {
        "display_name": "SQL & Database Schema/Tables",
        "doctree_tracks": ["databases", "software-architecture"],
        "default_tools": ["sqlfluff", "squawk", "pgroll", "gh-ost", "flyway"],
    },
    "shell": {
        "display_name": "POSIX Shell / Bash",
        "doctree_tracks": ["cloud-devops", "handcrafted-cpp", "networking"],
        "default_tools": ["shellcheck", "shfmt", "bats", "shellspec"],
    },
    "iac-config": {
        "display_name": "HCL (Terraform) / YAML (Kubernetes · CI)",
        "doctree_tracks": ["cloud-devops", "software-architecture"],
        "default_tools": ["terraform", "tflint", "actionlint", "kubeconform", "checkov"],
    },
}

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
        recommended_tools=("pytest", "unittest", "junit5", "googletest", "bats"),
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
        languages=("python", "c", "cpp", "java", "kotlin", "javascript-typescript"),
        requires_tests=False,
        behavior_preservation="MINIMAL_SEAM_INJECTION",
        summary=(
            "시계·파일시스템·네트워크·전역 상태에 강결합된 모듈에 매개변수 주입 이음새(Seam)를 "
            "최소 침습으로 도입해 테스트 격리 기반을 만듭니다."
        ),
        trigger_signals=("MISSING_TEST_SAFETY", "LARGE_FUNCTION", "DEEP_NESTING"),
        recommended_tools=("ruff", "clang-tidy", "openrewrite", "tsc"),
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
            "체계와 컨테이너 기반 전/후 스키마·행 수·체크섬 검증 하네스를 선행 구축합니다."
        ),
        trigger_signals=("DB_NO_MIGRATION_TOOL", "DB_UNSAFE_DDL"),
        recommended_tools=("flyway", "pgroll", "podman", "sqlfluff"),
        verification_gates=(
            "빈 데이터베이스 대상 순방향 마이그레이션 멱등 적용 통과",
            "샘플 데이터셋 행 수 및 외래 키 무결성 검증 통과",
        ),
        references=(
            "Refactoring Databases (ISBN 9780321293534)",
            "freeride/databases/docs/database-table-refactoring.md",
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
        recommended_tools=("ruff", "clang-format", "spotless", "ktlint", "shfmt", "terraform", "sqlfluff"),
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
        languages=("python", "c", "cpp", "java", "kotlin", "javascript-typescript", "shell"),
        requires_tests=False,
        behavior_preservation="DEAD_CODE_REMOVAL",
        summary=(
            "정적 도달성 분석으로 미사용 임포트·미호출 지역 함수·도달 불가 분기를 탐지하고 "
            "제거해 인지 부하와 리팩토링 표면을 축소합니다."
        ),
        trigger_signals=("DEAD_OR_UNUSED_CODE", "LONG_FILE"),
        recommended_tools=("vulture", "ruff", "clang-tidy", "tsc", "detekt", "shellcheck"),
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
        trigger_signals=("REPO_HAS_CODE", "SHELL_UNSAFE_PATTERN", "IAC_UNLINTED"),
        recommended_tools=("ruff", "clang-tidy", "openrewrite", "eslint", "shellcheck", "tflint", "actionlint"),
        verification_gates=(
            "정적 린트 위반 건수 감소 또는 0건",
            "기존 테스트 및 컴파일 게이트 통과",
        ),
        references=("Effective Java 3e", "Fluent Python", "Efficient Linux at the Command Line"),
    ),
    # Tier 2: Structural AST Refactorings
    StrategySpec(
        id="STR-01",
        name="보호 절(Guard Clause) 전환 및 깊은 중첩 평탄화",
        tier="structural",
        languages=("python", "c", "cpp", "java", "kotlin", "javascript-typescript", "shell"),
        requires_tests=True,
        behavior_preservation="CFG_EQUIVALENT",
        summary=(
            "깊이 4단계 이상 중첩된 조건문을 조기 반환 보호 절(Guard Clause)로 기계적 치환해 "
            "제어 흐름 가독성과 분기 추적성을 높입니다."
        ),
        trigger_signals=("DEEP_NESTING", "LARGE_FUNCTION"),
        recommended_tools=("ruff", "clang-tidy", "openrewrite", "eslint"),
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
        languages=("python", "c", "cpp", "java", "kotlin", "javascript-typescript", "shell"),
        requires_tests=True,
        behavior_preservation="BEHAVIOR_PRESERVING",
        summary=(
            "길이 임계치를 초과하고 변경 빈도가 높은 긴 함수에서 응집된 하위 연산을 순수 헬퍼 "
            "함수로 추출합니다. 의미 기반 함수명 선정은 대규모 언어 모델 조언 경계에서 보강합니다."
        ),
        trigger_signals=("LARGE_FUNCTION", "HIGH_CHURN_HOTSPOT"),
        recommended_tools=("ruff", "clang-tidy", "openrewrite", "jscodeshift"),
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
        languages=("python", "c", "cpp", "java", "kotlin", "javascript-typescript"),
        requires_tests=True,
        behavior_preservation="FACADE_PRESERVING",
        summary=(
            "비대한 소스 파일(400줄 초과)을 함수형 코어와 명령형 셸 경계로 분할하고 기존 공개 "
            "진입점은 얇은 파사드(Facade)로 유지해 하위 호환을 보장합니다."
        ),
        trigger_signals=("LONG_FILE", "HIGH_CHURN_HOTSPOT"),
        recommended_tools=("arch-fitness", "ruff", "openrewrite", "tsc"),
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
        languages=("python", "c", "cpp", "java", "kotlin", "javascript-typescript"),
        requires_tests=True,
        behavior_preservation="BEHAVIOR_PRESERVING",
        summary=(
            "5개 이상의 위치 인자를 반복 전달하는 함수 시그니처를 불변 값 객체(dataclass, record, "
            "struct, interface)로 묶어 인자 순서 오용을 차단합니다."
        ),
        trigger_signals=("LONG_PARAMETER_LIST", "LARGE_FUNCTION"),
        recommended_tools=("ruff", "clang-tidy", "openrewrite", "tsc"),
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
        languages=("python", "cpp", "java", "kotlin", "javascript-typescript"),
        requires_tests=True,
        behavior_preservation="BEHAVIOR_PRESERVING",
        summary=(
            "동일 판별자에 대한 반복적인 if/elif 또는 switch 분기를 선언적 디스패치 테이블 또는 "
            "다형성 전략 인터페이스로 치환합니다."
        ),
        trigger_signals=("HIGH_BRANCH_DENSITY", "LARGE_FUNCTION"),
        recommended_tools=("ruff", "openrewrite", "tsc", "clang-tidy"),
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
        name="JavaScript/TypeScript 동적 any 축소 및 엄격 타입 경계화",
        tier="structural",
        languages=("javascript-typescript",),
        requires_tests=True,
        behavior_preservation="TYPE_CHECK_VERIFIED",
        summary=(
            "TypeScript/JavaScript 코드의 암묵적 any, 느슨한 동등 비교(==), var 선언을 "
            "unknown·판별 유니온·const/let·===로 기계적 전환합니다."
        ),
        trigger_signals=("TS_LOOSE_TYPE_OR_VAR", "LARGE_FUNCTION"),
        recommended_tools=("tsc", "eslint", "biome", "jscodeshift"),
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
    # Tier 3: SQL Query & Database Table/Schema Refactorings (from new doctree canonical doc)
    StrategySpec(
        id="DB-01",
        name="데이터베이스 락-안전 DDL 정적 가드 도입 (lock_timeout · CONCURRENTLY · squawk)",
        tier="database",
        languages=("sql-database",),
        requires_tests=False,
        behavior_preservation="DDL_LOCK_SAFE",
        summary=(
            "SQL 마이그레이션 선두에 lock_timeout/statement_timeout을 강제하고 비동시 인덱스 생성, "
            "무제한 락 대기열 유발 DDL을 squawk·sqlfluff로 정적 차단합니다."
        ),
        trigger_signals=("DB_MISSING_LOCK_TIMEOUT", "DB_UNSAFE_DDL"),
        recommended_tools=("squawk", "sqlfluff", "flyway"),
        verification_gates=(
            "squawk 락-위험 규칙 위반 0건 및 sqlfluff lint 통과",
            "스테이징 DB 드라이런 실행 시 ACCESS EXCLUSIVE 장시간 점유 없음",
        ),
        references=(
            "PostgreSQL Explicit Locking & Online DDL",
            "MySQL 8.0 InnoDB Online DDL",
            "freeride/databases/docs/database-table-refactoring.md",
        ),
    ),
    StrategySpec(
        id="DB-02",
        name="Expand-Migrate-Contract 3단계 무중단 테이블·컬럼 구조 리팩토링",
        tier="database",
        languages=("sql-database",),
        requires_tests=True,
        behavior_preservation="ZERO_DOWNTIME_TRANSITION",
        summary=(
            "컬럼 이름 변경(Rename Column), 타입 변경(Replace Column), 테이블 분할/병합(Split/Merge "
            "Table)을 직접 ALTER 대신 Expand(신구조 추가+이중쓰기) -> Migrate(배치 백필+읽기 전환) "
            "-> Contract(구구조 제거) 3단계로 분해합니다."
        ),
        trigger_signals=("DB_UNSAFE_DDL", "DB_DESTRUCTIVE_ALTER"),
        recommended_tools=("pgroll", "gh-ost", "flyway", "squawk"),
        verification_gates=(
            "구·신 애플리케이션 쿼리 과도기 이중 호환 통합 테스트 통과",
            "백필 전후 행 수·핵심 컬럼 체크섬 100% 일치 및 롤백 검증",
        ),
        references=(
            "Refactoring Databases (ISBN 9780321293534)",
            "Martin Fowler Parallel Change (Expand and Contract)",
            "freeride/databases/docs/database-table-refactoring.md",
        ),
    ),
    StrategySpec(
        id="DB-03",
        name="데이터 품질·참조 무결성 비차단 단계적 강화 (NOT VALID -> VALIDATE)",
        tier="database",
        languages=("sql-database",),
        requires_tests=True,
        behavior_preservation="CONSTRAINT_PHASED",
        summary=(
            "NOT NULL·CHECK·FOREIGN KEY 제약을 즉시 전체 테이블 스캔으로 거는 대신, 인덱스 선행 생성 "
            "및 위반 행 배치 정제 후 NOT VALID 추가 -> VALIDATE CONSTRAINT 순서로 락 차단 없이 강화합니다."
        ),
        trigger_signals=("DB_UNSAFE_DDL", "DB_CONSTRAINT_RISK"),
        recommended_tools=("squawk", "pgroll", "gh-ost", "flyway"),
        verification_gates=(
            "제약 위반 및 고아 레코드 0건 사전 계측",
            "VALIDATE CONSTRAINT 완료 및 외래 키 참조 인덱스 존재 확인",
        ),
        references=(
            "Refactoring Databases (ISBN 9780321293534)",
            "PostgreSQL Explicit Locking & Online DDL",
            "freeride/databases/docs/database-table-refactoring.md",
        ),
    ),
    StrategySpec(
        id="DB-04",
        name="SQL 안티패턴 및 쿼리·테이블 정규화 기계적 치환",
        tier="database",
        languages=("sql-database",),
        requires_tests=True,
        behavior_preservation="QUERY_RESULT_EQUIVALENT",
        summary=(
            "SELECT * 확장, 쉼표 구분 목록(Jaywalking)의 교차 테이블 분리, 인덱스 무효화 함수 래핑, "
            "비명시적 JOIN 구문을 결정론적 SQL 스타일과 정규화 구조로 리팩토링합니다."
        ),
        trigger_signals=("DB_SQL_ANTIPATTERN", "SQL_FILE_PRESENT"),
        recommended_tools=("sqlfluff", "squawk", "flyway"),
        verification_gates=(
            "동일 테스트 픽스처 대상 쿼리 결과 집합(행/컬럼/정렬) 100% 일치",
            "sqlfluff 린트 및 실행 계획(EXPLAIN) 회귀 없음 확인",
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
