---
title: refactoring-mechanical-security-boundary
description: refactoring-mechanical의 읽기 전용 실행 경계, AE-09 파이프 전용 통신, 비신뢰 LLM 출력 가드레일 및 격리 경로(*.bak) 차단 명세
authors: [coralstay, ai-antigravity]
license: AGPL-3.0-only
status: draft
created_date: '2026-12-20'
updated_date: '2026-12-20'
---

# 보안 및 실행 경계 (`refactoring-mechanical`)

<!-- [왜] 여러 저장소를 횡단 스캔하고 외부 대규모 언어 모델 파이프 조언을 소비하는 도구에서 임의 파일 변조, 셸 명령 인젝션, 환각 전략 강행, 격리 파일 열람을 구조적으로 차단한다. -->
<!-- [동작] 읽기 전용 스캔 원칙, AE-09 파이프 전용 통신, shlex.split + shell=False 프로세스 격리, *.bak 및 심볼릭 링크 배제, LLM 응답 스키마·정책 이중 검증 규칙을 명시한다. -->
<!-- [확인] tests/test_scanner_and_advisor.py 및 tests/test_cli_contract.py에서 *.bak 무시, 차단 전략 강행 거부, 2 MiB stdin 상한, ECMA-48 출력 살균을 검증한다. -->
<!-- [한계] --advisor-cmd 및 --test-cmd로 사용자가 명시적으로 전달한 외부 실행 파일의 내부 동작은 호출자 책임이며 본 도구는 shell=False와 타임아웃 상한만 강제한다. -->

## 1. 기계적 리팩토링 전용 경계, 세션 격리 및 저장소 소유권 경계

- **기계적 리팩토링 전용 · 도메인 리팩토링 분리**: 본 도구는 외부 행위를 100% 보존하는 **기계적 리팩토링(Mechanical Refactoring)만** 다룹니다. 비즈니스 로직·도메인 모델·경계 컨텍스트를 변경하는 **도메인 리팩토링(Domain Refactoring)**은 범위에서 제외하며, `advise` 단계에서도 외부 대규모 언어 모델이 카탈로그 밖의 도메인 재설계 전략을 제안하면 즉시 차단합니다. 기계적 리팩토링과 도메인 리팩토링은 반드시 별도 커밋과 별도 검증 절차로 분리 수행합니다.
- **소스 무변경 및 세션 격리**: 본 도구는 대상 저장소의 소스 코드와 Git 이력을 일체 수정하지 않습니다. 기본 순서 강제 모드에서는 `<repo>/.refactoring-mechanical/`(자체 `.gitignore`로 Git 추적 제외)에만 세션 원장(`session.json`)과 `SHA-256` 봉인 산출물을 기록하며, `--stateless` 또는 `--dry-run` 명시 시 파일시스템 기록 0건의 순수 읽기 전용으로 동작합니다.
- **절차 순서 및 무결성 강제**: 0단계 `preflight --run-baseline` 통과 없이 1단계 `scan`으로 진행하거나 봉인된 `before.json`/`selection.json`을 임의 변조하거나 PostgreSQL `expand -> migrate -> contract` 릴리스 순서를 건너뛰면 종료 코드 `1`(`STEP_ORDER_VIOLATION`, `SESSION_ARTIFACT_TAMPERED`, `PG_RELEASE_ORDER_VIOLATION`)으로 즉시 차단합니다.
- **담당 에이전트 경계 준수**: 워크스페이스 `repos.tsv`에서 타 에이전트(`claude`)가 담당하는 저장소에 대해서는 `--stateless` 읽기 전용 진단과 초안 계획 제안만 수행하며 코드 수정은 담당 에이전트에 위임합니다.

## 2. 파이프 전용 통신 (`AE-09`) 및 네트워크 비의존

- 도구 내부에 `socket`, `http.client`, `urllib`, 원격 `HTTP` 서버, 백그라운드 데몬, 모델 인증 키를 일절 포함하지 않습니다.
- 타 워크스페이스 저장소의 내부 Python 패키지를 직접 `import`하지 않으며, 오직 `stdin`/`stdout`/`stderr` 파이프와 표준 종료 코드로만 통신합니다.

## 3. 비신뢰 입력 · 출력 및 프로세스 격리

- **격리 파일 차단**: `*.bak` 파일·디렉터리, 심볼릭 링크, `.git/`, `.opensource/`, `.refactoring-mechanical/`, `references/`, `official-docs/`, `oss-src/`, `ref/`, `contents/`, `content_data/` 등 외부 참조·저작권·산출물 디렉터리는 스캐너에서 무조건 제외합니다.
- **대규모 언어 모델 출력 불신 원칙**: `advise` 단계는 외부 조언 JSON을 비신뢰 입력으로 간주해 스키마 검증(`schema_version == 1`), 미등록 전략 ID 차단, `BLOCKED_BY_PREREQUISITE` 전략 강행 차단을 결정론적으로 수행합니다.
- **명령 인젝션 차단 (`CWE-78`)**: `--advisor-cmd`, `--baseline-cmd`, `--test-cmd` 및 `psql` 호출은 `shlex.split`과 `subprocess.run(..., shell=False, timeout=...)`으로만 실행하며 셸 메타문자 해석을 허용하지 않습니다.
- **운영 PostgreSQL 접속 차단**: `verify --pg-dsn`은 기본적으로 로컬 호스트(`localhost`, `127.0.0.1`, `::1`, 유닉스 소켓)만 허용하며 비로컬 호스트는 `PG_NONLOCAL_DSN_BLOCKED`로 거부합니다(격리 스테이징 전용 `--pg-allow-nonlocal` 명시 시 예외).
- **표준 입력·출력 위생**: `--from-stdin` 입력은 `2 MiB` 상한으로 제한하고, 출력 오류 메시지는 `ECMA-48` 터미널 제어 시퀀스를 제거하며(`CLI-03`), 닫힌 파이프(`SIGPIPE`)는 종료 코드 `141`로 종료합니다(`CLI-09`).
