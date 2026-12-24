---
title: refactoring-mechanical 기술 스택 — 02. 단위·계약·변이 테스트 · Ruff · 문서 일관성
description: 'Python unittest(카탈로그·계약·변이·PG 엔진), Ruff·coverage.py, docsync v2·source-header 정합성 계층'
authors: [coralstay, ai-antigravity]
license: AGPL-3.0-only
status: draft
created_date: '2026-12-24'
updated_date: '2026-12-24'
---
<!--
[왜] 02. 단위·계약·변이 테스트 · Ruff · 문서 일관성 영역의 기술 근거·코드·공식 문서 참조를 고정한다.
[동작] docs/tech-stack/catalog.json에서 영역별 기술 카드를 렌더링한다.
[확인] python3 scripts/generate_tech_stack_docs.py --check 실행으로 1:1 일치를 검증한다.
[한계] 외부 문서 URL 도달 가능성은 오프라인 --check 범위 밖이다.
-->

# 02. 단위·계약·변이 테스트 · Ruff · 문서 일관성

> 상위 허브: [refactoring-mechanical 기술 스택 추적 허브](README.md) · 단일 정본: [`catalog.json`](catalog.json)

Python unittest(카탈로그·계약·변이·PG 엔진), Ruff·coverage.py, docsync v2·source-header 정합성 계층

---

## Python unittest & Mutation/Fitness Gate (`47/47 Tests · cli-audit · mut-audit`)

- **분류**: 단위 · 계약 · 변이 검증
- **역할**: 카탈로그·프리플라이트·PG 엔진·CLI 계약·변이/적합성 게이트 47건 회귀 테스트 실행
- **공식 문서 루트**: [https://docs.python.org/3/library/unittest.html](https://docs.python.org/3/library/unittest.html)
- **소스 공개 경계**: `standard` (공식 표준·규격 또는 플랫폼 내장 — 공식 문서 참조)

### 1. 우리 코드 적용 지점

| 경로 | 적용 내용 |
| :--- | :--- |
| [`tests/test_catalog_and_selector.py`](../../tests/test_catalog_and_selector.py) | 13개 언어군·27종 전략 선택 단위 테스트 |
| [`tests/test_cli_contract.py`](../../tests/test_cli_contract.py) | CLI 입출력·종료 코드 계약 테스트 |
| [`tests/test_mutation_and_fitness_gate.py`](../../tests/test_mutation_and_fitness_gate.py) | 변이·적합성 게이트 검증 테스트 |

### 2. 공식 문서 세부 절 · 동작 원리

| 주제 | 공식 문서 | 동작 원리 |
| :--- | :--- | :--- |
| Python unittest | [링크](https://docs.python.org/3/library/unittest.html) | 외부 테스트 프레임워크 없이 결정론적 단위·계약 검증 |

---

## Ruff & coverage.py (`Ruff (target py39, line-length 100) · branch coverage`)

- **분류**: 정적 린트 · 분기 커버리지
- **역할**: Python 3.9 호환 린트·import 정렬(I)·UP/B/C4 규칙과 분기 커버리지 측정 설정
- **공식 문서 루트**: [https://docs.astral.sh/ruff/](https://docs.astral.sh/ruff/)
- **오픈소스 · 표준 저장소**: [https://github.com/astral-sh/ruff](https://github.com/astral-sh/ruff) (`0.14.10`)

### 1. 우리 코드 적용 지점

| 경로 | 적용 내용 |
| :--- | :--- |
| [`pyproject.toml`](../../pyproject.toml) | Ruff target-version=py39 및 coverage.run branch=true 설정 |

### 2. 공식 문서 세부 절 · 동작 원리

| 주제 | 공식 문서 | 동작 원리 |
| :--- | :--- | :--- |
| Ruff Linter Rules | [링크](https://docs.astral.sh/ruff/rules/) | Python 3.9 하위 호환과 정적 결함을 빠르게 탐지 |

---

## docsync v2 & source-header (`docsync v2 · source-header`)

- **분류**: 문서 일관성 · 4절 주석 정적 린트
- **역할**: cli_engine 문서 매트릭스·원시 unittest/gitleaks 재파싱 및 전 파일 YAML 4절 헤더 강제
- **공식 문서 루트**: [https://github.com/coralstay/docsync](https://github.com/coralstay/docsync)
- **오픈소스 · 표준 저장소**: [https://github.com/coralstay/docsync](https://github.com/coralstay/docsync) (`72af3e40225236dafcda09ea668db8650ca8585f`)

### 1. 우리 코드 적용 지점

| 경로 | 적용 내용 |
| :--- | :--- |
| [`.docsync.json`](../../.docsync.json) | cli_engine 매니페스트 및 원시 수집기 설정 |
| [`.source-header.json`](../../.source-header.json) | 4절 주석 헤더 검사 규칙 |

### 2. 공식 문서 세부 절 · 동작 원리

| 주제 | 공식 문서 | 동작 원리 |
| :--- | :--- | :--- |
| docsync v2 CLI Engine Contract | [링크](https://github.com/coralstay/docsync) | 문서 매트릭스와 원시 테스트 결과의 1:1 일치 검증 |
