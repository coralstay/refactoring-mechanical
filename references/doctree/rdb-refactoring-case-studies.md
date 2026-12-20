---
title: rdb-refactoring-case-studies
description: 관계형 데이터베이스(RDB) 무중단 리팩토링 제약, 스키마 고정 방식 불가 근거, 데이터 마이그레이션 필수 구조 및 산업계 실무 사례 정본
authors: [coralstay, ai-antigravity]
license: AGPL-3.0-only
status: draft
created_date: '2026-12-20'
updated_date: '2026-12-20'
---

# 관계형 데이터베이스(RDB) 무중단 리팩토링 원리 및 실무 사례

<!-- [왜] 코드 리팩토링과 달리 관계형 데이터베이스 리팩토링은 영속 데이터, 동시 접속, 테이블 락 제약이 겹쳐 단발 스키마 교체(스키마 고정 방식)로는 외부 실행 동작 보존이 성립하지 않음을 근거와 실무 사례로 명확히 정리한다. -->
<!-- [동작] 코드 vs 관계형 데이터베이스 리팩토링의 구조적 차이, 스키마 변경(DDL) 뒤에 데이터 마이그레이션(DML)·과도기 호환이 필수인 이유, GitLab·GitHub(gh-ost)·GoCardless/Stripe·pgroll 실무 사례 4종을 정리한다. -->
<!-- [확인] source-header lint --strict 및 docsync check --strict 실행으로 문서 규약과 정합성을 검증한다. -->
<!-- [한계] 본 문서는 단일·복제 관계형 데이터베이스의 온라인 스키마 리팩토링을 다루며, 분산 샤딩 재분배와 이벤트 소싱 재구축은 별도 아키텍처 전환 범위로 분리한다. -->

## 1. 왜 관계형 데이터베이스 리팩토링은 코드 리팩토링보다 어려운가

마틴 파울러의 리팩토링 정의는 **"외부 실행 동작(observable behavior)을 바꾸지 않고 내부 구조만 개선하는 것"**이다. 애플리케이션 코드 리팩토링은 무상태(stateless) 프로세스를 새 바이너리로 교체하면 끝나지만, 관계형 데이터베이스(`Relational Database`)에서는 아래 3가지 물리적·운영적 제약이 동시에 작동한다.

1. **영속 상태(Persistent Data) 보존**: 테이블 구조를 바꾸는 순간 이미 디스크에 저장된 수백만~수억 행의 기존 데이터 의미론(informational semantics)이 손상 없이 새 구조로 이어져야 한다.
2. **롤링 배포 중 구·신 버전 동시 공존**: 무중단 배포 중에는 구버전 애플리케이션 노드와 신버전 애플리케이션 노드가 **같은 데이터베이스 스키마에 동시에 쿼리**를 보낸다. ORM(ActiveRecord·Hibernate·SQLAlchemy 등)은 기동 시점에 테이블 스키마 메타데이터를 캐시하므로, 컬럼 하나만 즉시 삭제하거나 이름을 바꿔도 구버전 노드에서 즉시 오류가 발생한다.
3. **메타데이터 · 배타 락(`ACCESS EXCLUSIVE`) 큐잉**: 단발 `ALTER TABLE`이나 비동시 `CREATE INDEX`는 테이블 전체 배타 락을 요청한다. 선행 장기 조회 쿼리가 끝나기를 기다리는 동안 뒤따르는 모든 읽기·쓰기 요청이 락 대기열에 쌓여 커넥션 풀이 고갈되고 서비스가 중단된다.

## 2. 스키마 고정 방식 불가 이유와 데이터 마이그레이션 필수 구조

**스키마 고정 방식(단일 배포에서 `ALTER TABLE ... RENAME/DROP/ALTER TYPE`로 스키마만 교체)**은 서비스를 완전히 멈추는 유지보수 창(Maintenance Window)이 없는 한 외부 실행 동작(가용성·호환성)을 깨뜨리므로 무중단 리팩토링으로 성립하지 않는다.

따라서 관계형 데이터베이스에서 "외부 동작 무영향 + 내부 구조 변경"을 성립시키려면 반드시 **스키마 변경(`DDL`) + 데이터 마이그레이션(`DML` 백필) + 과도기 호환 계층 + 정리(`Contract`)**가 다단계 릴리스로 결합되어야 한다.

1. **Expand (구조 확장 `DDL`)**: 기존 컬럼·테이블을 건드리지 않고 새 컬럼(`NULL` 허용 또는 안전한 상수 기본값)·새 테이블·호환 뷰를 추가한다.
2. **Dual-Write & Backfill (데이터 마이그레이션 `DML`)**:
   - 애플리케이션(또는 트리거·바이너리 로그 스트리밍)이 구 구조와 신 구조 양쪽에 동시에 쓴다.
   - 기존 과거 행은 기본 키(`Primary Key`) 범위 청크 단위로 스로틀링 백필(`UPDATE`/`INSERT`)하여 Write-Ahead Log (사전 기록 로그) 폭증과 복제 지연(Replication Lag)을 억제한다.
