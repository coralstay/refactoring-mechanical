---
title: security-boundary
description: coralstay/bin 단일 심볼릭 링크 허브 불변식(R1·R2), 경로 탈출·운영체제 명령 충돌 차단 및 도메인 분리 보안 경계 문서
authors: [coralstay, ai-antigravity]
license: AGPL-3.0-only
status: draft
created_date: '2026-12-19'
updated_date: '2026-12-19'
---
<!--
[왜] 전역 PATH 진입점 허브에 잘못된 심볼릭 링크, 운영체제 기본 명령 덮어쓰기, 도메인 전용 앱 혼입, 실행 권한이 붙은 비실행 파일이 섞이면 워크스페이스 전체 실행 무결성이 무너진다.
[동작] ~/githubs/bin 상대 심볼릭 링크(120000)와 ~/.local/bin 단일 허브 불변식(R1·R2), 저장소 경계 검증, OS 명령 충돌 차단, 도메인 제외 목록(tools-ignore.tsv), 격리 파일(*.bak) 거부를 다층 감사로 강제한다.
[확인] dev-toolchain workspace tools audit, dev-toolchain workspace status, cli-catalog verify --strict, cli-audit --catalog --strict, docsync check --strict 실행으로 위반 0건을 검증한다.
[한계] 본 저장소는 상대 심볼릭 링크 인덱스만 추적하며 개별 대상 바이너리의 내부 권한·서명·런타임 보안은 각 원본 저장소와 dev-toolchain 버전 고정 체계에서 검증한다.
-->

# 보안 및 권한 경계 (`coralstay/bin`)

## 1. 단일 허브 및 심볼릭 링크 경계

- **단일 허브 불변식 (`R1` · `R2`)**: 사용자 홈 `~/.local/bin/<명령>`은 오직 `~/githubs/bin/<같은 이름>`만 가리키며(`R1`), `~/githubs/bin/*` 심볼릭 링크 집합과 `~/.local/bin/*` 이름 집합은 일치해야 합니다(`R2`).
- **Git 객체 모드 고정**: 실행 진입점 `58종`은 모두 POSIX 상대 심볼릭 링크(`120000`)로만 추적하며, 문서·매니페스트·라이선스 파일(`README.md`, `LICENSE`, `docs/**/*.md`, `.docsync.json`, `.source-header.json`)은 비실행 일반 파일(`100644` / `0644`)로 유지합니다.
- **저장소 경계 엄격 검증 (`CWE-59` 방어)**: `dev-toolchain workspace tools audit`는 심볼릭 링크 대상과 실경로가 선언된 소속 저장소 또는 `opensource/in-use/` 내부에 엄격히 포함되는지 검증해 심볼릭 링크 탈출과 섀도잉을 차단합니다.

## 2. 운영체제 명령 충돌 및 도메인 분리 경계

- **운영체제 기본 명령 보호 (`SYSTEM_SHADOW`)**: 자체 제작 도구(`origin: github-repo`, `19종`)는 `/bin`, `/usr/bin` 등 운영체제 기본 명령과 이름이 겹칠 수 없습니다. 외부 버전 고정 번들(`opensource/in-use/`, `39종`)만 의도적 버전 교체(예: `vim`) 예외로 허용합니다.
- **운영체제 · 셸 빌트인 비복제 (`origin: os-builtin`)**: `cd`, `pwd`, `echo`, `printf`, `export`, `read`, `test`, `cat`, `ls`, `find`, `grep`, `sed`, `awk`, `sort`, `uniq`, `wc`, `head`, `tail`, `git`, `python3` 등 핵심 유틸리티는 심볼릭 링크로 복제하지 않으며 `cli-catalog list --kind builtin`으로만 분류합니다.
- **도메인 종속 앱 제외**: 저장소 횡단 공용 도구만 등록합니다. 특정 도메인 종속 앱(`freeride` 전용 `doctree`·`hc`, `omnivim` 전용 `omnivim`/`omnivim-ai`/`practice`/`check`/`reset`)은 `dev-toolchain/workspace/tools-ignore.tsv`에 제외 사유를 명시하고 각 도메인 경로에서 실행합니다.

## 3. 감사 게이트 및 실패 시 차단 원칙

- **격리 파일 차단**: `*.bak` 격리 경로 또는 심볼릭 링크로 치환된 `README.md`는 `dev-toolchain workspace tools audit`와 `docsync` 모두 읽기 실패(Fail-Closed)로 거부합니다.
- **다중 정합성 검증 명령**:
  - `cli-catalog verify --strict`: `bin-cli-catalog.json`과 `~/githubs/bin` 심볼릭 링크 차집합 `0건` 검증.
  - `dev-toolchain workspace tools audit`: 미등록 실행 후보·낡은 제외 항목·`bin/README.md` 목록·운영체제 충돌 `0건` 검증.
  - `cli-audit --catalog --jobs 4 --timeout 15 --help-contract --broken-pipe --strict`: 자체 `19종` `CLI-01`~`CLI-09` 블랙박스 계약 검증.
  - `docsync check --strict .` 및 `source-header lint --strict`: 문서 매트릭스·상대 링크·머리말 정합성 검증.
- **단독 실행 불가 한계**: 본 저장소는 상위 `~/githubs` 상대 경로(`../<저장소>`, `../opensource/in-use/...`)에 의존하므로 단독 클론으로는 실행되지 않으며 `dev-toolchain workspace bootstrap` 및 `sync`로 워크스페이스 배치를 복원해야 합니다.
