---
title: refactor-selector-references
description: 워크스페이스 명령줄 인터페이스(CLI) 규칙 정본 10종 미러 및 doctree 다언어·데이터베이스 테이블 리팩토링 출처 색인
authors: [coralstay, ai-antigravity]
license: AGPL-3.0-only
status: draft
created_date: '2026-12-20'
updated_date: '2026-12-20'
---

# 참고 규격 및 정본 출처 (`references/`)

<!-- [왜] 신규 명령줄 인터페이스 도구(refactor-selector)가 워크스페이스 CLI 계약(CLI-01~CLI-09, AE-01~AE-09)과 독트리(freeride) 기반 다언어·데이터베이스 테이블 리팩토링 근거를 자립적으로 참조하고 검증할 수 있어야 한다. -->
<!-- [동작] engineering-baselines 및 bin 저장소의 기존 CLI 규칙 정본 10종을 본 디렉터리 하위에 원형 보존하고, freeride(doctree)에서 확인한 리팩토링 대상 9개 언어군과 신규 데이터베이스 테이블 리팩토링 정본의 매핑을 색인한다. -->
<!-- [확인] references/ 하위 10개 파일 존재 여부, cli-audit --strict, source-header lint --strict, docsync check --strict 실행으로 정합성을 검증한다. -->
<!-- [한계] references/ 하위 CLI 규칙 파일은 engineering-baselines 및 bin 정본의 스냅샷 미러이므로 원본 규격 개정 시 재동기화가 필요하며, 저작권 원서 PDF 본문은 수록하지 않는다. -->

## 1. 워크스페이스 명령줄 인터페이스 규칙 정본 미러 (10종)

| 구분 | 로컬 미러 경로 | 원본 정본 저장소 | 핵심 규격 |
| :--- | :--- | :--- | :--- |
| **표준 10선 기준서** | [`cli-standards/01-canonical-cli-standards.md`](cli-standards/01-canonical-cli-standards.md) | `coralstay/engineering-baselines` | POSIX.1-2024 §12.2 · GNU · `clig.dev` · 12-Factor · XDG · `NO_COLOR` · `sysexits(3)` · RFC 2119 · SemVer |
| **에이전트 친화 규격** | [`cli-standards/02-agent-ergonomic-cli-spec.md`](cli-standards/02-agent-ergonomic-cli-spec.md) | `coralstay/engineering-baselines` | `AE-01`~`AE-09` (JSON 봉투, 비대화형, 2단계 `dry-run`, 결정론 정렬, 파이프 전용 통신) |
| **통합 도움말·입출력 규격** | [`cli-standards/03-unified-help-and-io-spec.md`](cli-standards/03-unified-help-and-io-spec.md) | `coralstay/engineering-baselines` | 표준 6절 도움말(`CLI-08`), 공통 동사/옵션, `JSON Schema 2020-12`(`CLI-07`), `SIGPIPE 141`(`CLI-09`) |
| **JSON 봉투 스키마** | [`schemas/cli-envelope.v1.schema.json`](schemas/cli-envelope.v1.schema.json) | `coralstay/engineering-baselines` | `--json` / `--format json` 6키 최상위 봉투 계약 |
| **NDJSON 스트림 스키마** | [`schemas/cli-ndjson-record.v1.schema.json`](schemas/cli-ndjson-record.v1.schema.json) | `coralstay/engineering-baselines` | `--format ndjson` 레코드 단위 스트리밍 계약 |
| **오류 봉투 스키마** | [`schemas/cli-error.v1.schema.json`](schemas/cli-error.v1.schema.json) | `coralstay/engineering-baselines` | `AE-04` 복구 명령(`fix`) 포함 구조화 오류 계약 |
| **카탈로그 스키마** | [`schemas/cli-catalog.v1.schema.json`](schemas/cli-catalog.v1.schema.json) | `coralstay/engineering-baselines` | `bin-cli-catalog.json` 단일 정본 등록 계약 |
| **턴 스냅샷 스키마** | [`schemas/cli-turn-snapshot.v1.schema.json`](schemas/cli-turn-snapshot.v1.schema.json) | `coralstay/engineering-baselines` | `cli-matrix` 매 턴 실행 계측 계약 |
| **계약 점검 체크리스트** | [`templates/cli-contract-checklist-template.md`](templates/cli-contract-checklist-template.md) | `coralstay/engineering-baselines` | 신규 명령줄 도구 배포·`~/githubs/bin` 등록 전 점검표 |
| **전역 허브 보안 경계** | [`workspace/bin-security-boundary.md`](workspace/bin-security-boundary.md) | `coralstay/bin` | 단일 허브 불변식(`R1`·`R2`), OS 명령 충돌 차단, 도메인 분리 |

