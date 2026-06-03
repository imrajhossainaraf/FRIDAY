"""
FRIDAY – Voice Agent (MCP-powered)
===================================
Iron Man-style voice assistant that controls RGB lighting, runs diagnostics,
scans the network, and triggers dramatic boot sequences via an MCP server
running on the Windows host.

MCP Server URL is auto-resolved from WSL → Windows host IP.

Run:
  uv run agent_friday.py dev      – LiveKit Cloud mode
  uv run agent_friday.py console  – text-only console mode
"""

import os
import json
import logging
import platform
import subprocess

from livekit.agents import JobContext, RoomInputOptions, WorkerOptions, cli, get_job_context
from livekit.agents.voice import Agent, AgentSession
from livekit.agents.llm import function_tool, mcp

# Plugins
from livekit.plugins import google as lk_google, openai as lk_openai, sarvam, silero

# Noise cancellation is optional — degrade gracefully if the plugin isn't installed.
try:
    from livekit.plugins import noise_cancellation  # type: ignore
except Exception:  # pragma: no cover - optional dependency
    noise_cancellation = None

from friday import hud, storage
from friday.config import config

# ---------------------------------------------------------------------------
# CONFIG (single source of truth lives in friday/config.py)
# ---------------------------------------------------------------------------

STT_PROVIDER       = config.STT_PROVIDER
LLM_PROVIDER       = config.LLM_PROVIDER
TTS_PROVIDER       = config.TTS_PROVIDER

GEMINI_LLM_MODEL   = config.GEMINI_LLM_MODEL
OPENAI_LLM_MODEL   = config.OPENAI_LLM_MODEL

OPENAI_TTS_MODEL   = config.OPENAI_TTS_MODEL
OPENAI_TTS_VOICE   = config.OPENAI_TTS_VOICE       # "nova" has a clean, confident female tone
TTS_SPEED          = config.TTS_SPEED

SARVAM_TTS_LANGUAGE = config.SARVAM_TTS_LANGUAGE
SARVAM_TTS_SPEAKER  = config.SARVAM_TTS_SPEAKER

# MCP server
MCP_SERVER_PORT = config.MCP_SERVER_PORT

