"""
Memory & personalization — lets FRIDAY remember the user across sessions:
their name, preferences, and free-form facts she's told to keep.
"""

import datetime

from friday import storage


def _now() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


def register(mcp):

    @mcp.tool()
    def remember(content: str, category: str = "general") -> str:
        """
        Store a fact about the user or the world to recall later (e.g.
        'prefers metric units', 'birthday is March 4', 'is working on a thesis').
        """
        content = content.strip()
        if not content:
            return "There's nothing to remember there, master."

        def _mut(data):
            mem = {
                "id": storage.next_id(data["memories"]),
                "content": content,
                "category": category.strip().lower() or "general",
                "created": _now(),
            }
            data["memories"].append(mem)
            return mem["id"]

        mem_id = storage.update(_mut)
        return f"Noted, master. (memory #{mem_id})"

    @mcp.tool()
    def recall(query: str = "") -> str:
        """
        Recall stored memories. With a query, returns matching memories;
        empty query returns everything FRIDAY knows about the user.
        """
        data = storage.load()
        memories = data["memories"]
        if not memories:
            return "I don't have anything stored yet, master."

        q = query.strip().lower()
        if q:
            hits = [m for m in memories if q in m["content"].lower() or q in m["category"]]
        else:
            hits = memories

        if not hits:
            return f"Nothing on record about '{query}', master."

        lines = [f"#{m['id']} [{m['category']}] {m['content']}" for m in hits]
        return "Here's what I have:\n" + "\n".join(lines)

    @mcp.tool()
    def forget(query: str) -> str:
        """Delete stored memories matching a query (by content or id)."""
        q = query.strip().lower()
        if not q:
            return "Tell me what to forget, master."

        def _mut(data):
            before = len(data["memories"])
            data["memories"] = [
                m for m in data["memories"]
                if not (q in m["content"].lower() or q == str(m["id"]) or q in m["category"])
            ]
            return before - len(data["memories"])

        removed = storage.update(_mut)
        if not removed:
            return f"I had nothing matching '{query}', master."
        return f"Forgotten — removed {removed} {'entry' if removed == 1 else 'entries'}, master."

    @mcp.tool()
    def set_user_name(name: str) -> str:
        """Remember what to call the user."""
        name = name.strip()
        if not name:
            return "What name should I use, master?"
        storage.update(lambda d: d["profile"].update({"name": name}))
        return f"I'll remember you, {name}."

    @mcp.tool()
    def set_preference(key: str, value: str) -> str:
        """Store a user preference, e.g. key='units' value='metric'."""
        key = key.strip().lower()
        if not key:
            return "Which preference, master?"
        storage.update(lambda d: d["profile"]["preferences"].update({key: value.strip()}))
        return f"Preference saved: {key} = {value.strip()}."

    @mcp.tool()
    def get_user_profile() -> str:
        """Return the user's name and stored preferences."""
        profile = storage.load()["profile"]
        name = profile.get("name") or "unknown"
        prefs = profile.get("preferences", {})
        pref_str = ", ".join(f"{k}={v}" for k, v in prefs.items()) or "none"
        return f"Name: {name}. Preferences: {pref_str}."
