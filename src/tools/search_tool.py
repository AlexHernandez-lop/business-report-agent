"""
Web search tool for the NEWS/CONTEXT worker.

Uses ddgs (DuckDuckGo Search) by default (free, no API key required).
If TAVILY_API_KEY is set in the environment, uses Tavily instead
(cleaner/more summarized results, better for real production use).

This design (swapping providers via environment variable) is itself
worth documenting for a portfolio: the worker doesn't know or care
which search provider is behind it.
"""

import os


def web_search(query: str, max_results: int = 5) -> list[dict]:
    tavily_key = os.getenv("TAVILY_API_KEY", "").strip()

    if tavily_key:
        return _search_tavily(query, max_results, tavily_key)
    return _search_duckduckgo(query, max_results)


def _search_duckduckgo(query: str, max_results: int) -> list[dict]:
    # The `duckduckgo_search` package was renamed to `ddgs`. We try the
    # new name first and fall back to the old one only for compatibility
    # with existing installs.
    try:
        from ddgs import DDGS
    except ImportError:
        from duckduckgo_search import DDGS

    results = []
    with DDGS() as ddgs:
        for r in ddgs.text(query, max_results=max_results):
            results.append(
                {
                    "title": r.get("title", ""),
                    "url": r.get("href", ""),
                    "snippet": r.get("body", ""),
                }
            )
    return results


def _search_tavily(query: str, max_results: int, api_key: str) -> list[dict]:
    from tavily import TavilyClient

    client = TavilyClient(api_key=api_key)
    response = client.search(query=query, max_results=max_results)
    return [
        {
            "title": r.get("title", ""),
            "url": r.get("url", ""),
            "snippet": r.get("content", ""),
        }
        for r in response.get("results", [])
    ]
