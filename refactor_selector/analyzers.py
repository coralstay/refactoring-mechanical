# ---
# title: refactor-selector-analyzers
# description: 13개 언어군(Python·FastAPI·Alembic·C·C++·Java·Kotlin·Spring·JS·TS·React·Next·HTML/CSS·C#/Blazor·Swift·SQL·Shell·IaC) 정적 신호 및 프레임워크 분석기
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 13개 언어군과 8개 프레임워크(React·Next.js·FastAPI·Blazor·Spring Boot·SwiftPM·Alembic·HTML/CSS)의 정적 리팩토링 신호 분석을 스캐너 파일 순회 로직과 분리해 모듈 응집도와 아키텍처 적합성(FF-01~FF-05)을 유지한다.
# [동작] 입력: 상대 경로, 언어 ID, 텍스트, 줄 수 → 처리: Python AST·FastAPI·Alembic 분석, C/C++/Java/Kotlin/Spring/JS/TS/React/Next/C#/Blazor/Swift/HTML/CSS/Shell/IaC/SQL 패턴 분석 및 매니페스트 프레임워크 탐지 → 출력: FileSignal 목록 및 프레임워크·DB 메타데이터.
# [확인] tests/test_scanner_and_advisor.py 및 arch-fitness.py --strict 통과로 검증한다.
# [한계] Python 외 언어는 외부 컴파일러 없이 표준 라이브러리 정규식·토큰 휴리스틱으로 계측하므로 정밀 타입·심볼 해석은 각 언어별 전용 정적 도구에 위임한다.

