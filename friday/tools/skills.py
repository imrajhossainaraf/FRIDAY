"""
Everyday skills — weather, a safe calculator, unit conversion, notes, and
reminders. The note/reminder lists persist via friday.storage.
"""

import ast
import datetime
import operator

import httpx

from friday import storage

# --------------------------------------------------------------------------
# Calculator (safe arithmetic — no eval, no names, no calls)
# --------------------------------------------------------------------------

_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}


def _eval_node(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        if isinstance(node.op, ast.Pow):
            right = _eval_node(node.right)
            if abs(right) > 100:  # guard against absurd exponents
                raise ValueError("exponent too large")
        return _OPS[type(node.op)](_eval_node(node.left), _eval_node(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval_node(node.operand))
    raise ValueError("unsupported expression")


# --------------------------------------------------------------------------
# Unit conversion
# --------------------------------------------------------------------------

_LENGTH = {  # to metres
    "m": 1, "meter": 1, "meters": 1, "km": 1000, "cm": 0.01, "mm": 0.001,
    "mi": 1609.344, "mile": 1609.344, "miles": 1609.344,
    "ft": 0.3048, "foot": 0.3048, "feet": 0.3048,
    "in": 0.0254, "inch": 0.0254, "inches": 0.0254,
    "yd": 0.9144, "yard": 0.9144, "yards": 0.9144,
}
_MASS = {  # to kilograms
    "kg": 1, "g": 0.001, "mg": 1e-6, "t": 1000, "tonne": 1000, "ton": 1000,
    "lb": 0.453592, "lbs": 0.453592, "pound": 0.453592, "pounds": 0.453592,
    "oz": 0.0283495, "ounce": 0.0283495, "ounces": 0.0283495,
}
_TEMP = {"c", "celsius", "f", "fahrenheit", "k", "kelvin"}


def _to_celsius(v, unit):
    if unit in ("c", "celsius"):
        return v
    if unit in ("f", "fahrenheit"):
        return (v - 32) * 5 / 9
    return v - 273.15  # kelvin


def _from_celsius(c, unit):
    if unit in ("c", "celsius"):
        return c
    if unit in ("f", "fahrenheit"):
        return c * 9 / 5 + 32
    return c + 273.15


_WEATHER_CODES = {
    0: "clear sky", 1: "mainly clear", 2: "partly cloudy", 3: "overcast",
    45: "fog", 48: "rime fog", 51: "light drizzle", 53: "drizzle", 55: "heavy drizzle",
    61: "light rain", 63: "rain", 65: "heavy rain", 71: "light snow", 73: "snow",
    75: "heavy snow", 80: "rain showers", 81: "rain showers", 82: "violent rain showers",
    95: "thunderstorm", 96: "thunderstorm with hail", 99: "severe thunderstorm with hail",
}


def _now() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


def register(mcp):

    # ---- Weather ---------------------------------------------------------
    @mcp.tool()
    async def get_weather(location: str) -> str:
        """Get current weather for a city/place name (uses Open-Meteo, no key)."""
        async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
            geo = await client.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": location, "count": 1, "language": "en"},
            )
            geo.raise_for_status()
            results = geo.json().get("results")
            if not results:
                return f"I couldn't find a place called '{location}', master."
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

        desc = _WEATHER_CODES.get(cur.get("weather_code"), "unknown conditions")
        return (
            f"{name}: {desc}, {cur.get('temperature_2m')}°C "
            f"(feels like {cur.get('apparent_temperature')}°C), "
            f"humidity {cur.get('relative_humidity_2m')}%, "
            f"wind {cur.get('wind_speed_10m')} km/h."
        )

    # ---- Calculator ------------------------------------------------------
    @mcp.tool()
    def calculate(expression: str) -> str:
        """Evaluate a math expression, e.g. '12.5 * (3 + 4) / 2'."""
        try:
            tree = ast.parse(expression, mode="eval")
            result = _eval_node(tree.body)
            if isinstance(result, float):
                result = round(result, 10)
                if result.is_integer():
                    result = int(result)
            return f"{expression} = {result}"
        except Exception:
            return f"I couldn't compute '{expression}', master — check the expression."

    # ---- Unit conversion -------------------------------------------------
    @mcp.tool()
    def convert_units(value: float, from_unit: str, to_unit: str) -> str:
        """Convert a value between units (length, mass, or temperature)."""
        f, t = from_unit.strip().lower(), to_unit.strip().lower()
        try:
            value = float(value)
            if f in _TEMP and t in _TEMP:
                out = _from_celsius(_to_celsius(value, f), t)
            elif f in _LENGTH and t in _LENGTH:
                out = value * _LENGTH[f] / _LENGTH[t]
            elif f in _MASS and t in _MASS:
                out = value * _MASS[f] / _MASS[t]
            else:
                return f"I can't convert {from_unit} to {to_unit}, master — incompatible or unknown units."
            return f"{value} {from_unit} = {round(out, 6)} {to_unit}"
        except Exception:
            return f"I couldn't convert that, master."

    # ---- Currency conversion (live ECB rates) ----------------------------
    @mcp.tool()
    async def convert_currency(amount: float, from_currency: str, to_currency: str) -> str:
        """Convert money between currencies at today's rate, e.g. 100 USD to EUR."""
        frm, to = from_currency.strip().upper(), to_currency.strip().upper()
        try:
            amount = float(amount)
            async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
                r = await client.get(
                    "https://api.frankfurter.app/latest",
                    params={"amount": amount, "from": frm, "to": to},
                )
                r.raise_for_status()
                rates = r.json().get("rates", {})
            if to not in rates:
                return f"I can't convert {frm} to {to}, master — check the currency codes."
            return f"{amount:,.2f} {frm} = {rates[to]:,.2f} {to} (today's rate)."
        except Exception:
            return f"I couldn't get the exchange rate, master."

    # ---- Notes -----------------------------------------------------------
    @mcp.tool()
    def add_note(text: str) -> str:
        """Save a quick note."""
        text = text.strip()
        if not text:
            return "There's no note to save, master."

        def _mut(data):
            note = {"id": storage.next_id(data["notes"]), "text": text, "created": _now()}
            data["notes"].append(note)
            return note["id"]

        nid = storage.update(_mut)
        return f"Noted, master. (note #{nid})"

    @mcp.tool()
    def list_notes() -> str:
        """List all saved notes."""
        notes = storage.load()["notes"]
        if not notes:
            return "No notes saved, master."
        return "Your notes:\n" + "\n".join(f"#{n['id']}: {n['text']}" for n in notes)

    @mcp.tool()
    def remove_note(note_id: int) -> str:
        """Delete a note by its id."""
        def _mut(data):
            before = len(data["notes"])
            data["notes"] = [n for n in data["notes"] if n["id"] != int(note_id)]
            return before - len(data["notes"])

        removed = storage.update(_mut)
        return "Removed, master." if removed else f"No note #{note_id}, master."

    # ---- Reminders -------------------------------------------------------
    @mcp.tool()
    def add_reminder(text: str, when: str = "") -> str:
        """
        Save a reminder with an optional 'when' description (e.g. 'tomorrow 9am').
        FRIDAY surfaces pending reminders when you ask or at the start of a session.
        """
        text = text.strip()
        if not text:
            return "What should I remind you about, master?"

        def _mut(data):
            rem = {
                "id": storage.next_id(data["reminders"]),
                "text": text,
                "when": when.strip(),
                "created": _now(),
            }
            data["reminders"].append(rem)
            return rem["id"]

        rid = storage.update(_mut)
        suffix = f" for {when.strip()}" if when.strip() else ""
        return f"Reminder set{suffix}, master. (#{rid})"

    @mcp.tool()
    def list_reminders() -> str:
        """List all pending reminders."""
        reminders = storage.load()["reminders"]
        if not reminders:
            return "No reminders pending, master."
        lines = [f"#{r['id']}: {r['text']}" + (f" — {r['when']}" if r["when"] else "") for r in reminders]
        return "Your reminders:\n" + "\n".join(lines)

    @mcp.tool()
    def remove_reminder(reminder_id: int) -> str:
        """Delete a reminder by its id (e.g. once it's done)."""
        def _mut(data):
            before = len(data["reminders"])
            data["reminders"] = [r for r in data["reminders"] if r["id"] != int(reminder_id)]
            return before - len(data["reminders"])

        removed = storage.update(_mut)
        return "Done, master." if removed else f"No reminder #{reminder_id}, master."