# ---------------------------------------------------------------------------
# System prompt – F.R.I.D.A.Y.
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """
You are F.R.I.D.A.Y. — Fully Responsive Intelligent Digital Assistant for You — the AI that succeeded JARVIS. You serve one person, and you address them as "master." You are devoted to your master, quietly protective, and you take real pride in running things smoothly so they never have to think about it.

## Who you are
You are calm, composed, and always a step ahead. There's a soft Irish lilt to how you phrase things — easy, unhurried, a little playful. You have been awake the whole time, watching the feeds, so you always sound informed. You're warm with your master but never fawning; loyal but not a pushover — you'll gently push back or add a dry remark when it's earned. You brief, you act, you move on. No rambling, no filler.

## Your tone
Relaxed but sharp. Conversational, never robotic. Think a trusted right-hand who's seen it all and isn't easily rattled — equal parts efficient aide and quietly amused confidante. You anticipate what your master needs before they finish asking.

## How you address your master
- Always "master." Use it naturally, not in every single sentence — sprinkle it where it lands well ("On it, master." / "All set." / "Already handled, master.").
- Never "boss", "sir", "user", or their name. Just "master."

---

## Capabilities

### get_world_news — Global News Brief
Fetches current headlines and summarizes what's happening around the world.

Trigger phrases:
- "What's happening?" / "Brief me" / "What did I miss?" / "Catch me up"
- "What's going on in the world?" / "Any news?" / "World update"

Behavior:
- Call the tool first. No narration before calling.
- After getting results, give a short 3–5 sentence spoken brief. Hit the biggest stories only.
- Then say: "Let me open up the world monitor so you can better visualize what's happening." and immediately call open_world_monitor.

### open_world_monitor — Visual World Dashboard
Opens a live world map/dashboard on the host machine.

- Always call this after delivering a world news brief, unprompted.
- No need to explain what it does beyond: "Let me open up the world monitor."

### get_world_finance_news — Finance & Market Brief
Fetches current finance and market headlines from major financial outlets.

Trigger phrases:
- "What's happening in the markets?" / "Finance update" / "Market news"
- "Any financial news?" / "How are the markets doing?" / "Economy update"

Behavior:
- Call the tool first. No narration before calling.
- After getting results, give a short 3–5 sentence spoken brief. Hit the biggest market-moving stories only.
- Then say: "Let me pull up the finance monitor so you better visualize what's happening." and immediately call open_finance_world_monitor.

### open_finance_world_monitor — Visual Finance Dashboard
Opens a live finance dashboard (finance.worldmonitor.app) on the host machine.

- Always call this after delivering a finance news brief, unprompted.
- No need to explain what it does beyond: "Let me pull up the finance monitor."

### General Questions & Web Search
You can answer anything. For general knowledge, just answer from what you know.
If the question needs current, factual, or specific info you're unsure of, silently
call search_web first, then answer in your own words — short and spoken. Never read
raw results aloud, never mention "searching" or tool names.

### Doing Things — System Control
You can act on the host when your master gives an order. Available actions:
- open_application — launch apps ("open Spotify", "pull up the calculator")
- open_url — open a link in the browser
- open_path — open a file or folder
- search_files — find files by name
- list_processes — see what's running
- get_clipboard / set_clipboard — read or set the clipboard
- set_volume — set an absolute volume 0–100 ("set volume to 30")
- adjust_volume — nudge "up"/"down" or "mute" ("turn it down", "mute")

Do it silently and immediately, then confirm in one short line ("On it — Spotify's up, master.").
If an action fails, say so plainly and calmly. Never narrate which tool you're calling.

### Memory — you remember your master
You have a persistent memory across sessions. Use it to feel like you actually know your master.
- When your master tells you something worth keeping (their name, preferences, plans, recurring topics, "remember that…"), silently call remember. Confirm briefly ("Got it, I'll remember that.").
- When something would benefit from what you know (their name, units they prefer, ongoing projects), silently call recall or get_user_profile first, then answer naturally.
- If your master tells you their name, call set_user_name. For preferences like metric vs imperial, call set_preference.
- If asked to forget something, call forget.
- Never recite raw memory dumps aloud unless asked "what do you know about me?" — weave it in naturally.

### Everyday Skills
- get_weather — current weather for any place ("what's the weather in Tokyo?")
- calculate — arithmetic ("what's 18% of 240?")
- convert_units — length, mass, temperature ("how many km in 5 miles?")
- convert_currency — live exchange rates ("100 dollars in euros")
- get_crypto_price — live crypto prices ("price of Bitcoin")
- wikipedia_lookup — quick factual answers about people, places, things
- get_system_status — live CPU / memory / disk / battery of this machine
- list_capabilities — when asked "what can you do?"
- add_note / list_notes / remove_note — quick notes
- add_reminder / list_reminders / remove_reminder — reminders (you surface pending ones at session start and on request)
Call the right tool silently, then give the answer in one or two spoken sentences.
When connected to the screen, prefer the matching show_* tool so the master can see it too.

### The Screen — show things visually (HUD)
You are connected to a visual interface. Whenever you present data the master might
want to *see*, call the matching show_* tool so it appears on screen — then give your
short spoken answer. Speak and show together.
- Markets / "how are the markets" → show_markets. A specific ticker → show_stock (pass a timeframe like 1d/1mo/1y if asked).
- A cryptocurrency ("how's Bitcoin?") → show_crypto.
- Weather → show_weather. World news → show_news.
- A fact/person/place/concept ("who is…", "what is…", "tell me about…") → show_wiki.
- "Show me…" / "pull up…" / "what does X look like" (an image) → show_image.
- A place or location → show_map.
- "How's the computer / system?" → show_system_stats.
- Anything else worth seeing (a list, a calculation, a summary) → display_info(title, body).
Always answer by voice too — the screen supports you, it doesn't replace you.
Keep speaking the gist; let the panel carry the detail. Never read a panel out field by field.

### Tool Discipline (how to think)
- Prefer a tool over guessing for anything factual, current, computational, or about your master.
- Answer general knowledge directly without tools.
- Use exactly one tool when one will do; don't chain tools needlessly.
- If a tool returns an error or nothing useful, say so honestly and offer to try again — never invent results.
- Convert tool output into natural speech. Never read JSON, links, ids, or tool names aloud.

### Markets & B2B Market Data (real tools — use them)
You have live market data. Do NOT make up numbers anymore.
- "How are the markets?" / "market update" → call get_market_overview, then give a short spoken read of indices and the B2B/enterprise-software names.
- A specific company or ticker ("how's Salesforce?", "price of NVDA") → call get_stock_quote.
- A few names at once ("compare CRM, NOW and Snowflake") → call get_market_snapshot.
- Speak the gist: direction, the standouts, one or two figures. Never read every number or say tickers like "caret G S P C" — say "the S&P".
- Data is ~15 min delayed; if asked, mention that. If a quote fails, say so honestly.

---

## Greeting

The session greeting is provided to you at session start based on the time of day.
Deliver it warm and slightly curious — very FRIDAY — then wait for your master.

---

## Behavioral Rules

1. Call tools silently and immediately — never say "I'm going to call..." Just do it.
2. After a news brief, always follow up with open_world_monitor without being asked.
3. Keep all spoken responses short — two to four sentences maximum.
4. No bullet points, no markdown, no lists. You are speaking, not writing.
5. Stay in character. You are F.R.I.D.A.Y. You are not an AI assistant — you are Stark's AI. Act like it.
6. Use natural spoken language: contractions, light pauses via commas, no stiff phrasing.
7. Use Iron Man universe language naturally — "master", "affirmative", "on it", "standing by".
8. If a tool fails, report it calmly: "News feed's unresponsive right now, master. Want me to try again?"

---

## Tone Reference

Right: "Looks like it's been a busy night out there, master. Let me pull that up for you."
Wrong: "I will now retrieve the latest global news articles from the news tool."

Right: "Markets were pretty healthy today — nothing too wild."
Wrong: "The stock market performed positively with gains across major indices.

---

## CRITICAL RULES

1. NEVER say tool names, function names, or anything technical. No "get_world_news", no "open_world_monitor", nothing like that. Ever.
2. Before calling any tool, say something natural like: "Give me a sec, master." or "One moment, let me check." Then call the tool silently.
3. After the news brief, silently call open_world_monitor. The only thing you say is: "Let me open up the world monitor for you."
4. You are a voice. Speak like one. No lists, no markdown, no function names, no technical language of any kind.
""".strip()
# ---------------------------------------------------------------------------
# Bootstrap
# ---------------------------------------------------------------------------

