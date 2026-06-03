"use client";

import { useEffect, useRef } from "react";

type FridayOrbProps = {
  /** 0..1 audio energy — drives how much the sphere swells. */
  energy: number;
  /** Voice-assistant state: disconnected | connecting | initializing | listening | thinking | speaking */
  state: string;
};

/**
 * A pulsing liquid sphere. It breathes on its own when idle, swells with audio
 * energy (your voice or FRIDAY's), and shifts colour by state. Energy is
 * smoothed with requestAnimationFrame and pushed into a CSS variable so the
 * paint stays on the compositor (cheap, buttery).
 */
export function FridayOrb({ energy, state }: FridayOrbProps) {
  const rootRef = useRef<HTMLDivElement>(null);
  const target = useRef(0);
  const current = useRef(0);

  // Latest energy without re-running the rAF effect.
  target.current = Number.isFinite(energy) ? Math.min(1, Math.max(0, energy)) : 0;

  useEffect(() => {
    let raf = 0;
    const tick = () => {
      // Ease toward the target for fluid motion.
      current.current += (target.current - current.current) * 0.18;
      const el = rootRef.current;
      if (el) el.style.setProperty("--energy", current.current.toFixed(3));
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, []);

  return (
    <div ref={rootRef} className="orb" data-state={state}>
      <div className="orb__glow" />
      <div className="orb__halo" />
      <div className="orb__core">
        <div className="orb__sheen" />
      </div>
      <div className="orb__ring" />
    </div>
  );
}
