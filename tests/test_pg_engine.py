# ---
# title: test-pg-engine
# description: PostgreSQL 전용 PG-01~PG-10 정적 규칙, 안전 예외(오탐 0건), pg-plan 3-릴리스 청사진 및 relfilenode·이중 호환 실측 게이트 테스트
# authors: [coralstay, ai-antigravity]
# license: AGPL-3.0-only
# status: draft
# created_date: '2026-12-20'
# updated_date: '2026-12-20'
# ---
# [왜] PostgreSQL 단일 고정 엔진이 PG-01~PG-10 위험을 미탐 없이 포착하고 메타데이터 전용 안전 패턴을 오탐하지 않으며, 비로컬 DB 차단과 relfilenode 재작성 탐지를 정확히 수행함을 보증한다.
# [동작] 위험 SQL/Alembic 10종, 안전 SQL 예외, pg-plan CLI 출력, 비로컬 DSN 차단, 모의 psql 기반 relfilenode 불변/재작성/이중 호환 테스트를 수행한다.
# [확인] python3 -B -m unittest tests/test_pg_engine.py -v 통과.
# [한계] 단위 테스트는 로컬 격리 모의 psql 스크립트로 카탈로그 실측 인터페이스를 검증한다.

"""Unit and CLI tests for PostgreSQL-only PG-01..PG-10 rules, pg-plan, and catalog verifier."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from mechanical_refactor.pg_engine import (
    analyze_pg_alembic_file,
    analyze_pg_sql_file,
    run_pg_catalog_verification,
)
from mechanical_refactor.runtime import CliRuntimeError

REPO_ROOT = Path(__file__).resolve().parent.parent
ENTRYPOINT = REPO_ROOT / "mechanical-refactor.py"


class TestPgEngine(unittest.TestCase):
    def test_pg01_through_pg10_all_detected(self) -> None:
        risky_sql = (
            "ALTER TABLE orders RENAME COLUMN price TO amount;\n"
            "ALTER TABLE orders ALTER COLUMN amount TYPE NUMERIC(18, 2);\n"
            "CREATE INDEX idx_orders_user ON orders(user_id);\n"
            "ALTER TABLE orders ADD CONSTRAINT fk_customer FOREIGN KEY (customer_id) REFERENCES customers(id);\n"
            "ALTER TABLE orders ALTER COLUMN status SET NOT NULL;\n"
            "ALTER TABLE orders ADD COLUMN token UUID DEFAULT gen_random_uuid();\n"
            "ALTER TABLE orders ADD COLUMN code TEXT UNIQUE;\n"
            "UPDATE orders SET status = 'NEW';\n"
        )
        _, rules, engines, unsafe_ddl, missing_lock, _ = analyze_pg_sql_file(
            "migrations/V1__risky.sql", risky_sql, 10
        )
        self.assertEqual(engines, {"postgresql"})
        self.assertTrue(unsafe_ddl)
        self.assertTrue(missing_lock)
        for expected_rule in ("PG-01", "PG-02", "PG-03", "PG-04", "PG-05", "PG-06", "PG-07", "PG-08", "PG-09", "PG-10"):
            self.assertIn(expected_rule, rules, f"missed {expected_rule}")

    def test_pg02_detects_concurrently_inside_transaction_and_safe_sql_has_zero_false_positives(self) -> None:
        tx_sql = "SET lock_timeout = '2s';\nBEGIN;\nCREATE INDEX CONCURRENTLY idx_a ON t(a);\nCOMMIT;\n"
        _, tx_rules, _, _, _, _ = analyze_pg_sql_file("migrations/V2__tx.sql", tx_sql, 4)
        self.assertIn("PG-02", tx_rules)

        safe_sql = (
            "SET lock_timeout = '2s';\n"
            "SET statement_timeout = '30s';\n"
            "ALTER TABLE users ADD COLUMN nickname VARCHAR(120);\n"
            "ALTER TABLE users ALTER COLUMN nickname TYPE TEXT;\n"
            "CREATE INDEX CONCURRENTLY idx_users_org ON users(org_id);\n"
            "ALTER TABLE users ADD CONSTRAINT fk_org FOREIGN KEY (org_id) REFERENCES orgs(id) NOT VALID;\n"
            "ALTER TABLE users ADD CONSTRAINT chk_nick CHECK (nickname IS NOT NULL) NOT VALID;\n"
            "ALTER TABLE users VALIDATE CONSTRAINT chk_nick;\n"
            "ALTER TABLE users ALTER COLUMN nickname SET NOT NULL;\n"
        )
        _, safe_rules, _, unsafe_ddl, missing_lock, _ = analyze_pg_sql_file(
            "migrations/V3__safe.sql", safe_sql, 9
        )
        self.assertEqual(safe_rules, set())
        self.assertFalse(unsafe_ddl)
        self.assertFalse(missing_lock)

    def test_alembic_rules_detect_missing_timeout_drop_type_and_nonconcurrent_index(self) -> None:
        alembic_code = (
            "from alembic import op\n"
            "def upgrade():\n"
            "    op.drop_column('docs', 'legacy')\n"
            "    op.alter_column('docs', 'size', type_=sa.BigInteger())\n"
            "    op.create_index('ix_docs_tenant', 'docs', ['tenant_id'])\n"
            "    op.create_foreign_key('fk_docs_org', 'docs', 'orgs', ['org_id'], ['id'])\n"
        )
        _, rules, unsafe = analyze_pg_alembic_file("platform/alembic/versions/001.py", alembic_code, 6)
        self.assertTrue(unsafe)
        self.assertTrue({"PG-01", "PG-02", "PG-03", "PG-04", "PG-05"}.issubset(rules))

    def test_pg_plan_cli_generates_three_release_blueprint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mig = root / "migrations"
            mig.mkdir()
            (mig / "V1__rename.sql").write_text(
                "ALTER TABLE ledger RENAME COLUMN amt TO amount_cents;\n", encoding="utf-8"
            )
            proc = subprocess.run(
                [sys.executable, str(ENTRYPOINT), "pg-plan", str(root), "--stateless", "--json"],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            self.assertEqual(proc.returncode, 0)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["command"], "pg-plan")
            self.assertEqual(payload["summary"]["engine"], "postgresql")
            self.assertEqual(len(payload["items"]), 1)
            plan = payload["items"][0]
            self.assertEqual(plan["table"], "ledger")
            self.assertIn("PG-03", plan["rules_triggered"])
            self.assertIn("IS DISTINCT FROM", plan["release_2_migrate"]["parity_verify_sql"])

    def test_nonlocal_pg_dsn_blocked_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sql_file = Path(tmp) / "m.sql"
            sql_file.write_text("SELECT 1;\n", encoding="utf-8")
            with self.assertRaises(CliRuntimeError) as ctx:
                run_pg_catalog_verification(
                    "postgresql://admin:secret@prod.example.com:5432/app",
                    str(sql_file),
                )
            self.assertEqual(ctx.exception.code, "PG_NONLOCAL_DSN_BLOCKED")

    def test_relfilenode_rewrite_detection_and_dual_query_compat_with_mock_psql(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            state_file = tpath / "state.txt"
            state_file.write_text("before", encoding="utf-8")

            mock_psql = tpath / "mock_psql.py"
            mock_psql.write_text(
                f"#!{sys.executable}\n"
                "import pathlib, sys\n"
                f"state = pathlib.Path({str(state_file)!r})\n"
                "joined = ' '.join(sys.argv[1:])\n"
                "if 'pg_class' in joined:\n"
                "    mode = state.read_text()\n"
                "    print('public.orders=1001' if mode == 'before' else 'public.orders=' + mode)\n"
                "    raise SystemExit(0)\n"
                "if 'rewrite.sql' in joined:\n"
                "    state.write_text('2002')\n"
                "    raise SystemExit(0)\n"
                "if 'safe.sql' in joined:\n"
                "    state.write_text('1001')\n"
                "    raise SystemExit(0)\n"
                "if 'fail_old.sql' in joined:\n"
                "    raise SystemExit(1)\n"
                "raise SystemExit(0)\n",
                encoding="utf-8",
            )
            os.chmod(mock_psql, os.stat(mock_psql).st_mode | stat.S_IXUSR)

            safe_sql = tpath / "safe.sql"
            rewrite_sql = tpath / "rewrite.sql"
            old_ok = tpath / "old_ok.sql"
            new_ok = tpath / "new_ok.sql"
            fail_old = tpath / "fail_old.sql"
            for f in (safe_sql, rewrite_sql, old_ok, new_ok, fail_old):
                f.write_text("SELECT 1;\n", encoding="utf-8")

            verdict_ok, summary_ok, checks_ok = run_pg_catalog_verification(
                "postgresql://localhost:5432/testdb",
                str(safe_sql),
                compat_old_sql=str(old_ok),
                compat_new_sql=str(new_ok),
                psql_binary=str(mock_psql),
            )
            self.assertEqual(verdict_ok, "PASS")
            self.assertEqual(summary_ok["rewritten_tables"], 0)
            self.assertEqual(len(checks_ok), 4)

            state_file.write_text("before", encoding="utf-8")
            verdict_bad, summary_bad, checks_bad = run_pg_catalog_verification(
                "postgresql://127.0.0.1:5432/testdb",
                str(rewrite_sql),
                compat_old_sql=str(fail_old),
                psql_binary=str(mock_psql),
            )
            self.assertEqual(verdict_bad, "FAIL")
            self.assertEqual(summary_bad["rewritten_tables"], 1)
            self.assertEqual(checks_bad[0]["status"], "FAIL")
            self.assertEqual(checks_bad[0]["rewritten_tables"], ["public.orders"])
            self.assertEqual(checks_bad[2]["status"], "FAIL")

    def test_alembic_downgrade_ignored_and_create_index_table_extracted(self) -> None:
        alembic_init = (
            "from alembic import op\n"
            "def upgrade() -> None:\n"
            "    op.execute(\"SET LOCAL lock_timeout = '2s'\")\n"
            "    op.create_table('source_documents')\n"
            "    op.create_index('ix_source', 'source_documents', ['id'], postgresql_concurrently=True)\n"
            "def downgrade() -> None:\n"
            "    op.drop_index('ix_source', table_name='source_documents')\n"
            "    op.drop_table('source_documents')\n"
        )
        _, rules, unsafe = analyze_pg_alembic_file("alembic/versions/0001_init.py", alembic_init, 8)
        self.assertEqual(rules, set())
        self.assertFalse(unsafe)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mig = root / "db/migration"
            mig.mkdir(parents=True)
            (mig / "V4__idx.sql").write_text(
                "CREATE INDEX IF NOT EXISTS idx_ledger ON ledger_entries (tenant_id);\n",
                encoding="utf-8",
            )
            proc = subprocess.run(
                [sys.executable, str(ENTRYPOINT), "pg-plan", str(root), "--stateless", "--json"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["items"][0]["table"], "ledger_entries")
            self.assertEqual(payload["items"][0]["rules_triggered"], ["PG-01", "PG-02"])


if __name__ == "__main__":
    unittest.main()
