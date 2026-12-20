# ---
# title: refactoring-mechanical-package
# description: 결정론적 다언어·데이터베이스 기계적 리팩토링 전략 선택기 패키지 공개 인터페이스
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 명령줄 인터페이스 진입점과 테스트가 내부 모듈 구현 세부에 결합되지 않도록 버전과 공개 API를 단일 진입점으로 노출한다.
# [동작] 패키지 버전(__version__), 도구 이름(TOOL_NAME), 핵심 진입점(main)을 재노출한다.
# [확인] python3 -B -m unittest discover -s tests -v 및 cli-audit --strict 통과로 확인한다.
# [한계] 패키지 초기화 시 외부 프로세스 실행이나 파일시스템 쓰기를 수행하지 않는다.

"""Deterministic mechanical refactoring strategy selector package."""

from __future__ import annotations

TOOL_NAME = "refactoring-mechanical"
__version__ = "0.1.0"

__all__ = ["TOOL_NAME", "__version__"]
