"""Tests for the new feature helpers (no network)."""

from friday.tools.control import _app_exists
from friday.tools.market import _coin_id
from friday.hud import _TIMEFRAMES


def test_app_exists_finds_python():
    # The interpreter running the tests is guaranteed to be on PATH.
    assert _app_exists("python") or _app_exists("python3")


def test_app_exists_rejects_nonsense():
    assert _app_exists("definitely-not-an-app-xyz123") is False


def test_coin_id_maps_symbols_and_passes_through():
    assert _coin_id("BTC") == "bitcoin"
    assert _coin_id("eth") == "ethereum"
    assert _coin_id("Dogecoin") == "dogecoin"
    assert _coin_id("litecoin") == "litecoin"  # unknown → lowercased passthrough


def test_timeframe_map_has_expected_keys():
    for tf in ("1d", "5d", "1mo", "1y"):
        assert tf in _TIMEFRAMES
        rng, interval = _TIMEFRAMES[tf]
        assert isinstance(rng, str) and isinstance(interval, str)
