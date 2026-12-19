# ---
# title: test-scanner-and-advisor
# description: 9개 언어군 합성 저장소 스캔, *.bak 격리 차단, 외부 대규모 언어 모델 파이프 조언 가드레일 검증 테스트
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 스캐너가 9개 언어군과 데이터베이스 DDL 위험을 누락 없이 탐지하고 *.bak 파일을 격리하며, advisor가 차단·환각 전략 강행을 100% 거부함을 검증한다.
# [동작] 임시 디렉터리에 9개 언어군과 위험 SQL 마이그레이션, *.bak 격리 파일을 배치해 scan_repository를 검증하고, 정상·위반·외부 파이프 명령으로 advisor 모듈을 검증한다.
# [확인] python3 -B -m unittest tests/test_scanner_and_advisor.py -v 통과.
# [한계] 외부 원격 LLM 네트워크 호출 없이 로컬 파이프 스크립트로만 어댑터 계약을 검증한다.

"""Tests for multi-language/DB repository scanner and LLM advisor guardrails."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from refactor_selector.advisor import run_advisor_command, validate_and_merge_advice
from refactor_selector.catalog import SUPPORTED_LANGUAGES
from refactor_selector.scanner import scan_repository
from refactor_selector.selector import build_advisor_packet, select_strategies


class TestScannerAndAdvisor(unittest.TestCase):
    def _create_polyglot_repo(self, root: Path, *, with_tests: bool = True) -> None:
        # 1. Python (large function, deep nesting, unused import, long params)
        py_body = "\n".join(
            [
                "import os",
                "import unused_mod",
                "def complex_proc(a, b, c, d, e, f):",
                "    if a:",
                "        if b:",
                "            if c:",
                "                if d:",
                "                    return os.name",
            ]
            + ["    x = 1" for _ in range(52)]
            + ["    return x"]
        )
        (root / "app.py").write_text(py_body + "\n", encoding="utf-8")

        # 2. C & 3. C++
        (root / "net.c").write_text("#define MAX_BUF 1024\nvoid *p = malloc(16);\n", encoding="utf-8")
        (root / "engine.cpp").write_text("void f(int* p) { delete p; }\n", encoding="utf-8")

        # 4. Java & 5. Kotlin
        (root / "Service.java").write_text(
            "class Service { Vector<String> v = new Vector<>(); }\n", encoding="utf-8"
        )
        (root / "Model.kt").write_text("data class Model(val id: String)\n", encoding="utf-8")

        # 6. TypeScript / JavaScript
        (root / "client.ts").write_text("var x: any = 1; if (x == 1) {}\n", encoding="utf-8")

        # 7. SQL & Database Table Migration
        mig = root / "migrations"
        mig.mkdir(parents=True)
        (mig / "V1__alter_orders.sql").write_text(
            "ALTER TABLE orders RENAME COLUMN price TO amount_cents;\n"
            "ALTER TABLE orders ADD COLUMN tenant_id INT NOT NULL;\n"
            "CREATE INDEX idx_orders_tenant ON orders(tenant_id);\n"
            "ALTER TABLE orders ADD CONSTRAINT fk_user FOREIGN KEY (user_id) REFERENCES users(id);\n"
            "SELECT * FROM orders WHERE code LIKE '%abc';\n",
            encoding="utf-8",
        )

        # 8. Shell
        (root / "deploy.sh").write_text("#!/bin/sh\nOUT=`ls`\necho $OUT\n", encoding="utf-8")

        # 9. IaC (Terraform + Kubernetes YAML)
        k8s = root / "k8s"
        k8s.mkdir(parents=True)
        (root / "main.tf").write_text('resource "null_resource" "a" {}\n', encoding="utf-8")
        (k8s / "deploy.yaml").write_text(
            "apiVersion: apps/v1\nkind: Deployment\nspec:\n  image: app:latest\n",
            encoding="utf-8",
        )

        # Quarantined *.bak file must never be scanned
        (root / "poison.py.bak").write_text("def never_read(): pass\n", encoding="utf-8")
        (root / "legacy.sql.bak").write_text("ALTER TABLE x DROP COLUMN y;\n", encoding="utf-8")

        if with_tests:
            tdir = root / "tests"
            tdir.mkdir(parents=True)
            for idx in range(4):
                (tdir / f"test_case_{idx}.py").write_text("def test_ok(): assert True\n", encoding="utf-8")

    def test_polyglot_scan_detects_all_nine_languages_and_ignores_bak(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._create_polyglot_repo(root, with_tests=True)
            scan = scan_repository(root)

            found_langs = {lp.language_id for lp in scan.languages}
            self.assertEqual(found_langs, set(SUPPORTED_LANGUAGES))
            self.assertEqual(scan.test_safety.safety_level, "ESTABLISHED")
            self.assertTrue(scan.database_signals.has_migration_tool)
            self.assertIn("DESTRUCTIVE_ALTER_TABLE", scan.database_signals.unsafe_ddl_patterns)
            self.assertIn("NON_CONCURRENT_INDEX", scan.database_signals.unsafe_ddl_patterns)
            self.assertIn("BLOCKING_CONSTRAINT_VALIDATION", scan.database_signals.unsafe_ddl_patterns)
            self.assertIn("MISSING_LOCK_TIMEOUT", scan.database_signals.unsafe_ddl_patterns)

            all_paths = {sig.path for sig in scan.signals}
            for path in all_paths:
                self.assertFalse(path.endswith(".bak"), f"quarantined file leaked: {path}")

    def test_advisor_blocks_hallucinated_and_prerequisite_blocked_strategies(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._create_polyglot_repo(root, with_tests=False)
            scan = scan_repository(root)
            decisions = select_strategies(scan)

            # STR-02 is blocked when tests are missing; FAKE-99 is hallucinated
            bad_advice = {
                "schema_version": 1,
                "advisor_name": "mock-llm",
                "selected_strategies": [
                    {
                        "id": "STR-02",
                        "rationale": "extract anyway",
                        "proposed_steps": ["split function"],
                    },
                    {
                        "id": "FAKE-99",
                        "rationale": "hallucinated",
                        "proposed_steps": ["magic"],
                    },
                ],
                "rejected_strategies": [],
            }
            selected, _, violations = validate_and_merge_advice(decisions, bad_advice)
            self.assertEqual(selected, [])
            self.assertEqual(len(violations), 2)
            self.assertIn("안전 가드레일 위반", violations[0])
            self.assertIn("환각 전략 ID 거부", violations[1])

    def test_external_advisor_pipe_command_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._create_polyglot_repo(root, with_tests=True)
            scan = scan_repository(root)
            decisions = select_strategies(scan)
            packet = build_advisor_packet(scan, decisions)

            helper = root / "mock_advisor.py"
            helper.write_text(
                "import json, sys\n"
                "pkt = json.load(sys.stdin)\n"
                "first_id = pkt['allowed_strategy_ids'][0]\n"
                "print(json.dumps({\n"
                "  'schema_version': 1,\n"
                "  'advisor_name': 'local-pipe-mock',\n"
                "  'selected_strategies': [{\n"
                "    'id': first_id,\n"
                "    'rationale': 'highest safe priority',\n"
                "    'proposed_names': ['validate_order_transition'],\n"
                "    'proposed_steps': ['run static gate', 'apply mechanical step']\n"
                "  }],\n"
                "  'rejected_strategies': []\n"
                "}))\n",
                encoding="utf-8",
            )
            advice = run_advisor_command(f"{sys.executable} {helper}", packet, timeout=15)
            selected, rejected, violations = validate_and_merge_advice(decisions, advice)
            self.assertEqual(violations, [])
            self.assertEqual(rejected, [])
            self.assertEqual(len(selected), 1)
            self.assertEqual(selected[0]["proposed_names"], ["validate_order_transition"])
            self.assertTrue(selected[0]["verification_gates"])
            self.assertEqual(json.loads(json.dumps(selected))[0]["id"], packet["allowed_strategy_ids"][0])


if __name__ == "__main__":
    unittest.main()
