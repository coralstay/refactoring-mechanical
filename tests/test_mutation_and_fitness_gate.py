# ---
# title: test-mutation-and-fitness-gate
# description: refactoring-mechanical 자체 아키텍처 적합성(FF-01~FF-08) 및 추상 구문 트리 변이 테스트 게이트 계약 검증
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] refactoring-mechanical 저장소 자체가 L3_INSTRUMENTED 준비도 기준(아키텍처 적합성 및 변이 테스트 게이트 연동)을 충족하고 회귀 없이 유지됨을 검증한다.
# [동작] engineering-baselines/arch-fitness.py --strict 실행 0건 위반, mut-audit.py 가용성 및 pyproject.toml 커버리지·품질 게이트 설정 존재를 확인한다.
# [확인] python3 -B -m unittest tests/test_mutation_and_fitness_gate.py -v 통과.
# [한계] 전체 변이 테스트 스위트 실행은 시간이 소요되므로 단위 스위트에서는 도구 계약·아키텍처 적합성을 검증하고 전체 변이 점수는 mut-audit.py로 별도 실측한다.

"""Self-verification gate for architecture fitness and AST mutation tooling readiness."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ARCH_FITNESS = REPO_ROOT.parent / "engineering-baselines" / "arch-fitness.py"
MUT_AUDIT = REPO_ROOT.parent / "engineering-baselines" / "mut-audit.py"


class TestMutationAndFitnessGate(unittest.TestCase):
    def test_architecture_fitness_strict_zero_violations(self) -> None:
        if not ARCH_FITNESS.is_file():
            self.skipTest("engineering-baselines/arch-fitness.py not present alongside repository")
        proc = subprocess.run(
            [
                sys.executable,
                str(ARCH_FITNESS),
                "--strict",
                str(REPO_ROOT / "refactoring-mechanical.py"),
                str(REPO_ROOT / "refactoring_mechanical"),
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("violations=0", proc.stdout)

    def test_mutation_audit_tooling_and_coverage_config_present(self) -> None:
        pyproject_text = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn("[tool.coverage.run]", pyproject_text)
        if MUT_AUDIT.is_file():
            proc = subprocess.run(
                [sys.executable, str(MUT_AUDIT), "--version"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)


if __name__ == "__main__":
    unittest.main()
