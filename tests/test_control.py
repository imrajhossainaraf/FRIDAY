"""Tests for the app-name sanitizer in friday.tools.control."""

from friday.tools.control import _APP_NAME_RE


def test_allows_normal_app_names():
    for name in ["notepad", "chrome", "Spotify", "vs code", "calc", "msedge"]:
        assert _APP_NAME_RE.match(name), name


def test_allows_simple_paths():
    assert _APP_NAME_RE.match(r"C:\Windows\System32\notepad.exe")


def test_blocks_shell_metacharacters():
    for bad in ["notepad & calc", "foo | del", "a; rm -rf", "x > y", "$(whoami)", "`id`"]:
        assert not _APP_NAME_RE.match(bad), bad
