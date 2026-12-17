import sqlite3
import json
from datetime import datetime

DB = "company.db"

def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    return db

def initialize():
    db = connect()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS company_decisions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        department TEXT NOT NULL,
        title TEXT NOT NULL,
        analysis TEXT NOT NULL,
        evidence TEXT DEFAULT '[]',
        alternatives TEXT DEFAULT '[]',
        recommendation TEXT NOT NULL,
        risks TEXT DEFAULT '',
        status TEXT DEFAULT 'PENDING_OWNER',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        executed_at TEXT
    );

    CREATE TABLE IF NOT EXISTS decision_actions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        decision_id INTEGER NOT NULL,
        action TEXT NOT NULL,
        result TEXT DEFAULT '',
        status TEXT DEFAULT 'PROPOSED',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(decision_id) REFERENCES company_decisions(id)
    );

    CREATE TABLE IF NOT EXISTS company_reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        department TEXT NOT NULL,
        title TEXT NOT NULL,
        objective TEXT NOT NULL,
        findings TEXT NOT NULL,
        recommendations TEXT NOT NULL,
        evidence TEXT DEFAULT '[]',
        report_type TEXT DEFAULT 'REAL',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)
    db.commit()
    db.close()
    print("Decision and reporting systems initialized.")

if __name__ == "__main__":
    initialize()
