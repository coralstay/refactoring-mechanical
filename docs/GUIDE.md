---
title: refactoring-mechanical-guide
description: 다언어·프레임워크·PostgreSQL 기계적 리팩토링 전략 선택기(refactoring-mechanical) 상세 아키텍처(Why·How·Verify·Limit), 순서 강제 세션 엔진, 13개 언어군·8개 프레임워크·27종 전략 카탈로그 및 LLM 파이프 협업 가이드
authors: [coralstay, ai-antigravity]
license: AGPL-3.0-only
status: draft
created_date: '2026-12-20'
updated_date: '2026-12-20'
---

# refactoring-mechanical 상세 아키텍처 및 운영 가이드

<!-- [왜] 루트 README.md의 간결한 분량 상한을 유지하면서 의사결정 4단(Why·How·Verify·Limit), 독트리 및 실전 배포 서비스 기반 13개 언어군·8개 프레임워크·26종 전략 카탈로그, 대규모 언어 모델 파이프 계약, 사후 검증 게이트 상세 명세를 보존한다. -->
<!-- [동작] 입력(대상 저장소 경로, 외부 LLM JSON 조언, 전후 스캔 스냅샷) -> 처리(결정론적 스캔·안전망 차단·전략 순위화·조언 가드레일 검증·차분 비교) -> 출력(평문 표·RFC 8259 JSON 6키 봉투·NDJSON 스트림)의 전체 구조를 기술한다. -->
<!-- [확인] python3 -B -m unittest discover -s tests -v, /usr/bin/python3 -B -m unittest discover -s tests -v, cli-audit ./refactoring-mechanical.py --help-contract --broken-pipe --strict, ruff check ., source-header lint --strict ., docsync check . --strict 통과로 확인한다. -->
<!-- [한계] 본 도구는 전략 선택과 검증 게이트에 집중하며 언어별 추상 구문 트리 코드 변환기 자체를 내장하지 않는다. -->

## 1. 설계 결정 (`Why · How · Verify · Limit`)

| 항목 | 내용 |
| :--- | :--- |
| **1. 왜 필요한가 (`Why`)** | 다중 저장소 환경에서는 언어(Python·C·C++·Java·Kotlin·JS·TS·HTML/CSS·C#/Blazor·Swift·SQL·Shell·IaC), 프레임워크(React·Next.js·FastAPI·Blazor·Spring Boot·SwiftPM·Alembic), 테스트 안전망, Git 변경 빈도, 데이터베이스 락 위험도가 모두 다르다. 대규모 언어 모델에 저장소 전체를 곧바로 맡기면 실행마다 판단이 흔들리고 테스트 없는 구간이나 운영 테이블에 파괴적 변경을 제안할 위험이 크다. |
| **2. 어떻게 동작하는가 (`How`)** | 기본 실행 모드는 저장소별 세션 원장(`.refactoring-mechanical/session.json`, 자체 `.gitignore` 포함)으로 아래 5단계 순서를 `SHA-256` 해시 봉인으로 강제하며, 순서를 건너뛰거나 산출물을 변조하면 `STEP_ORDER_VIOLATION` / `SESSION_ARTIFACT_TAMPERED`(종료 코드 `1`)로 차단한다(단순 조회는 `--stateless` 명시).<br>0) `preflight --run-baseline`: 5개 축을 감지 언어별로 교차 필터링해 `L0`~`L3` 등급을 산출하고 모노레포 전 스택 기준선 테스트를 실행·기록한다.<br>1) `scan`: 0단계 기준선 통과를 확인한 뒤 외부 참조(`references`/`oss-src`/`ref`)·`*.bak`·`.refactoring-mechanical`를 배제하고 13개 언어군·8개 프레임워크·PostgreSQL `PG-01`~`PG-10` 신호를 `before.json`으로 `SHA-256` 봉인한다.<br>2) `select`: 봉인된 `before.json`으로 27종 전략(`SAFE`/`HYG`/`STR`/`DB`)을 평가해 `selection.json`을 봉인하고 `advisor_packet`을 생성한다.<br>3) `advise` / `pg-plan`: 외부 조언 JSON 가드레일 검증(`plan.json`) 및 PostgreSQL 3-릴리스(`expand -> migrate -> contract`) 청사진·릴리스 잠금을 생성한다.<br>4) `verify`: 봉인된 `before.json`과 현재 재스캔 결과를 대조하고 0단계 기준선 명령을 자동 재실행하며, PostgreSQL `--pg-release` 순서(`expand -> migrate -> contract`)와 `relfilenode` 불변을 실측 판정한다. |
| **3. 무엇으로 확인하는가 (`Verify`)** | • Python 3.9(`/usr/bin/python3`) 및 기본 `python3` 단위·계약 테스트 스위트 전수 통과<br>• 동일 저장소 반복 실행 시 `scan`/`select` JSON 출력 바이트 단위 결정론 일치<br>• `cli-audit ./refactoring-mechanical.py --help-contract --broken-pipe --strict` (`CLI-01`~`CLI-09`) 통과<br>• `ruff check .`, `source-header lint --strict .`, `docsync check . --strict` 종료 코드 `0` |
| **4. 어디까지이고 대가·한계는 무엇인가 (`Limit`)** | • 비기계적 도메인 재설계 및 실제 코드 수정 엔진은 의도적으로 제외한다.<br>• Python 외 언어는 무의존성 표준 라이브러리 휴리스틱으로 1차 계측하므로 정밀 타입·심볼 진단은 언어별 전용 정적 도구(`clang-tidy`, `tsc`, `squawk` 등)를 연계한다.<br>• 외부 대규모 언어 모델 출력은 확률적이므로 스키마 검증과 `verify` 게이트 통과분만 신뢰한다. |

