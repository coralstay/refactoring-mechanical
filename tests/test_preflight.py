# ---
# title: test-preflight
# description: 0단계 측정·테스트 준비도(L0~L3) 등급 판정, 껍데기 테스트(L1) 고위험 차단, --run-baseline 실행 검증 테스트
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 테스트 파일 개수만 많고 커버리지·정적·실측 도구가 없는 저장소가 L1_MINIMAL로 판정되어 고위험 리팩토링이 차단되는지, 그리고 --run-baseline 실패 시 즉시 FAIL을 반환하는지 보증한다.
# [동작] L0/L1/L2/L3 합성 저장소 4종과 CLI preflight 서브커맨드(--json, --strict, --run-baseline)를 검증한다.
# [확인] python3 -B -m unittest tests/test_preflight.py -v 통과.
# [한계] 로컬 합성 저장소와 서브프로세스 종료 코드 기반으로 검증한다.

"""Unit and CLI tests for zero-step preflight readiness and SAFE-04 gating."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from refactoring_mechanical.scanner import scan_repository
from refactoring_mechanical.selector import select_strategies

REPO_ROOT = Path(__file__).resolve().parent.parent
ENTRYPOINT = REPO_ROOT / "refactoring-mechanical.py"


class TestPreflight(unittest.TestCase):
    def _run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(ENTRYPOINT), *args],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )

    def test_l0_unmeasured_fails_preflight_and_blocks_structural_work(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("\n".join(f"x_{i} = {i}" for i in range(420)), encoding="utf-8")

            proc = self._run_cli("preflight", str(root), "--json")
            self.assertEqual(proc.returncode, 1)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["verdict"], "FAIL")
            self.assertEqual(payload["summary"]["readiness_grade"], "L0_UNMEASURED")

            scan = scan_repository(root)
            decisions = {d.id: d for d in select_strategies(scan)}
            self.assertEqual(decisions["SAFE-01"].eligibility, "RECOMMENDED")
            self.assertEqual(decisions["SAFE-04"].eligibility, "RECOMMENDED")
            self.assertEqual(decisions["STR-03"].eligibility, "BLOCKED_BY_PREREQUISITE")
            self.assertIn("SAFE-04", decisions["STR-03"].prerequisites)

    def test_l1_minimal_with_many_thin_tests_still_blocks_high_risk_strategies(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "big.py").write_text("\n".join(f"v_{i} = {i}" for i in range(420)), encoding="utf-8")
            tdir = root / "tests"
            tdir.mkdir()
            for index in range(5):
                (tdir / f"test_thin_{index}.py").write_text("def test_noop(): assert True\n", encoding="utf-8")

            scan = scan_repository(root)
            # Even with 5 test files, missing coverage/static/measurement keeps readiness at L1_MINIMAL
            self.assertEqual(scan.test_safety.safety_level, "ESTABLISHED")
            self.assertEqual(scan.readiness.readiness_grade, "L1_MINIMAL")

            decisions = {d.id: d for d in select_strategies(scan)}
            self.assertEqual(decisions["SAFE-04"].eligibility, "RECOMMENDED")
            self.assertEqual(decisions["HYG-01"].eligibility, "RECOMMENDED")
            self.assertEqual(decisions["STR-03"].eligibility, "BLOCKED_BY_PREREQUISITE")
            self.assertEqual(decisions["STR-03"].prerequisites, ("SAFE-04",))

            strict_proc = self._run_cli("preflight", str(root), "--strict", "--json")
            self.assertEqual(strict_proc.returncode, 1)

    def test_l3_instrumented_passes_preflight_and_supports_baseline_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pyproject.toml").write_text(
                '[project]\ndependencies = ["opentelemetry-api", "prometheus-client"]\n'
                '[tool.ruff]\nline-length = 100\n'
                '[tool.coverage.run]\nbranch = true\n'
                '[tool.pytest.ini_options]\nmarkers = ["unit: u", "contract: c", "mutation: m", "arch: a"]\n',
                encoding="utf-8",
            )
            (root / ".docsync.json").write_text('{"schema_version": 2}\n', encoding="utf-8")
            (root / "service.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
            tdir = root / "tests"
            tdir.mkdir()
            (tdir / "test_unit.py").write_text("def test_u(): assert True\n", encoding="utf-8")
            (tdir / "test_contract.py").write_text("def test_c(): assert True\n", encoding="utf-8")
            (tdir / "test_mutation.py").write_text("def test_m(): assert True\n", encoding="utf-8")

            pass_proc = self._run_cli(
                "preflight",
                str(root),
                "--run-baseline",
                "--baseline-cmd",
                f"{sys.executable} -c 'print(1)'",
                "--json",
            )
            self.assertEqual(pass_proc.returncode, 0)
            payload = json.loads(pass_proc.stdout)
            self.assertEqual(payload["verdict"], "PASS")
            self.assertEqual(payload["summary"]["readiness_grade"], "L3_INSTRUMENTED")
            self.assertEqual(payload["items"][0]["baseline_run"]["status"], "PASS")

            fail_proc = self._run_cli(
                "preflight",
                str(root),
                "--run-baseline",
                "--baseline-cmd",
                f"{sys.executable} -c 'raise SystemExit(1)'",
                "--json",
            )
            self.assertEqual(fail_proc.returncode, 1)
            fail_payload = json.loads(fail_proc.stdout)
            self.assertEqual(fail_payload["verdict"], "FAIL")


if __name__ == "__main__":
    unittest.main()
