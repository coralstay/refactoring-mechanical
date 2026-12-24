---
title: refactoring-mechanical 기술 스택 — 01. 무의존 Python CLI · JSON Schema · PostgreSQL 락-안전 이관 · CLI 표준
description: 'Python 3.9+ 표준 라이브러리 CLI, JSON Schema 2020-12 봉투 계약, PostgreSQL Expand-Migrate-Contract 3-릴리스 엔진, POSIX·clig.dev·AE-01~09 표준'
authors: [coralstay, ai-antigravity]
license: AGPL-3.0-only
status: draft
created_date: '2026-12-24'
updated_date: '2026-12-24'
---
<!--
[왜] 01. 무의존 Python CLI · JSON Schema · PostgreSQL 락-안전 이관 · CLI 표준 영역의 기술 근거·코드·공식 문서 참조를 고정한다.
[동작] docs/tech-stack/catalog.json에서 영역별 기술 카드를 렌더링한다.
[확인] python3 scripts/generate_tech_stack_docs.py --check 실행으로 1:1 일치를 검증한다.
[한계] 외부 문서 URL 도달 가능성은 오프라인 --check 범위 밖이다.
-->

# 01. 무의존 Python CLI · JSON Schema · PostgreSQL 락-안전 이관 · CLI 표준

> 상위 허브: [refactoring-mechanical 기술 스택 추적 허브](README.md) · 단일 정본: [`catalog.json`](catalog.json)

Python 3.9+ 표준 라이브러리 CLI, JSON Schema 2020-12 봉투 계약, PostgreSQL Expand-Migrate-Contract 3-릴리스 엔진, POSIX·clig.dev·AE-01~09 표준

---

## Python 3.9+ Standard Library (Zero-Dep CLI) (`Python 3.9+ (외부 런타임 의존성 0개)`)

- **분류**: 명령줄 엔진 런타임
- **역할**: 13개 언어군·8개 프레임워크 전략 선택, 0단계 preflight 준비도 판정 및 사후 행위 보존 게이트를 표준 라이브러리만으로 구현
- **공식 문서 루트**: [https://docs.python.org/3/library/index.html](https://docs.python.org/3/library/index.html)
- **오픈소스 · 표준 저장소**: [https://github.com/python/cpython](https://github.com/python/cpython) (`v3.12.8`)

### 1. 우리 코드 적용 지점

| 경로 | 적용 내용 |
| :--- | :--- |
| [`refactoring-mechanical.py`](../../refactoring-mechanical.py) | CLI 실행 진입점 |
| [`refactoring_mechanical`](../../refactoring_mechanical) | 전략 선택·프리플라이트·PG 엔진·게이트 모듈 패키지 |

### 2. 공식 문서 세부 절 · 동작 원리

| 주제 | 공식 문서 | 동작 원리 |
| :--- | :--- | :--- |
| Python Standard Library | [링크](https://docs.python.org/3/library/index.html) | 시스템 Python 3.9 이상에서 추가 패키지 없이 즉시 실행되는 결정론적 CLI |

---

## JSON Schema Draft 2020-12 & CLI Envelope (`Draft 2020-12 · CLI-07 · AE-01~09`)

- **분류**: 입출력 기계 계약
- **역할**: 에이전트·파이프 연동용 --json/--format ndjson 출력 봉투와 오류 복구 계약을 JSON Schema로 강제
- **공식 문서 루트**: [https://json-schema.org/draft/2020-12/json-schema-core](https://json-schema.org/draft/2020-12/json-schema-core)
- **소스 공개 경계**: `standard` (공식 표준·규격 또는 플랫폼 내장 — 공식 문서 참조)

### 1. 우리 코드 적용 지점

| 경로 | 적용 내용 |
| :--- | :--- |
| [`schemas`](../../schemas) | 출력·전략·진단 JSON Schema 계약 디렉터리 |
| [`references/cli-standards/03-unified-help-and-io-spec.md`](../../references/cli-standards/03-unified-help-and-io-spec.md) | 통합 도움말·입출력·SIGPIPE 규격 정본 |

### 2. 공식 문서 세부 절 · 동작 원리

| 주제 | 공식 문서 | 동작 원리 |
| :--- | :--- | :--- |
| JSON Schema Draft 2020-12 | [링크](https://json-schema.org/draft/2020-12/json-schema-core) | 구조화 JSON/NDJSON 출력 필드를 스키마로 고정해 파이프 오동작 차단 |

---

## PostgreSQL Lock-Safe 3-Release DDL (Expand-Migrate-Contract) (`PostgreSQL Lock Safety · Ambler-Sadalage`)

- **분류**: 데이터베이스 테이블 리팩토링 엔진
- **역할**: 테이블 재작성·장기 AccessExclusiveLock을 유발하는 위험 DDL을 차단하고 3-릴리스 확장·이관·축소 절차로 강제
- **공식 문서 루트**: [https://www.postgresql.org/docs/18/explicit-locking.html](https://www.postgresql.org/docs/18/explicit-locking.html)
- **소스 공개 경계**: `standard` (공식 표준·규격 또는 플랫폼 내장 — 공식 문서 참조)

### 1. 우리 코드 적용 지점

| 경로 | 적용 내용 |
| :--- | :--- |
| [`tests/test_pg_engine.py`](../../tests/test_pg_engine.py) | PostgreSQL 락-안전 이관 규칙 검증 테스트 |
| [`references/doctree/database-table-refactoring.md`](../../references/doctree/database-table-refactoring.md) | Ambler·Sadalage 6대 범주 및 락-안전 DDL 정본 |
| [`references/doctree/rdb-refactoring-case-studies.md`](../../references/doctree/rdb-refactoring-case-studies.md) | GitLab·Stripe·pgroll 실무 마이그레이션 사례 |

### 2. 공식 문서 세부 절 · 동작 원리

| 주제 | 공식 문서 | 동작 원리 |
| :--- | :--- | :--- |
| PostgreSQL Explicit Locking & Table Locks | [링크](https://www.postgresql.org/docs/18/explicit-locking.html) | NOT VALID 제약·CONCURRENTLY 인덱스·다단계 전환으로 무중단 스키마 변경 |

---

## POSIX.1-2024 · GNU · clig.dev · 12-Factor CLI (`CLI-01~09 · AE-01~09`)

- **분류**: 명령줄 인터페이스 표준
- **역할**: 비대화형 실행, 2단계 dry-run, 결정론적 정렬, 파이프 전용 통신(AE-09)과 표준 종료 코드 규약 준수
- **공식 문서 루트**: [https://clig.dev/](https://clig.dev/)
- **소스 공개 경계**: `standard` (공식 표준·규격 또는 플랫폼 내장 — 공식 문서 참조)

### 1. 우리 코드 적용 지점

| 경로 | 적용 내용 |
| :--- | :--- |
| [`references/cli-standards/01-canonical-cli-standards.md`](../../references/cli-standards/01-canonical-cli-standards.md) | POSIX·GNU·clig.dev·NO_COLOR·sysexits 10선 기준서 |
| [`references/cli-standards/02-agent-ergonomic-cli-spec.md`](../../references/cli-standards/02-agent-ergonomic-cli-spec.md) | 에이전트 친화 CLI 규격 AE-01~AE-09 |

### 2. 공식 문서 세부 절 · 동작 원리

| 주제 | 공식 문서 | 동작 원리 |
| :--- | :--- | :--- |
| clig.dev CLI Guidelines | [링크](https://clig.dev/) | 사람과 에이전트 모두가 예측 가능하게 호출하는 Unix 철학 CLI 계약 |
