from fastapi.testclient import TestClient

import database
import app as app_module


def test_protected_action_requires_owner_approval(monkeypatch, tmp_path):
    db_file = tmp_path / "approvals.db"
    monkeypatch.setattr(database, "DB_PATH", db_file)
    database.migrate(db_file)
    client = TestClient(app_module.app)

    decision = client.post("/api/decisions", json={
        "title": "Purchase test",
        "department": "CFO",
        "recommended_action": "Purchase a test resource",
        "estimated_cost": 100,
        "confidence": 0.8,
    })
    assert decision.status_code == 200
    decision_id = decision.json()["id"]

    blocked = client.post("/api/protected-actions/execute", params={
        "entity_type": "decision",
        "entity_id": decision_id,
        "action": "purchase",
    })
    assert blocked.status_code == 403

    approved = client.post(f"/api/decisions/{decision_id}/approve")
    assert approved.status_code == 200
    allowed = client.post("/api/protected-actions/execute", params={
        "entity_type": "decision",
        "entity_id": decision_id,
        "action": "purchase",
    })
    assert allowed.status_code == 200