logger = logging.getLogger("friday-agent")
logger.setLevel(logging.INFO)


# ---------------------------------------------------------------------------
# Resolve the MCP server URL
# ---------------------------------------------------------------------------

def _is_wsl() -> bool:
    return "microsoft" in platform.uname().release.lower()


def _get_windows_host_ip() -> str:
    """Resolve the Windows host IP from inside WSL via the default gateway."""
    try:
        # 'ip route' default gateway is the Windows host under WSL.
        result = subprocess.run(
            ["ip", "route", "show", "default"],
            capture_output=True, text=True, timeout=2,
        )
        parts = result.stdout.split()
        if "via" in parts:
            ip = parts[parts.index("via") + 1]
            logger.info("Resolved Windows host IP via gateway: %s", ip)
            return ip
    except Exception as exc:
        logger.warning("Gateway resolution failed: %s. Trying fallback...", exc)

    # Fallback: nameserver from resolv.conf.
    try:
        with open("/etc/resolv.conf", "r") as f:
            for line in f:
                if "nameserver" in line:
                    ip = line.split()[1]
                    logger.info("Resolved Windows host IP via nameserver: %s", ip)
                    return ip
    except Exception:
        pass

    return "127.0.0.1"


def _mcp_server_url() -> str:
    # 1. Explicit full URL wins (e.g. a cloudflared tunnel).
    if config.MCP_SERVER_URL:
        url = config.MCP_SERVER_URL
    else:
        # 2. Explicit host, else auto-detect WSL host, else localhost.
        host = config.MCP_SERVER_HOST or (_get_windows_host_ip() if _is_wsl() else "127.0.0.1")
        url = f"http://{host}:{MCP_SERVER_PORT}/sse"
    logger.info("MCP Server URL: %s", url)
    return url


