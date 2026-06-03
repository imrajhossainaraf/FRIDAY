"use client";

import {
  RoomAudioRenderer,
  useDataChannel,
  useLocalParticipant,
  useMultibandTrackVolume,
  useVoiceAssistant,
} from "@livekit/components-react";
import { Track } from "livekit-client";
import { useState } from "react";
import { decodeHudEvent, HUD_TOPIC, type HudEvent } from "@/lib/hud";
import { Captions } from "./Captions";
import { FridayOrb } from "./FridayOrb";
import { HudPanel } from "./HudPanel";

const STATUS_LABEL: Record<string, string> = {
  disconnected: "Offline",
  connecting: "Connecting…",
  initializing: "Waking up…",
  listening: "Listening",
  thinking: "Thinking",
  speaking: "Speaking",
};

/**
 * Renders inside <LiveKitRoom>. Drives the orb from audio energy, shows live
 * captions, and renders whatever data panel FRIDAY pushes over the HUD channel.
 */
export function VoiceInterface({ onDisconnect }: { onDisconnect: () => void }) {
  const { state, audioTrack } = useVoiceAssistant();
  const { localParticipant, microphoneTrack } = useLocalParticipant();
  const [hudEvent, setHudEvent] = useState<HudEvent | null>(null);

  // Listen for HUD events from the agent.
  useDataChannel(HUD_TOPIC, (msg) => {
    const event = decodeHudEvent(msg.payload);
    if (event) setHudEvent(event);
  });

  const micTrackRef = {
    participant: localParticipant,
    source: Track.Source.Microphone,
    publication: microphoneTrack,
  };

  const agentBands = useMultibandTrackVolume(audioTrack, { bands: 1 });
  const micBands = useMultibandTrackVolume(micTrackRef, { bands: 1 });
  const energy = Math.min(1, Math.max(agentBands[0] ?? 0, micBands[0] ?? 0) * 1.6);

  const label = STATUS_LABEL[state] ?? state;

  return (
    <div className="hud">
      {/* Plays FRIDAY's voice back through your speakers. */}
      <RoomAudioRenderer />

      <div className="hud__main">
        <FridayOrb energy={energy} state={state} />
        <div className="status">
          F.R.I.D.A.Y. — <strong>{label}</strong>
        </div>
        <button className="btn btn--ghost" onClick={onDisconnect}>
          Disconnect
        </button>
      </div>

      {hudEvent && (
        <aside className="hud__panel">
          <HudPanel event={hudEvent} />
          <button className="panel__close" onClick={() => setHudEvent(null)} aria-label="Dismiss">
            ✕
          </button>
        </aside>
      )}

      <Captions />
    </div>
  );
}
