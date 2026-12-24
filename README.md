---
title: refactoring-mechanical
description: 기계적 리팩토링(Mechanical Refactoring) 전용 전략 선택·순서 강제 검증 명령줄 인터페이스 (도메인·비즈니스 로직 리팩토링 제외)
authors: [coralstay, ai-antigravity]
license: AGPL-3.0-only
status: draft
created_date: '2026-12-20'
updated_date: '2026-12-20'
---

# refactoring-mechanical

<!-- [왜] 다중 저장소에 흩어진 다언어 코드와 데이터베이스 스키마에 감이나 임의 프롬프트로 리팩토링을 적용하면 행위 손상·락 장애·재현성 붕괴가 발생하므로 결정론적 계측·전략 선택·검증 게이트를 단일 명령줄 도구로 고정한다. -->
<!-- [동작] 0단계 측정·테스트 준비도 점검(preflight)으로 테스트 계층·커버리지·변이·정적·실측 도구 유무(L0~L3)를 먼저 판정하고, 저장소를 읽기 전용으로 스캔(scan)해 27종 기계적 리팩토링 전략을 순위화·차단(select)한 뒤, 외부 대규모 언어 모델 파이프 조언(advise)과 사후 행위 보존 게이트(verify)로 검증한다. -->
<!-- [확인] python3 -B -m unittest discover -s tests -v, /usr/bin/python3 -B -m unittest discover -s tests -v, cli-audit ./refactoring-mechanical.py --help-contract --broken-pipe --strict, ruff check ., source-header lint --strict ., docsync check . --strict 통과로 확인한다. -->
<!-- [한계] 본 도구는 전략 진단·선택·조언 가드레일·사후 검증까지만 수행하는 읽기 전용 엔진이며, 실제 소스 코드 변환은 언어별 정적 도구(ruff·clang-tidy·openrewrite·pgroll 등)와 코딩 에이전트에 위임한다. -->

- **소개**: **기계적 리팩토링(Mechanical Refactoring) 전용** 무의존성 Python 3.9+ 명령줄 인터페이스입니다. 외부 행위를 100% 보존하는 구조·위생·안전망·PostgreSQL 락 안전 변환만 다루며, 비즈니스 규칙·경계 컨텍스트를 바꾸는 **도메인 리팩토링(Domain Refactoring)과는 반드시 구분해 분리 사용**합니다(`Python(FastAPI·Alembic)`, `C`, `C++`, `Java(Spring Boot)`, `Kotlin`, `JavaScript`, `TypeScript(React·Next.js)`, `HTML/CSS`, `C#/Blazor`, `Swift`, `PostgreSQL SQL`, `POSIX Shell`, `HCL/YAML` 13개 언어군 · 8개 프레임워크 지원).
- **실측 · 특징**: 시스템 Python 3.9 이상 표준 라이브러리 전용(외부 의존성 0개 · 네트워크/API 직접 호출 0건), **0~4단계 순서 강제 세션 상태 머신**(`.refactoring-mechanical/session.json` · `SHA-256` 산출물 봉인 · `STEP_ORDER_VIOLATION` 차단 · `--stateless` 읽기 전용 진단), 0단계 `preflight`(`L0`~`L3`) 모노레포 다중 기준선 테스트 실행, **PostgreSQL 단일 고정** 정적 규칙(`PG-01`~`PG-10`)·3-릴리스 순서 잠금(`expand->migrate->contract`)·`relfilenode` 실측 게이트, 13개 언어군 · 8개 프레임워크 · 27종 전략, `CLI-01`~`CLI-09` 및 `AE-01`~`AE-09` 규격 준수.
- **설치 · CLI**: `./refactoring-mechanical.py` (`preflight`, `catalog`, `scan`, `select`, `pg-plan`, `advise`, `verify`, `session`) · [`schemas/`](schemas/) 도메인 계약 6종 · [`references/`](references/README.md) 워크스페이스 규칙 정본 12종 + 독트리 자료 3종
- **설계 · 운영 문서**: [상세 아키텍처 · 운영 가이드 (`docs/GUIDE.md`)](docs/GUIDE.md) · [보안 · 파이프 경계 (`docs/security-boundary.md`)](docs/security-boundary.md) · [통합 도움말 · 입출력 규격 (`references/cli-standards/03-unified-help-and-io-spec.md`)](references/cli-standards/03-unified-help-and-io-spec.md) · [전체 문서 색인 (`docs/README.md`)](docs/README.md) · [기술 스택 7종 추적 허브](docs/tech-stack/README.md)
- **실측 · 근거**: [표준 검증 리포트 (`docs/docsync/VERIFICATION.md`)](docs/docsync/VERIFICATION.md) · [단일 사실 원장 (`docs/docsync/facts.v1.json`)](docs/docsync/facts.v1.json) · [참고 정본 (`references/README.md`)](references/README.md) · [`LICENSE`](LICENSE)

