# ---
# title: test-scanner-and-advisor
# description: 13개 언어군·8개 프레임워크 합성 저장소 스캔, oss-src 및 *.bak 격리 차단, 외부 LLM 파이프 가드레일 테스트
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] 스캐너가 13개 언어군(React·Next.js·HTML/CSS·Blazor·Swift·FastAPI·Alembic·Spring 포함)과 DB DDL 위험을 누락 없이 탐지하고 *.bak·oss-src를 격리하며, advisor가 차단·환각 전략 강행을 100% 거부함을 검증한다.
# [동작] 임시 디렉터리에 13개 언어군·8개 프레임워크·위험 SQL/Alembic 마이그레이션·*.bak·oss-src를 배치해 scan_repository, select_strategies 및 advisor 모듈을 검증한다.
# [확인] python3 -B -m unittest tests/test_scanner_and_advisor.py -v 통과.
# [한계] 외부 원격 LLM 네트워크 호출 없이 로컬 파이프 스크립트로만 어댑터 계약을 검증한다.

"""Tests for 13-language/8-framework repository scanner and LLM advisor guardrails."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from refactor_selector.advisor import run_advisor_command, validate_and_merge_advice
from refactor_selector.catalog import SUPPORTED_FRAMEWORKS, SUPPORTED_LANGUAGES
from refactor_selector.scanner import scan_repository
from refactor_selector.selector import build_advisor_packet, select_strategies


class TestScannerAndAdvisor(unittest.TestCase):
    def _create_polyglot_repo(self, root: Path, *, with_tests: bool = True) -> None:
        # 1. Python + FastAPI + Alembic
        (root / "pyproject.toml").write_text(
            '[project]\ndependencies = ["fastapi", "sqlalchemy", "alembic", "opentelemetry-api"]\n'
            '[tool.ruff]\nline-length = 100\n'
            '[tool.coverage.run]\nbranch = true\n',
            encoding="utf-8",
        )
        py_body = "\n".join(
            [
                "import os",
                "import time",
                "import unused_mod",
                "from fastapi import APIRouter",
                "router = APIRouter()",
                "async def complex_proc(a, b, c, d, e, f):",
                "    time.sleep(1)",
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
        alembic_dir = root / "platform" / "alembic" / "versions"
        alembic_dir.mkdir(parents=True)
        (alembic_dir / "0001_drop_legacy.py").write_text(
            "from alembic import op\ndef upgrade():\n    op.drop_column('jobs', 'old_col')\n",
            encoding="utf-8",
        )

        # 2. C & 3. C++
        (root / "net.c").write_text("#define MAX_BUF 1024\nvoid *p = malloc(16);\n", encoding="utf-8")
        (root / "engine.cpp").write_text("void f(int* p) { delete p; }\n", encoding="utf-8")

        # 4. Java (Spring Boot) & 5. Kotlin
        (root / "build.gradle.kts").write_text(
            'plugins { id("org.springframework.boot") }\n', encoding="utf-8"
        )
        (root / "Service.java").write_text(
            "@RestController class Service { @Autowired private Repo repo; Vector<String> v = new Vector<>(); }\n",
            encoding="utf-8",
        )
        (root / "Model.kt").write_text("data class Model(val id: String)\n", encoding="utf-8")

        # 6. JavaScript & 7. TypeScript (React + Next.js)
        (root / "package.json").write_text(
            '{"dependencies": {"react": "^19.0.0", "next": "^16.0.0"}}\n', encoding="utf-8"
        )
        (root / "next.config.ts").write_text("export default {};\n", encoding="utf-8")
        (root / "legacy.js").write_text("var x = 1; if (x == 1) {}\n", encoding="utf-8")
        (root / "Page.tsx").write_text(
            "'use client';\nimport React, { useEffect } from 'react';\n"
            "export function Page(props: any) {\n"
            "  useEffect(() => {}, []); useEffect(() => {}, []); useEffect(() => {}, []);\n"
            "  return <div dangerouslySetInnerHTML={{__html: ''}} />;\n}\n",
            encoding="utf-8",
        )

        # 8. HTML / CSS
        (root / "index.html").write_text(
            '<div style="color:red"></div><p style="margin:0"></p><span style="padding:1px"></span>\n',
            encoding="utf-8",
        )
        (root / "styles.css").write_text(
            ".a { color: red !important; } .b { display: block !important; }\n", encoding="utf-8"
        )

        # 9. C# / Blazor
        (root / "WebApp.csproj").write_text(
            '<Project Sdk="Microsoft.NET.Sdk.BlazorWebAssembly"></Project>\n', encoding="utf-8"
        )
        (root / "Counter.razor").write_text(
            "@page \"/counter\"\n@inject HttpClient Http\n@code {\n"
            + "\n".join(f"  private int v{i} = {i};" for i in range(50))
            + "\n}\n",
            encoding="utf-8",
        )
        (root / "Program.cs").write_text("public class Program {}\n", encoding="utf-8")

        # 10. Swift (SwiftPM)
        (root / "Package.swift").write_text("// swift-tools-version: 6.0\n", encoding="utf-8")
        (root / "Signer.swift").write_text(
            "final class Signer: @unchecked Sendable { func run() { let _ = try! decode() } }\n",
            encoding="utf-8",
        )

        # 11. SQL & Database Table Migration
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

        # 12. Shell
        (root / "deploy.sh").write_text("#!/bin/sh\nOUT=`ls`\necho $OUT\n", encoding="utf-8")

        # 13. IaC (Terraform + Kubernetes YAML)
        k8s = root / "k8s"
        k8s.mkdir(parents=True)
        (root / "main.tf").write_text('resource "null_resource" "a" {}\n', encoding="utf-8")
        (k8s / "deploy.yaml").write_text(
            "apiVersion: apps/v1\nkind: Deployment\nspec:\n  image: app:latest\n",
            encoding="utf-8",
        )

        # Quarantined *.bak and vendored references/oss-src must never be scanned
        (root / "poison.py.bak").write_text("def never_read(): pass\n", encoding="utf-8")
        (root / "legacy.sql.bak").write_text("ALTER TABLE x DROP COLUMN y;\n", encoding="utf-8")
        oss_vendor = root / "references" / "oss-src" / "external_lib"
        oss_vendor.mkdir(parents=True)
        (oss_vendor / "vendored.py").write_text("import unused_vendor\n", encoding="utf-8")

        if with_tests:
            tdir = root / "tests"
            tdir.mkdir(parents=True)
            for idx in range(4):
                (tdir / f"test_case_{idx}.py").write_text("def test_ok(): assert True\n", encoding="utf-8")
            (tdir / "test_contract.py").write_text("def test_c(): assert True\n", encoding="utf-8")

    def test_polyglot_scan_detects_thirteen_languages_eight_frameworks_and_isolates_vendor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._create_polyglot_repo(root, with_tests=True)
            scan = scan_repository(root)

            found_langs = {lp.language_id for lp in scan.languages}
            self.assertEqual(found_langs, set(SUPPORTED_LANGUAGES))
            self.assertEqual(set(scan.detected_frameworks), set(SUPPORTED_FRAMEWORKS))
            self.assertEqual(scan.test_safety.safety_level, "ESTABLISHED")
            self.assertTrue(scan.database_signals.has_migration_tool)
            self.assertIn("ALEMBIC_DESTRUCTIVE_ALTER", scan.database_signals.unsafe_ddl_patterns)
            self.assertIn("DESTRUCTIVE_ALTER_TABLE", scan.database_signals.unsafe_ddl_patterns)

            all_paths = {sig.path for sig in scan.signals}
            for path in all_paths:
                self.assertFalse(path.endswith(".bak"), f"quarantined file leaked: {path}")
                self.assertNotIn("oss-src", path, f"vendored oss-src leaked: {path}")

            decisions = {d.id: d for d in select_strategies(scan)}
            for expected_id in ("STR-11", "STR-12", "STR-13", "STR-14", "STR-15", "STR-16", "DB-02"):
                self.assertEqual(decisions[expected_id].eligibility, "RECOMMENDED", expected_id)

    def test_advisor_blocks_hallucinated_and_prerequisite_blocked_strategies(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._create_polyglot_repo(root, with_tests=False)
            scan = scan_repository(root)
            decisions = select_strategies(scan)

            bad_advice = {
                "schema_version": 1,
                "advisor_name": "mock-llm",
                "selected_strategies": [
                    {
                        "id": "STR-14",
                        "rationale": "refactor swift without tests",
                        "proposed_steps": ["replace try!"],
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
            self.assertIn("react", packet["detected_frameworks"])
            self.assertIn("blazor", packet["detected_frameworks"])
            self.assertIn("fastapi", packet["detected_frameworks"])
            self.assertIn("swift-spm", packet["detected_frameworks"])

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
            self.assertEqual(json.loads(json.dumps(selected))[0]["id"], packet["allowed_strategy_ids"][0])


if __name__ == "__main__":
    unittest.main()