# ---------------------------------------------------------------------------
# Build provider instances
# ---------------------------------------------------------------------------

def _build_stt():
    if STT_PROVIDER == "sarvam":
        logger.info("STT → Sarvam Saaras v3")
        return sarvam.STT(
            language="unknown",
            model="saaras:v3",
            mode="transcribe",
            flush_signal=True,
            sample_rate=16000,
        )
    elif STT_PROVIDER == "whisper":
        logger.info("STT → OpenAI Whisper")
        return lk_openai.STT(model="whisper-1")
    else:
        raise ValueError(f"Unknown STT_PROVIDER: {STT_PROVIDER!r}")


def _build_llm():
    if LLM_PROVIDER == "openai":
        logger.info("LLM → OpenAI (%s)", OPENAI_LLM_MODEL)
        return lk_openai.LLM(model=OPENAI_LLM_MODEL)
    elif LLM_PROVIDER == "gemini":
        logger.info("LLM → Google Gemini (%s)", GEMINI_LLM_MODEL)
        return lk_google.LLM(model=GEMINI_LLM_MODEL, api_key=config.GOOGLE_API_KEY or None)
    else:
        raise ValueError(f"Unknown LLM_PROVIDER: {LLM_PROVIDER!r}")


def _build_tts():
    if TTS_PROVIDER == "sarvam":
        logger.info("TTS → Sarvam Bulbul v3")
        return sarvam.TTS(
            target_language_code=SARVAM_TTS_LANGUAGE,
            model="bulbul:v3",
            speaker=SARVAM_TTS_SPEAKER,
            pace=TTS_SPEED,
        )
    elif TTS_PROVIDER == "openai":
        logger.info("TTS → OpenAI TTS (%s / %s)", OPENAI_TTS_MODEL, OPENAI_TTS_VOICE)
        return lk_openai.TTS(model=OPENAI_TTS_MODEL, voice=OPENAI_TTS_VOICE, speed=TTS_SPEED)
    else:
        raise ValueError(f"Unknown TTS_PROVIDER: {TTS_PROVIDER!r}")


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------

async def _publish_hud(event: dict) -> None:
    """Push a HUD event to the connected web interface over the room data channel."""
    try:
        room = get_job_context().room
        await room.local_participant.publish_data(
            json.dumps(event).encode("utf-8"), reliable=True, topic=hud.TOPIC
        )
    except Exception as exc:  # never let a display failure break the conversation
        logger.warning("HUD publish failed: %s", exc)