---

## 1. 핵심 구조

### 기계적 리팩토링 전용 (도메인 리팩토링 분리 원칙)

**이 도구는 기계적 리팩토링(Mechanical Refactoring)만 다룹니다.** 기계적 리팩토링과 도메인(비즈니스 로직) 리팩토링은 판단 근거와 검증 수단이 다르므로 같은 커밋·작업 단위에 섞지 않고 **1차 기계적 리팩토링 완료 -> 2차 도메인 리팩토링 별도 수행** 순서로 분리해 사용해야 합니다.

| 구분 | 기계적 리팩토링 (본 도구 전담) | 도메인 · 비즈니스 로직 리팩토링 (본 도구 범위 외) |
| :--- | :--- | :--- |
| **핵심 원칙** | 외부 입출력·부수효과·데이터 계약 **100% 보존** | 업무 규칙·상태 전이·경계 컨텍스트·엔티티 책임 재설계 |
| **판단 근거** | Abstract Syntax Tree (추상 구문 트리), 중첩·길이, 타입, PostgreSQL 락 규칙(`PG-01`~`PG-10`) | 요구사항 명세, 도메인 용어, 조직·서비스 변경 축(본질적 중복 vs 우발적 중복) |
| **검증 게이트** | 기준선 테스트 통과, 계약 차분 0건, `relfilenode` 불변, 쿼리 결과 동등 | 요구사항 명세(`req-lint`), [`refactoring-domain`](https://github.com/coralstay/refactoring-domain) 반례 주도 수렴·사람 승인 게이트, Architecture Decision Record (아키텍처 결정 기록) |
| **작업 순서** | **선행(1차)**: `refactoring-mechanical` 0~4단계로 안전망·구조 정리 완료 | **후행(2차)**: 정돈된 경계 위에서 [`refactoring-domain`](https://github.com/coralstay/refactoring-domain) 이중 진화 루프와 별도 커밋으로 수행 |

```mermaid
flowchart LR
    Repo["대상 저장소 (읽기 전용)"] --> Pre["0. preflight<br/>테스트 계층·커버리지·변이·정적·실측 준비도(L0~L3)"]
    Pre --> Scan["1. scan<br/>13개 언어 · 8개 프레임워크 · Git 핫스팟 · DB DDL 신호"]
    Scan --> Select["2. select<br/>27종 전략 평가 · L0/L1 사전 차단 · advisor_packet"]
    Select --> Pipe["외부 파이프 (AE-09)<br/>코딩 에이전트 / --advisor-cmd"]
    Pipe --> Advise["3. advise<br/>JSON 스키마 검증 · 차단 전략 강행 거부 · 실행 계획 병합"]
    Advise --> Verify["4. verify<br/>전후 스캔 차분 · 테스트 명령 행위 보존 게이트"]
```

| 서브커맨드 | 역할 | 세션 기록 | 대표 파이프 출력 |
| :--- | :--- | :---: | :--- |
| **`preflight`** | 0단계 5축 준비도(`L0`~`L3`) 및 모노레포 다중 기준선 테스트 실행(`--run-baseline`) | `session.json` 시작 | `refactor-preflight.v1` 봉투 |
| **`catalog`** | 지원 언어 13종 · 프레임워크 8종과 기계적 리팩토링 전략 27종 조회 | 없음 | `cli-envelope.v1` / `NDJSON` |
| **`scan`** | 1단계 저장소 계측 및 `before.json` `SHA-256` 봉인(0단계 기준선 통과 선행 필수) | `before.json` 봉인 | `refactor-scan.v1` 봉투 |
| **`select`** | 2단계 스캔 봉인 원장 기반 전략 선별·차단 및 `advisor_packet` 생성 | `selection.json` 봉인 | `refactor-selection.v1` 봉투 |
| **`pg-plan`** | 3b단계 PostgreSQL `PG-01`~`PG-10` 탐지 및 3-릴리스 청사진·릴리스 잠금 초기화 | `pg-plan.json` 봉인 | `refactor-pg-plan.v1` 봉투 |
| **`advise`** | 3단계 외부 대규모 언어 모델 JSON 조언 가드레일 검증 후 실행 계획 병합 | `plan.json` 봉인 | 승인 전략 목록 및 위반 리포트 |
| **`verify`** | 4단계 봉인 `before.json` 대조·전 스택 테스트 자동 재실행·PostgreSQL 릴리스 순서·`relfilenode` 실측 | `after.json` 봉인 | `VERIFY-01`~`05`, `PG-VERIFY-01`~`04` |
| **`session`** | 순서 강제 세션 상태·`SHA-256` 무결성·다음 필수 명령 조회(`status`) 및 초기화(`reset`) | 조회/정리 | `refactor-session.v1` 상태 |

---

## 2. 저장소 구조

```text
refactoring-mechanical/
├── refactoring-mechanical.py             # 최상위 실행 명령줄 인터페이스 진입점 (Python 3.9+, 0755)
├── refactoring_mechanical/               # 함수형 코어 · 명령형 셸 분리 패키지 (13개 모듈)
│   ├── __init__.py · models.py      # 버전 · 불변 도메인 모델 (MeasurementReadiness 포함)
│   ├── runtime.py                   # CLI-01~CLI-09 런타임 · NO_COLOR · 살균 · SIGPIPE 141
│   ├── catalog.py                   # 13개 언어군 · 8개 프레임워크 · 27종 전략 정본
│   ├── preflight.py                 # 0단계 5축 준비도(L0~L3) · 언어 교차 필터 · 다중 기준선 실행기
│   ├── session.py                   # 0~4단계 순서 강제 상태 머신 · SHA-256 봉인 · PG 릴리스 잠금
│   ├── pg_engine.py                 # PostgreSQL 단일 고정 PG-01~10 · pg-plan · relfilenode 실측 게이트
│   ├── analyzers.py                 # Python/FastAPI · React/Next · HTML/CSS · Blazor · Swift 정적 분석기
│   ├── scanner.py                   # 외부 참조(references/oss-src/ref)·.refactoring-mechanical 격리 스캐너
│   ├── selector.py                  # 순수 함수형 전략 선택기 · L0/L1 안전망 차단 · advisor_packet
│   ├── advisor.py                   # 외부 LLM 파이프 어댑터 · 환각/차단 전략 강행 거부 가드레일
│   ├── verifier.py                  # 전후 스캔 차분 · 다중 테스트 명령 행위 보존 검증 게이트
│   ├── workflow_cli.py              # session status/reset 및 순서 강제 verify 워크플로 어댑터
│   └── cli.py                       # 표준 6절 도움말 및 8개 서브커맨드 라우터
├── schemas/                         # 도메인 JSON Schema 2020-12 6종 (preflight · scan · selection · pg-plan · advisor · session)
├── references/                      # 워크스페이스 기존 CLI 규칙·평가 정본 12종 미러 + 독트리 출처 색인
├── docs/                            # GUIDE.md · security-boundary.md · README.md · docsync/
├── tests/                           # 다언어/DB 전략 · LLM 가드레일 · 검증 · CLI-01~09 계약 테스트
├── .docsync.json · .source-header.json · pyproject.toml
└── LICENSE                          # GNU AGPL-3.0-only
```

---

## 3. 빠른 시작

```bash
# 0) 0단계 테스트 강도·커버리지·정적·실측 준비도(L0~L3) 및 실제 기준선 테스트 통과 기록
./refactoring-mechanical.py preflight /path/to/repo --run-baseline --json

# 1) 1단계 기준선 스냅샷 봉인 (0단계 미통과 시 STEP_ORDER_VIOLATION으로 차단)
./refactoring-mechanical.py scan /path/to/repo --json

# 2) 2단계 전략 선별·차단 및 대규모 언어 모델 조언 패킷 생성
./refactoring-mechanical.py select /path/to/repo --emit-advisor-packet --json

# 3) 3단계(선택) 외부 코딩 에이전트 JSON 조언 가드레일 검증 / 3b단계 PostgreSQL 3-릴리스 청사진
./refactoring-mechanical.py advise /path/to/repo --advisor-input advice.json --json
./refactoring-mechanical.py pg-plan /path/to/repo --json

# 4) 4단계 리팩토링 완료 후 봉인 before.json 대조 + 0단계 기준선 테스트 자동 재실행
./refactoring-mechanical.py verify /path/to/repo --strict --json
# PostgreSQL 3-릴리스 순서 강제 실측 (expand -> migrate -> contract)
./refactoring-mechanical.py verify /path/to/repo --pg-release expand --pg-dsn "postgresql://localhost:5432/testdb" --pg-sql V6__expand.sql --json

# 5) 세션 상태·SHA-256 무결성 조회 및 초기화 (단순 읽기 전용 진단은 --stateless 명시)
./refactoring-mechanical.py session status /path/to/repo --json
./refactoring-mechanical.py session reset /path/to/repo --dry-run --json

# 6) 테스트 · 블랙박스 CLI 계약 감사 · 린트 · 문서 정합성 일괄 검증
python3 -B -m unittest discover -s tests -v
cli-audit ./refactoring-mechanical.py --help-contract --broken-pipe --strict
ruff check . && source-header lint --strict . && docsync check . --strict
```

---

## 4. 문서 지도

| 문서 | 경로 | 내용 |
| :--- | :--- | :--- |
| **상세 아키텍처 · 운영 가이드** | [`docs/GUIDE.md`](docs/GUIDE.md) | `Why · How · Verify · Limit` 설계 결정, 0단계 `preflight`, 13개 언어군·27종 전략 표, LLM 파이프 계약 |
| **보안 · 파이프 통신 경계** | [`docs/security-boundary.md`](docs/security-boundary.md) | 읽기 전용 원칙, `AE-09` 파이프 전용 격리, 비신뢰 LLM 출력 가드레일, `*.bak` 격리 |
| **전체 문서 색인** | [`docs/README.md`](docs/README.md) | 저장소 내 모든 문서·스키마·참조 정본 통합 색인 |
| **명령줄 규칙 정본 · 출처** | [`references/README.md`](references/README.md) | 기존 CLI 표준·루브릭 12종 미러 및 독트리·서비스 다언어·DB 테이블 리팩토링 근거 |
| **도메인 JSON 스키마** | [`schemas/`](schemas/) | `refactor-preflight.v1`, `refactor-scan.v1`, `refactor-selection.v1`, `refactor-pg-plan.v1`, `refactor-advisor.v1`, `refactor-session.v1` 스키마 6종 |
| **표준 검증 리포트** | [`docs/docsync/VERIFICATION.md`](docs/docsync/VERIFICATION.md) | `docsync` 단일 사실 원장 기반 결정론 검증 요약 |
| **기술 스택 추적 허브** | [`docs/tech-stack/README.md`](docs/tech-stack/README.md) | 7종 기술 스택·공식 문서·표준/오픈소스 추적 지도 |

---

## 5. 적용 경계 및 라이선스

- **적용 경계**: **기계적 리팩토링(Mechanical Refactoring) 전용 도구**입니다. 비즈니스 규칙 변경·도메인 모델·경계 컨텍스트 재설계 같은 **도메인 리팩토링(Domain Refactoring)**은 범위에서 명시적으로 제외하며, 반드시 기계적 리팩토링과 분리된 별도 설계 승인·커밋으로 수행해야 합니다. 데이터베이스 리팩토링 엔진은 **PostgreSQL 단일 고정**이며 MySQL·Oracle·SQLite 락 규칙은 다루지 않습니다. 운영 데이터베이스 접속은 기본 차단되며(`--pg-dsn` 로컬 호스트 강제), 내부에 원격 `HTTP` 응용 프로그래밍 인터페이스 호출이나 인증 키를 포함하지 않습니다(`AE-09`).
- **라이선스**: 본 저장소는 `GNU AGPL-3.0-only` 라이선스를 따릅니다([`LICENSE`](LICENSE)).