"""Language- and framework-specific deterministic static analyzers."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from refactor_selector.models import FileSignal

_LONG_FILE_LINES = 400
_LONG_SHELL_LINES = 250
_LARGE_FUNC_LINES = 50
_LONG_PARAM_COUNT = 6
_DEEP_NESTING_LIMIT = 4
_HIGH_BRANCH_LIMIT = 8

_SQL_DESTRUCTIVE_RE = re.compile(
    r"\bALTER\s+TABLE\b[^;]*?\b(RENAME\s+COLUMN|RENAME\s+TO|DROP\s+COLUMN|ALTER\s+COLUMN\b[^;]*?\bTYPE)\b",
    re.IGNORECASE | re.DOTALL,
)
_SQL_ADD_NOT_NULL_RE = re.compile(
    r"\bALTER\s+TABLE\b[^;]*?\bADD\s+(?:COLUMN\s+)?\w+[^;]*?\bNOT\s+NULL\b",
    re.IGNORECASE | re.DOTALL,
)
_SQL_CREATE_INDEX_RE = re.compile(
    r"\bCREATE\s+(?:UNIQUE\s+)?INDEX\b(?!\s+CONCURRENTLY\b)",
    re.IGNORECASE,
)
_SQL_CONSTRAINT_RE = re.compile(
    r"\bALTER\s+TABLE\b[^;]*?\bADD\s+CONSTRAINT\b[^;]*?\b(FOREIGN\s+KEY|CHECK)\b",
    re.IGNORECASE | re.DOTALL,
)
_SQL_SET_NOT_NULL_RE = re.compile(
    r"\bALTER\s+TABLE\b[^;]*?\bSET\s+NOT\s+NULL\b",
    re.IGNORECASE | re.DOTALL,
)
_SQL_SELECT_STAR_RE = re.compile(r"\bSELECT\s+\*\s+FROM\b", re.IGNORECASE)
_SQL_LEADING_WILDCARD_RE = re.compile(r"\bLIKE\s+'%[^']*'", re.IGNORECASE)
_SQL_LOCK_TIMEOUT_RE = re.compile(r"\block_timeout\b", re.IGNORECASE)
_SQL_DDL_PRESENT_RE = re.compile(r"\b(ALTER\s+TABLE|CREATE\s+(?:UNIQUE\s+)?INDEX)\b", re.IGNORECASE)

_ALEMBIC_DESTRUCTIVE_RE = re.compile(r"\bop\.(drop_column|alter_column|rename_table|drop_table)\s*\(")
_ALEMBIC_INDEX_RE = re.compile(r"\bop\.create_index\s*\([^)]*\)")
_ALEMBIC_CONSTRAINT_RE = re.compile(r"\bop\.(create_foreign_key|create_check_constraint)\s*\(")

_CPP_RAW_RE = re.compile(r"\b(malloc|calloc|realloc|free|delete)\s*(\(|\[|\s)")
_CPP_MACRO_CONST_RE = re.compile(r"^\s*#define\s+[A-Z][A-Z0-9_]*\s+[0-9\"']", re.MULTILINE)
_JVM_LEGACY_RE = re.compile(r"\b(Vector|Hashtable|StringBuffer)\b")
_SPRING_AUTOWIRED_FIELD_RE = re.compile(r"@Autowired\s+(?:private|protected)?\s+[A-Za-z0-9_<>, ]+\s+\w+\s*;")
_SPRING_MARKER_RE = re.compile(r"@(SpringBootApplication|RestController|Controller|Service)\b")
_TS_LOOSE_RE = re.compile(r"(:\s*any\b|\bvar\s+[A-Za-z_$]|[^=!<>]==[^=])")
_REACT_DANGEROUS_RE = re.compile(r"\bdangerouslySetInnerHTML\b")
_REACT_USE_EFFECT_RE = re.compile(r"\buseEffect\s*\(")
_REACT_USE_CLIENT_RE = re.compile(r"""^\s*['"]use client['"]""", re.MULTILINE)
_HTML_INLINE_STYLE_RE = re.compile(r"""\bstyle\s*=\s*["'][^"']+["']""", re.IGNORECASE)
_CSS_IMPORTANT_RE = re.compile(r"!important\b", re.IGNORECASE)
_BLAZOR_CODE_BLOCK_RE = re.compile(r"@code\s*\{")
_BLAZOR_DIRECT_HTTP_RE = re.compile(r"@inject\s+HttpClient\b")
_SWIFT_UNSAFE_RE = re.compile(r"(\bas!|\btry!|@unchecked\s+Sendable)")
_FASTAPI_IMPORT_RE = re.compile(r"\b(?:from\s+fastapi\s+import|import\s+fastapi|APIRouter\b)")
_FASTAPI_BLOCKING_RE = re.compile(r"\b(time\.sleep|requests\.(?:get|post|put|delete|patch))\s*\(")
_SHELL_STRICT_RE = re.compile(r"^\s*set\s+-[a-zA-Z]*e", re.MULTILINE)
_SHELL_BACKTICK_RE = re.compile(r"`[^`]+`")
_IAC_LATEST_RE = re.compile(r"image:\s*[^\s]+:latest\b")


_MANIFEST_TOKEN_RULES: tuple[tuple[tuple[str, ...], str, tuple[str, ...]], ...] = (
    (("package.json",), '"react"', ("react",)),
    (("package.json",), '"next"', ("nextjs", "react")),
    (("pyproject.toml", "requirements.txt"), "fastapi", ("fastapi",)),
    (("pyproject.toml", "requirements.txt"), "alembic", ("alembic-sqlalchemy",)),
    (("pyproject.toml", "requirements.txt"), "sqlalchemy", ("alembic-sqlalchemy",)),
    (("build.gradle", "build.gradle.kts", "pom.xml"), "spring-boot", ("spring-boot",)),
    (("build.gradle", "build.gradle.kts", "pom.xml"), "org.springframework.boot", ("spring-boot",)),
)


def detect_frameworks_from_manifest(filename: str, rel_path: str, text: str) -> set[str]:
    """Detect frameworks from repository manifests and build descriptors."""
    found: set[str] = set()
    lowered_name = filename.lower()
    lowered_text = text.lower()

    if lowered_name.startswith("next.config."):
        found.update({"nextjs", "react"})
    elif lowered_name == "alembic.ini":
        found.add("alembic-sqlalchemy")
    elif lowered_name == "package.swift":
        found.add("swift-spm")
    elif lowered_name.endswith(".csproj") and (
        "blazor" in lowered_text or "microsoft.net.sdk.web" in lowered_text
    ):
        found.add("blazor")

    for names, token, frameworks in _MANIFEST_TOKEN_RULES:
        if lowered_name in names and token in lowered_text:
            found.update(frameworks)

    if "alembic/versions/" in rel_path.lower():
        found.add("alembic-sqlalchemy")
    return found


