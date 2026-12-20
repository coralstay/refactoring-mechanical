# ---
# title: test-cli-contract
# description: CLI-01~CLI-09, AE-01~AE-09 파이프 전용 통신, 표준 6절 도움말, NO_COLOR, SIGPIPE 141 블랙박스 계약 테스트
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] refactoring-mechanical 실행 파일이 references/cli-standards/에 정의된 CLI-01~CLI-09 및 AE-01~AE-09 계약을 회귀 없이 충족함을 서브프로세스 블랙박스 테스트로 보증한다.
# [동작] --help, --version, NO_COLOR=1, 미지원 플래그, scan->select 파이프, NDJSON 스트리밍, 오류 봉투, SIGPIPE 닫힌 파이프, AE-09 비네트워크 정적 불변식을 검증한다.
# [확인] python3 -B -m unittest tests/test_cli_contract.py -v 통과.
# [한계] POSIX 파이프 및 시그널 규약을 전제로 검증한다.

"""Black-box CLI contract tests covering CLI-01..CLI-09 and AE-01..AE-09."""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ENTRYPOINT = REPO_ROOT / "refactoring-mechanical.py"


class TestCliContract(unittest.TestCase):
    def _run(
        self,
        *args: str,
        stdin_text: str | None = None,
        env_override: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        if env_override:
            env.update(env_override)
        return subprocess.run(
            [sys.executable, str(ENTRYPOINT), *args],
            input=stdin_text,
            capture_output=True,
            text=True,
            env=env,
            timeout=15,
            check=False,
        )

    def test_cli01_cli08_help_six_sections_and_no_banner(self) -> None:
        proc = self._run("--help")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stderr, "")
        for heading in ("Scope:", "Usage:", "Examples:", "Commands:", "Options:", "Exit Codes:", "Environment:"):
            self.assertIn(heading, proc.stdout)
        self.assertIn("기계적 리팩토링", proc.stdout)
        self.assertIn("도메인 리팩토링", proc.stdout)
        self.assertIn("|", proc.stdout)
        self.assertNotIn("=" * 20, proc.stdout)

    def test_cli02_version(self) -> None:
        proc = self._run("--version")
        self.assertEqual(proc.returncode, 0)
        self.assertTrue(proc.stdout.strip().startswith("refactoring-mechanical 0."))

    def test_cli03_no_color_and_cli04_unknown_flag(self) -> None:
        proc = self._run("--__cli_audit_invalid_flag__", env_override={"NO_COLOR": "1"})
        self.assertEqual(proc.returncode, 2)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertNotIn("\x1b[", proc.stdout + proc.stderr)

    def test_cli06_cli07_catalog_json_envelope_and_ndjson(self) -> None:
        proc = self._run("catalog", "--json")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stderr, "")
        data = json.loads(proc.stdout)
        for key in ("schema_version", "tool", "command", "verdict", "summary", "items"):
            self.assertIn(key, data)
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(data["tool"], "refactoring-mechanical")
        self.assertEqual(data["summary"]["supported_languages"], 13)
        self.assertEqual(data["summary"]["supported_frameworks"], 8)
        self.assertEqual(data["summary"]["strategies"], 27)

        nd = self._run("catalog", "--format", "ndjson")
        self.assertEqual(nd.returncode, 0)
        lines = [line for line in nd.stdout.splitlines() if line.strip()]
        self.assertEqual(len(lines), 27)
        first = json.loads(lines[0])
        self.assertEqual(first["schema_version"], 1)
        self.assertEqual(first["tool"], "refactoring-mechanical")

    def test_scan_to_select_pipe_and_actionable_error_envelope(self) -> None:
        scan_proc = self._run("scan", str(REPO_ROOT), "--stateless", "--json")
        self.assertEqual(scan_proc.returncode, 0)
        select_proc = self._run(
            "select",
            "--from-stdin",
            "--stateless",
            "--emit-advisor-packet",
            "--json",
            stdin_text=scan_proc.stdout,
        )
        self.assertEqual(select_proc.returncode, 0)
        sel = json.loads(select_proc.stdout)
        self.assertIn("advisor_packet", sel)
        self.assertEqual(sel["verdict"], "PASS")

        err_proc = self._run("scan", "/nonexistent/path/for/refactoring-mechanical", "--stateless", "--json")
        self.assertEqual(err_proc.returncode, 2)
        err_obj = json.loads(err_proc.stdout)
        self.assertEqual(err_obj["verdict"], "FAIL")
        self.assertIn("fix", err_obj["error"])

    def test_cli09_broken_pipe_clean_exit(self) -> None:
        proc = subprocess.Popen(
            [sys.executable, str(ENTRYPOINT), "catalog", "--format", "ndjson"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        assert proc.stdout is not None and proc.stderr is not None
        proc.stdout.readline()
        proc.stdout.close()
        stderr_bytes = proc.stderr.read()
        proc.stderr.close()
        rc = proc.wait(timeout=10)
        self.assertNotIn(b"BrokenPipeError", stderr_bytes)
        self.assertNotIn(b"Traceback", stderr_bytes)
        self.assertIn(rc, (0, 141, -13))

    def test_ae09_no_network_or_ipc_imports_in_package(self) -> None:
        forbidden = {"socket", "socketserver", "http", "urllib", "xmlrpc", "requests", "httpx"}
        for py_file in (REPO_ROOT / "refactoring_mechanical").glob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        root_mod = alias.name.split(".")[0]
                        self.assertNotIn(root_mod, forbidden, f"{py_file}: forbidden import {root_mod}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    root_mod = node.module.split(".")[0]
                    self.assertNotIn(root_mod, forbidden, f"{py_file}: forbidden import {root_mod}")

    def test_end_to_end_advise_cli_via_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            sel_proc = self._run("select", str(REPO_ROOT), "--stateless", "--emit-advisor-packet", "--json")
            self.assertEqual(sel_proc.returncode, 0)
            pkt = json.loads(sel_proc.stdout)["advisor_packet"]
            allowed = pkt["allowed_strategy_ids"]
            self.assertTrue(allowed)
            advice_file = tpath / "advice.json"
            advice_file.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "advisor_name": "test-agent",
                        "selected_strategies": [
                            {
                                "id": allowed[0],
                                "rationale": "safe first step",
                                "proposed_steps": ["verify tests", "apply formatting"],
                            }
                        ],
                        "rejected_strategies": [],
                    }
                ),
                encoding="utf-8",
            )
            adv_proc = self._run(
                "advise", str(REPO_ROOT), "--stateless", "--advisor-input", str(advice_file), "--json"
            )
            self.assertEqual(adv_proc.returncode, 0)
            out = json.loads(adv_proc.stdout)
            self.assertEqual(out["verdict"], "PASS")
            self.assertEqual(out["summary"]["approved_strategies"], 1)


if __name__ == "__main__":
    unittest.main()