## 2. 독트리(`freeride`) 전수 조사 기반 1차 지원 언어 및 리팩토링 출처

`freeride/doctree/config/category_tree.yaml`, `freeride/*/.doctree-track.yaml`, `freeride/doctree/docs/VERIFIED_LIBRARY_CATALOG.md`, `freeride/references/registry.yaml` 및 신규 추가된 `freeride/databases/docs/database-table-refactoring.md`에서 식별한 리팩토링 대상 9개 언어군과 근거 정본입니다.

| 언어군 (`language_id`) | 확장자 · 대상 | 독트리 트랙 및 근거 문헌 | 연계 정적 · 검증 도구 |
| :--- | :--- | :--- | :--- |
| **`python`** | `.py`, `.pyi` | `handcrafted-python`, `coding-style-refactoring-principles` (*Fluent Python*, *PEP 8/257/484/517*, *리팩터링 2판*, *Tidy First?*) | `ruff`, `vulture`, `unittest`/`pytest`, `mut-audit` |
| **`c`** | `.c`, `.h` | `handcrafted-cpp`, `networking` (*전문가를 위한 C*, *TLPI 1/2*, *ARM 리눅스 커널*, `ISO/IEC 9899`) | `clang-tidy`, `clang-format`, `cppcheck` |
| **`cpp`** | `.cpp`, `.cc`, `.cxx`, `.hpp`, `.hh`, `.hxx` | `handcrafted-cpp`, `coding-style-refactoring-principles` (*A Tour of C++*, *C++17 STL*, *전문가를 위한 C++*, `ISO/IEC 14882`) | `clang-tidy`, `clang-format`, `googletest` |
| **`java`** | `.java` | `handcrafted-java`, `coding-style-refactoring-principles` (*이펙티브 자바 3판*, *모던 자바 인 액션*, *자바로 배우는 리팩토링 입문*, *JUnit in Action 3판*, *Spring/JPA*) | `openrewrite`, `spotless`, `checkstyle`, `junit5` |
| **`kotlin`** | `.kt`, `.kts` | `handcrafted-java` (*Atomic Kotlin*, *이펙티브 코틀린*, `Kotlin Language Specification`) | `ktlint`, `detekt`, `gradle` |
| **`javascript-typescript`** | `.ts`, `.tsx`, `.js`, `.jsx`, `.mjs`, `.cjs` | `handcrafted-ts`, `coding-style-refactoring-principles`, `databases` (*모던 자바스크립트 Deep Dive*, *이펙티브 타입스크립트*, *리팩터링 2판*, `ECMA-262`) | `tsc`, `eslint`, `biome`, `jscodeshift` |
| **`sql-database`** | `.sql`, 마이그레이션(`migrations/`, `flyway/`, `liquibase/`, `alembic/`, `prisma/`) | `databases` 18종(*SQL 안티패턴*, *SQL 쿡북*, *Oracle 성능 고도화*, *MySQL 8.0*) + **`freeride/databases/docs/database-table-refactoring.md`** (*Refactoring Databases* ISBN `9780321293534`, *Parallel Change*, PostgreSQL/MySQL Online DDL) | `sqlfluff`, `squawk`, `pgroll`, `gh-ost`, `flyway` |
| **`shell`** | `.sh`, `.bash`, `.zsh` | `cloud-devops`, `handcrafted-cpp`, `networking`, `software-architecture` (*Efficient Linux at the Command Line*, `POSIX.1-2024`) | `shellcheck`, `shfmt`, `bats`, `shellspec` |
| **`iac-config`** | `.tf`, `.tfvars`, `.hcl`, CI/Kubernetes `.yaml`/`.yml` | `cloud-devops`, `software-architecture` (*Kubernetes*, *Docker*, *Terraform*, *AWS Well-Architected*) | `terraform fmt`, `tflint`, `actionlint`, `kubeconform`, `checkov` |

## 3. 공통 리팩토링 원칙 원전 (`freeride/coding-style-refactoring-principles`)

- Martin Fowler, *Refactoring: Improving the Design of Existing Code (2nd Edition)* (`ISBN 9791162242742`)
- Michael C. Feathers, *Working Effectively with Legacy Code* (`ISBN 9791161752075`)
- Kent Beck, *Tidy First?* (`ISBN 9791169218139`)
- Joshua Kerievsky, *Refactoring to Patterns* (`ISBN 9788991268920`)
- Scott W. Ambler & Pramod J. Sadalage, *Refactoring Databases: Evolutionary Database Design* (`ISBN 9780321293534`)
- Martin Fowler & Danilo Sato, *Parallel Change (Expand and Contract)* (<https://martinfowler.com/bliki/ParallelChange.html>)
