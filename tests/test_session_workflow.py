# ---
# title: test-session-workflow
# description: 0~4단계 순서 강제 상태 머신, SHA-256 변조 차단, PostgreSQL 3-릴리스 순서 잠금 및 실측 오탐 5종 회귀 테스트
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 리팩토링 절차가 반드시 0단계(preflight --run-baseline) -> 1단계(scan) -> 2단계(select) -> 3단계(advise/pg-plan) -> 4단계(verify) 순서로만 진행되고, 봉인 산출물 변조·PostgreSQL 릴리스 건너뛰기·실전 오탐 5종이 회귀 없이 차단됨을 검증한다.
# [동작] 순서 위반 시나리오, before.json 변조, 전체 순차 라이프사이클(실제 코드 수정 + 자동 기준선 재실행 verify), PostgreSQL expand->migrate->contract 순서 잠금, 오탐 5종 단위·통합 테스트를 실행한다.
# [확인] python3 -B -m unittest tests/test_session_workflow.py -v 통과.
# [한계] 로컬 임시 저장소와 실제 Python 테스트 실행으로 종단간 검증한다.

"""End-to-end tests for strict step-order session enforcement and dogfooding false-positive fixes."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from refactoring_mechanical.pg_engine import analyze_pg_alembic_file, analyze_pg_sql_file
from refactoring_mechanical.runtime import CliRuntimeError
from refactoring_mechanical.scanner import scan_repository
from refactoring_mechanical.selector import select_strategies
from refactoring_mechanical.session import (
    AFTER_FILE_NAME,
    BEFORE_FILE_NAME,
    SESSION_FILE_NAME,
    canonical_json_bytes,
    enforce_pg_release_order,
    inspect_session_status,
    load_session,
    record_pg_plan_step,
    record_preflight_step,
    record_scan_step,
    record_select_step,
    record_verify_step,
    require_preflight_ready,
    require_scan_sealed,
    require_select_sealed,
    reset_session,
    resolve_session_dir,
    sha256_bytes,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
ENTRYPOINT = REPO_ROOT / "refactoring-mechanical.py"


class TestSessionWorkflow(unittest.TestCase):
    def _run(self, *args: str, stdin_text: str | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(ENTRYPOINT), *args],
            input=stdin_text,
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )

    def _create_verified_repo(self, root: Path) -> None:
        (root / "pyproject.toml").write_text(
            "[tool.ruff]\nline-length = 100\n[tool.coverage.run]\nbranch = true\n",
            encoding="utf-8",
        )
        (root / ".docsync.json").write_text('{"schema_version": 2}\n', encoding="utf-8")
        (root / "service.py").write_text(
            "import json\n\ndef compute(value: int) -> int:\n    return value + 1\n",
            encoding="utf-8",
        )
        tests_dir = root / "tests"
        tests_dir.mkdir()
        (tests_dir / "test_service.py").write_text(
            "import unittest\nfrom service import compute\n"
            "class T(unittest.TestCase):\n"
            "    def test_compute(self):\n"
            "        self.assertEqual(compute(2), 3)\n",
            encoding="utf-8",
        )
        (tests_dir / "test_contract.py").write_text(
            "import unittest\nclass C(unittest.TestCase):\n    def test_ok(self): self.assertTrue(True)\n",
            encoding="utf-8",
        )

    def test_out_of_order_commands_blocked_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._create_verified_repo(root)

            # Step 1 before Step 0 -> blocked
            scan_blocked = self._run("scan", str(root), "--json")
            self.assertEqual(scan_blocked.returncode, 1)
            self.assertEqual(json.loads(scan_blocked.stdout)["error"]["code"], "STEP_ORDER_VIOLATION")

            # Static preflight WITHOUT --run-baseline still blocks Step 1
            static_pre = self._run("preflight", str(root), "--json")
            self.assertEqual(static_pre.returncode, 0)
            still_blocked = self._run("scan", str(root), "--json")
            self.assertEqual(still_blocked.returncode, 1)
            self.assertEqual(json.loads(still_blocked.stdout)["error"]["code"], "STEP_ORDER_VIOLATION")

            # Step 2, 3b, 4 before Step 1 -> all blocked
            for cmd in (
                ("select", str(root), "--json"),
                ("pg-plan", str(root), "--json"),
                ("verify", str(root), "--json"),
            ):
                res = self._run(*cmd)
                self.assertEqual(res.returncode, 1, cmd)
                self.assertEqual(json.loads(res.stdout)["error"]["code"], "STEP_ORDER_VIOLATION")

    def test_full_ordered_lifecycle_tamper_detection_and_reset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._create_verified_repo(root)

            # Step 0: preflight with real baseline execution
            step0 = self._run(
                "preflight",
                str(root),
                "--run-baseline",
                "--baseline-cmd",
                f"{sys.executable} -B -m unittest discover -s tests",
                "--json",
            )
            self.assertEqual(step0.returncode, 0, step0.stdout + step0.stderr)
            self.assertTrue((root / ".refactoring-mechanical" / ".gitignore").is_file())

            # Step 1: scan seals before.json
            step1 = self._run("scan", str(root), "--json")
            self.assertEqual(step1.returncode, 0, step1.stdout + step1.stderr)

            # Step 2: select seals selection.json
            step2 = self._run("select", str(root), "--emit-advisor-packet", "--json")
            self.assertEqual(step2.returncode, 0, step2.stdout + step2.stderr)
            allowed_ids = json.loads(step2.stdout)["advisor_packet"]["allowed_strategy_ids"]
            self.assertIn("HYG-02", allowed_ids)

            # Step 3: advise with valid plan
            advice_file = root / "advice_tmp.json"
            advice_file.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "advisor_name": "test-agent",
                        "selected_strategies": [
                            {
                                "id": "HYG-02",
                                "rationale": "remove unused import",
                                "proposed_steps": ["remove unused_helper import"],
                            }
                        ],
                        "rejected_strategies": [],
                    }
                ),
                encoding="utf-8",
            )
            step3 = self._run("advise", str(root), "--advisor-input", str(advice_file), "--json")
            self.assertEqual(step3.returncode, 0, step3.stdout + step3.stderr)
            advice_file.unlink()

            # Step 4 work: perform the actual mechanical refactoring
            (root / "service.py").write_text(
                "def compute(value: int) -> int:\n    return value + 1\n",
                encoding="utf-8",
            )

            # Step 5: verify auto-loads sealed before.json, re-scans, and re-runs baseline cmd
            step5 = self._run("verify", str(root), "--strict", "--json")
            self.assertEqual(step5.returncode, 0, step5.stdout + step5.stderr)
            verify_payload = json.loads(step5.stdout)
            self.assertEqual(verify_payload["verdict"], "PASS")
            check_ids = [item["check_id"] for item in verify_payload["items"]]
            self.assertIn("VERIFY-05", check_ids)

            # Status check reports intact artifacts
            status_proc = self._run("session", "status", str(root), "--json")
            self.assertEqual(status_proc.returncode, 0)
            status_obj = json.loads(status_proc.stdout)["items"][0]
            self.assertEqual(status_obj["current_step"], "verify")
            self.assertTrue(all(a["status"] == "INTACT" for a in status_obj["artifact_integrity"]))

            # Tampering with sealed before.json triggers immediate SHA-256 tamper block
            before_file = root / ".refactoring-mechanical" / "before.json"
            before_file.write_text(before_file.read_text(encoding="utf-8") + " ", encoding="utf-8")
            tampered = self._run("verify", str(root), "--json")
            self.assertEqual(tampered.returncode, 1)
            self.assertEqual(json.loads(tampered.stdout)["error"]["code"], "SESSION_ARTIFACT_TAMPERED")

            # Reset --dry-run preserves files; real reset removes directory
            dry = self._run("session", "reset", str(root), "--dry-run", "--json")
            self.assertEqual(dry.returncode, 0)
            self.assertTrue((root / ".refactoring-mechanical").is_dir())
            reset = self._run("session", "reset", str(root), "--json")
            self.assertEqual(reset.returncode, 0)
            self.assertFalse((root / ".refactoring-mechanical").exists())

    def test_pg_three_release_ordering_enforced(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            session_dir = resolve_session_dir(root)
            record_preflight_step(
                root,
                session_dir,
                {
                    "head_commit": "abc123",
                    "readiness_grade": "L2_VERIFIED",
                    "readiness_score": 60,
                    "verdict": "PASS",
                    "baseline_commands": ["pytest"],
                    "baseline_runs": [{"command": "pytest", "status": "PASS", "detail": "exit_code=0"}],
                    "has_db": True,
                },
            )
            record_scan_step(root, session_dir, {"repo_path": str(root), "head_commit": "abc123", "signals": []})
            record_select_step(root, session_dir, {"items": []}, ["DB-02"], [])
            state = record_pg_plan_step(root, session_dir, [{"table": "orders"}])

            with self.assertRaises(CliRuntimeError) as ctx_mig:
                enforce_pg_release_order(state, "migrate")
            self.assertEqual(ctx_mig.exception.code, "PG_RELEASE_ORDER_VIOLATION")

            with self.assertRaises(CliRuntimeError) as ctx_con:
                enforce_pg_release_order(state, "contract")
            self.assertEqual(ctx_con.exception.code, "PG_RELEASE_ORDER_VIOLATION")

            state = record_verify_step(root, session_dir, verdict="PASS", checks=[], pg_release="expand")
            enforce_pg_release_order(state, "migrate")
            with self.assertRaises(CliRuntimeError):
                enforce_pg_release_order(state, "contract")

            state = record_verify_step(root, session_dir, verdict="PASS", checks=[], pg_release="migrate")
            enforce_pg_release_order(state, "contract")
            state = record_verify_step(root, session_dir, verdict="PASS", checks=[], pg_release="contract")
            self.assertEqual(
                state["pg_releases"],
                {"expand": "PASS", "migrate": "PASS", "contract": "PASS"},
            )

    def test_five_real_world_dogfooding_fixes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1. External references/official-docs HTML must be ignored
            ext_docs = root / "references" / "official-docs" / "gcp"
            ext_docs.mkdir(parents=True)
            (ext_docs / "cloud-run.html").write_text("<div>" * 500 + "</div>" * 500, encoding="utf-8")

            # 2. Gradle Kotlin DSL build file nesting must NOT trigger DEEP_NESTING / STR-01
            backend = root / "backend"
            backend.mkdir()
            (backend / "gradlew").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            (backend / "build.gradle.kts").write_text(
                "plugins { id(\"java\") }\n" + "a { b { c { d { e { f { g { h { } } } } } } } }\n",
                encoding="utf-8",
            )

            # 3. Frontend + backend monorepo commands both inferred
            frontend = root / "frontend"
            frontend.mkdir()
            (frontend / "package.json").write_text(
                '{"scripts": {"verify": "vitest run"}, "dependencies": {"react": "^19.0.0"}}\n',
                encoding="utf-8",
            )

            # 4. Workflow mentioning archunit in Python-only repo must NOT report archunit
            wf_dir = root / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            (wf_dir / "ci.yml").write_text("name: ci\n# mentions archunit in comment\n", encoding="utf-8")
            (root / "pyproject.toml").write_text(
                "[tool.ruff]\nline-length = 100\n[tool.pytest.ini_options]\n", encoding="utf-8"
            )
            (root / "app.py").write_text("\n".join(f"val_{i} = {i}" for i in range(420)), encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests" / "test_app.py").write_text("def test_ok(): assert True\n", encoding="utf-8")

            scan = scan_repository(root)
            lang_ids = {lp.language_id for lp in scan.languages}
            self.assertNotIn("html-css", lang_ids)
            self.assertFalse(any(sig.path.endswith("build.gradle.kts") for sig in scan.signals))
            self.assertIn("./backend/gradlew -p backend test", scan.readiness.suggested_baseline_commands)
            self.assertIn("npm --prefix frontend run verify", scan.readiness.suggested_baseline_commands)
            self.assertIn("pytest", scan.readiness.suggested_baseline_commands)

            # Separate pure Python repo whose CI mentions archunit must NOT report archunit
            py_only = root / "py_only_sub"
            py_only.mkdir()
            (py_only / ".github" / "workflows").mkdir(parents=True)
            (py_only / ".github" / "workflows" / "ci.yml").write_text(
                "name: ci\n# mentions archunit\n", encoding="utf-8"
            )
            (py_only / "app.py").write_text("x = 1\n", encoding="utf-8")
            py_scan = scan_repository(py_only)
            self.assertNotIn("archunit", py_scan.readiness.static_gates)

            # HYG-02 must NOT trigger solely from LONG_FILE when no dead code exists
            decisions = {d.id: d for d in select_strategies(scan)}
            self.assertEqual(decisions["HYG-02"].eligibility, "NOT_APPLICABLE")

            # 5. Initial CREATE TABLE + index on same new table has zero PG-01/PG-02 false positives
            init_sql = (
                "CREATE TABLE users (id BIGINT PRIMARY KEY, email TEXT);\n"
                "CREATE INDEX idx_users_email ON users (email);\n"
            )
            _, init_rules, _, init_unsafe, init_nolock, _ = analyze_pg_sql_file("V1__init.sql", init_sql, 2)
            self.assertEqual(init_rules, set())
            self.assertFalse(init_unsafe)
            self.assertFalse(init_nolock)

            # Alembic initial create_table + create_index on same new table also has zero false positives
            init_alembic = (
                "from alembic import op\n"
                "def upgrade():\n"
                "    op.create_table('jobs')\n"
                "    op.create_index('ix_jobs_id', 'jobs', ['id'])\n"
                "def downgrade():\n"
                "    op.drop_table('jobs')\n"
            )
            _, alembic_rules, alembic_unsafe = analyze_pg_alembic_file("0001_init.py", init_alembic, 6)
            self.assertEqual(alembic_rules, set())
            self.assertFalse(alembic_unsafe)

    def test_session_unit_invariants_corrupted_missing_and_verify_cli_errors(self) -> None:
        # Canonical 2-space indent & trailing newline
        encoded = canonical_json_bytes({"b": 2, "a": 1}).decode("utf-8")
        self.assertEqual(encoded, '{\n  "a": 1,\n  "b": 2\n}\n')

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._create_verified_repo(root)
            custom_dir = resolve_session_dir(root, str(root / "custom_sess"))

            # Inactive status before preflight
            inactive = inspect_session_status(root, custom_dir)
            self.assertFalse(inactive["active"])
            self.assertIn("preflight", inactive["next_command"])

            # Empty reset reports ALREADY_EMPTY
            empty_reset = reset_session(custom_dir)
            self.assertEqual(empty_reset["status"], "ALREADY_EMPTY")

            # Corrupted and invalid-schema session.json rejected
            custom_dir.mkdir(parents=True)
            (custom_dir / SESSION_FILE_NAME).write_text("{corrupt", encoding="utf-8")
            with self.assertRaises(CliRuntimeError) as corr:
                load_session(custom_dir)
            self.assertEqual(corr.exception.code, "SESSION_FILE_CORRUPTED")

            (custom_dir / SESSION_FILE_NAME).write_text('{"schema_version": 99}', encoding="utf-8")
            with self.assertRaises(CliRuntimeError) as bad_schema:
                load_session(custom_dir)
            self.assertEqual(bad_schema.exception.code, "SESSION_SCHEMA_INVALID")

            # Failed preflight blocks Step 1 scan
            state = record_preflight_step(
                root,
                custom_dir,
                {
                    "head_commit": "abc123",
                    "readiness_grade": "L0_UNMEASURED",
                    "readiness_score": 0,
                    "verdict": "FAIL",
                    "baseline_commands": [],
                    "baseline_runs": [],
                    "has_db": False,
                },
            )
            self.assertEqual(len(state["session_id"]), 12)
            self.assertEqual(state["pg_releases"], {})
            with self.assertRaises(CliRuntimeError) as pre_fail:
                require_preflight_ready(root, custom_dir)
            self.assertEqual(pre_fail.exception.code, "STEP_ORDER_VIOLATION")

            # Passing preflight -> scan -> missing before.json raises SESSION_ARTIFACT_MISSING
            db_state = record_preflight_step(
                root,
                custom_dir,
                {
                    "head_commit": "abc123",
                    "readiness_grade": "L2_VERIFIED",
                    "readiness_score": 55,
                    "verdict": "PASS",
                    "baseline_commands": [f"{sys.executable} -B -m unittest discover -s tests"],
                    "baseline_runs": [{"command": "unittest", "status": "PASS", "detail": "exit_code=0"}],
                    "has_db": True,
                },
            )
            self.assertEqual(
                db_state["pg_releases"],
                {"expand": "PENDING", "migrate": "PENDING", "contract": "PENDING"},
            )
            record_scan_step(root, custom_dir, {"repo_path": str(root), "head_commit": "abc123", "signals": []})
            (custom_dir / BEFORE_FILE_NAME).unlink()
            missing_status = inspect_session_status(root, custom_dir)
            self.assertEqual(missing_status["artifact_integrity"][0]["status"], "MISSING")
            with self.assertRaises(CliRuntimeError) as missing_err:
                require_scan_sealed(root, custom_dir)
            self.assertEqual(missing_err.exception.code, "SESSION_ARTIFACT_MISSING")

            # Re-seal scan -> select -> verify with and without after_payload
            before_dict = scan_repository(root).to_dict()
            record_scan_step(root, custom_dir, before_dict)
            with self.assertRaises(CliRuntimeError) as no_sel:
                require_select_sealed(root, custom_dir)
            self.assertEqual(no_sel.exception.code, "STEP_ORDER_VIOLATION")
            sel_state = record_select_step(root, custom_dir, {"items": []}, ["HYG-01"], [])
            self.assertIsNotNone(sel_state)
            self.assertEqual(sel_state["current_step"], "select")

            with self.assertRaises(CliRuntimeError) as bad_rel:
                enforce_pg_release_order(load_session(custom_dir) or {}, "invalid_stage")
            self.assertEqual(bad_rel.exception.code, "INVALID_PG_RELEASE")

            ver_no_after = record_verify_step(root, custom_dir, verdict="PASS", checks=[], after_payload=None)
            self.assertEqual(ver_no_after["steps"]["verify"]["after_sha256"], "")
            ver_with_after = record_verify_step(
                root, custom_dir, verdict="PASS", checks=[], after_payload=before_dict
            )
            after_path = custom_dir / AFTER_FILE_NAME
            self.assertTrue(after_path.is_file())
            self.assertEqual(
                ver_with_after["steps"]["verify"]["after_sha256"],
                sha256_bytes(after_path.read_bytes()),
            )

            # CLI forged --before in stateful verify rejected with SESSION_ARTIFACT_TAMPERED
            forged = root / "forged.json"
            forged_data = dict(before_dict)
            forged_data["repo_name"] = "forged_repo"
            forged.write_text(json.dumps(forged_data), encoding="utf-8")
            after_file = root / "after_tmp.json"
            after_file.write_text(json.dumps(before_dict), encoding="utf-8")
            forge_proc = self._run(
                "verify",
                str(root),
                "--session-dir",
                str(custom_dir),
                "--before",
                str(forged),
                "--after",
                str(after_file),
                "--json",
            )
            self.assertEqual(forge_proc.returncode, 1)
            self.assertEqual(json.loads(forge_proc.stdout)["error"]["code"], "SESSION_ARTIFACT_TAMPERED")

            # Stateless verify CLI input validation errors
            for bad_args, expected_code in (
                (("verify", "--stateless", "--json"), "VERIFY_INPUT_REQUIRED"),
                (("verify", "--stateless", "--before", str(after_file), "--json"), "VERIFY_SNAPSHOT_PAIR_REQUIRED"),
                (("verify", "--stateless", "--pg-dsn", "postgresql://localhost/db", "--json"), "PG_VERIFY_ARGS_REQUIRED"),
            ):
                err_proc = self._run(*bad_args)
                self.assertEqual(err_proc.returncode, 2, bad_args)
                self.assertEqual(json.loads(err_proc.stdout)["error"]["code"], expected_code)


if __name__ == "__main__":
    unittest.main()
