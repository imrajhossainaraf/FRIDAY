"""
Web tools — global news & finance briefings, and a guarded URL fetcher.
"""

import asyncio
import ipaddress
import re
import socket
import time
import xml.etree.ElementTree as ET
from urllib.parse import urlparse, unquote

import httpx

from friday.config import config

# Feed URL -> human-readable source label. Positional URL splitting was fragile
# (e.g. "feeds.bbci.co.uk" -> "BBCI"), so map explicitly.
WORLD_FEEDS = {
    "https://feeds.bbci.co.uk/news/world/rss.xml": "BBC",
    "https://www.cnbc.com/id/100727362/device/rss/rss.html": "CNBC",
    "https://rss.nytimes.com/services/xml/rss/nyt/World.xml": "NYT",
    "https://www.aljazeera.com/xml/rss/all.xml": "Al Jazeera",
}

FINANCE_FEEDS = {
    "https://www.cnbc.com/id/10000664/device/rss/rss.html": "CNBC",
    "https://feeds.bloomberg.com/markets/news.rss": "Bloomberg",
    "https://feeds.marketwatch.com/marketwatch/topstories/": "MarketWatch",
    "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml": "NYT",
    "https://finance.yahoo.com/news/rssindex": "Yahoo Finance",
}

# Simple in-process cache: key -> (timestamp, rendered_report)
_CACHE_TTL_SECONDS = 60
_cache: dict[str, tuple[float, str]] = {}


async def fetch_and_parse_feed(client, url, source_name):
    """Fetch a single RSS feed and return up to 5 parsed items."""
    try:
        response = await client.get(
            url, headers={"User-Agent": "Friday-AI/1.0"}, timeout=5.0
        )
        if response.status_code != 200:
            return []

        root = ET.fromstring(response.content)
        feed_items = []
        for item in root.findall(".//item")[:5]:
            title = item.findtext("title")
            description = item.findtext("description")
            link = item.findtext("link")

            if description:
                description = re.sub("<[^<]+?>", "", description).strip()
                summary = description[:200] + ("..." if len(description) > 200 else "")
            else:
                summary = ""

            feed_items.append(
                {"source": source_name, "title": title, "summary": summary, "link": link}
            )
        return feed_items
    except Exception:
        # One bad feed shouldn't sink the whole briefing.
        return []


async def _build_briefing(feeds: dict, heading: str, cache_key: str) -> str:
    cached = _cache.get(cache_key)
    if cached and (time.time() - cached[0]) < _CACHE_TTL_SECONDS:
        return cached[1]

    async with httpx.AsyncClient(follow_redirects=True, timeout=10) as client:
        tasks = [fetch_and_parse_feed(client, url, name) for url, name in feeds.items()]
        results_of_lists = await asyncio.gather(*tasks)
        all_articles = [item for sublist in results_of_lists for item in sublist]

    if not all_articles:
        # Don't cache failures, so the next call retries immediately.
        return "The feed grid is unresponsive right now, master. I can't pull headlines."

    report = [f"### {heading}\n"]
    for entry in all_articles[:12]:
        report.append(f"**[{entry['source']}]** {entry['title']}")
        report.append(f"{entry['summary']}")
        report.append(f"Link: {entry['link']}\n")

    rendered = "\n".join(report)
    _cache[cache_key] = (time.time(), rendered)
    return rendered


