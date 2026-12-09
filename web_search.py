"""Bounded public-web search for the campus Agentic RAG workflow."""

from datetime import date
from urllib.parse import urlsplit
import os

import requests

from documents import SourceChunk


def search_web(query, limit=3):
    """Return provider excerpts, with original URL and search date, without fetching pages."""
    key = os.getenv("TAVILY_API_KEY", "").strip()
    if not key:
        raise RuntimeError("尚未配置联网搜索服务。")
    if not 1 <= len(query.strip()) <= 400:
        raise ValueError("联网搜索词长度不合法。")
    try:
        response = requests.post(
            "https://api.tavily.com/search",
            headers={"Authorization": f"Bearer {key}"},
            json={"query": query, "search_depth": "basic", "max_results": limit,
                  "include_answer": False, "include_raw_content": False},
            timeout=15,
        )
        response.raise_for_status()
        payload = response.json()
        results = payload["results"]
        if not isinstance(results, list):
            raise ValueError("Invalid search results")
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        raise RuntimeError("联网搜索暂时不可用，请稍后重试。") from exc

    sources, seen = [], set()
    for item in results:
        if not isinstance(item, dict):
            continue
        url = item.get("url")
        content = item.get("content")
        if not isinstance(url, str) or not isinstance(content, str) or not content.strip():
            continue
        try:
            parsed = urlsplit(url)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
                continue
        except ValueError:
            continue
        if url in seen:
            continue
        seen.add(url)
        title = item.get("title")
        title = title[:160] if isinstance(title, str) else parsed.hostname
        sources.append(SourceChunk(content.strip()[:1600], "联网搜索 · " + title,
                                   locations=(url, f"检索日期 {date.today().isoformat()}"),
                                   url=url))
        if len(sources) == limit:
            break
    return sources
