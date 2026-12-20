#!/usr/bin/env python3
# ---
# title: refactoring-mechanical-entrypoint
# description: 다언어·데이터베이스 기계적 리팩토링 전략 선택기 최상위 실행 명령줄 인터페이스 진입점
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] ~/githubs/bin/refactoring-mechanical 심볼릭 링크와 로컬 직접 실행 모두에서 외부 패키지 없이 시스템 Python 3.9+ 표준 라이브러리만으로 도구를 기동한다.
# [동작] 심볼릭 링크 실경로를 해석해 저장소 루트를 sys.path에 추가하고 refactoring_mechanical.cli.main()의 종료 코드를 반환한다.
# [확인] chmod +x 부여 후 ./refactoring-mechanical.py --help, --version, catalog --json 및 cli-audit --strict 통과로 확인한다.
# [한계] 실행 권한(0755) 및 Python 3.9 이상 표준 라이브러리가 필요하다.

"""Executable CLI entrypoint for refactoring-mechanical."""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from refactoring_mechanical.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
