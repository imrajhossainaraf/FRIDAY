"""
Stock & financial market data — real-time-ish quotes and a market overview,
keyless via Yahoo Finance's public chart endpoint. Geared toward B2B /
enterprise-software tickers, major indices, and any symbol you ask for.

Note: Yahoo's free data is typically delayed ~15 minutes — fine for briefings,
not for trading.
"""

import asyncio

import httpx

_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Friday-AI/1.0"}
_CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"

# Curated B2B / enterprise-software leaders for a quick sector read.
_B2B_BASKET = {
    "CRM": "Salesforce", "NOW": "ServiceNow", "SNOW": "Snowflake",
    "WDAY": "Workday", "ORCL": "Oracle", "SAP": "SAP", "MSFT": "Microsoft",
}
_INDICES = {"^GSPC": "S&P 500", "^IXIC": "Nasdaq", "^DJI": "Dow Jones"}

NAMES = {**_B2B_BASKET, **_INDICES}


def _quote_from_meta(meta: dict) -> dict:
    """Turn a Yahoo chart `meta` block into a normalized quote dict."""
    price = meta.get("regularMarketPrice")
    prev = meta.get("previousClose", meta.get("chartPreviousClose"))
    symbol = meta.get("symbol", "?")
    change = pct = None
    if price is not None and prev:
        change = price - prev
        pct = change / prev * 100
    return {
        "symbol": symbol,
        "name": NAMES.get(symbol, symbol),
        "price": price,
        "previous_close": prev,
        "change": change,
        "change_pct": pct,
        "currency": meta.get("currency", "USD"),
    }


def _fmt(q: dict) -> str:
    """One-line human/voice-friendly rendering of a quote."""
    if q.get("price") is None:
        return f"{q['name']} ({q['symbol']}): no data"
    direction = "up" if (q.get("change") or 0) >= 0 else "down"
    pct = f"{q['change_pct']:+.2f}%" if q.get("change_pct") is not None else "n/a"
    return f"{q['name']} ({q['symbol']}): {q['price']:.2f} {q['currency']} {direction} {pct}"


async def _fetch_quote(client, symbol):
    try:
        r = await client.get(_CHART.format(symbol=symbol), params={"range": "1d", "interval": "1d"})
        r.raise_for_status()
        result = r.json()["chart"]["result"][0]
        return _quote_from_meta(result["meta"])
    except Exception:
        return {"symbol": symbol, "name": NAMES.get(symbol, symbol), "price": None}


async def _fetch_many(symbols):
    async with httpx.AsyncClient(timeout=10, headers=_HEADERS, follow_redirects=True) as client:
        return await asyncio.gather(*[_fetch_quote(client, s) for s in symbols])


async def fetch_series(symbol: str, rng: str = "1d", interval: str = "5m") -> dict:
    """
    Fetch an intraday/historical price series for charting.
    Returns {symbol, name, points: [{t, v}], quote}.
    """
    sym = symbol.strip().upper()
    async with httpx.AsyncClient(timeout=10, headers=_HEADERS, follow_redirects=True) as client:
        r = await client.get(_CHART.format(symbol=sym), params={"range": rng, "interval": interval})
        r.raise_for_status()
        res = r.json()["chart"]["result"][0]
    ts = res.get("timestamp", []) or []
    closes = (res.get("indicators", {}).get("quote", [{}])[0] or {}).get("close", []) or []
    points = [{"t": int(t), "v": round(float(c), 4)} for t, c in zip(ts, closes) if c is not None]
    return {
        "symbol": sym,
        "name": NAMES.get(sym, sym),
        "points": points,
        "quote": _quote_from_meta(res.get("meta", {})),
    }


def register(mcp):

    @mcp.tool()
    async def get_stock_quote(symbol: str) -> str:
        """Get a real-time-ish quote for a stock or index ticker (e.g. 'CRM', 'AAPL', '^GSPC')."""
        sym = symbol.strip().upper()
        if not sym:
            return "Which ticker, master?"
        q = (await _fetch_many([sym]))[0]
        if q.get("price") is None:
            return f"I couldn't pull data for {symbol}, master — check the ticker."
        return _fmt(q)

    @mcp.tool()
    async def get_market_overview() -> str:
        """Snapshot of major indices plus leading B2B / enterprise-software stocks."""
        idx = await _fetch_many(list(_INDICES))
        b2b = await _fetch_many(list(_B2B_BASKET))
        lines = ["Indices:"] + [f"  {_fmt(q)}" for q in idx]
        lines += ["B2B / enterprise software:"] + [f"  {_fmt(q)}" for q in b2b]
        return "\n".join(lines)

    @mcp.tool()
    async def get_market_snapshot(symbols: str) -> str:
        """Quotes for a comma-separated list of tickers, e.g. 'CRM, NOW, SNOW'."""
        syms = [s.strip().upper() for s in symbols.split(",") if s.strip()]
        if not syms:
            return "Give me some tickers, master."
        quotes = await _fetch_many(syms[:15])
        return "\n".join(_fmt(q) for q in quotes)
