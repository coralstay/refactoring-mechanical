---
title: refactoring-mechanical-docs-index
description: refactoring-mechanical 저장소의 아키텍처 가이드, 보안 경계, 명령줄 규칙 정본 미러, 도메인 스키마 전체 색인
authors: [coralstay, ai-antigravity]
license: AGPL-3.0-only
status: draft
created_date: '2026-12-20'
updated_date: '2026-12-20'
---

# refactoring-mechanical 전체 문서 색인

<!-- [왜] 저장소 루트와 docs/·references/·schemas/ 아래에 분산된 설계서, 보안 경계, 기존 CLI 규칙 미러, 도메인 스키마를 단일 색인으로 묶어 탐색 비용을 낮춘다. -->
<!-- [동작] docsync v2 cli_engine 필수 문서 역할(architecture·cli_contract·security·docs_index·verification·references)과 보조 스키마 경로를 표로 정리한다. -->
<!-- [확인] docsync check . --strict 및 source-header lint --strict . 실행으로 상대 링크 실존과 머리말 규약을 검증한다. -->
<!-- [한계] references/cli-standards/·schemas/·templates/·workspace/ 파일은 외부 정본의 읽기 전용 미러이다. -->

## 1. 핵심 문서

| 문서 역할 | 경로 | 설명 |
| :--- | :--- | :--- |
| **저장소 대문** | [`README.md`](../README.md) | 5단 요약 카드, 파이프라인 구조, 빠른 시작, 적용 경계 |
| **상세 아키텍처 · 운영 가이드** | [`docs/GUIDE.md`](GUIDE.md) | `Why · How · Verify · Limit`, 순서 강제 세션 엔진, 13개 언어군·8개 프레임워크·27종 전략 카탈로그, LLM 파이프 계약 |
| **보안 · 파이프 통신 경계** | [`docs/security-boundary.md`](security-boundary.md) | 읽기 전용 경계, `AE-09` 파이프 격리, LLM 비신뢰 출력 차단, 타 에이전트 저장소 경계 |
| **참고 규격 · CLI 정본 미러** | [`references/README.md`](../references/README.md) | 기존 CLI 표준·루브릭 12종 미러 및 독트리 다언어·DB 테이블 리팩토링 출처 |
| **독트리 리팩토링 서지·표준 카탈로그** | [`references/doctree/refactoring-corpus-catalog.md`](../references/doctree/refactoring-corpus-catalog.md) | 독트리 5대 공학 분야 100권(`ISBN-13`) 및 공개 테스트·아키텍처·스타일 표준 16종 |
| **데이터베이스 테이블 리팩토링 정본** | [`references/doctree/database-table-refactoring.md`](../references/doctree/database-table-refactoring.md) | Ambler·Sadalage 6대 범주, `Expand-Migrate-Contract`, 4대 엔진 락-안전 DDL 및 실무 사례 |
| **관계형 데이터베이스 실무 사례** | [`references/doctree/rdb-refactoring-case-studies.md`](../references/doctree/rdb-refactoring-case-studies.md) | 스키마 고정 방식 불가 근거, 데이터 마이그레이션 결합 구조, GitLab·GitHub·GoCardless/Stripe 사례 |
| **표준 검증 리포트** | [`docs/docsync/VERIFICATION.md`](docsync/VERIFICATION.md) | `docsync` 단일 사실 원장 기반 검증 요약 |
| **단일 사실 원장 (JSON)** | [`docs/docsync/facts.v1.json`](docsync/facts.v1.json) | `docsync` 오프라인 결정론 사실 원장 |

## 2. 도메인 JSON Schema (`schemas/`)

| 스키마 파일 | 대상 |
| :--- | :--- |
| [`schemas/refactor-preflight.v1.schema.json`](../schemas/refactor-preflight.v1.schema.json) | `preflight` 서브커맨드 0단계 측정·테스트 준비도 레코드 계약 |
| [`schemas/refactor-scan.v1.schema.json`](../schemas/refactor-scan.v1.schema.json) | `scan` 서브커맨드 저장소 프로파일 레코드 계약 |
| [`schemas/refactor-selection.v1.schema.json`](../schemas/refactor-selection.v1.schema.json) | `select` 서브커맨드 전략 판정 레코드 계약 |
| [`schemas/refactor-pg-plan.v1.schema.json`](../schemas/refactor-pg-plan.v1.schema.json) | `pg-plan` 서브커맨드 PostgreSQL 3-릴리스 무중단 청사진 계약 |
| [`schemas/refactor-advisor.v1.schema.json`](../schemas/refactor-advisor.v1.schema.json) | `advise` 서브커맨드 외부 대규모 언어 모델 JSON 응답 계약 |
| [`schemas/refactor-session.v1.schema.json`](../schemas/refactor-session.v1.schema.json) | `session` 순서 강제 원장(`.refactoring-mechanical/session.json`) 및 `SHA-256` 봉인 계약 |
