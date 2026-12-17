"""External AI and web-search providers used by NexaWorks.

Keys are read only from environment variables. Never persist or log credentials.
"""
import json
import os
from typing import Any

import httpx

AI_NOT_CONNECTED = {"connected": False, "provider": None, "message": "AI NOT CONNECTED"}


class AIProvider:
    def __init__(self, transport=None):
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1/chat/completions")
        self.client = httpx.Client(transport=transport, timeout=90)

    def connected_provider(self):
        return "OpenAI" if self.api_key else None

    def status(self):
        # This means configured, not that a live API request has been verified.
        if not self.api_key:
            return dict(AI_NOT_CONNECTED)
        return {"connected": True, "configured": True, "verified": False,
                "provider": "OpenAI", "model": self.model,
                "message": "API key configured; live connection is checked on first request"}

    def generate(self, prompt, role="NexaWorks AI employee"):
        return self.ask(role, prompt)

    def ask(self, department, task, context=""):
        if not self.api_key:
            raise RuntimeError("AI NOT CONNECTED: OPENAI_API_KEY is not configured")
        system_prompt = f"""You are a professional AI employee in the {department} department of NexaWorks AI.
Perform the requested analytical work. Never invent facts, sources, customers, revenue, or research.
Separate verified facts, assumptions, and estimates. If evidence is absent, say so explicitly.
Return a JSON object with: objective, research, findings, analysis, alternatives,
recommendations, risks, results, next_actions, fact_assumption_estimate.
Do not claim external research unless sources were supplied or retrieved."""
        payload = {"model": self.model,
                   "messages": [{"role": "system", "content": system_prompt},
                                {"role": "user", "content": f"Task: {task}\nContext: {context}"}],
                   "temperature": 0.3}
        try:
            response = self.client.post(self.base_url, json=payload,
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"})
            response.raise_for_status()
            data = response.json()
            content = data["choices"][0]["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("The AI provider returned an empty response")
            return content
        except httpx.HTTPStatusError as exc:
            # Do not include response body: providers may echo sensitive request data.
            raise RuntimeError(f"AI API returned HTTP {exc.response.status_code}") from exc
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise RuntimeError(f"Invalid AI response format: {exc}") from exc
        except httpx.HTTPError as exc:
            raise RuntimeError(f"AI network request failed: {type(exc).__name__}") from exc

    def close(self):
        self.client.close()


class SearchProvider:
    """Tavily-first, Brave-fallback web search. Returns normalized source records."""
    def __init__(self, transport=None):
        self.tavily_key = os.getenv("TAVILY_API_KEY")
        self.brave_key = os.getenv("BRAVE_API_KEY")
        self.client = httpx.Client(transport=transport, timeout=30)

    def status(self):
        if self.tavily_key:
            return "Tavily"
        if self.brave_key:
            return "Brave Search"
        return None

    def search(self, query, limit=8):
        query = (query or "").strip()
        if not query:
            raise ValueError("Search query cannot be empty")
        limit = max(1, min(int(limit), 20))
        if self.tavily_key:
            response = self.client.post("https://api.tavily.com/search", json={
                "api_key": self.tavily_key, "query": query, "max_results": limit,
                "search_depth": "basic", "include_answer": False})
            response.raise_for_status()
            rows = response.json().get("results", [])
            return [self._normalize(x, "Tavily") for x in rows if x.get("url")]
        if self.brave_key:
            response = self.client.get("https://api.search.brave.com/res/v1/web/search",
                params={"q": query, "count": limit},
                headers={"X-Subscription-Token": self.brave_key, "Accept": "application/json"})
            response.raise_for_status()
            rows = response.json().get("web", {}).get("results", [])
            return [self._normalize(x, "Brave Search") for x in rows if x.get("url")]
        return None

    @staticmethod
    def _normalize(item: dict[str, Any], provider: str):
        return {"title": item.get("title") or "Untitled source",
                "url": item.get("url"),
                "content": item.get("content") or item.get("description") or "",
                "provider": provider}

    def close(self):
        self.client.close()
