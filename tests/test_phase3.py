import os

from fastapi.testclient import TestClient

import database
import app as app_module


def test_task_states_dependency_and_lock(monkeypatch, tmp_path):
    db_file = tmp_path / "tasks.db"
    monkeypatch.setattr(database, "DB_PATH", db_file)
    database.migrate(db_file)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    client = TestClient(app_module.app)
    first = client.post("/api/tasks", json={
        "department": "CTO", "title": "Base task", "priority": 2
    })
    assert first.status_code == 200
    first_id = first.json()["id"]
    second = client.post("/api/tasks", json={
        "department": "CTO", "title": "Dependent task", "priority": 2
    })
    assert second.status_code == 200
    second_id = second.json()["id"]

    dep = client.post(f"/api/tasks/{second_id}/dependencies/{first_id}")
    assert dep.status_code == 200
    blocked = client.patch(
        f"/api/tasks/{second_id}/transition",
        params={"status": "ASSIGNED", "lock_owner": "test-a"},
    )
    assert blocked.status_code == 409

    completed = client.patch(
        f"/api/tasks/{first_id}/transition",
        params={"status": "COMPLETED", "lock_owner": "test-a"},
    )
    assert completed.status_code == 200
    assigned = client.patch(
        f"/api/tasks/{second_id}/transition",
        params={"status": "ASSIGNED", "lock_owner": "test-b"},
    )
    assert assigned.status_code == 200
    conflict = client.patch(
        f"/api/tasks/{second_id}/transition",
        params={"status": "EXECUTING", "lock_owner": "test-c"},
    )
    assert conflict.status_code == 409