def _max_python_nesting(node: ast.AST, depth: int = 0) -> int:
    nesting_types = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith, ast.Try)
    best = depth
    for child in ast.iter_child_nodes(node):
        next_depth = depth + 1 if isinstance(child, nesting_types) else depth
        child_best = _max_python_nesting(child, next_depth)
        if child_best > best:
            best = child_best
    return best


def _collect_used_python_names(tree: ast.Module) -> set[str]:
    used_names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            used_names.add(node.id)
        elif isinstance(node, ast.Attribute):
            used_names.add(node.attr)
    return used_names


def _collect_bound_import_names(tree: ast.Module) -> list[str]:
    bound_names: list[str] = []
    for stmt in tree.body:
        if isinstance(stmt, ast.Import):
            bound_names.extend(alias.asname or alias.name.split(".")[0] for alias in stmt.names)
        elif isinstance(stmt, ast.ImportFrom) and stmt.module != "__future__":
            bound_names.extend(alias.asname or alias.name for alias in stmt.names if alias.name != "*")
    return bound_names


def _collect_unused_python_imports(tree: ast.Module, rel_path: str) -> list[str]:
    if Path(rel_path).name == "__init__.py":
        return []
    used_names = _collect_used_python_names(tree)
    bound_names = _collect_bound_import_names(tree)
    return sorted(
        name for name in bound_names if name not in used_names and not name.startswith("_")
    )


def _analyze_python_function(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    rel_path: str,
    line_count: int,
) -> list[FileSignal]:
    signals: list[FileSignal] = []
    start = getattr(node, "lineno", 0)
    end = getattr(node, "end_lineno", start)
    span = max(0, end - start + 1)
    if span >= _LARGE_FUNC_LINES:
        signals.append(
            FileSignal(
                rel_path, "python", "LARGE_FUNCTION", "MEDIUM", line_count,
                f"함수 '{node.name}' 길이 {span}줄 (임계치 {_LARGE_FUNC_LINES}줄)", span,
            )
        )
    params = [arg.arg for arg in node.args.posonlyargs + node.args.args + node.args.kwonlyargs]
    non_self = [name for name in params if name not in ("self", "cls")]
    if len(non_self) >= _LONG_PARAM_COUNT:
        signals.append(
            FileSignal(
                rel_path, "python", "LONG_PARAMETER_LIST", "LOW", line_count,
                f"함수 '{node.name}' 매개변수 {len(non_self)}개 (임계치 {_LONG_PARAM_COUNT}개)",
                len(non_self),
            )
        )
    nesting = _max_python_nesting(node)
    if nesting >= _DEEP_NESTING_LIMIT:
        signals.append(
            FileSignal(
                rel_path, "python", "DEEP_NESTING", "MEDIUM", line_count,
                f"함수 '{node.name}' 제어 흐름 중첩 깊이 {nesting}", nesting,
            )
        )
    branches = sum(1 for sub in ast.walk(node) if isinstance(sub, ast.If))
    if branches >= _HIGH_BRANCH_LIMIT:
        signals.append(
            FileSignal(
                rel_path, "python", "HIGH_BRANCH_DENSITY", "MEDIUM", line_count,
                f"함수 '{node.name}' 조건 분기 {branches}개", branches,
            )
        )
    return signals


