---
title: refactor-selector
description: 독트리(freeride) 및 배포 서비스 전수 13개 언어군·8개 프레임워크·DB 테이블 리팩토링 기반 결정론적 기계적 리팩토링 전략 선택기 명령줄 인터페이스
authors: [coralstay, ai-antigravity]
license: AGPL-3.0-only
status: draft
created_date: '2026-12-20'
updated_date: '2026-12-20'
---

# refactor-selector

<!-- [왜] 다중 저장소에 흩어진 다언어 코드와 데이터베이스 스키마에 감이나 임의 프롬프트로 리팩토링을 적용하면 행위 손상·락 장애·재현성 붕괴가 발생하므로 결정론적 계측·전략 선택·검증 게이트를 단일 명령줄 도구로 고정한다. -->
<!-- [동작] 0단계 측정·테스트 준비도 점검(preflight)으로 테스트 계층·커버리지·변이·정적·실측 도구 유무(L0~L3)를 먼저 판정하고, 저장소를 읽기 전용으로 스캔(scan)해 27종 기계적 리팩토링 전략을 순위화·차단(select)한 뒤, 외부 대규모 언어 모델 파이프 조언(advise)과 사후 행위 보존 게이트(verify)로 검증한다. -->
<!-- [확인] python3 -B -m unittest discover -s tests -v, /usr/bin/python3 -B -m unittest discover -s tests -v, cli-audit ./refactor-selector.py --help-contract --broken-pipe --strict, ruff check ., source-header lint --strict ., docsync check . --strict 통과로 확인한다. -->
<!-- [한계] 본 도구는 전략 진단·선택·조언 가드레일·사후 검증까지만 수행하는 읽기 전용 엔진이며, 실제 소스 코드 변환은 언어별 정적 도구(ruff·clang-tidy·openrewrite·pgroll 등)와 코딩 에이전트에 위임한다. -->

- **소개**: `Python(FastAPI·Alembic)`, `C`, `C++`, `Java(Spring Boot)`, `Kotlin`, `JavaScript`, `TypeScript(React·Next.js)`, `HTML/CSS`, `C#/Blazor`, `Swift`, `SQL/데이터베이스 테이블`, `POSIX Shell`, `HCL/YAML` 13개 언어군과 8개 프레임워크를 대상으로 저장소별 기계적 리팩토링 전략을 결정론적으로 계측·선택하고, 외부 `Large Language Model (대규모 언어 모델)` 또는 코딩 에이전트의 파이프 조언을 안전 가드레일로 검증하는 무의존성 Python 3.9+ 명령줄 인터페이스입니다.
- **실측 · 특징**: 시스템 Python 3.9 이상 표준 라이브러리 전용(외부 의존성 0개 · 네트워크/API 직접 호출 0건), 0단계 `preflight`(`L0`~`L3`) 5축 측정·테스트 준비도 게이트, **PostgreSQL 단일 고정** 정적 규칙(`PG-01`~`PG-10`)·3-릴리스 청사진(`pg-plan`)·`relfilenode` 실측 게이트, 13개 언어군 · 8개 프레임워크 · 27종 전략, `CLI-01`~`CLI-09` 및 `AE-01`~`AE-09` 규격 준수.
- **설치 · CLI**: `./refactor-selector.py` (`preflight`, `catalog`, `scan`, `select`, `pg-plan`, `advise`, `verify`) · [`schemas/`](schemas/) 도메인 계약 5종 · [`references/`](references/README.md) 워크스페이스 규칙 정본 12종 + 독트리 자료 3종
- **설계 · 운영 문서**: [상세 아키텍처 · 운영 가이드 (`docs/GUIDE.md`)](docs/GUIDE.md) · [보안 · 파이프 경계 (`docs/security-boundary.md`)](docs/security-boundary.md) · [통합 도움말 · 입출력 규격 (`references/cli-standards/03-unified-help-and-io-spec.md`)](references/cli-standards/03-unified-help-and-io-spec.md) · [전체 문서 색인 (`docs/README.md`)](docs/README.md)
- **실측 · 근거**: [표준 검증 리포트 (`docs/docsync/VERIFICATION.md`)](docs/docsync/VERIFICATION.md) · [단일 사실 원장 (`docs/docsync/facts.v1.json`)](docs/docsync/facts.v1.json) · [참고 정본 (`references/README.md`)](references/README.md) · [`LICENSE`](LICENSE)

