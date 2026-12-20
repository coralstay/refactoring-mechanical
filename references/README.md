---
title: refactoring-mechanical-references
description: 워크스페이스 명령줄 인터페이스(CLI) 규칙 정본 12종 미러 및 독트리·배포 서비스 다언어·데이터베이스 테이블 리팩토링 출처 색인
authors: [coralstay, ai-antigravity]
license: AGPL-3.0-only
status: draft
created_date: '2026-12-20'
updated_date: '2026-12-20'
---

# 참고 규격 및 정본 출처 (`references/`)

<!-- [왜] 신규 명령줄 인터페이스 도구(refactoring-mechanical)가 워크스페이스 CLI 계약(CLI-01~CLI-09, AE-01~AE-09)과 독트리(freeride) 기반 다언어·데이터베이스 테이블 리팩토링 근거를 자립적으로 참조하고 검증할 수 있어야 한다. -->
<!-- [동작] engineering-baselines 및 bin 저장소의 기존 CLI 규칙·평가 루브릭·품질 게이트 정본 12종을 본 디렉터리 하위에 원형 보존하고, freeride(doctree) 및 실전 서비스 13개 언어군과 신규 데이터베이스 테이블 리팩토링 정본의 매핑을 색인한다. -->
<!-- [확인] references/ 하위 12개 정본 파일 존재 여부, cli-audit --strict, source-header lint --strict, docsync check --strict 실행으로 정합성을 검증한다. -->
<!-- [한계] references/ 하위 CLI 규칙 파일은 engineering-baselines 및 bin 정본의 스냅샷 미러이므로 원본 규격 개정 시 재동기화가 필요하며, 저작권 원서 PDF 본문은 수록하지 않는다. -->

## 1. 워크스페이스 명령줄 인터페이스 규칙 정본 미러 (12종)

| 구분 | 로컬 미러 경로 | 원본 정본 저장소 | 핵심 규격 |
| :--- | :--- | :--- | :--- |
| **표준 10선 기준서** | [`cli-standards/01-canonical-cli-standards.md`](cli-standards/01-canonical-cli-standards.md) | `coralstay/engineering-baselines` | POSIX.1-2024 §12.2 · GNU · `clig.dev` · 12-Factor · XDG · `NO_COLOR` · `sysexits(3)` · RFC 2119 · SemVer |
| **에이전트 친화 규격** | [`cli-standards/02-agent-ergonomic-cli-spec.md`](cli-standards/02-agent-ergonomic-cli-spec.md) | `coralstay/engineering-baselines` | `AE-01`~`AE-09` (JSON 봉투, 비대화형, 2단계 `dry-run`, 결정론 정렬, 파이프 전용 통신) |
| **통합 도움말·입출력 규격** | [`cli-standards/03-unified-help-and-io-spec.md`](cli-standards/03-unified-help-and-io-spec.md) | `coralstay/engineering-baselines` | 표준 6절 도움말(`CLI-08`), 공통 동사/옵션, `JSON Schema 2020-12`(`CLI-07`), `SIGPIPE 141`(`CLI-09`) |
| **평가 루브릭 (6대 축)** | [`cli-standards/experiment-rubric.md`](cli-standards/experiment-rubric.md) | `coralstay/engineering-baselines` | 정확성·규범 준수율·안전 게이트·결정론·효율성·마찰 비용 6축 평가 기준 |
| **품질 게이트 운영 가이드** | [`cli-standards/engineering-baselines-guide.md`](cli-standards/engineering-baselines-guide.md) | `coralstay/engineering-baselines` | `cli-audit` · `cli-catalog` · `cli-matrix` · `arch-fitness`(`FF-01`~`FF-08`) · `mut-audit` 기준서 |
| **JSON 봉투 스키마** | [`schemas/cli-envelope.v1.schema.json`](schemas/cli-envelope.v1.schema.json) | `coralstay/engineering-baselines` | `--json` / `--format json` 6키 최상위 봉투 계약 |
| **NDJSON 스트림 스키마** | [`schemas/cli-ndjson-record.v1.schema.json`](schemas/cli-ndjson-record.v1.schema.json) | `coralstay/engineering-baselines` | `--format ndjson` 레코드 단위 스트리밍 계약 |
| **오류 봉투 스키마** | [`schemas/cli-error.v1.schema.json`](schemas/cli-error.v1.schema.json) | `coralstay/engineering-baselines` | `AE-04` 복구 명령(`fix`) 포함 구조화 오류 계약 |
| **카탈로그 스키마** | [`schemas/cli-catalog.v1.schema.json`](schemas/cli-catalog.v1.schema.json) | `coralstay/engineering-baselines` | `bin-cli-catalog.json` 단일 정본 등록 계약 |
| **턴 스냅샷 스키마** | [`schemas/cli-turn-snapshot.v1.schema.json`](schemas/cli-turn-snapshot.v1.schema.json) | `coralstay/engineering-baselines` | `cli-matrix` 매 턴 실행 계측 계약 |
| **계약 점검 체크리스트** | [`templates/cli-contract-checklist-template.md`](templates/cli-contract-checklist-template.md) | `coralstay/engineering-baselines` | 신규 명령줄 도구 배포·`~/githubs/bin` 등록 전 점검표 |
| **전역 허브 보안 경계** | [`workspace/bin-security-boundary.md`](workspace/bin-security-boundary.md) | `coralstay/bin` | 단일 허브 불변식(`R1`·`R2`), OS 명령 충돌 차단, 도메인 분리 |

