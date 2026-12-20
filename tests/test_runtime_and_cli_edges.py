# ---
# title: test-runtime-and-cli-edges
# description: runtime.py 살균·봉투·NDJSON·2 MiB stdin 경계, preflight 다중 기준선 오류 및 인프로세스 cli.main() 엣지 테스트
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 서브프로세스 블랙박스 테스트만으로는 놓치기 쉬운 runtime.py 살균·BrokenPipe·2 MiB stdin 차단, preflight 기준선 실행 오류, cli.main() 인프로세스 분기를 단위 수준에서 정밀 검증한다.
# [동작] sanitize_text, color_enabled, safe_write_line, write_json_envelope, stream_ndjson_records, write_error, read_bounded_stdin, run_baseline_commands, cli.main()을 인프로세스로 검증한다.
# [확인] python3 -B -m unittest tests/test_runtime_and_cli_edges.py -v 통과.
# [한계] 로컬 인메모리 스트림과 임시 디렉터리 기반으로 검증한다.

"""In-process unit tests for runtime helpers, baseline runners, and CLI edge branches."""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from refactoring_mechanical import cli
from refactoring_mechanical.preflight import run_baseline_command, run_baseline_commands
from refactoring_mechanical.runtime import (
    EXIT_FAIL,
    EXIT_OK,
    EXIT_SIGPIPE,
    EXIT_USAGE,
    MAX_STDIN_BYTES,
    BrokenPipeExit,
    CliRuntimeError,
    color_enabled,
    read_bounded_stdin,
    safe_write_line,
    sanitize_text,
    stream_ndjson_records,
    write_error,
    write_json_envelope,
)


class _BrokenStream:
    def write(self, _text: str) -> int:
        raise BrokenPipeError()

    def flush(self) -> None:
        return None


class _TtyStream:
    def __init__(self, tty: bool) -> None:
        self._tty = tty

    def isatty(self) -> bool:
        return self._tty


class _FakeBinaryStdin:
    def __init__(self, data: bytes) -> None:
        self.buffer = io.BytesIO(data)


