"""Tests for quote parsing/formatting in friday.tools.market (no network)."""

from friday.tools.market import _quote_from_meta, _fmt


def test_quote_from_meta_computes_change():
    meta = {
        "symbol": "CRM",
        "regularMarketPrice": 312.0,
        "previousClose": 308.0,
        "currency": "USD",
    }
    q = _quote_from_meta(meta)
    assert q["symbol"] == "CRM"
    assert q["name"] == "Salesforce"
    assert round(q["change"], 2) == 4.0
    assert round(q["change_pct"], 4) == round(4.0 / 308.0 * 100, 4)


def test_quote_from_meta_handles_missing_prev():
    q = _quote_from_meta({"symbol": "XYZ", "regularMarketPrice": 10.0})
    assert q["change"] is None and q["change_pct"] is None
    assert q["name"] == "XYZ"  # falls back to symbol


def test_quote_from_meta_uses_chart_previous_close_fallback():
    q = _quote_from_meta({"symbol": "AAA", "regularMarketPrice": 5.0, "chartPreviousClose": 4.0})
    assert q["previous_close"] == 4.0
    assert round(q["change"], 2) == 1.0


def test_fmt_up_and_down_and_nodata():
    up = _fmt({"symbol": "CRM", "name": "Salesforce", "price": 312.0,
               "change": 4.0, "change_pct": 1.3, "currency": "USD"})
    assert "up" in up and "+1.30%" in up

    down = _fmt({"symbol": "NOW", "name": "ServiceNow", "price": 900.0,
                 "change": -5.0, "change_pct": -0.55, "currency": "USD"})
    assert "down" in down and "-0.55%" in down

    nodata = _fmt({"symbol": "ZZZ", "name": "ZZZ", "price": None})
    assert "no data" in nodata
