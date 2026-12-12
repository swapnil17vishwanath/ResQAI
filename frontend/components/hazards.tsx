"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, Radar } from "lucide-react";
import { api } from "../lib/api";

type Signal = {
  id: string;
  title: string;
  detail: string;
  basis: "Forecast" | "Observation";
  starts_at: string;
  expires_at: string;
  url: string;
  latitude: number;
  longitude: number;
};

export type MapHazard = Signal & { feed: string; stale: boolean; exercise: boolean };

type FeedStatus = "waiting" | "current" | "stale" | "unavailable" | "not_configured";
type Snapshot = {
  mode: "off" | "live" | "exercise";
  area: string;
  radius_km: number;
  interval_seconds: number;
  ai_review_id: string | null;
  feeds: { label: string; url: string; status: FeedStatus; updated_at: string | null; signals: Signal[] }[];
};

const STATUS_LABEL: Record<FeedStatus, string> = {
  waiting: "Checking",
  current: "Current",
  stale: "Last successful check",
  unavailable: "Unavailable",
  not_configured: "Key not configured",
};

export function formatHazardTime(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}

export function useHazardSnapshot() {
  return useQuery({
    queryKey: ["hazards"],
    queryFn: () => api<Snapshot>("/hazards"),
    refetchInterval: 30000,
  });
}

export function HazardBoard() {
  const { data, isPending, isError } = useHazardSnapshot();

  return <section className="panel" aria-label="Local hazard monitor">
    <header className="panel-head">
      <div>
        <h2>Local hazard monitor</h2>
        {data && data.mode !== "off" && <p>{data.area} · {data.radius_km} km observation radius · Checks every {data.interval_seconds / 60} min</p>}
      </div>
      <Radar className="accent" aria-hidden="true" size={21} />
    </header>
    <div className="panel-body hazard-board">
      {isPending && <p role="status">Loading monitoring status…</p>}
      {isError && <p role="alert">The console could not retrieve monitoring status. Try refreshing the page.</p>}
      {data?.mode === "off" && <p>Automatic monitoring is off for this deployment.</p>}
      {data?.mode === "exercise" && <p className="hazard-exercise">Exercise mode · Fictional monitoring signals</p>}
      {data && data.mode !== "off" && <div className="hazard-grid">
        {data.feeds.map(feed => {
          const signals = feed.signals.filter(signal => new Date(signal.expires_at).getTime() > Date.now());
          return <article className="hazard-feed" key={feed.label}>
            <div className="hazard-feed-head">
              <a href={feed.url} target="_blank" rel="noreferrer" className="text-link">
                {feed.label} <ArrowUpRight aria-hidden="true" size={14} />
              </a>
              <span className="tag">{STATUS_LABEL[feed.status]}</span>
            </div>
            {feed.updated_at && <p className="hazard-time">Checked {formatHazardTime(feed.updated_at)}</p>}
            {feed.status === "waiting" && <p>Waiting for the first successful check.</p>}
            {feed.status === "not_configured" && <p>Satellite monitoring needs a NASA FIRMS key.</p>}
            {feed.status === "unavailable" && <p>Monitoring could not verify this feed.</p>}
            {feed.status === "stale" && <p>Feed unavailable. Showing earlier signals that are still in their time window.</p>}
            {feed.status === "current" && signals.length === 0 && <p>No matching signals on the last check.</p>}
            {signals.map(signal => <div className="hazard-signal" key={signal.id}>
              <strong>{signal.title}</strong>
              <p>{signal.detail}</p>
              <div className="hazard-time">
                {signal.basis} · {formatHazardTime(signal.starts_at)}
                {signal.basis === "Forecast" && " – " + formatHazardTime(signal.expires_at)}
              </div>
              {data.ai_review_id === signal.id && feed.status === "current" && <span className="tag">AI suggested first review</span>}
              <a className="text-link" href={signal.url} target="_blank" rel="noreferrer">
                Check source <ArrowUpRight aria-hidden="true" size={14} />
              </a>
            </div>)}
          </article>;
        })}
      </div>}
      {data && data.mode !== "off" && <p className="hazard-time">Confirm signals with local authorities before acting. Team assignment requires an operator.</p>}
    </div>
  </section>;
}
