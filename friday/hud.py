"""
HUD event builders — produce the structured payloads FRIDAY pushes to the web
interface so data appears on screen (charts, weather cards, news, images, maps).

Each builder returns a plain dict (a "HUD event") with a `type` the frontend
switches on. Builders only fetch + shape data; publishing to the room happens
in the agent. Keeping them pure(ish) here makes them unit-testable.
"""

import httpx

from friday.tools import market
from friday.tools.web import WORLD_FEEDS, fetch_and_parse_feed, _strip_html

TOPIC = "friday-hud"

_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Friday-AI/1.0"}


# --------------------------------------------------------------------------
# Pure helpers (unit-tested)
# --------------------------------------------------------------------------

def downsample(points: list, max_points: int = 80) -> list:
    """Reduce a series to at most `max_points`, keeping first and last."""
    n = len(points)
    if n <= max_points or max_points < 2:
        return points
    step = n / max_points
    out = [points[int(i * step)] for i in range(max_points)]
    out[-1] = points[-1]
    return out


def bbox(lat: float, lon: float, pad: float = 0.05) -> list:
    """A small [minLon, minLat, maxLon, maxLat] box around a point (for map embeds)."""
    return [lon - pad, lat - pad, lon + pad, lat + pad]


def text_event(title: str, body: str) -> dict:
    """Generic info panel for anything that doesn't have a dedicated widget."""
    return {"type": "text", "title": title, "body": body}


# --------------------------------------------------------------------------
# Async builders (live data)
# --------------------------------------------------------------------------

async def markets_event() -> dict:
    """Index chart (S&P 500 intraday) + a movers list of the B2B basket."""
    series = await market.fetch_series("^GSPC", rng="1d", interval="5m")
    movers = await market._fetch_many(list(market._B2B_BASKET))
    return {
        "type": "chart",
        "title": "Markets — S&P 500 (intraday)",
        "symbol": series["quote"].get("symbol", "^GSPC"),
        "change_pct": series["quote"].get("change_pct"),
        "points": downsample(series["points"]),
        "movers": [
            {
                "name": m["name"], "symbol": m["symbol"],
                "price": m.get("price"), "change_pct": m.get("change_pct"),
            }
            for m in movers
        ],
    }


# Map a friendly timeframe to Yahoo (range, interval).
_TIMEFRAMES = {
    "1d": ("1d", "5m"), "5d": ("5d", "15m"), "1mo": ("1mo", "1d"),
    "1m": ("1mo", "1d"), "6mo": ("6mo", "1d"), "1y": ("1y", "1wk"), "5y": ("5y", "1mo"),
}


async def stock_event(symbol: str, timeframe: str = "1d") -> dict:
    """Price chart for a single ticker over a timeframe (1d/5d/1mo/6mo/1y/5y)."""
    rng, interval = _TIMEFRAMES.get(timeframe.lower(), ("1d", "5m"))
    series = await market.fetch_series(symbol, rng=rng, interval=interval)
    q = series["quote"]
    # For multi-day ranges, base the % move on the series itself.
    pts = series["points"]
    change_pct = q.get("change_pct")
    if timeframe.lower() not in ("1d",) and len(pts) >= 2 and pts[0]["v"]:
        change_pct = (pts[-1]["v"] - pts[0]["v"]) / pts[0]["v"] * 100
    return {
        "type": "chart",
        "title": f"{series['name']} ({series['symbol']}) · {timeframe}",
        "symbol": series["symbol"],
        "price": q.get("price"),
        "currency": q.get("currency", "USD"),
        "change_pct": change_pct,
        "points": downsample(pts),
        "movers": [],
    }


async def crypto_event(coin: str, days: int = 1) -> dict:
    """Price chart for a cryptocurrency."""
    series = await market.fetch_crypto_series(coin, days=days)
    return {
        "type": "chart",
        "title": f"{series['coin'].title()} · {days}d",
        "symbol": series["coin"].upper(),
        "price": series.get("price"),
        "currency": "USD",
        "change_pct": series.get("change_pct"),
        "points": downsample(series["points"]),
        "movers": [],
    }


