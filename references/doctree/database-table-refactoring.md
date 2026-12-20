---
title: database-table-refactoring
description: 진화적 데이터베이스 설계(Ambler·Sadalage), Expand-Migrate-Contract 무중단 스키마 전환, 엔진별 락-안전 DDL 및 테이블 리팩토링 카탈로그 정본
authors: [coralstay, ai-antigravity]
license: AGPL-3.0-only
status: draft
created_date: '2026-12-20'
updated_date: '2026-12-20'
---

# 데이터베이스 테이블 · 스키마 기계적 리팩토링 정본

<!-- [왜] 기존 databases 트랙 코퍼스 18종에는 SQL 쿼리 작성과 실행 계획 튜닝은 포함되나, 운영 중인 테이블 구조·제약·인덱스를 행위 보존과 무중단 원칙으로 변경하는 테이블 리팩토링 정본이 누락되어 있다. -->
<!-- [동작] Ambler·Sadalage 6대 범주 테이블 리팩토링 카탈로그, Parallel Change(Expand-Migrate-Contract) 3단계 전환 절차, PostgreSQL·MySQL·Oracle·SQLite 락-안전 DDL 매트릭스, 사전·사후 행위 보존 검증 게이트를 정리한다. -->
<!-- [확인] freeride/references/registry.yaml 표준·도구 등록, doctree oss render --strict, source-header lint --strict, docsync check --strict 실행으로 정합성을 검증한다. -->
<!-- [한계] 본 문서는 기계적 스키마 구조 변환과 무중단 전환 전략을 다루며, 도메인 모델 자체를 재정의하는 비즈니스 규칙 변경 및 분산 샤딩 재설계는 적용 범위에서 제외한다. -->

## 1. 진화적 데이터베이스 설계와 6대 리팩토링 범주

Scott W. Ambler와 Pramod J. Sadalage의 *Refactoring Databases: Evolutionary Database Design* (Addison-Wesley, ISBN `9780321293534`)은 데이터베이스 리팩토링을 **"정보 의미론(informational semantics)과 외부 행위(behavioral semantics)를 보존하면서 데이터베이스 스키마 설계를 점진적으로 개선하는 작은 변환"**으로 정의한다.

| 범주 | 대표 테이블 리팩토링 기법 | 핵심 안전 장치 |
| :--- | :--- | :--- |
| **구조 (Structural)** | 테이블 분할(`Split Table`), 테이블 병합(`Merge Tables`), 컬럼 이름 변경(`Rename Column`), 컬럼 분리(`Split Column`), 컬럼 병합(`Merge Columns`), 컬럼 타입 변경(`Replace Column`), 대리 키 도입(`Introduce Surrogate Key`), 중복 컬럼 이동(`Move Column`) | 과도기 뷰(View)·트리거 또는 애플리케이션 이중 쓰기(Dual Write) 유지 |
| **데이터 품질 (Data Quality)** | `NOT NULL` 제약 도입(`Make Column Non-Nullable`), 조회 테이블 도입(`Introduce Lookup Table`), 기본값 도입(`Introduce Default Value`), `CHECK` 제약 도입(`Add Check Constraint`), 계산 컬럼 도입(`Introduce Calculated Column`) | 기존 위반 행 정제(Backfill) 완료 후 비차단 검증(`NOT VALID` -> `VALIDATE`) |
| **참조 무결성 (Referential Integrity)** | 외래 키 제약 추가(`Add Foreign Key Constraint`), 고아 레코드 정리 후 참조 무결성 강화, 다대다 교차 테이블 도입(Jaywalking 제거) | 고아 행 사전 검사, 참조 컬럼 인덱스 선행 생성, `NOT VALID` 단계적 활성화 |
| **아키텍처 (Architectural)** | 읽기 전용 스냅샷 테이블·구체화 뷰 도입, 이력/감사 테이블 분리, CRUD 접근 경계 캡슐화 | 쓰기 경로와 읽기 경로의 최종 일관성 허용 지연 명시 |
| **메서드 (Method)** | 저장 프로시저·트리거·뷰 내부 로직 분리 및 파라미터화, 중복 SQL 조건의 뷰·함수 추출 | 호출 시그니처 유지 및 회귀 데이터셋 결과 비교 |
| **변환 (Transformations)** | 데이터 마이그레이션(인코딩·단위·정규화 변환), 스키마 버전 관리 도입(`Flyway`/`Liquibase`/`pgroll`) | 배치 단위 백필(Primary Key 범위 청크) 및 멱등 재실행 보장 |

## 2. Parallel Change (Expand · Migrate · Contract) 3단계 절차