## 2. 기계적 리팩토링과 도메인 리팩토링의 분리 원칙

`refactoring-mechanical`는 **행위를 100% 보존하는 기계적 리팩토링(Mechanical Refactoring)만** 다루도록 의도적으로 설계되었습니다.

1. **구분 사용 필수**: 기계적 리팩토링(포맷, 죽은 코드 제거, 보호 절 전환, 긴 함수·모듈 추출, PostgreSQL `Expand -> Migrate -> Contract` 락-안전 이관)과 도메인 리팩토링(업무 규칙 변경, 상태 머신 재설계, 경계 컨텍스트 분할, 정책 통합)은 **같은 세션이나 같은 커밋에 섞지 않습니다**.
2. **왜 자동 도구에서 도메인 리팩토링을 제외하는가**: 정적 분석과 추상 구문 트리 계측만으로는 두 코드 블록이 같은 업무 규칙을 공유하는 **본질적 중복**인지, 우연히 식이 같을 뿐 서로 다른 속도로 변할 **우발적 중복**인지 판별할 수 없습니다. 도메인 리팩토링은 반드시 요구사항 명세·아키텍처 결정 기록·도메인 승인 절차를 거쳐야 합니다.
3. **권장 2단계 협업 순서**: 먼저 `refactoring-mechanical` 0~4단계(`preflight -> scan -> select -> [advise/pg-plan] -> verify`)로 테스트 안전망을 확인하고 구조를 행위 변경 없이 정돈한 뒤, 그다음 별도 작업 단위로 도메인 리팩토링을 진행합니다.

## 3. 1차 지원 13개 언어군 · 8개 프레임워크 · 전략 27종 구조

1차 지원 범위는 `freeride` 독트리 전수 트랙, 신규 데이터베이스 테이블 리팩토링 정본(`freeride/databases/docs/database-table-refactoring.md`), 그리고 실제 배포·개발 서비스(`settlebook`, `pdf-flow-server`, `pdf-flow-markdown`, `enclave-ssh-queue`, `infra-cost-radar`, `cli-showcase`, `Blazor`) 스택 실측을 모두 반영했습니다.

| 계층 (`tier`) | 전략 ID 범위 | 수량 | 핵심 역할 |
| :--- | :--- | ---: | :--- |
| **`safety-net`** | `SAFE-01` ~ `SAFE-04` | 4 | 테스트 부재 시 특성화 테스트·이음새·DB 마이그레이션 샌드박스 + **0단계 측정·커버리지·정적·실측 도구 선행 구축(`SAFE-04`)** |
| **`hygiene`** | `HYG-01` ~ `HYG-03` | 3 | 포맷·임포트 정규화, 죽은 코드 제거, 정적 린터 안전 자동 수정 |
| **`structural`** | `STR-01` ~ `STR-16` | 16 | 보호 절, 긴 함수·모듈 분리, 매개변수 객체, 다형성 치환 + C/C++·Java/Kotlin·JS/TS·Shell·IaC + **React/Next.js(`STR-11`) · HTML/CSS(`STR-12`) · C#/Blazor(`STR-13`) · Swift(`STR-14`) · FastAPI(`STR-15`) · Spring Boot(`STR-16`)** |
| **`database`** | `DB-01` ~ `DB-04` | 4 | **PostgreSQL 단일 고정** `PG-01`~`PG-10` 락-안전 DDL 가드(`lock_timeout`/`CONCURRENTLY`/`squawk`), `pg-plan` 3-릴리스 `Expand-Migrate-Contract` 청사진, `NOT VALID`->`VALIDATE` 제약 강화, 로컬 PostgreSQL `relfilenode`·이중 호환 실측 게이트 |

## 4. 대규모 언어 모델 협업 파이프 프로토콜 (`A안`)

도구 내부에 원격 모델 `HTTP` 응용 프로그래밍 인터페이스 호출이나 인증 키를 두지 않고 표준 입출력 파이프로만 협업합니다([`references/cli-standards/02-agent-ergonomic-cli-spec.md`](../references/cli-standards/02-agent-ergonomic-cli-spec.md) `AE-09`).

1. **압축 패킷 산출**: `./refactoring-mechanical.py select <repo> --emit-advisor-packet --json` 실행.
2. **의미론적 선별**: 코딩 에이전트 또는 `--advisor-cmd`가 `advisor_packet.allowed_strategy_ids` 안에서만 최종 전략, 도메인 기반 추출 이름(`proposed_names`), 단계(`proposed_steps`)를 [`schemas/refactor-advisor.v1.schema.json`](../schemas/refactor-advisor.v1.schema.json) 형식으로 반환.
3. **결정론적 가드레일 병합**: `./refactoring-mechanical.py advise <repo> --advisor-input advice.json --json`이 환각 ID 및 `blocked_strategy_ids` 강행 시도를 종료 코드 `1`로 즉시 차단.
4. **행위 보존 확인**: 실제 변환 완료 후 `./refactoring-mechanical.py verify --before before.json --after after.json --test-cmd "..." --json`으로 비회귀 판정.
