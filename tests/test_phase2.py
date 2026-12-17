import httpx

from ai_provider import AIProvider, AI_NOT_CONNECTED, SearchProvider


def test_no_key_is_not_connected(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert AIProvider().status() == AI_NOT_CONNECTED


def test_openai_mock_response(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    transport = httpx.MockTransport(lambda request: httpx.Response(
        200, json={"choices": [{"message": {"content": "parsed response"}}]}))
    client = AIProvider(transport=transport)
    assert client.generate("hello") == "parsed response"
    assert client.status()["verified"] is False
    client.close()


def test_search_disabled_without_key(monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.delenv("BRAVE_API_KEY", raising=False)
    search = SearchProvider()
    assert search.status() is None
    assert search.search("market") is None
    search.close()


def test_tavily_search_returns_normalized_sources(monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={
        "results": [{"title": "Tender notice", "url": "https://example.org/tender",
                     "content": "Application deadline is listed."}]}))
    search = SearchProvider(transport=transport)
    assert search.status() == "Tavily"
    assert search.search("open tenders") == [{
        "title": "Tender notice", "url": "https://example.org/tender",
        "content": "Application deadline is listed.", "provider": "Tavily"}]
    search.close()
