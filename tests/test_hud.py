"""Tests for the pure HUD builders in friday.hud (no network)."""

from friday import hud


def test_downsample_caps_and_keeps_endpoints():
    pts = [{"t": i, "v": i} for i in range(500)]
    out = hud.downsample(pts, 80)
    assert len(out) == 80
    assert out[0] == pts[0]
    assert out[-1] == pts[-1]


def test_downsample_noop_when_small():
    pts = [{"t": i, "v": i} for i in range(10)]
    assert hud.downsample(pts, 80) is pts


def test_bbox_is_centered():
    box = hud.bbox(35.0, 139.0, pad=0.05)
    assert box == [138.95, 34.95, 139.05, 35.05]


def test_text_event_shape():
    e = hud.text_event("Title", "Body")
    assert e == {"type": "text", "title": "Title", "body": "Body"}