운영 중인 애플리케이션의 구버전과 신버전이 동시에 실행되는 롤링 배포 환경에서는 직접적인 `ALTER TABLE ... RENAME`이나 `DROP COLUMN`이 즉시 장애를 유발한다. Martin Fowler와 Danilo Sato의 *Parallel Change (Expand and Contract)* 패턴에 따라 모든 파괴적 테이블 리팩토링은 최소 3개 배포 단계로 분해한다.

1. **확장 (`Expand`)**:
   - 기존 컬럼·테이블을 건드리지 않고 새 컬럼(초기에는 `NULL` 허용 또는 안전한 기본값), 새 테이블, 호환 뷰, 또는 섀도우 구조를 추가한다.
   - 애플리케이션이 구 구조와 신 구조에 **이중 쓰기(Dual Write)**를 수행하되 읽기는 기존 구조를 유지한다.
2. **이행 (`Migrate`)**:
   - 과거 데이터를 기본 키(`Primary Key`) 범위로 분할한 소규모 배치(Throttled Batch Backfill)로 복사·변환하고, Write-Ahead Log (사전 기록 로그) 및 복제 지연(Replication Lag) 임계치를 감시한다.
   - 구·신 데이터 체크섬과 행 수 일치를 검증한 뒤, 애플리케이션 읽기를 신 구조로 전환한다.
3. **수축 (`Contract`)**:
   - 안정화 기간 동안 구 구조 참조 쿼리 `0건`을 확인한 뒤, 구 구조 쓰기 코드를 제거하고 최종적으로 구 컬럼·임시 트리거·구 테이블을 삭제한다.

## 3. 엔진별 락-안전 DDL (Data Definition Language) 전략 매트릭스

| 작업 유형 | PostgreSQL 안전 전략 | MySQL 8.0 (`InnoDB`) 안전 전략 | SQLite 안전 전략 | Oracle 안전 전략 |
| :--- | :--- | :--- | :--- | :--- |
| **컬럼 추가** | 기본값 없는 `NULL` 허용 또는 비휘발성(Non-volatile) 상수 기본값 사용(11+ 메타데이터 전용), `SET lock_timeout` 필수 | 끝 위치 추가 시 `ALGORITHM=INSTANT, LOCK=NONE` 확인 | `ALTER TABLE ADD COLUMN` (기본값 상수) | 11g+ `NOT NULL DEFAULT` 메타데이터 최적화 확인 |
| **`NOT NULL` / `CHECK` 추가** | `ADD CONSTRAINT ... CHECK (col IS NOT NULL) NOT VALID` -> `VALIDATE CONSTRAINT` -> `SET NOT NULL` | 대용량 테이블은 `gh-ost` 섀도우 테이블 스왑 사용 | 12단계 테이블 재생성 패턴(트랜잭션 내 복사·교체) | `ENABLE NOVALIDATE` 후 `VALIDATE` 분리 |
| **인덱스 생성 · 삭제** | `CREATE INDEX CONCURRENTLY` / `DROP INDEX CONCURRENTLY` (트랜잭션 블록 외부 실행) | `ALGORITHM=INPLACE, LOCK=NONE` | 오프라인 유지보수 창 또는 쓰기 경합 낮은 구간 실행 | `CREATE INDEX ... ONLINE` |
| **컬럼 이름 변경 · 타입 축소 · 테이블 분할** | 직접 `RENAME`/`ALTER TYPE` 금지 -> `Expand-Migrate-Contract` 또는 `pgroll` 이중 스키마 뷰 활용 | `Expand-Migrate-Contract` 또는 `gh-ost` 바이너리 로그 기반 섀도우 스왑 | 12단계 테이블 재생성 패턴 + `PRAGMA foreign_key_check` | `DBMS_REDEFINITION` 온라인 테이블 재정의 |
| **외래 키 추가** | 참조 컬럼 인덱스 선행 생성 -> `ADD CONSTRAINT ... FOREIGN KEY ... NOT VALID` -> `VALIDATE CONSTRAINT` | 인덱스 선행 확인 후 `ALGORITHM=INPLACE` 또는 `gh-ost` | 12단계 테이블 재생성 + `PRAGMA foreign_key_check` | `NOVALIDATE` -> `VALIDATE` 단계적 적용 |

## 4. 기계적 테이블 리팩토링 사전·사후 검증 게이트

1. **사전 정적 게이트**:
   - `sqlfluff`: SQL 방언별 구문·스타일 일관성 검사.
   - `squawk`: PostgreSQL 마이그레이션에서 락 대기열(`ACCESS EXCLUSIVE`), 비동시 인덱스, 비안전 타입 변경, 미인덱스 외래 키 정적 탐지.
   - 세션 보호: 마이그레이션 스크립트 선두에 `lock_timeout`과 `statement_timeout` 선언 여부 검사.