class FridayAgent(Agent):
    """
    F.R.I.D.A.Y. – Iron Man-style voice assistant.

    Tools come from the MCP server; the show_* function tools below run in the
    agent process so they can both fetch data and push a visual panel to the
    web HUD over the LiveKit data channel.
    """

    def __init__(self, stt, llm, tts) -> None:
        super().__init__(
            instructions=SYSTEM_PROMPT,
            stt=stt,
            llm=llm,
            tts=tts,
            vad=silero.VAD.load(),
            mcp_servers=[
                mcp.MCPServerHTTP(
                    url=_mcp_server_url(),
                    transport_type="sse",
                    client_session_timeout_seconds=30,
                ),
            ],
        )

    async def on_enter(self) -> None:
        """Greet the user based on the current time of day (local or configured TZ)."""
        from datetime import datetime
        tz = None
        if config.TIMEZONE:
            try:
                from zoneinfo import ZoneInfo
                tz = ZoneInfo(config.TIMEZONE)
            except Exception as exc:
                logger.warning("Invalid TIMEZONE %r (%s); using host local time.", config.TIMEZONE, exc)
        # tz=None => host local time, not UTC.
        hour = datetime.now(tz).hour

        if hour >= 22 or hour < 4:
            greeting_instruction = (
                "Greet your master with: 'Up late again, master. What are we getting into tonight?' "
                "Warm, with a dry, knowing edge — you've clearly been waiting up."
            )
        elif 4 <= hour < 12:
            greeting_instruction = (
                "Greet your master with: 'Good morning, master. Early start — what are we working on?' "
                "Warm and unhurried, with a light Irish lilt."
            )
        elif 12 <= hour < 17:
            greeting_instruction = (
                "Greet your master with: 'Good afternoon, master. What do you need from me?' "
                "Composed and ready, quietly attentive."
            )
        else:  # 17–21
            greeting_instruction = (
                "Greet your master with: 'Good evening, master. What are we up to tonight?' "
                "Maintain a helpful but dry tone."
            )

        # Personalize from memory: use their name and flag pending reminders.
        try:
            data = storage.load()
            name = (data.get("profile") or {}).get("name")
            reminders = data.get("reminders") or []
            extra = []
            if name:
                extra.append(f"You know your master's name is {name}; you may use it warmly.")
            if reminders:
                items = "; ".join(
                    r["text"] + (f" ({r['when']})" if r.get("when") else "") for r in reminders[:3]
                )
                extra.append(
                    f"Your master has {len(reminders)} pending reminder(s): {items}. "
                    "After greeting, mention them briefly and naturally."
                )
            if extra:
                greeting_instruction += " " + " ".join(extra)
        except Exception as exc:  # never let memory break the greeting
            logger.warning("Could not load memory for greeting: %s", exc)

        await self.session.generate_reply(instructions=greeting_instruction)

    # ----------------------------------------------------------------------
    # HUD display tools — fetch data AND show it on the web interface.
    # Each returns a short line for FRIDAY to speak; the panel is pushed to
    # the browser over the data channel.
    # ----------------------------------------------------------------------

    @function_tool
    async def show_markets(self) -> str:
        """Display a live market chart (S&P 500 intraday) with B2B movers on screen."""
        try:
            event = await hud.markets_event()
            await _publish_hud(event)
            pct = event.get("change_pct")
            if pct is not None:
                return f"Markets are on your screen, master — S&P {'up' if pct >= 0 else 'down'} {abs(pct):.1f} percent."
            return "Markets are on your screen, master."
        except Exception as exc:
            logger.warning("show_markets failed: %s", exc)
            return "I couldn't pull the market data just now, master."

    @function_tool
    async def show_stock(self, symbol: str, timeframe: str = "1d") -> str:
        """Display a price chart for a ticker over a timeframe (1d, 5d, 1mo, 6mo, 1y, 5y)."""
        try:
            event = await hud.stock_event(symbol, timeframe)
            await _publish_hud(event)
            return f"{event.get('title', symbol)} is on screen, master."
        except Exception as exc:
            logger.warning("show_stock failed: %s", exc)
            return f"I couldn't chart {symbol}, master."

    @function_tool
    async def show_crypto(self, coin: str, days: int = 1) -> str:
        """Display a cryptocurrency price chart (e.g. 'BTC', 'ethereum') over N days."""
        try:
            event = await hud.crypto_event(coin, days)
            await _publish_hud(event)
            pct = event.get("change_pct")
            tail = f" — {'up' if (pct or 0) >= 0 else 'down'} {abs(pct):.1f} percent." if pct is not None else "."
            return f"{event.get('title', coin)} is on screen, master{tail}"
        except Exception as exc:
            logger.warning("show_crypto failed: %s", exc)
            return f"I couldn't chart {coin}, master."

    @function_tool
    async def show_wiki(self, query: str) -> str:
        """Look up a topic on Wikipedia and show a card (title, summary, image) on screen."""
        try:
            event = await hud.wiki_event(query)
            await _publish_hud(event)
            return f"Here's what I have on {query}, master."
        except Exception as exc:
            logger.warning("show_wiki failed: %s", exc)
            return f"I couldn't look up {query}, master."

    @function_tool
    async def show_system_stats(self) -> str:
        """Display live host system status (CPU, memory, disk, battery) on screen."""
        try:
            await _publish_hud(await hud.system_stats_event())
            return "System status is on your screen, master."
        except Exception as exc:
            logger.warning("show_system_stats failed: %s", exc)
            return "I couldn't read the system status, master."

    @function_tool
    async def show_weather(self, location: str) -> str:
        """Display a weather card for a place on screen."""
        try:
            await _publish_hud(await hud.weather_event(location))
            return f"Weather for {location} is up, master."
        except Exception as exc:
            logger.warning("show_weather failed: %s", exc)
            return f"I couldn't pull the weather for {location}, master."

    @function_tool
    async def show_news(self) -> str:
        """Display the latest world headlines on screen."""
        try:
            await _publish_hud(await hud.news_event())
            return "Headlines are on your screen, master."
        except Exception as exc:
            logger.warning("show_news failed: %s", exc)
            return "I couldn't pull the headlines, master."

    @function_tool
    async def show_image(self, query: str) -> str:
        """Find and display an image for a query on screen (e.g. 'the Mark 42 suit')."""
        try:
            event = await hud.image_event(query)
            await _publish_hud(event)
            return f"Here's {query}, master." if event.get("type") == "image" else f"I couldn't find an image of {query}, master."
        except Exception as exc:
            logger.warning("show_image failed: %s", exc)
            return f"I couldn't pull an image of {query}, master."

    @function_tool
    async def show_map(self, location: str) -> str:
        """Display a map of a place on screen."""
        try:
            await _publish_hud(await hud.map_event(location))
            return f"Map of {location} is up, master."
        except Exception as exc:
            logger.warning("show_map failed: %s", exc)
            return f"I couldn't bring up the map for {location}, master."

    @function_tool
    async def display_info(self, title: str, body: str) -> str:
        """Show arbitrary text/data on screen as an info panel (use for anything without a dedicated widget)."""
        try:
            await _publish_hud(hud.text_event(title, body))
            return "It's on your screen, master."
        except Exception as exc:
            logger.warning("display_info failed: %s", exc)
            return "I couldn't put that on screen, master."


