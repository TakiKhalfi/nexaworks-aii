from fastapi.testclient import TestClient

import database
import app as app_module


def test_dashboard_is_connected_to_real_api(monkeypatch, tmp_path):
    db_file = tmp_path / "dashboard.db"
    monkeypatch.setattr(database, "DB_PATH", db_file)
    database.migrate(db_file)
    client = TestClient(app_module.app)

    root = client.get("/dashboard")
    assert root.status_code == 200
    html = root.text
    for page_name in (
        "Executive Overview", "Departments", "AI Employees", "Tasks", "Reports",
        "Decisions", "Approvals", "Products", "Market Opportunities",
        "Finance", "Internal Communications", "System Settings",
    ):
        assert page_name in html

    ai = client.get("/api/ai/status")
    assert ai.status_code == 200
    assert ai.json()["status"] == "AI NOT CONNECTED"

    goal = client.post("/api/goals", json={"title": "Dashboard verified goal"})
    assert goal.status_code == 200
    tasks = client.get("/api/tasks")
    assert tasks.status_code == 200
