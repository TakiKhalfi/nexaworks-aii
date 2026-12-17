import sqlite3

import database


REQUIRED_TABLES = {
    "departments", "employees", "tasks", "task_dependencies", "decisions",
    "reports", "research_sources", "products", "finance_transactions",
    "company_memory", "internal_messages", "audit_log", "approvals",
}


def test_migration_creates_required_tables(tmp_path):
    db_file = tmp_path / "migration.db"
    database.migrate(db_file)
    db = sqlite3.connect(db_file)
    tables = {row[0] for row in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    )}
    assert REQUIRED_TABLES <= tables
    db.close()


def test_audit_log_is_append_only(tmp_path):
    db_file = tmp_path / "audit.db"
    database.migrate(db_file)
    with database.transaction(db_file) as db:
        database.audit(db, "owner", "TEST", "created test row", "verification")
        row_id = db.execute(
            "SELECT id FROM audit_log WHERE action='TEST'"
        ).fetchone()[0]
    db = sqlite3.connect(db_file)
    try:
        db.execute("UPDATE audit_log SET details='changed' WHERE id=?", (row_id,))
        assert False, "audit update should be blocked"
    except sqlite3.IntegrityError:
        pass
    db.close()