- **외부 원문 표준 스냅샷 아카이브 (별도 보관)**: POSIX.1-2024, GNU CLI, `clig.dev`, `NO_COLOR`, XDG 원문 HTML 5종은 공개 저장소 HTML 스캔 오염 방지를 위해 중복 복제하지 않고 `freeride/references/drive-staging/03-cli-posix-standards/` 및 `01-canonical-cli-standards.md` 공식 URL로 참조합니다.

## 2. 독트리(`freeride`) 리팩토링 정본 자료 (`references/doctree/`)

독트리(`freeride`) 코퍼스, 공개 표준, 신규 데이터베이스 테이블 리팩토링 정본 및 관계형 데이터베이스 실무 사례를 아래 3개 파일로 정리해 보관합니다.

| 구분 | 로컬 경로 | 내용 |
| :--- | :--- | :--- |
| **독트리 리팩토링 서지·표준 카탈로그** | [`doctree/refactoring-corpus-catalog.md`](doctree/refactoring-corpus-catalog.md) | 5대 공학 분야 실물 검증 서지 100권(`ISBN-13`) 및 테스트·아키텍처·스타일 공개 표준 16종 색인 |
| **데이터베이스 테이블 리팩토링 정본** | [`doctree/database-table-refactoring.md`](doctree/database-table-refactoring.md) | `freeride/databases/docs/database-table-refactoring.md` 동기화 본(Ambler·Sadalage 6대 범주, `Expand-Migrate-Contract`, 4대 엔진 락-안전 DDL) |
| **관계형 데이터베이스 실무 사례** | [`doctree/rdb-refactoring-case-studies.md`](doctree/rdb-refactoring-case-studies.md) | 스키마 고정 방식 불가 근거, 데이터 마이그레이션 필수 구조, GitLab·GitHub(`gh-ost`)·GoCardless/Stripe·`pgroll` 실무 사례 |

## 3. 독트리(`freeride`) 및 실전 배포 서비스 기반 1차 지원 13개 언어군 · 8개 프레임워크

`freeride` 독트리 전수 트랙·신규 데이터베이스 테이블 리팩토링 정본(`freeride/databases/docs/database-table-refactoring.md`)과 실제 워크스페이스 서비스(`toy-project/settlebook`, `toy-project/pdf-flow-server`, `toy-project/pdf-flow-markdown`, `enclave-ssh-queue`, `infra-cost-radar`, `cli-showcase`) 및 `Blazor` 스택을 반영한 13개 언어군 매핑입니다.

