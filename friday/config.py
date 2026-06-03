"""
Configuration — load environment variables and app-wide settings.

This is the single source of truth for the MCP server *and* the voice agent.
Override any value via environment variables (see .env.example).
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


class Config:
    # ---- Server identity -------------------------------------------------
    SERVER_NAME: str = os.getenv("SERVER_NAME", "Friday")
    DEBUG: bool = _env_bool("DEBUG", False)

    # ---- MCP server location --------------------------------------------
    MCP_SERVER_PORT: int = int(os.getenv("MCP_SERVER_PORT", "8000"))
    # If set, used verbatim (e.g. a cloudflared tunnel). Otherwise the agent
    # builds http://<host>:<port>/sse, where host falls back to 127.0.0.1.
    MCP_SERVER_URL: str = os.getenv("MCP_SERVER_URL", "").strip()
    # Optional explicit host (e.g. the Windows host IP when running under WSL).
    MCP_SERVER_HOST: str = os.getenv("MCP_SERVER_HOST", "").strip()

    # ---- Voice agent: provider selection --------------------------------
    STT_PROVIDER: str = os.getenv("STT_PROVIDER", "sarvam")   # sarvam | whisper
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "gemini")   # gemini | openai
    TTS_PROVIDER: str = os.getenv("TTS_PROVIDER", "openai")   # openai | sarvam

    GEMINI_LLM_MODEL: str = os.getenv("GEMINI_LLM_MODEL", "gemini-2.5-flash")
    OPENAI_LLM_MODEL: str = os.getenv("OPENAI_LLM_MODEL", "gpt-4o")

    OPENAI_TTS_MODEL: str = os.getenv("OPENAI_TTS_MODEL", "tts-1")
    OPENAI_TTS_VOICE: str = os.getenv("OPENAI_TTS_VOICE", "nova")
    TTS_SPEED: float = float(os.getenv("TTS_SPEED", "1.15"))

    SARVAM_TTS_LANGUAGE: str = os.getenv("SARVAM_TTS_LANGUAGE", "en-IN")
    SARVAM_TTS_SPEAKER: str = os.getenv("SARVAM_TTS_SPEAKER", "rahul")

    # ---- Localization ----------------------------------------------------
    # IANA timezone used for the time-of-day greeting (e.g. "Asia/Kolkata").
    # Empty => use the host's local time.
    TIMEZONE: str = os.getenv("TIMEZONE", "").strip()

    # ---- Persistent data (memory, notes, reminders) ---------------------
    # Where FRIDAY keeps what she remembers. Defaults to ~/.friday.
    DATA_DIR: str = os.getenv("FRIDAY_DATA_DIR", str(Path.home() / ".friday"))

    # ---- Web search ------------------------------------------------------
    # "tavily" (needs TAVILY_API_KEY) or "duckduckgo" (free, keyless fallback).
    SEARCH_PROVIDER: str = os.getenv("SEARCH_PROVIDER", "tavily")
    TAVILY_API_KEY: str = os.getenv("TAVILY_API_KEY", "")

    # ---- External API keys (read where actually used) -------------------
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    GOOGLE_API_KEY: str = os.getenv("GOOGLE_API_KEY", "")
    SARVAM_API_KEY: str = os.getenv("SARVAM_API_KEY", "")


config = Config()