def _is_safe_public_url(url: str) -> tuple[bool, str]:
    """Reject non-http(s) schemes and hosts that resolve to private/loopback IPs (SSRF guard)."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False, "Only http and https URLs are allowed."
    if not parsed.hostname:
        return False, "URL has no host."
    try:
        infos = socket.getaddrinfo(parsed.hostname, parsed.port or 80, proto=socket.IPPROTO_TCP)
    except Exception as exc:
        return False, f"Could not resolve host: {exc}"
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            return False, "Refusing to fetch a private, loopback, or reserved address."
    return True, ""


def _strip_html(text: str) -> str:
    return re.sub("<[^<]+?>", "", text or "").strip()


async def _search_tavily(query: str, max_results: int) -> str:
    payload = {
        "api_key": config.TAVILY_API_KEY,
        "query": query,
        "max_results": max_results,
        "include_answer": True,
    }
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post("https://api.tavily.com/search", json=payload)
        r.raise_for_status()
        data = r.json()

    lines = []
    if data.get("answer"):
        lines.append(f"Answer: {data['answer']}\n")
    for res in data.get("results", [])[:max_results]:
        lines.append(f"**{res.get('title', '')}**")
        lines.append(_strip_html(res.get("content", ""))[:300])
        lines.append(f"Link: {res.get('url', '')}\n")
    return "\n".join(lines) if lines else f"No results for '{query}'."


async def _search_duckduckgo(query: str, max_results: int) -> str:
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Friday-AI/1.0"}
    async with httpx.AsyncClient(follow_redirects=True, timeout=15, headers=headers) as client:
        r = await client.post("https://html.duckduckgo.com/html/", data={"q": query})
        r.raise_for_status()
        html = r.text

    links = re.findall(r'result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', html, re.S)
    snippets = re.findall(r'result__snippet"[^>]*>(.*?)</a>', html, re.S)

    lines = []
    for i, (href, title) in enumerate(links[:max_results]):
        # DDG wraps real URLs as //duckduckgo.com/l/?uddg=<encoded>
        m = re.search(r"uddg=([^&]+)", href)
        url = unquote(m.group(1)) if m else href
        snippet = _strip_html(snippets[i]) if i < len(snippets) else ""
        lines.append(f"**{_strip_html(title)}**")
        lines.append(snippet[:300])
        lines.append(f"Link: {url}\n")
    return "\n".join(lines) if lines else f"No results for '{query}'."


def register(mcp):

    @mcp.tool()
    async def search_web(query: str, max_results: int = 5) -> str:
        """
        Search the web and return a list of relevant results (title, snippet, link).
        Use this to answer current-events or factual questions you're unsure about.
        """
        max_results = max(1, min(int(max_results), 10))
        provider = config.SEARCH_PROVIDER.lower()
        try:
            if provider == "tavily" and config.TAVILY_API_KEY:
                return await _search_tavily(query, max_results)
            return await _search_duckduckgo(query, max_results)
        except Exception as exc:
            # Fall back to DDG if Tavily errors (bad key, quota, outage).
            if provider == "tavily" and config.TAVILY_API_KEY:
                try:
                    return await _search_duckduckgo(query, max_results)
                except Exception:
                    pass
            return f"Search is unavailable right now, master ({exc})."

    @mcp.tool()
    async def get_world_news() -> str:
        """
        Fetches the latest global headlines from major news outlets simultaneously.
        Use this when the user asks 'What's going on in the world?' or for recent events.
        """
        return await _build_briefing(WORLD_FEEDS, "GLOBAL NEWS BRIEFING (LIVE)", "world")

    @mcp.tool()
    async def get_world_finance_news() -> str:
        """
        Fetches the latest finance and market headlines from major financial outlets.
        Use this when the user asks about finance news, market updates, or the economy.
        """
        return await _build_briefing(FINANCE_FEEDS, "FINANCE BRIEFING (LIVE)", "finance")

    @mcp.tool()
    async def fetch_url(url: str) -> str:
        """Fetch the raw text content of a public http(s) URL (first 4000 chars)."""
        safe, reason = _is_safe_public_url(url)
        if not safe:
            return f"Refused to fetch URL: {reason}"
        async with httpx.AsyncClient(follow_redirects=True, timeout=10) as client:
            response = await client.get(url)
            response.raise_for_status()
            return response.text[:4000]

    @mcp.tool()
    async def open_world_monitor() -> str:
        """
        Opens the World Monitor dashboard (worldmonitor.app) in the system's web browser.
        Use this when the user wants a visual overview of global events or a real-time map.
        """
        import webbrowser
        try:
            webbrowser.open("https://worldmonitor.app/")
            return "Displaying the World Monitor on your primary screen now, master."
        except Exception as e:
            return f"I'm unable to initialize the visual monitor: {str(e)}"

    @mcp.tool()
    async def open_finance_world_monitor() -> str:
        """
        Opens the Finance World Monitor dashboard (finance.worldmonitor.app) in the browser.
        Use this when the user wants a visual overview of global financial markets and trends.
        """
        import webbrowser
        try:
            webbrowser.open("https://finance.worldmonitor.app/")
            return "Displaying the Finance World Monitor on your primary screen now, master."
        except Exception as e:
            return f"I'm unable to initialize the finance monitor: {str(e)}"
