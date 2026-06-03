"""Tests for the persistent store, isolated to a temp DATA_DIR."""

import importlib

import pytest


@pytest.fixture
def store(tmp_path, monkeypatch):
    """Point the store at a throwaway directory and reload it fresh."""
    from friday.config import config
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    import friday.storage as storage
    importlib.reload(storage)
    return storage


def test_starts_empty(store):
    data = store.load()
    assert data["memories"] == []
    assert data["profile"]["name"] is None


def test_update_persists_and_reloads(store):
    def add(d):
        d["memories"].append({"id": store.next_id(d["memories"]), "content": "likes tea", "category": "general"})
        return d["memories"][-1]["id"]

    mem_id = store.update(add)
    assert mem_id == 1

    # Fresh load reflects the saved data.
    reloaded = store.load()
    assert len(reloaded["memories"]) == 1
    assert reloaded["memories"][0]["content"] == "likes tea"


def test_next_id_is_monotonic(store):
    items = [{"id": 1}, {"id": 4}, {"id": 2}]
    assert store.next_id(items) == 5
    assert store.next_id([]) == 1


def test_profile_update(store):
    store.update(lambda d: d["profile"].update({"name": "Imraj"}))
    assert store.load()["profile"]["name"] == "Imraj"