| 언어군 (`language_id`) | 확장자 · 대상 | 독트리 트랙 · 실전 서비스 근거 | 연계 정적 · 검증 도구 |
| :--- | :--- | :--- | :--- |
| **`python`** | `.py`, `.pyi` | `handcrafted-python`, `pdf-flow-server`(FastAPI·Alembic), `pdf-flow-markdown` | `ruff`, `vulture`, `pytest`, `unittest` |
| **`c`** | `.c`, `.h` | `handcrafted-cpp`, `networking`, `ebpf-wire-to-code-tracer` | `clang-tidy`, `clang-format`, `cppcheck` |
| **`cpp`** | `.cpp`, `.cc`, `.cxx`, `.hpp`, `.hh`, `.hxx` | `handcrafted-cpp`, `coding-style-refactoring-principles` | `clang-tidy`, `clang-format`, `googletest` |
| **`java`** | `.java` | `handcrafted-java`, `settlebook`(Spring Boot), `pg-orm-boundary-lab` | `openrewrite`, `spotless`, `checkstyle`, `junit5` |
| **`kotlin`** | `.kt`, `.kts` | `handcrafted-java`, `settlebook`, `pg-orm-boundary-lab` | `ktlint`, `detekt`, `gradle` |
| **`javascript`** | `.js`, `.jsx`, `.mjs`, `.cjs` | `handcrafted-ts`, `cli-showcase`, `settlebook` | `eslint`, `biome`, `vitest`, `jscodeshift` |
| **`typescript`** | `.ts`, `.tsx`, `.mts`, `.cts` | `handcrafted-ts`, `settlebook`(React 19·Next.js 16), `pdf-flow-server`(React 19·Vite) | `tsc`, `eslint`, `biome`, `vitest`, `playwright` |
| **`html-css`** | `.html`, `.htm`, `.css`, `.scss`, `.sass`, `.less` | `cli-showcase`, `settlebook`(Tailwind CSS), `pdf-flow-server` | `stylelint`, `prettier`, `htmlhint`, `playwright` |
| **`csharp-blazor`** | `.cs`, `.razor`, `.cshtml`, `.csproj` | Blazor 컴포넌트/코드비하인드 및 .NET 서비스 대상 | `dotnet-format`, `roslyn-analyzers`, `bunit`, `xunit` |
| **`swift`** | `.swift`, `Package.swift` | `enclave-ssh-queue`(Swift 6), `infra-cost-radar`(Swift 6) | `swiftformat`, `swiftlint`, `swift-test` |
| **`sql-database`** | `.sql`, PostgreSQL/Alembic/Flyway 마이그레이션 (PostgreSQL 단일 고정) | `databases` 18종 + **`freeride/databases/docs/database-table-refactoring.md`**, `settlebook`, `pdf-flow-server`, `pg-orm-boundary-lab` | `sqlfluff`, `squawk`, `pgroll`, `pg_repack`, `flyway`, `alembic`, `psql` |
| **`shell`** | `.sh`, `.bash`, `.zsh` | `cloud-devops`, `handcrafted-cpp`, `networking`, `software-architecture` | `shellcheck`, `shfmt`, `bats`, `shellspec` |
| **`iac-config`** | `.tf`, `.tfvars`, `.hcl`, `Dockerfile`, CI/Kubernetes `.yaml`/`.yml` | `cloud-devops`, `settlebook`, `pdf-flow-server` | `terraform`, `tflint`, `actionlint`, `kubeconform`, `checkov` |

## 4. 공통 리팩토링 원칙 원전 (`freeride/coding-style-refactoring-principles`)

- Martin Fowler, *Refactoring: Improving the Design of Existing Code (2nd Edition)* (`ISBN 9791162242742`)
- Michael C. Feathers, *Working Effectively with Legacy Code* (`ISBN 9791161752075`)
- Kent Beck, *Tidy First?* (`ISBN 9791169218139`)
- Joshua Kerievsky, *Refactoring to Patterns* (`ISBN 9788991268920`)
- Scott W. Ambler & Pramod J. Sadalage, *Refactoring Databases: Evolutionary Database Design* (`ISBN 9780321293534`)
- Martin Fowler & Danilo Sato, *Parallel Change (Expand and Contract)* (<https://martinfowler.com/bliki/ParallelChange.html>)
