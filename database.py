import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("NEXAWORKS_DB", ROOT / "company.db"))


def connect(db_path=None):
    db = sqlite3.connect(str(db_path or DB_PATH), timeout=30)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("PRAGMA busy_timeout = 30000")
    return db


@contextmanager
def transaction(db_path=None):
    db = connect(db_path)
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def table_columns(db, table):
    return {row["name"] for row in db.execute(f'PRAGMA table_info("{table}")')}


def add_column(db, table, column, definition):
    if column not in table_columns(db, table):
        db.execute(f'ALTER TABLE "{table}" ADD COLUMN {column} {definition}')


def migrate(db_path=None):
    with transaction(db_path) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS departments(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            deleted_at TEXT
        );
        CREATE TABLE IF NOT EXISTS employees(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            department TEXT NOT NULL,
            role TEXT,
            role_prompt TEXT,
            status TEXT NOT NULL DEFAULT 'STOPPED',
            memory TEXT DEFAULT '',
            deleted_at TEXT
        );
        CREATE TABLE IF NOT EXISTS tasks(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            department TEXT,
            title TEXT,
            status TEXT NOT NULL DEFAULT 'CREATED',
            created_at TEXT,
            objective_id INTEGER,
            assigned_employee_id INTEGER,
            priority INTEGER NOT NULL DEFAULT 3,
            deadline TEXT,
            retries INTEGER NOT NULL DEFAULT 0,
            max_retries INTEGER NOT NULL DEFAULT 3,
            locked_at TEXT,
            lock_owner TEXT,
            result TEXT
        );
        CREATE TABLE IF NOT EXISTS task_dependencies(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL,
            depends_on_task_id INTEGER NOT NULL,
            UNIQUE(task_id, depends_on_task_id),
            FOREIGN KEY(task_id) REFERENCES tasks(id),
            FOREIGN KEY(depends_on_task_id) REFERENCES tasks(id)
        );
        CREATE TABLE IF NOT EXISTS decisions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            department TEXT NOT NULL,
            evidence TEXT DEFAULT '',
            analysis TEXT DEFAULT '',
            alternatives TEXT DEFAULT '',
            benefits TEXT DEFAULT '',
            risks TEXT DEFAULT '',
            estimated_cost REAL,
            confidence REAL,
            recommended_action TEXT DEFAULT '',
            approval_status TEXT NOT NULL DEFAULT 'PENDING',
            execution_result TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS reports(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            department TEXT NOT NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            report_type TEXT NOT NULL DEFAULT 'REAL',
            source TEXT DEFAULT '',
            objective TEXT DEFAULT '',
            research_performed TEXT DEFAULT '',
            sources TEXT DEFAULT '',
            findings TEXT DEFAULT '',
            analysis TEXT DEFAULT '',
            recommendations TEXT DEFAULT '',
            risks TEXT DEFAULT '',
            results TEXT DEFAULT '',
            next_actions TEXT DEFAULT '',
            fact_assumption_estimate TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS research_sources(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            objective TEXT,
            title TEXT,
            url TEXT,
            excerpt TEXT,
            provider TEXT,
            retrieved_at TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS business_opportunities(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            source_url TEXT NOT NULL UNIQUE,
            summary TEXT DEFAULT '',
            search_query TEXT DEFAULT '',
            provider TEXT DEFAULT '',
            issuer TEXT DEFAULT '',
            deadline TEXT DEFAULT '',
            location TEXT DEFAULT '',
            category TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'UNVERIFIED',
            retrieved_at TEXT,
            reviewed_at TEXT,
            review_notes TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS products(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            deleted_at TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS finance_transactions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL,
            amount REAL NOT NULL,
            currency TEXT NOT NULL DEFAULT 'USD',
            recorded_at TEXT,
            description TEXT DEFAULT '',
            real_or_estimate TEXT NOT NULL DEFAULT 'REAL',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS company_memory(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            department TEXT,
            key TEXT NOT NULL,
            value TEXT NOT NULL,
            source TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS internal_messages(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender_department TEXT,
            recipient_department TEXT,
            message TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS audit_log(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action TEXT,
            details TEXT,
            created_at TEXT,
            who TEXT,
            what_changed TEXT,
            changed_at TEXT,
            why TEXT,
            approval_required TEXT NOT NULL DEFAULT 'NO'
        );
        CREATE TABLE IF NOT EXISTS approvals(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entity_type TEXT NOT NULL,
            entity_id INTEGER,
            status TEXT NOT NULL DEFAULT 'PENDING',
            requested_by TEXT,
            reviewed_by TEXT,
            reason TEXT,
            requested_at TEXT,
            executed_at TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS company_goals(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            deleted_at TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS messages(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            department TEXT,
            message TEXT,
            created_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
        CREATE INDEX IF NOT EXISTS idx_tasks_department ON tasks(department);
        CREATE INDEX IF NOT EXISTS idx_approval_status ON approvals(status);
        """)

        add_column(db, "departments", "deleted_at", "TEXT")
        add_column(db, "employees", "role_prompt", "TEXT")
        add_column(db, "employees", "memory", "TEXT DEFAULT ''")
        add_column(db, "employees", "deleted_at", "TEXT")
        add_column(db, "tasks", "objective_id", "INTEGER")
        add_column(db, "tasks", "assigned_employee_id", "INTEGER")
        add_column(db, "tasks", "priority", "INTEGER NOT NULL DEFAULT 3")
        add_column(db, "tasks", "deadline", "TEXT")
        add_column(db, "tasks", "retries", "INTEGER NOT NULL DEFAULT 0")
        add_column(db, "tasks", "max_retries", "INTEGER NOT NULL DEFAULT 3")
        add_column(db, "tasks", "locked_at", "TEXT")
        add_column(db, "tasks", "lock_owner", "TEXT")
        add_column(db, "tasks", "result", "TEXT")
        add_column(db, "reports", "objective", "TEXT DEFAULT ''")
        add_column(db, "reports", "research_performed", "TEXT DEFAULT ''")
        add_column(db, "reports", "sources", "TEXT DEFAULT ''")
        add_column(db, "reports", "findings", "TEXT DEFAULT ''")
        add_column(db, "reports", "analysis", "TEXT DEFAULT ''")
        add_column(db, "reports", "recommendations", "TEXT DEFAULT ''")
        add_column(db, "reports", "risks", "TEXT DEFAULT ''")
        add_column(db, "reports", "results", "TEXT DEFAULT ''")
        add_column(db, "reports", "next_actions", "TEXT DEFAULT ''")
        add_column(db, "reports", "fact_assumption_estimate", "TEXT DEFAULT ''")
        add_column(db, "audit_log", "who", "TEXT")
        add_column(db, "audit_log", "what_changed", "TEXT")
        add_column(db, "audit_log", "changed_at", "TEXT")
        add_column(db, "audit_log", "why", "TEXT")
        add_column(db, "audit_log", "approval_required", "TEXT NOT NULL DEFAULT 'NO'")

        for name in ("CEO", "R&D", "CTO", "CMO", "SALES", "CFO"):
            exists = db.execute(
                "SELECT 1 FROM departments WHERE name=? "
                "AND deleted_at IS NULL LIMIT 1",
                (name,),
            ).fetchone()
            if not exists:
                db.execute(
                    "INSERT INTO departments(name,status,deleted_at) VALUES(?,?,NULL)",
                    (name, "ACTIVE"),
                )

        db.executescript("""
        CREATE TRIGGER IF NOT EXISTS protect_audit_update
        BEFORE UPDATE ON audit_log
        BEGIN
            SELECT RAISE(ABORT,'Immutable audit log');
        END;
        CREATE TRIGGER IF NOT EXISTS protect_audit_delete
        BEFORE DELETE ON audit_log
        BEGIN
            SELECT RAISE(ABORT,'Immutable audit log');
        END;
        """)


def audit(db, who, action, what_changed, why="", approval_required="NO"):
    now = datetime.now().isoformat(timespec="seconds")
    db.execute(
        """INSERT INTO audit_log
           (action,details,created_at,who,what_changed,changed_at,why,approval_required)
           VALUES(?,?,?,?,?,?,?,?)""",
        (action, what_changed, now, who, what_changed, now, why, approval_required),
    )