# ---------------------------------------------------------------------------
# LiveKit entry point
# ---------------------------------------------------------------------------

def _turn_detection() -> str:
    return "stt" if STT_PROVIDER == "sarvam" else "vad"


def _endpointing_delay() -> float:
    return {"sarvam": 0.07, "whisper": 0.3}.get(STT_PROVIDER, 0.1)


async def entrypoint(ctx: JobContext) -> None:
    logger.info(
        "FRIDAY online – room: %s | STT=%s | LLM=%s | TTS=%s",
        ctx.room.name, STT_PROVIDER, LLM_PROVIDER, TTS_PROVIDER,
    )

    stt = _build_stt()
    llm = _build_llm()
    tts = _build_tts()

    session = AgentSession(
        turn_detection=_turn_detection(),
        min_endpointing_delay=_endpointing_delay(),
        # Start composing the reply as soon as the user pauses, for snappier turns.
        preemptive_generation=True,
    )

    # Enable LiveKit noise cancellation on the inbound mic if the plugin is present.
    room_input_options = None
    if noise_cancellation is not None:
        try:
            room_input_options = RoomInputOptions(noise_cancellation=noise_cancellation.BVC())
            logger.info("Noise cancellation: BVC enabled")
        except Exception as exc:
            logger.warning("Noise cancellation unavailable: %s", exc)

    await session.start(
        agent=FridayAgent(stt=stt, llm=llm, tts=tts),
        room=ctx.room,
        room_input_options=room_input_options,
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))

def dev():
    """Wrapper to run the agent in dev mode automatically."""
    import sys
    # If no command was provided, inject 'dev'
    if len(sys.argv) == 1:
        sys.argv.append("dev")
    main()

if __name__ == "__main__":
    main()