def analyze_alembic_python_file(
    rel_path: str,
    text: str,
    line_count: int,
) -> tuple[list[FileSignal], set[str], bool]:
    """Detect lock-risky DDL operations inside Python Alembic migration files."""
    signals: list[FileSignal] = []
    patterns: set[str] = set()
    unsafe_ddl = False

    if _ALEMBIC_DESTRUCTIVE_RE.search(text):
        unsafe_ddl = True
        patterns.add("ALEMBIC_DESTRUCTIVE_ALTER")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_DESTRUCTIVE_ALTER", "HIGH", line_count,
                "Alembic 파괴적 스키마 연산(drop_column/alter_column/rename_table) 탐지", 1,
            )
        )
    for match in _ALEMBIC_INDEX_RE.finditer(text):
        if "postgresql_concurrently=True" not in match.group(0):
            unsafe_ddl = True
            patterns.add("ALEMBIC_NON_CONCURRENT_INDEX")
            signals.append(
                FileSignal(
                    rel_path, "sql-database", "DB_UNSAFE_DDL", "MEDIUM", line_count,
                    "Alembic op.create_index에 postgresql_concurrently=True 미지정", 1,
                )
            )
            break
    if _ALEMBIC_CONSTRAINT_RE.search(text):
        unsafe_ddl = True
        patterns.add("ALEMBIC_CONSTRAINT_RISK")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_CONSTRAINT_RISK", "MEDIUM", line_count,
                "Alembic 외래 키/체크 제약 추가 탐지 (NOT VALID 단계적 적용 검토 필요)", 1,
            )
        )
    return signals, patterns, unsafe_ddl


def analyze_python_file(rel_path: str, text: str, line_count: int) -> tuple[list[FileSignal], set[str]]:
    """Analyze Python AST plus FastAPI route patterns."""
    signals: list[FileSignal] = []
    frameworks: set[str] = set()

    if line_count > _LONG_FILE_LINES:
        signals.append(
            FileSignal(
                rel_path, "python", "LONG_FILE", "MEDIUM", line_count,
                f"Python 파일 길이 {line_count}줄 (임계치 {_LONG_FILE_LINES}줄 초과)", line_count,
            )
        )
    if _FASTAPI_IMPORT_RE.search(text):
        frameworks.add("fastapi")
        if _FASTAPI_BLOCKING_RE.search(text) or line_count > 220:
            signals.append(
                FileSignal(
                    rel_path, "python", "FASTAPI_FAT_ROUTE", "MEDIUM", line_count,
                    "FastAPI 라우트 모듈 비대화 또는 동기 블로킹 호출 탐지 (서비스 계층 분리 권장)", 1,
                )
            )

    try:
        tree = ast.parse(text, filename=rel_path)
    except SyntaxError:
        return signals, frameworks

    unused_imports = _collect_unused_python_imports(tree, rel_path)
    if unused_imports:
        signals.append(
            FileSignal(
                rel_path, "python", "DEAD_OR_UNUSED_CODE", "LOW", line_count,
                f"미사용 임포트 추정 {len(unused_imports)}건: {', '.join(unused_imports[:5])}",
                len(unused_imports),
            )
        )
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            signals.extend(_analyze_python_function(node, rel_path, line_count))
    return signals, frameworks


def _max_brace_depth(text: str) -> int:
    depth = 0
    best = 0
    for ch in text:
        if ch == "{":
            depth += 1
            best = max(best, depth)
        elif ch == "}":
            depth = max(0, depth - 1)
    return best


def _analyze_jvm_signals(
    rel_path: str,
    lang: str,
    text: str,
    line_count: int,
) -> tuple[list[FileSignal], set[str]]:
    signals: list[FileSignal] = []
    frameworks: set[str] = set()
    legacy_hits = len(_JVM_LEGACY_RE.findall(text))
    if legacy_hits > 0:
        signals.append(
            FileSignal(
                rel_path, lang, "JVM_LEGACY_PATTERN", "LOW", line_count,
                f"레거시 컬렉션/동기화 타입 {legacy_hits}건 탐지", legacy_hits,
            )
        )
    if _SPRING_MARKER_RE.search(text):
        frameworks.add("spring-boot")
    autowired_hits = len(_SPRING_AUTOWIRED_FIELD_RE.findall(text))
    if autowired_hits > 0:
        frameworks.add("spring-boot")
        signals.append(
            FileSignal(
                rel_path, lang, "SPRING_DI_OR_BOUNDARY", "MEDIUM", line_count,
                f"@Autowired 필드 주입 {autowired_hits}건 탐지 (생성자 주입 치환 권장)", autowired_hits,
            )
        )
    return signals, frameworks


