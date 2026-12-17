from fastapi.testclient import TestClient

import database
import app as app_module


def test_department_logic_without_provider(monkeypatch, tmp_path):
    db_file = tmp_path / "departments.db"
    monkeypatch.setattr(database, "DB_PATH", db_file)
    database.migrate(db_file)
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY",
                "TAVILY_API_KEY", "BRAVE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    client = TestClient(app_module.app)

    for department in ("CEO", "R&D", "CTO", "CMO", "SALES", "CFO"):
        response = client.post(
            f"/api/departments/{department}/run",
            params={"objective": "Test objective"},
        )
        assert response.status_code == 503

    research = client.post("/api/rd/research", params={"query": "test market"})
    assert research.status_code == 200
    assert research.json()["status"] == "R&D RESEARCH DISABLED"

    finance = client.get("/api/finance/summary")
    assert finance.status_code == 200
    assert finance.json()["verified"]["profit_loss"] == 0
