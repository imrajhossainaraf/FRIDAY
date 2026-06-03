import { AccessToken, type AccessTokenOptions, type VideoGrant } from "livekit-server-sdk";
import { NextResponse } from "next/server";

// Don't cache — every connection gets a fresh, short-lived token.
export const revalidate = 0;

const API_KEY = process.env.LIVEKIT_API_KEY;
const API_SECRET = process.env.LIVEKIT_API_SECRET;
const LIVEKIT_URL = process.env.LIVEKIT_URL;

export type ConnectionDetails = {
  serverUrl: string;
  roomName: string;
  participantName: string;
  participantToken: string;
};

function createToken(userInfo: AccessTokenOptions, grant: VideoGrant) {
  const at = new AccessToken(API_KEY, API_SECRET, { ...userInfo, ttl: "15m" });
  at.addGrant(grant);
  return at.toJwt();
}

export async function GET() {
  try {
    if (!API_KEY || !API_SECRET || !LIVEKIT_URL) {
      throw new Error("Missing LIVEKIT_URL / LIVEKIT_API_KEY / LIVEKIT_API_SECRET in .env.local");
    }

    // A fresh room + identity per session so the agent gets dispatched cleanly.
    const roomName = `friday-${Math.floor(Math.random() * 1e5)}`;
    const participantName = "master";
    const participantIdentity = `master-${Math.floor(Math.random() * 1e5)}`;

    const participantToken = await createToken(
      { identity: participantIdentity, name: participantName },
      { room: roomName, roomJoin: true, canPublish: true, canSubscribe: true },
    );

    const data: ConnectionDetails = {
      serverUrl: LIVEKIT_URL,
      roomName,
      participantName,
      participantToken,
    };

    return NextResponse.json(data, {
      headers: { "Cache-Control": "no-store" },
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Unknown error";
    return NextResponse.json({ error: message }, { status: 500 });
  }
}