def _detect_react_next_frameworks(rel_path: str, text: str) -> set[str]:
    frameworks: set[str] = set()
    if rel_path.endswith((".tsx", ".jsx")) or "from 'react'" in text or 'from "react"' in text:
        frameworks.add("react")
    if _REACT_USE_CLIENT_RE.search(text) or "from 'next/" in text or 'from "next/' in text:
        frameworks.update({"react", "nextjs"})
    return frameworks


def _analyze_js_ts_signals(
    rel_path: str,
    lang: str,
    text: str,
    line_count: int,
) -> tuple[list[FileSignal], set[str]]:
    signals: list[FileSignal] = []
    frameworks = _detect_react_next_frameworks(rel_path, text)
    loose_hits = len(_TS_LOOSE_RE.findall(text))
    if loose_hits > 0:
        signals.append(
            FileSignal(
                rel_path, lang, "TS_LOOSE_TYPE_OR_VAR", "MEDIUM", line_count,
                f"any 타입 · var 선언 · 느슨한 동등 비교 {loose_hits}건 탐지", loose_hits,
            )
        )
    react_issues: list[str] = []
    if _REACT_DANGEROUS_RE.search(text):
        react_issues.append("dangerouslySetInnerHTML 사용")
    if len(_REACT_USE_EFFECT_RE.findall(text)) >= 3:
        react_issues.append("useEffect 3건 이상 혼재")
    if _REACT_USE_CLIENT_RE.search(text) and line_count > 180:
        react_issues.append("'use client' 경계 컴포넌트 180줄 초과")
    if react_issues:
        signals.append(
            FileSignal(
                rel_path, lang, "REACT_NEXT_PATTERN", "MEDIUM", line_count,
                ", ".join(react_issues), len(react_issues),
            )
        )
    return signals, frameworks


def _analyze_blazor_and_swift_signals(
    rel_path: str,
    lang: str,
    text: str,
    line_count: int,
) -> tuple[list[FileSignal], set[str]]:
    signals: list[FileSignal] = []
    frameworks: set[str] = set()
    if lang == "csharp-blazor":
        if rel_path.endswith(".razor"):
            frameworks.add("blazor")
            code_match = _BLAZOR_CODE_BLOCK_RE.search(text)
            code_lines = text[code_match.start() :].count("\n") if code_match else 0
            if code_lines >= 45 or _BLAZOR_DIRECT_HTTP_RE.search(text):
                signals.append(
                    FileSignal(
                        rel_path, lang, "BLAZOR_CODE_BEHIND_NEEDED", "MEDIUM", line_count,
                        f"Blazor .razor 컴포넌트 내 @code({code_lines}줄) 또는 직접 HttpClient 주입 탐지",
                        max(1, code_lines),
                    )
                )
        return signals, frameworks

    if lang == "swift":
        unsafe_hits = len(_SWIFT_UNSAFE_RE.findall(text))
        if unsafe_hits > 0:
            signals.append(
                FileSignal(
                    rel_path, lang, "SWIFT_UNSAFE_OR_CONCURRENCY", "MEDIUM", line_count,
                    f"Swift 강제 언래핑(as!/try!) 또는 @unchecked Sendable {unsafe_hits}건 탐지",
                    unsafe_hits,
                )
            )
    return signals, frameworks


