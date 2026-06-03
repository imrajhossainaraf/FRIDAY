# FRIDAY — Web Interface (reactive orb)

A Next.js front end for the FRIDAY voice agent. A pulsing liquid-sphere orb
swells and ripples with your voice and FRIDAY's, and changes colour by state
(listening / thinking / speaking). It replaces the generic LiveKit playground
with a proper Stark-style interface.

### HUD — data panels on screen
When you ask FRIDAY for something visual, she pushes a data panel to the browser
over the LiveKit data channel (topic `friday-hud`) while answering by voice:

| Say | Panel |
|-----|-------|
| "How are the markets?" | Live S&P intraday chart + B2B movers |
| "How's Salesforce / NVDA?" | Single-ticker intraday chart |
| "Weather in Tokyo" | Weather card |
| "What's the news?" | Headlines list |
| "Show me the Mark 42 suit" | Image |
| "Pull up a map of Dublin" | OpenStreetMap |
| anything else | Generic info panel |

Live captions of FRIDAY's speech appear along the bottom. The backend builders
live in `friday/hud.py`; the agent's `show_*` tools (in `agent_friday.py`) fetch
the data and publish the event. Frontend rendering is in `components/HudPanel.tsx`.

## How it fits together

```
Browser (this app) ──┐
                     ├──► LiveKit Cloud room ──► Python voice agent (uv run friday_voice)
  mic in / orb +     │                                      │
  FRIDAY's voice out ┘                                      └──► MCP server (uv run friday)
```

The browser mints a short-lived room token via `/api/connection-details`,
joins the LiveKit room, and publishes your mic. The Python agent is dispatched
into the same room, so they talk to each other in real time.

## Setup

```bash
cd web
npm install
cp .env.local.example .env.local   # fill in the SAME LiveKit project as the Python agent
```

`.env.local` needs `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`
(server-side only — never shipped to the browser).

## Run (three processes)

```bash
# 1. MCP server (tools backend)
uv run friday

# 2. Voice agent (joins LiveKit rooms)
uv run friday_voice

# 3. Web UI
cd web && npm run dev
```

Open <http://localhost:3000>, click **Wake FRIDAY**, allow microphone access,
and talk. The orb reacts live.

## Where things live

| File | Purpose |
|------|---------|
| `app/page.tsx` | Connect screen + `LiveKitRoom` wrapper |
| `app/api/connection-details/route.ts` | Mints the LiveKit room token |
| `components/VoiceInterface.tsx` | Reads mic + agent audio energy, drives the orb |
| `components/FridayOrb.tsx` | The orb element (rAF-smoothed energy → CSS var) |
| `app/globals.css` | Orb visuals, states, animations, theme |

## Tweaks

- **Orb feel:** edit `app/globals.css` — `--energy` scales the sphere; tune the
  `scale(...)`, glow `blur`, and `orb-morph` keyframes.
- **Colours per state:** the `.orb[data-state="…"]` rules.
- **Sensitivity:** the `* 1.6` gain in `VoiceInterface.tsx`.
