"use client";

import type { Point } from "@/lib/hud";

/** Lightweight dependency-free SVG area/line chart. */
export function LineChart({ points, up }: { points: Point[]; up: boolean }) {
  if (!points || points.length < 2) {
    return <div className="chart-empty">No chart data, master.</div>;
  }

  const W = 520;
  const H = 180;
  const PAD = 8;

  const vs = points.map((p) => p.v);
  const min = Math.min(...vs);
  const max = Math.max(...vs);
  const range = max - min || 1;
  const stepX = (W - PAD * 2) / (points.length - 1);
  const x = (i: number) => PAD + i * stepX;
  const y = (v: number) => PAD + (H - PAD * 2) * (1 - (v - min) / range);

  const line = points.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(p.v).toFixed(1)}`).join(" ");
  const area = `${line} L ${x(points.length - 1).toFixed(1)} ${H - PAD} L ${x(0).toFixed(1)} ${H - PAD} Z`;
  const color = up ? "#22d3ee" : "#f87171";

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="chart-svg" preserveAspectRatio="none">
      <defs>
        <linearGradient id="hud-chart-fill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity="0.35" />
          <stop offset="100%" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      <path d={area} fill="url(#hud-chart-fill)" />
      <path d={line} fill="none" stroke={color} strokeWidth="2" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}