def analyze_brace_language(
    rel_path: str,
    lang: str,
    text: str,
    line_count: int,
) -> tuple[list[FileSignal], set[str]]:
    """Analyze brace-delimited languages (C, C++, Java, Kotlin, JS, TS, C#/Blazor, Swift)."""
    signals: list[FileSignal] = []
    frameworks: set[str] = set()
    if line_count > _LONG_FILE_LINES:
        signals.append(
            FileSignal(
                rel_path, lang, "LONG_FILE", "MEDIUM", line_count,
                f"{lang} 파일 길이 {line_count}줄 (임계치 {_LONG_FILE_LINES}줄 초과)", line_count,
            )
        )
    brace_depth = _max_brace_depth(text)
    if brace_depth >= 6:
        signals.append(
            FileSignal(
                rel_path, lang, "DEEP_NESTING", "MEDIUM", line_count,
                f"블록 중첩 깊이 {brace_depth}", brace_depth,
            )
        )
    if lang in ("c", "cpp"):
        hits = len(_CPP_RAW_RE.findall(text)) + len(_CPP_MACRO_CONST_RE.findall(text))
        if hits > 0:
            signals.append(
                FileSignal(
                    rel_path, lang, "CPP_RAW_MEMORY_OR_MACRO", "MEDIUM", line_count,
                    f"원시 메모리 연산 또는 매크로 상수 {hits}건 탐지", hits,
                )
            )
    elif lang in ("java", "kotlin"):
        extra_sigs, extra_fw = _analyze_jvm_signals(rel_path, lang, text, line_count)
        signals.extend(extra_sigs)
        frameworks.update(extra_fw)
    elif lang in ("javascript", "typescript"):
        extra_sigs, extra_fw = _analyze_js_ts_signals(rel_path, lang, text, line_count)
        signals.extend(extra_sigs)
        frameworks.update(extra_fw)
    elif lang in ("csharp-blazor", "swift"):
        extra_sigs, extra_fw = _analyze_blazor_and_swift_signals(rel_path, lang, text, line_count)
        signals.extend(extra_sigs)
        frameworks.update(extra_fw)
    return signals, frameworks


def analyze_html_css_file(rel_path: str, text: str, line_count: int) -> tuple[list[FileSignal], set[str]]:
    """Analyze HTML and CSS/SCSS files for inline styles, !important abuse, and size."""
    signals: list[FileSignal] = []
    frameworks = {"frontend-static"}
    if line_count > _LONG_FILE_LINES:
        signals.append(
            FileSignal(
                rel_path, "html-css", "LONG_FILE", "LOW", line_count,
                f"프론트엔드 마크업/스타일 길이 {line_count}줄", line_count,
            )
        )
    important_hits = len(_CSS_IMPORTANT_RE.findall(text))
    inline_hits = len(_HTML_INLINE_STYLE_RE.findall(text))
    issues: list[str] = []
    if important_hits >= 2:
        issues.append(f"CSS !important {important_hits}건")
    if inline_hits >= 3:
        issues.append(f"HTML 인라인 style 속성 {inline_hits}건")
    if issues:
        signals.append(
            FileSignal(
                rel_path, "html-css", "HTML_CSS_SMELL", "LOW", line_count,
                ", ".join(issues), important_hits + inline_hits,
            )
        )
    return signals, frameworks


def analyze_shell_file(rel_path: str, text: str, line_count: int) -> list[FileSignal]:
    """Analyze POSIX shell scripts for strict mode omissions and legacy syntax."""
    signals: list[FileSignal] = []
    if line_count > _LONG_SHELL_LINES:
        signals.append(
            FileSignal(
                rel_path, "shell", "LONG_FILE", "MEDIUM", line_count,
                f"셸 스크립트 길이 {line_count}줄 (임계치 {_LONG_SHELL_LINES}줄 초과)", line_count,
            )
        )
    issues: list[str] = []
    if not _SHELL_STRICT_RE.search(text):
        issues.append("set -e/pipefail 미선언")
    if _SHELL_BACKTICK_RE.search(text):
        issues.append("레거시 백틱 명령 치환 사용")
    if issues:
        signals.append(
            FileSignal(
                rel_path, "shell", "SHELL_UNSAFE_PATTERN", "MEDIUM", line_count,
                ", ".join(issues), len(issues),
            )
        )
    return signals


def analyze_iac_file(rel_path: str, text: str, line_count: int) -> list[FileSignal]:
    """Analyze Terraform HCL, Dockerfile, and Kubernetes/CI YAML files."""
    signals: list[FileSignal] = []
    if line_count > _LONG_FILE_LINES:
        signals.append(
            FileSignal(
                rel_path, "iac-config", "LONG_FILE", "LOW", line_count,
                f"인프라 설정 파일 길이 {line_count}줄", line_count,
            )
        )
    if _IAC_LATEST_RE.search(text):
        signals.append(
            FileSignal(
                rel_path, "iac-config", "IAC_UNLINTED", "MEDIUM", line_count,
                "미고정 :latest 컨테이너 이미지 태그 탐지", 1,
            )
        )
    return signals