---

## 1. 핵심 구조

```mermaid
flowchart LR
    Repo["대상 저장소 (읽기 전용)"] --> Pre["0. preflight<br/>테스트 계층·커버리지·변이·정적·실측 준비도(L0~L3)"]
    Pre --> Scan["1. scan<br/>13개 언어 · 8개 프레임워크 · Git 핫스팟 · DB DDL 신호"]
    Scan --> Select["2. select<br/>27종 전략 평가 · L0/L1 사전 차단 · advisor_packet"]
    Select --> Pipe["외부 파이프 (AE-09)<br/>코딩 에이전트 / --advisor-cmd"]
    Pipe --> Advise["3. advise<br/>JSON 스키마 검증 · 차단 전략 강행 거부 · 실행 계획 병합"]
    Advise --> Verify["4. verify<br/>전후 스캔 차분 · 테스트 명령 행위 보존 게이트"]
```

| 서브커맨드 | 역할 | 부작용 | 대표 파이프 출력 |
| :--- | :--- | :---: | :--- |
| **`preflight`** | 0단계 테스트 계층·커버리지·변이·정적·실측 도구 준비도(`L0`~`L3`) 및 선택적 기준선 실행 | 없음(기본) | `refactor-preflight.v1` 봉투 |
| **`catalog`** | 지원 언어 13종 · 프레임워크 8종과 기계적 리팩토링 전략 27종 조회 | 없음 | `cli-envelope.v1` / `NDJSON` |
| **`scan`** | 저장소 언어·프레임워크 분포, 테스트 안전망, Git 핫스팟, 정적·SQL/Alembic DDL 위험 신호 계측 | 없음 | `refactor-scan.v1` 봉투 |
| **`select`** | 스캔 원장 기반 전략 우선순위 산출, 사전 조건 차단 및 `advisor_packet` 생성 | 없음 | `refactor-selection.v1` 봉투 |
| **`pg-plan`** | PostgreSQL 전용 `PG-01`~`PG-10` 위반 탐지 및 3-릴리스 `Expand-Migrate-Contract` 청사진 생성 | 없음 | `refactor-pg-plan.v1` 봉투 |
| **`advise`** | 외부 대규모 언어 모델 JSON 조언을 가드레일 검증 후 실행 계획으로 병합 | 없음 | 승인 전략 목록 및 위반 리포트 |
| **`verify`** | 전후 스캔 차분·테스트 명령 및 선택적 로컬 PostgreSQL `relfilenode`·이중 호환 실측 판정 | 없음(기본) | `VERIFY-01`~`05`, `PG-VERIFY-01`~`04` |

---

## 2. 저장소 구조

