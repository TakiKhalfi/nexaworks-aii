from fastapi.testclient import TestClient

import database
import app as app_module


def test_ceo_cycle_creates_missing_goal_tasks(monkeypatch, tmp_path):
    db_file = tmp_path / "ceo.db"
    monkeypatch.setattr(database, "DB_PATH", db_file)
    database.migrate(db_file)
    client = TestClient(app_module.app)

    goal = client.post("/api/goals", json={"title": "Launch a verified customer program"})
    assert goal.status_code == 200
    cycle = client.post("/api/ceo/run-cycle")
    assert cycle.status_code == 200
    assert len(cycle.json()["tasks_created"]) == 1
    repeat = client.post("/api/ceo/run-cycle")
    assert repeat.json()["tasks_created"] == []