class TestRuntimeAndCliEdges(unittest.TestCase):
    def test_sanitize_text_strips_csi_osc_and_controls(self) -> None:
        raw = "\x1b[31mred\x1b[0m \x1b]0;title\x07\x1bhello\x00\x07\u2028world"
        self.assertEqual(sanitize_text(raw), "red helloworld")
        self.assertEqual(MAX_STDIN_BYTES, 2 * 1024 * 1024)
        self.assertEqual(EXIT_SIGPIPE, 141)

    def test_color_enabled_respects_no_color_and_tty(self) -> None:
        with mock.patch.dict(os.environ, {"NO_COLOR": "1"}, clear=False):
            self.assertFalse(color_enabled(_TtyStream(True)))
        with mock.patch.dict(os.environ, {"NO_COLOR": ""}, clear=False):
            self.assertTrue(color_enabled(_TtyStream(True)))
            self.assertFalse(color_enabled(_TtyStream(False)))

    def test_safe_write_line_envelope_ndjson_and_errors(self) -> None:
        with self.assertRaises(BrokenPipeExit):
            safe_write_line("hello", stream=_BrokenStream(), flush=True)

        buf = io.StringIO()
        with redirect_stdout(buf):
            write_json_envelope("scan", "PASS", {"k": 1}, [{"a": 2}], extra={"x": 9, "tool": "ignored"})
        parsed = json.loads(buf.getvalue())
        self.assertEqual(parsed["tool"], "refactoring-mechanical")
        self.assertEqual(parsed["x"], 9)

        nd_buf = io.StringIO()
        with redirect_stdout(nd_buf):
            stream_ndjson_records("catalog", "PASS", [{"id": "SAFE-01"}, {"id": "HYG-01"}])
        lines = [json.loads(line) for line in nd_buf.getvalue().splitlines() if line.strip()]
        self.assertEqual([line["id"] for line in lines], ["SAFE-01", "HYG-01"])

        err = CliRuntimeError("E_CODE", "\x1b[31mbad\x1b[0m", "fix it", target="/tmp/x", exit_code=EXIT_FAIL)
        err_out = io.StringIO()
        with redirect_stderr(err_out):
            write_error("scan", err, output_format="text")
        self.assertIn("[FAIL] E_CODE: bad", err_out.getvalue())
        self.assertIn("Target : /tmp/x", err_out.getvalue())
        self.assertNotIn("\x1b[", err_out.getvalue())

        json_err = io.StringIO()
        with redirect_stdout(json_err):
            write_error("scan", err, output_format="json")
        self.assertIn('\n  "error": {', json_err.getvalue())
        err_payload = json.loads(json_err.getvalue())
        self.assertEqual(err_payload["error"]["code"], "E_CODE")
        self.assertEqual(err_payload["error"]["target"], "/tmp/x")

    def test_read_bounded_stdin_valid_overflow_and_invalid_utf8(self) -> None:
        with mock.patch.object(sys, "stdin", _FakeBinaryStdin(b"hello")):
            self.assertEqual(read_bounded_stdin(max_bytes=10), "hello")
        with mock.patch.object(sys, "stdin", _FakeBinaryStdin(b"0123456789X")):
            with self.assertRaises(CliRuntimeError) as too_big:
                read_bounded_stdin(max_bytes=10)
            self.assertEqual(too_big.exception.code, "STDIN_TOO_LARGE")
        with mock.patch.object(sys, "stdin", _FakeBinaryStdin(b"\xff\xfe")):
            with self.assertRaises(CliRuntimeError) as bad_utf8:
                read_bounded_stdin(max_bytes=10)
            self.assertEqual(bad_utf8.exception.code, "INVALID_UTF8_STDIN")

    def test_run_baseline_commands_error_and_timeout_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(CliRuntimeError) as bad_q:
                run_baseline_command("python3 -c 'unclosed", tmp)
            self.assertEqual(bad_q.exception.code, "INVALID_BASELINE_CMD")

            with self.assertRaises(CliRuntimeError) as empty_c:
                run_baseline_command("   ", tmp)
            self.assertEqual(empty_c.exception.code, "EMPTY_BASELINE_CMD")

            runs = run_baseline_commands(
                [
                    f"{sys.executable} -c 'print(1)'",
                    "__missing_baseline_binary__",
                    f"{sys.executable} -c 'import time; time.sleep(3)'",
                ],
                tmp,
                timeout=1,
            )
            self.assertEqual([r["status"] for r in runs], ["PASS", "FAIL", "FAIL"])

    def test_inprocess_cli_main_text_ndjson_and_error_branches(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(cli.main(["--version"]), EXIT_OK)
        self.assertIn("refactoring-mechanical 0.", out.getvalue())

        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(cli.main(["catalog", "--language", "python", "--tier", "structural"]), EXIT_OK)
        self.assertIn("STR-01", out.getvalue())

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pyproject.toml").write_text("[tool.ruff]\n[tool.coverage.run]\n", encoding="utf-8")
            (root / "app.py").write_text("import json\ndef f(): return 1\n", encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests" / "test_app.py").write_text("import unittest\nclass T(unittest.TestCase):\n    def test_a(self): self.assertTrue(True)\n", encoding="utf-8")
            (root / "tests" / "test_contract.py").write_text("import unittest\nclass C(unittest.TestCase):\n    def test_c(self): self.assertTrue(True)\n", encoding="utf-8")

            for argv in (
                ["preflight", str(root), "--stateless"],
                ["preflight", str(root), "--stateless", "--format", "ndjson"],
                ["scan", str(root), "--stateless"],
                ["scan", str(root), "--stateless", "--format", "ndjson"],
                ["select", str(root), "--stateless"],
                ["select", str(root), "--stateless", "--format", "ndjson"],
                ["pg-plan", str(root), "--stateless"],
                ["session", "status", str(root)],
                ["session", "reset", str(root), "--dry-run"],
            ):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = cli.main(argv)
                self.assertEqual(rc, EXIT_OK, f"{argv}: {buf.getvalue()}")

            # advise missing source and missing file errors
            err_buf = io.StringIO()
            with redirect_stderr(err_buf):
                self.assertEqual(cli.main(["advise", str(root), "--stateless"]), EXIT_USAGE)
            self.assertIn("ADVISOR_SOURCE_REQUIRED", err_buf.getvalue())

            err_buf = io.StringIO()
            with redirect_stderr(err_buf):
                self.assertEqual(
                    cli.main(["advise", str(root), "--stateless", "--advisor-input", str(root / "missing.json")]),
                    EXIT_USAGE,
                )
            self.assertIn("ADVISOR_FILE_NOT_FOUND", err_buf.getvalue())


if __name__ == "__main__":
    unittest.main()