2. **행위 보존 검증 게이트**:
   - **스키마 동등성**: 마이그레이션 전후 예상 DDL 스냅샷과 실제 카탈로그 메타데이터 대조.
   - **데이터 불변식**: 변환 대상 행 수, `NULL` 비율, 합계/해시 체크섬, 외래 키 고아 레코드 `0건` 검증.
   - **양방향 호환성**: 구버전 애플리케이션 쿼리와 신버전 애플리케이션 쿼리가 과도기 스키마에서 모두 통과하는지 통합 테스트로 확인.
   - **가역성 검증**: 롤백 스크립트 또는 `pgroll rollback`으로 이전 버전 복귀 가능 여부 확인.

## 5. 관계형 데이터베이스 실무 사례 및 스키마 고정 방식 불가 근거

코드 리팩토링은 메모리 내 프로세스만 교체하면 되지만, 관계형 데이터베이스(`Relational Database`)는 **영속 데이터 보존, 롤링 배포 중 구·신 애플리케이션 버전 동시 호환, 메타데이터·배타 락(`ACCESS EXCLUSIVE`) 큐잉 방지**라는 3가지 제약이 동시에 작용한다. 따라서 단일 배포에서 스키마를 즉시 바꾸는 스키마 고정 방식(`ALTER TABLE ... RENAME/DROP/ALTER TYPE`)은 서비스 정지 없이는 행위 보존이 불가능하며, 반드시 **스키마 변경(`DDL`) 뒤에 배치 데이터 백필·이중 쓰기·과도기 정리 마이그레이션(`DML` + 다중 릴리스)**이 결합되어야 한다.

| 사례 (엔진) | 핵심 문제 | 검증된 무중단 리팩토링 해법 |
| :--- | :--- | :--- |
| **GitLab (PostgreSQL)** | 롤링 업데이트 중 ActiveRecord 스키마 캐시와 구버전 노드가 삭제·변경된 컬럼을 참조해 `PG::UndefinedColumn` 장애 발생 | **3-릴리스 절차** 강제: `Release M`(코드 참조 제거 + `ignore_column`) -> `Release M+1`(배포 후 마이그레이션으로 컬럼 물리 삭제) -> `Release M+2`(`ignore_column` 정리) |
| **GitHub `gh-ost` (MySQL)** | 트리거 기반 온라인 스키마 변경(`pt-online-schema-change`)이 고부하 테이블에서 락 경합과 트랜잭션 지연 유발 | **무트리거 바이너리 로그(`binlog`) 스트리밍**: 빈 섀도우 테이블(`_gho`) 생성 -> 기본 키 청크 백필 + `binlog` 비동기 반영 -> 복제 지연 기반 동적 스로틀링 -> 원자적 `RENAME TABLE` 스왑 |
| **GoCardless · Stripe (PostgreSQL)** | 장기 조회 쿼리 뒤에 `ALTER TABLE`이 대기하면 모든 후속 읽기·쓰기가 락 대기열에 막혀 커넥션 풀 고갈 | 세션 선두 `SET lock_timeout = '2s'` 강제 + `CREATE INDEX CONCURRENTLY` + `ADD CONSTRAINT ... NOT VALID` 후 `VALIDATE CONSTRAINT` + `Expand-Backfill-DualWrite-Contract` |
| **`pgroll` · `pg_repack` (PostgreSQL)** | 컬럼 타입 변경·테이블 재작성 시 구·신 애플리케이션 스키마 동시 서빙 및 무잠금 물리 재구성 필요 | `pgroll` 이중 버전 스키마 뷰 기반 가역적 전환 및 `pg_repack` 무잠금 물리 테이블 재구성 |

## 6. 정본 출처 및 연계 도구

- **원전 · 패턴**:
  - Scott W. Ambler & Pramod J. Sadalage, *Refactoring Databases: Evolutionary Database Design* (Addison-Wesley, ISBN `9780321293534`, <https://martinfowler.com/articles/evodb.html>)
  - Martin Fowler & Danilo Sato, *Parallel Change (Expand and Contract)* (<https://martinfowler.com/bliki/ParallelChange.html>)
- **엔진 공식 문서**:
  - PostgreSQL Explicit Locking & Online DDL (<https://www.postgresql.org/docs/current/explicit-locking.html>)
  - MySQL 8.0 InnoDB and Online DDL Operations (<https://dev.mysql.com/doc/refman/8.0/en/innodb-online-ddl.html>)
- **자동화 · 정적 린트 도구** (`freeride/references/registry.yaml` 등록):
  - `squawk` (<https://github.com/sbdchd/squawk>) · `pgroll` (<https://github.com/xataio/pgroll>) · `gh-ost` (<https://github.com/github/gh-ost>) · `flyway` (<https://github.com/flyway/flyway>)
