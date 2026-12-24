---
title: refactoring-mechanical 기술 스택 · 공식 문서 · 표준·오픈소스 추적 허브
description: 'refactoring-mechanical의 Python 3.9+ 무의존 기계적 리팩토링 CLI, JSON Schema 계약, PostgreSQL 락-안전 3-릴리스 이관, 13개 언어 전략 카탈로그 및 검증 게이트 전 기술 스택 추적 지도'
authors: [coralstay, ai-antigravity]
license: AGPL-3.0-only
status: draft
created_date: '2026-12-24'
updated_date: '2026-12-24'
---
<!--
[왜] refactoring-mechanical 기술 스택을 코드·공식 문서·표준/오픈소스로 1:1 추적한다.
[동작] catalog.json에서 영역별 문서와 전체 기술 표를 결정론적으로 렌더링한다.
[확인] python3 scripts/generate_tech_stack_docs.py --check 및 python3 -m unittest scripts/test_tech_stack_docs.py -v 실행으로 검증한다.
[한계] 오프라인 정합성만 검증하며 외부 URL 응답 코드는 별도 점검 대상이다.
-->

# refactoring-mechanical 기술 스택 · 공식 문서 · 표준·오픈소스 추적 허브

이 디렉터리는 `refactoring-mechanical` 저장소에 적용된 전체 기술 스택을 **우리 코드 → 공식 문서 루트 → 공식 문서 세부 절 → 표준·오픈소스 고정 참조** 4단계로 추적하는 단일 정본 허브입니다.

- **단일 정본 데이터**: [`catalog.json`](catalog.json) (총 **7종 기술** · 공식 문서 세부 절 **7건** · 표준/오픈소스 고정 참조 **0건**)
- **자동 무결성 검증**: `python3 scripts/generate_tech_stack_docs.py --check` (로컬 경로 실존 · 움직이는 브랜치 금지 · 워크플로 커버리지 · 마크다운 일치)
- **연계 문서**: [상세 아키텍처 · 운영 가이드 (docs/GUIDE.md)](../GUIDE.md)
- **연계 문서**: [보안 · 파이프 통신 경계 (docs/security-boundary.md)](../security-boundary.md)
- **연계 문서**: [참고 규격 및 정본 출처 (references/README.md)](../../references/README.md)
- **연계 문서**: [표준 검증 리포트 (VERIFICATION.md)](../docsync/VERIFICATION.md)

---

## 1. 영역별 상세 추적 문서

| 영역 문서 | 포함 기술 수 | 다루는 범위 |
| :--- | ---: | :--- |
| [01. 무의존 Python CLI · JSON Schema · PostgreSQL 락-안전 이관 · CLI 표준](01-python-cli-and-contracts.md) | 4 | Python 3.9+ 표준 라이브러리 CLI, JSON Schema 2020-12 봉투 계약, PostgreSQL Expand-Migrate-Contract 3-릴리스 엔진, POSIX·clig.dev·AE-01~09 표준 |
| [02. 단위·계약·변이 테스트 · Ruff · 문서 일관성](02-quality-and-verification.md) | 3 | Python unittest(카탈로그·계약·변이·PG 엔진), Ruff·coverage.py, docsync v2·source-header 정합성 계층 |

---

## 2. 전체 기술 스택 한눈에 보기

| 영역 | 기술 | 버전 / 고정 기준 | 역할 요약 | 공식 문서 | 상세 추적 카드 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 01. 무의존 Python CLI · JSON Schema · PostgreSQL 락-안전 이관 · CLI 표준 | **Python 3.9+ Standard Library (Zero-Dep CLI)** | `Python 3.9+ (외부 런타임 의존성 0개)` | 13개 언어군·8개 프레임워크 전략 선택, 0단계 preflight 준비도 판정 및 사후 행위 보존 게이트를 표준 라이브러리만으로 구현 | [공식 문서](https://docs.python.org/3/library/index.html) | [상세 추적](01-python-cli-and-contracts.md#python-39-standard-library-zero-dep-cli-python-39-외부-런타임-의존성-0개) |
| 01. 무의존 Python CLI · JSON Schema · PostgreSQL 락-안전 이관 · CLI 표준 | **JSON Schema Draft 2020-12 & CLI Envelope** | `Draft 2020-12 · CLI-07 · AE-01~09` | 에이전트·파이프 연동용 --json/--format ndjson 출력 봉투와 오류 복구 계약을 JSON Schema로 강제 | [공식 문서](https://json-schema.org/draft/2020-12/json-schema-core) | [상세 추적](01-python-cli-and-contracts.md#json-schema-draft-2020-12--cli-envelope-draft-2020-12--cli-07--ae-0109) |
| 01. 무의존 Python CLI · JSON Schema · PostgreSQL 락-안전 이관 · CLI 표준 | **PostgreSQL Lock-Safe 3-Release DDL (Expand-Migrate-Contract)** | `PostgreSQL Lock Safety · Ambler-Sadalage` | 테이블 재작성·장기 AccessExclusiveLock을 유발하는 위험 DDL을 차단하고 3-릴리스 확장·이관·축소 절차로 강제 | [공식 문서](https://www.postgresql.org/docs/18/explicit-locking.html) | [상세 추적](01-python-cli-and-contracts.md#postgresql-lock-safe-3-release-ddl-expand-migrate-contract-postgresql-lock-safety--ambler-sadalage) |
| 01. 무의존 Python CLI · JSON Schema · PostgreSQL 락-안전 이관 · CLI 표준 | **POSIX.1-2024 · GNU · clig.dev · 12-Factor CLI** | `CLI-01~09 · AE-01~09` | 비대화형 실행, 2단계 dry-run, 결정론적 정렬, 파이프 전용 통신(AE-09)과 표준 종료 코드 규약 준수 | [공식 문서](https://clig.dev/) | [상세 추적](01-python-cli-and-contracts.md#posix1-2024--gnu--cligdev--12-factor-cli-cli-0109--ae-0109) |
| 02. 단위·계약·변이 테스트 · Ruff · 문서 일관성 | **Python unittest & Mutation/Fitness Gate** | `47/47 Tests · cli-audit · mut-audit` | 카탈로그·프리플라이트·PG 엔진·CLI 계약·변이/적합성 게이트 47건 회귀 테스트 실행 | [공식 문서](https://docs.python.org/3/library/unittest.html) | [상세 추적](02-quality-and-verification.md#python-unittest--mutationfitness-gate-4747-tests--cli-audit--mut-audit) |
| 02. 단위·계약·변이 테스트 · Ruff · 문서 일관성 | **Ruff & coverage.py** | `Ruff (target py39, line-length 100) · branch coverage` | Python 3.9 호환 린트·import 정렬(I)·UP/B/C4 규칙과 분기 커버리지 측정 설정 | [공식 문서](https://docs.astral.sh/ruff/) | [상세 추적](02-quality-and-verification.md#ruff--coveragepy-ruff-target-py39-line-length-100--branch-coverage) |
| 02. 단위·계약·변이 테스트 · Ruff · 문서 일관성 | **docsync v2 & source-header** | `docsync v2 · source-header` | cli_engine 문서 매트릭스·원시 unittest/gitleaks 재파싱 및 전 파일 YAML 4절 헤더 강제 | [공식 문서](https://github.com/coralstay/docsync) | [상세 추적](02-quality-and-verification.md#docsync-v2--source-header-docsync-v2--source-header) |
