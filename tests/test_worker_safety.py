import json

import database
from worker_engine import work_once


class FakeAI:
    def status(self):
        return {"connected": True}

    def generate(self, prompt, role):
        return json.dumps({
            "objective": "Assess a sample opportunity",
            "research": "No external research performed",
            "findings": "No independently verified facts supplied",
            "analysis": "This is a test analysis",
            "recommendations": "Verify the opportunity with its issuer",
            "risks": "Information may be incomplete",
            "results": "Draft analysis created",
            "next_actions": "Obtain primary-source evidence",
            "fact_assumption_estimate": "AI-generated estimate; not independently verified",
        })


def test_worker_stores_unverified_ai_output_as_estimate(monkeypatch, tmp_path):
    db_file = tmp_path / "worker.db"
    monkeypatch.setattr(database, "DB_PATH", db_file)
    database.migrate(db_file)
    with database.transaction(db_file) as db:
        db.execute("INSERT INTO tasks(department,title,status,created_at) VALUES(?,?,?,?)",
                   ("R&D", "Test research task", "CREATED", "2026-01-01T00:00:00"))

    assert work_once(FakeAI()) is True
    with database.connect(db_file) as db:
        task = db.execute("SELECT status,lock_owner FROM tasks WHERE id=1").fetchone()
        report = db.execute("SELECT report_type,fact_assumption_estimate FROM reports WHERE id=1").fetchone()
    assert task["status"] == "COMPLETED"
    assert task["lock_owner"] is None
    assert report["report_type"] == "ESTIMATE"
    assert "not independently verified" in report["fact_assumption_estimate"]