def _detect_sql_engines(text: str) -> set[str]:
    found: set[str] = set()
    upper = text.upper()
    if any(tok in upper for tok in ("CONCURRENTLY", "JSONB", "SERIAL", "LOCK_TIMEOUT", "NOT VALID")):
        found.add("postgresql")
    if any(tok in upper for tok in ("INNODB", "AUTO_INCREMENT", "ALGORITHM=INSTANT", "ALGORITHM=INPLACE")):
        found.add("mysql")
    if "PRAGMA " in upper or "AUTOINCREMENT" in upper:
        found.add("sqlite")
    if "VARCHAR2" in upper or "DBMS_REDEFINITION" in upper:
        found.add("oracle")
    return found


def _collect_sql_ddl_signals(
    rel_path: str,
    text: str,
    line_count: int,
) -> tuple[list[FileSignal], set[str], bool]:
    signals: list[FileSignal] = []
    patterns: set[str] = set()
    unsafe_ddl = False
    upper = text.upper()

    if _SQL_DESTRUCTIVE_RE.search(text):
        unsafe_ddl = True
        patterns.add("DESTRUCTIVE_ALTER_TABLE")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_DESTRUCTIVE_ALTER", "HIGH", line_count,
                "직접 RENAME/DROP COLUMN 또는 컬럼 타입 변경 탐지 (Expand-Migrate-Contract 필요)", 1,
            )
        )
    if _SQL_ADD_NOT_NULL_RE.search(text) and "DEFAULT" not in upper:
        unsafe_ddl = True
        patterns.add("ADD_NOT_NULL_WITHOUT_DEFAULT")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_UNSAFE_DDL", "HIGH", line_count,
                "기본값 없는 NOT NULL 컬럼 추가 탐지 (테이블 락·기존 행 충돌 위험)", 1,
            )
        )
    if _SQL_CREATE_INDEX_RE.search(text):
        unsafe_ddl = True
        patterns.add("NON_CONCURRENT_INDEX")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_UNSAFE_DDL", "MEDIUM", line_count,
                "비동시 CREATE INDEX 탐지 (PostgreSQL은 CONCURRENTLY, MySQL은 LOCK=NONE 검토 필요)", 1,
            )
        )
    if (_SQL_CONSTRAINT_RE.search(text) and "NOT VALID" not in upper) or _SQL_SET_NOT_NULL_RE.search(text):
        unsafe_ddl = True
        patterns.add("BLOCKING_CONSTRAINT_VALIDATION")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_CONSTRAINT_RISK", "HIGH", line_count,
                "NOT VALID 분리 없는 제약 추가 또는 직접 SET NOT NULL 탐지", 1,
            )
        )
    return signals, patterns, unsafe_ddl


def analyze_sql_file(
    rel_path: str,
    text: str,
    line_count: int,
) -> tuple[list[FileSignal], set[str], set[str], bool, bool, bool]:
    """Analyze SQL scripts for lock-unsafe DDL, missing lock_timeout, and query antipatterns."""
    signals, patterns, unsafe_ddl = _collect_sql_ddl_signals(rel_path, text, line_count)
    engines = _detect_sql_engines(text)
    missing_lock_timeout = False
    has_antipattern = False

    if _SQL_DDL_PRESENT_RE.search(text) and not _SQL_LOCK_TIMEOUT_RE.search(text):
        missing_lock_timeout = True
        patterns.add("MISSING_LOCK_TIMEOUT")
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_MISSING_LOCK_TIMEOUT", "MEDIUM", line_count,
                "DDL 스크립트 내 lock_timeout 미선언 (락 대기열 확산 위험)", 1,
            )
        )
    if _SQL_SELECT_STAR_RE.search(text) or _SQL_LEADING_WILDCARD_RE.search(text):
        has_antipattern = True
        signals.append(
            FileSignal(
                rel_path, "sql-database", "DB_SQL_ANTIPATTERN", "LOW", line_count,
                "SELECT * 또는 선행 와일드카드 LIKE '%...' 안티패턴 탐지", 1,
            )
        )
    return signals, patterns, engines, unsafe_ddl, missing_lock_timeout, has_antipattern
