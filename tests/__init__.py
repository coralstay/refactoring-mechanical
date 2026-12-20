# ---
# title: refactoring-mechanical-tests-pkg
# description: refactoring-mechanical 단위·계약·가드레일 테스트 패키지 초기화 모듈
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] unittest discover가 tests 패키지를 표준 모듈 경로로 로드하도록 패키지 마커를 둔다.
# [동작] 별도 부작용 없이 테스트 패키지 네임스페이스를 선언한다.
# [확인] python3 -B -m unittest discover -s tests -v 통과로 확인한다.
# [한계] 테스트 실행 이외의 런타임 로직을 포함하지 않는다.