3. **Verify & Switch Reads (동등성 검증 및 읽기 전환)**: 구·신 구조 간 행 수, `NULL` 비율, 체크섬 불일치 `0건`을 실측한 뒤 읽기를 신 구조로 전환한다.
4. **Contract (구 구조 수축 `DDL`)**: 모든 구버전 애플리케이션 노드가 종료되고 구 구조 참조 쿼리 `0건`이 확인된 후속 배포에서 비로소 구 컬럼·구 테이블·이중 쓰기 코드를 제거한다.

## 3. 검증된 산업계 관계형 데이터베이스 리팩토링 실무 사례

| 조직 · 도구 | 대상 엔진 | 실제 직면 문제 | 무중단 리팩토링 실행 절차 | 출처 |
| :--- | :--- | :--- | :--- | :--- |
| **GitLab** | PostgreSQL | 롤링 배포 중 ActiveRecord 스키마 캐시와 구버전 노드가 삭제·이름 변경된 컬럼을 조회해 `PG::UndefinedColumn` 발생 | **3-릴리스(3-Release) 규칙** 강제: `Release M`(코드 참조 제거 + `ignore_column` 등록) -> `Release M+1`(배포 후 마이그레이션 `post_deployment_migration`으로 물리 삭제) -> `Release M+2`(`ignore_column` 정리) | [GitLab Database Migration Style Guide](https://docs.gitlab.com/ee/development/database/avoiding_downtime_in_migrations.html) |
| **GitHub (`gh-ost`)** | MySQL | 기존 트리거 기반 온라인 스키마 변경(`pt-online-schema-change`)이 고부하 테이블에서 락 경합과 동일 트랜잭션 지연 유발 | **무트리거 바이너리 로그(`binlog`) 스트리밍**: 빈 섀도우 테이블(`_gho`) 생성 -> 복제본/주 서버 `binlog` 비동기 반영 + 기본 키 청크 백필 -> 복제 지연·부하 기반 동적 스로틀링 -> 원자적 `RENAME TABLE` 스왑 | [github/gh-ost](https://github.com/github/gh-ost) |
| **GoCardless · Stripe** | PostgreSQL | 장기 쿼리 뒤 `ALTER TABLE` 락 대기열이 모든 후속 읽기·쓰기를 차단하고, 제약 검증이 전체 테이블 스캔 락 유발 | `SET lock_timeout = '2s'` 강제(락 미획득 시 빠른 실패 후 재시도) + `CREATE INDEX CONCURRENTLY` + `ADD CONSTRAINT ... NOT VALID` 후 `VALIDATE CONSTRAINT` + `Expand-Backfill-DualWrite-Contract` | [PostgreSQL Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html) · [GoCardless Zero-Downtime Postgres Migrations](https://gocardless.com/blog/zero-downtime-postgres-migrations-the-hard-parts/) |
| **`pgroll` · `pg_repack`** | PostgreSQL | 컬럼 타입 변경·테이블 분할 시 애플리케이션 코드 이중 쓰기 부담 및 물리 테이블 재작성 락 문제 | `pgroll`이 버전별 스키마 뷰와 백필 트리거로 구·신 애플리케이션에 서로 다른 스키마 버전을 동시 서빙(가역 롤백 지원); 물리 재구성은 `pg_repack`으로 무잠금 수행 | [xataio/pgroll](https://github.com/xataio/pgroll) · [reorg/pg_repack](https://github.com/reorg/pg_repack) |

## 4. `refactoring-mechanical` 적용 매핑

- `0단계 preflight`: 마이그레이션 버전 관리 도구(`flyway`, `alembic`, `pgroll`) 및 컨테이너 검증 샌드박스 유무 확인.
- `SAFE-03`: 마이그레이션 버전 관리 체계 부재 시 구조 변경 차단 및 버전 관리 선행 권고.
- `DB-01`: `lock_timeout` 누락, 비동시 `CREATE INDEX`, `squawk`/`sqlfluff` 정적 가드 도입.
- `DB-02`: 직접 `RENAME`/`DROP`/`ALTER TYPE` 탐지 시 `Expand-Migrate-Contract` 3단계 전환 강제.
- `DB-03`: `NOT NULL`·외래 키·`CHECK` 제약의 `NOT VALID` -> 배치 정제 -> `VALIDATE CONSTRAINT` 분리.
