"use client";

import type { HudEvent, Mover } from "@/lib/hud";
import { LineChart } from "./LineChart";

function pct(v?: number | null) {
  if (v === null || v === undefined) return "—";
  const s = v >= 0 ? "+" : "";
  return `${s}${v.toFixed(2)}%`;
}

function MoverRow({ m }: { m: Mover }) {
  const up = (m.change_pct ?? 0) >= 0;
  return (
    <div className="mover">
      <span className="mover__name">{m.name}</span>
      <span className={`mover__pct ${up ? "is-up" : "is-down"}`}>{pct(m.change_pct)}</span>
    </div>
  );
}

export function HudPanel({ event }: { event: HudEvent }) {
  return (
    <div className="panel" key={event.title}>
      <div className="panel__title">{event.title}</div>
      <div className="panel__body">
        {event.type === "chart" && (
          <>
            <div className={`panel__delta ${(event.change_pct ?? 0) >= 0 ? "is-up" : "is-down"}`}>
              {event.price != null ? `${event.price.toFixed(2)} ${event.currency ?? ""} ` : ""}
              {pct(event.change_pct)}
            </div>
            <LineChart points={event.points} up={(event.change_pct ?? 0) >= 0} />
            {event.movers && event.movers.length > 0 && (
              <div className="movers">
                {event.movers.map((m) => (
                  <MoverRow key={m.symbol} m={m} />
                ))}
              </div>
            )}
          </>
        )}

        {event.type === "weather" && (
          <div className="weather">
            <div className="weather__temp">{event.temp}°C</div>
            <div className="weather__desc">{event.desc}</div>
            <div className="weather__meta">
              Feels {event.feels}°C · Humidity {event.humidity}% · Wind {event.wind} km/h
            </div>
          </div>
        )}

        {event.type === "news" && (
          <ul className="news">
            {event.items.map((it, i) => (
              <li key={i} className="news__item">
                <span className="news__source">{it.source}</span>
                <a href={it.link} target="_blank" rel="noreferrer" className="news__title">
                  {it.title}
                </a>
              </li>
            ))}
          </ul>
        )}

        {event.type === "image" &&
          (event.url ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img className="hud-image" src={event.url} alt={event.title} referrerPolicy="no-referrer" />
          ) : (
            <div className="chart-empty">No image found, master.</div>
          ))}

        {event.type === "map" && (
          <iframe
            className="hud-map"
            title={event.title}
            src={`https://www.openstreetmap.org/export/embed.html?bbox=${event.bbox.join(",")}&layer=mapnik&marker=${event.lat},${event.lon}`}
          />
        )}

        {event.type === "wiki" && (
          <div className="wiki">
            {event.image && (
              // eslint-disable-next-line @next/next/no-img-element
              <img className="wiki__img" src={event.image} alt={event.title} referrerPolicy="no-referrer" />
            )}
            <p className="wiki__summary">{event.summary}</p>
            {event.url && (
              <a className="wiki__link" href={event.url} target="_blank" rel="noreferrer">
                Read more →
              </a>
            )}
          </div>
        )}

        {event.type === "stats" && (
          <div className="stats">
            {event.items.map((s) => (
              <div className="stat" key={s.name}>
                <div className="stat__head">
                  <span>{s.name}</span>
                  <span>{s.label}</span>
                </div>
                <div className="stat__bar">
                  <div
                    className={`stat__fill ${s.pct >= 85 ? "is-down" : ""}`}
                    style={{ width: `${Math.min(100, Math.max(0, s.pct))}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        )}

        {event.type === "text" && <div className="panel__text">{event.body}</div>}
      </div>
    </div>
  );
}
