"use client";

import { useVoiceAssistant } from "@livekit/components-react";

/** Live on-screen captions of what FRIDAY is saying. */
export function Captions() {
  const { agentTranscriptions } = useVoiceAssistant();
  const last = agentTranscriptions?.[agentTranscriptions.length - 1];
  if (!last?.text) return null;
  return (
    <div className="captions">
      <span className="captions__who">FRIDAY</span>
      {last.text}
    </div>
  );
}
