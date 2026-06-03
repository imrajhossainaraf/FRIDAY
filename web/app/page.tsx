"use client";

import { LiveKitRoom } from "@livekit/components-react";
import { useCallback, useState } from "react";
import type { ConnectionDetails } from "./api/connection-details/route";
import { FridayOrb } from "@/components/FridayOrb";
import { VoiceInterface } from "@/components/VoiceInterface";

export default function Page() {
  const [details, setDetails] = useState<ConnectionDetails | null>(null);
  const [connecting, setConnecting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const connect = useCallback(async () => {
    setConnecting(true);
    setError(null);
    try {
      const res = await fetch("/api/connection-details");
      const data = await res.json();
      if (!res.ok) throw new Error(data?.error ?? "Failed to get connection details");
      setDetails(data as ConnectionDetails);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not connect");
    } finally {
      setConnecting(false);
    }
  }, []);

  const disconnect = useCallback(() => setDetails(null), []);

  return (
    <main className="stage">
      <div className="brand">F.R.I.D.A.Y.</div>

      {details ? (
        <LiveKitRoom
          serverUrl={details.serverUrl}
          token={details.participantToken}
          connect
          audio
          video={false}
          onDisconnected={disconnect}
          style={{ width: "100%", height: "100%" }}
        >
          <VoiceInterface onDisconnect={disconnect} />
        </LiveKitRoom>
      ) : (
        <>
          {/* Idle preview orb before connecting. */}
          <FridayOrb energy={0} state={connecting ? "connecting" : "disconnected"} />
          <div className="status">
            F.R.I.D.A.Y. — <strong>{connecting ? "Connecting…" : "Standing by"}</strong>
          </div>
          <button className="btn" onClick={connect} disabled={connecting}>
            {connecting ? "Connecting…" : "Wake FRIDAY"}
          </button>
          {error && <div className="error">{error}</div>}
          <div className="hint">Make sure the MCP server and voice agent are running.</div>
        </>
      )}
    </main>
  );
}