async def wiki_event(query: str) -> dict:
    """A Wikipedia card: title, summary, image."""
    from friday.tools.knowledge import wiki_summary
    info = await wiki_summary(query)
    if info.get("error"):
        return text_event("Wikipedia", info["error"])
    return {
        "type": "wiki",
        "title": info["title"],
        "summary": info.get("extract", ""),
        "image": info.get("image"),
        "url": info.get("url"),
    }


async def system_stats_event() -> dict:
    """A stats panel with CPU / memory / disk / battery gauges."""
    import psutil
    cpu = psutil.cpu_percent(interval=0.3)
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage(__import__("os").path.abspath(__import__("os").sep))
    items = [
        {"name": "CPU", "pct": round(cpu, 1), "label": f"{cpu:.0f}%"},
        {"name": "Memory", "pct": round(mem.percent, 1), "label": f"{mem.percent:.0f}%"},
        {"name": "Disk", "pct": round(disk.percent, 1), "label": f"{disk.percent:.0f}%"},
    ]
    try:
        bat = psutil.sensors_battery()
        if bat is not None:
            items.append({
                "name": "Battery",
                "pct": round(bat.percent, 1),
                "label": f"{bat.percent:.0f}%{' ⚡' if bat.power_plugged else ''}",
            })
    except Exception:
        pass
    return {"type": "stats", "title": "System Status", "items": items}


async def weather_event(location: str) -> dict:
    async with httpx.AsyncClient(timeout=10, headers=_HEADERS, follow_redirects=True) as client:
        geo = await client.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": location, "count": 1, "language": "en"},
        )
        geo.raise_for_status()
        results = geo.json().get("results")
        if not results:
            return text_event("Weather", f"No place called '{location}' found.")
        place = results[0]
        lat, lon = place["latitude"], place["longitude"]
        name = ", ".join(filter(None, [place.get("name"), place.get("country")]))
        wx = await client.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat, "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
            },
        )
        wx.raise_for_status()
        cur = wx.json().get("current", {})

    from friday.tools.skills import _WEATHER_CODES
    return {
        "type": "weather",
        "title": f"Weather — {name}",
        "place": name,
        "temp": cur.get("temperature_2m"),
        "feels": cur.get("apparent_temperature"),
        "desc": _WEATHER_CODES.get(cur.get("weather_code"), "unknown"),
        "humidity": cur.get("relative_humidity_2m"),
        "wind": cur.get("wind_speed_10m"),
        "lat": lat, "lon": lon,
    }


async def news_event() -> dict:
    import asyncio
    async with httpx.AsyncClient(follow_redirects=True, timeout=10) as client:
        tasks = [fetch_and_parse_feed(client, url, name) for url, name in WORLD_FEEDS.items()]
        results = await asyncio.gather(*tasks)
    items = [item for sub in results for item in sub][:8]
    return {"type": "news", "title": "World News", "items": items}


async def image_event(query: str) -> dict:
    """Find an image for a query via Openverse (keyless, CC-licensed)."""
    async with httpx.AsyncClient(timeout=10, headers=_HEADERS, follow_redirects=True) as client:
        r = await client.get(
            "https://api.openverse.org/v1/images/",
            params={"q": query, "page_size": 1},
        )
        r.raise_for_status()
        results = r.json().get("results") or []
    if not results:
        return text_event("Image", f"No image found for '{query}'.")
    img = results[0]
    return {
        "type": "image",
        "title": query,
        "url": img.get("url"),
        "source": img.get("source") or img.get("provider"),
        "creator": img.get("creator"),
    }


async def map_event(location: str) -> dict:
    async with httpx.AsyncClient(timeout=10, headers=_HEADERS, follow_redirects=True) as client:
        geo = await client.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": location, "count": 1, "language": "en"},
        )
        geo.raise_for_status()
        results = geo.json().get("results")
    if not results:
        return text_event("Map", f"No place called '{location}' found.")
    place = results[0]
    lat, lon = place["latitude"], place["longitude"]
    name = ", ".join(filter(None, [place.get("name"), place.get("country")]))
    return {
        "type": "map",
        "title": f"Map — {name}",
        "place": name,
        "lat": lat, "lon": lon,
        "bbox": bbox(lat, lon),
    }
