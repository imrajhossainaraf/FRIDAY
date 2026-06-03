"""Smoke tests for RSS parsing in friday.tools.web."""

import pytest

from friday.tools.web import fetch_and_parse_feed, _is_safe_public_url

SAMPLE_RSS = b"""<?xml version="1.0"?>
<rss version="2.0"><channel>
  <item>
    <title>First headline</title>
    <description>&lt;p&gt;Some &lt;b&gt;HTML&lt;/b&gt; summary.&lt;/p&gt;</description>
    <link>https://example.com/1</link>
  </item>
  <item>
    <title>Second headline</title>
    <description>Plain summary.</description>
    <link>https://example.com/2</link>
  </item>
</channel></rss>"""


class _FakeResponse:
    def __init__(self, content, status_code=200):
        self.content = content
        self.status_code = status_code


class _FakeClient:
    def __init__(self, response):
        self._response = response

    async def get(self, url, headers=None, timeout=None):
        return self._response


@pytest.mark.asyncio
async def test_fetch_and_parse_feed_parses_items_and_strips_html():
    client = _FakeClient(_FakeResponse(SAMPLE_RSS))
    items = await fetch_and_parse_feed(client, "https://feed", "BBC")

    assert len(items) == 2
    assert items[0]["source"] == "BBC"
    assert items[0]["title"] == "First headline"
    assert "<" not in items[0]["summary"]  # HTML stripped
    assert items[0]["link"] == "https://example.com/1"


@pytest.mark.asyncio
async def test_fetch_and_parse_feed_returns_empty_on_non_200():
    client = _FakeClient(_FakeResponse(b"", status_code=503))
    assert await fetch_and_parse_feed(client, "https://feed", "BBC") == []


@pytest.mark.asyncio
async def test_fetch_and_parse_feed_returns_empty_on_garbage():
    client = _FakeClient(_FakeResponse(b"not xml at all"))
    assert await fetch_and_parse_feed(client, "https://feed", "BBC") == []


def test_ssrf_guard_blocks_localhost_and_bad_schemes():
    assert _is_safe_public_url("http://127.0.0.1/")[0] is False
    assert _is_safe_public_url("http://localhost:8000/sse")[0] is False
    assert _is_safe_public_url("file:///etc/passwd")[0] is False
    assert _is_safe_public_url("ftp://example.com/")[0] is False