```text
refactor-selector/
├── refactor-selector.py             # 최상위 실행 명령줄 인터페이스 진입점 (Python 3.9+, 0755)
├── refactor_selector/               # 함수형 코어 · 명령형 셸 분리 패키지 (11개 모듈)
│   ├── __init__.py · models.py      # 버전 · 불변 도메인 모델 (MeasurementReadiness 포함)
│   ├── runtime.py                   # CLI-01~CLI-09 런타임 · NO_COLOR · 살균 · SIGPIPE 141
│   ├── catalog.py                   # 13개 언어군 · 8개 프레임워크 · 27종 전략 정본
│   ├── preflight.py                 # 0단계 5축 측정·테스트 준비도(L0~L3) 및 기준선 실행기
│   ├── pg_engine.py                 # PostgreSQL 단일 고정 PG-01~10 · pg-plan · relfilenode 실측 게이트
│   ├── analyzers.py                 # Python/FastAPI · React/Next · HTML/CSS · Blazor · Swift 정적 분석기
│   ├── scanner.py                   # 외부 참조(oss-src/ref) 격리 다언어·프레임워크·Git 핫스팟 스캐너
│   ├── selector.py                  # 순수 함수형 전략 선택기 · L0/L1 안전망 차단 · advisor_packet
│   ├── advisor.py                   # 외부 LLM 파이프 어댑터 · 환각/차단 전략 강행 거부 가드레일
│   ├── verifier.py                  # 전후 스캔 차분 · 테스트 명령 행위 보존 검증 게이트
│   └── cli.py                       # 표준 6절 도움말 및 7개 서브커맨드 라우터
├── schemas/                         # 도메인 JSON Schema 2020-12 5종 (preflight · scan · selection · pg-plan · advisor)
├── references/                      # 워크스페이스 기존 CLI 규칙·평가 정본 12종 미러 + 독트리 출처 색인
├── docs/                            # GUIDE.md · security-boundary.md · README.md · docsync/
├── tests/                           # 다언어/DB 전략 · LLM 가드레일 · 검증 · CLI-01~09 계약 테스트
├── .docsync.json · .source-header.json · pyproject.toml
└── LICENSE                          # GNU AGPL-3.0-only
```

---

## 3. 빠른 시작

```bash
# 0) 0단계 테스트 강도·커버리지·정적·실측 도구 준비도(L0~L3) 점검
./refactor-selector.py preflight /path/to/repo --json

# 1) 지원 언어 13종 · 프레임워크 8종 및 27종 기계적 리팩토링 전략 카탈로그 조회
./refactor-selector.py catalog --json

# 2) 대상 저장소 스캔 -> 파이프로 전략 선택 및 대규모 언어 모델 조언 패킷 생성
./refactor-selector.py scan /path/to/repo --json | ./refactor-selector.py select --from-stdin --emit-advisor-packet --json

# 3) PostgreSQL 마이그레이션 3-릴리스 무중단 청사진(PG-01~PG-10) 생성
./refactor-selector.py pg-plan /path/to/repo --json

# 4) 외부 코딩 에이전트 또는 파이프 명령의 JSON 조언 가드레일 검증 및 병합
./refactor-selector.py advise /path/to/repo --advisor-input advice.json --json

# 5) 리팩토링 전후 스캔 비교 및 로컬 테스트 PostgreSQL relfilenode·이중 호환 실측
./refactor-selector.py verify --before before.json --after after.json --test-cmd "python3 -m unittest" --json
./refactor-selector.py verify --pg-dsn "postgresql://localhost:5432/testdb" --pg-sql migration.sql --json

# 6) 테스트 · 블랙박스 CLI 계약 감사 · 린트 · 문서 정합성 일괄 검증
python3 -B -m unittest discover -s tests -v
cli-audit ./refactor-selector.py --help-contract --broken-pipe --strict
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
| **도메인 JSON 스키마** | [`schemas/`](schemas/) | `refactor-preflight.v1`, `refactor-scan.v1`, `refactor-selection.v1`, `refactor-pg-plan.v1`, `refactor-advisor.v1` 스키마 5종 |
| **표준 검증 리포트** | [`docs/docsync/VERIFICATION.md`](docs/docsync/VERIFICATION.md) | `docsync` 단일 사실 원장 기반 결정론 검증 요약 |

---

## 5. 적용 경계 및 라이선스

- **적용 경계**: 비즈니스 규칙 변경·도메인 모델 재설계 같은 비기계적 변경은 범위에서 제외합니다. 데이터베이스 리팩토링 엔진은 **PostgreSQL 단일 고정**이며 MySQL·Oracle·SQLite 락 규칙은 다루지 않습니다. 운영 데이터베이스 접속은 기본 차단되며(`--pg-dsn` 로컬 호스트 강제), 내부에 원격 `HTTP` 응용 프로그래밍 인터페이스 호출이나 인증 키를 포함하지 않습니다(`AE-09`).
- **라이선스**: 본 저장소는 `GNU AGPL-3.0-only` 라이선스를 따릅니다([`LICENSE`](LICENSE)).
