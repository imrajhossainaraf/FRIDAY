"""
Knowledge tools — Wikipedia lookup (keyless) for quick factual answers.
"""

import httpx

_HEADERS = {"User-Agent": "Friday-AI/1.0 (voice assistant)"}


async def wiki_summary(query: str) -> dict:
    """
    Resolve a query to a Wikipedia article and return its summary.
    Returns {title, extract, image, url} or {error}.
    """
    async with httpx.AsyncClient(timeout=10, headers=_HEADERS, follow_redirects=True) as client:
        # 1. Find the best-matching article title.
        search = await client.get(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "query", "list": "search", "srsearch": query,
                    "format": "json", "srlimit": 1},
        )
        search.raise_for_status()
        hits = search.json().get("query", {}).get("search", [])
        if not hits:
            return {"error": f"Nothing on Wikipedia for '{query}'."}
        title = hits[0]["title"]

        # 2. Fetch the article summary.
        summ = await client.get(
            f"https://en.wikipedia.org/api/rest_v1/page/summary/{title.replace(' ', '_')}"
        )
        summ.raise_for_status()
        data = summ.json()

    return {
        "title": data.get("title", title),
        "extract": data.get("extract", ""),
        "image": (data.get("thumbnail") or {}).get("source"),
        "url": (data.get("content_urls", {}).get("desktop", {}) or {}).get("page"),
    }


def register(mcp):

    @mcp.tool()
    async def wikipedia_lookup(query: str) -> str:
        """Look up a topic on Wikipedia and return a short factual summary."""
        info = await wiki_summary(query)
        if info.get("error"):
            return info["error"] + " master."
        extract = info["extract"]
        return extract[:600] if extract else f"I found '{info['title']}' but no summary, master."
