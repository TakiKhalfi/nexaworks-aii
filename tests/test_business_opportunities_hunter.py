from fastapi.testclient import TestClient

import database
import app as app_module


class FakeSearch:
    calls = 0

    def status(self):
        return "Mock Search"

    def search(self, query, limit=8):
        type(self).calls += 1
        return [
            {"title": "Public service request", "url": "https://example.org/tender/1",
             "content": "Check the issuer page for current status and deadline.", "provider": "Mock Search"},
            {"title": "Bad URL", "url": "javascript:alert(1)",
             "content": "Must be ignored", "provider": "Mock Search"},
        ]

    def close(self):
        pass


def test_hunter_stores_candidates_as_unverified_and_deduplicates(monkeypatch, tmp_path):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "hunter.db")
    database.migrate(tmp_path / "hunter.db")
    monkeypatch.setattr(app_module, "SearchProvider", FakeSearch)
    client = TestClient(app_module.app)

    first = client.post("/api/business-opportunities/hunt", json={
        "query": "open logistics tenders Algeria", "limit": 5
    })
    assert first.status_code == 200
    body = first.json()
    assert body["count"] == 1
    assert body["results"][0]["status"] == "UNVERIFIED"
    assert body["results"][0]["source_url"] == "https://example.org/tender/1"

    second = client.post("/api/business-opportunities/hunt", json={
        "query": "open logistics tenders Algeria", "limit": 5
    })
    assert second.status_code == 200
    assert second.json()["count"] == 1
    listed = client.get("/api/business-opportunities")
    assert listed.status_code == 200
    assert len(listed.json()) == 1


def test_hunter_requires_search_provider(monkeypatch, tmp_path):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "no_search.db")
    database.migrate(tmp_path / "no_search.db")

    class DisabledSearch:
        def status(self):
            return None
        def close(self):
            pass

    monkeypatch.setattr(app_module, "SearchProvider", DisabledSearch)
    response = TestClient(app_module.app).post(
        "/api/business-opportunities/hunt", json={"query": "tenders Algeria"}
    )
    assert response.status_code == 503
