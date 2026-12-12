"use client";

import L from "leaflet";
import { useEffect, useRef, useState } from "react";
import type { Incident, Team } from "../lib/api";
import { incidentId } from "../lib/format.mjs";
import { formatHazardTime, type MapHazard } from "./hazards";

const COLORS: Record<string, string> = { Critical: "#fb6380", High: "#f5a451", Medium: "#efcf65", Low: "#48d6b1", Pending: "#a8b3c7" };
type HeatLeaflet = typeof L & { heatLayer(points: [number, number, number][], options: object): L.Layer };
type Props = {
  incidents: Incident[];
  teams: Team[];
  hazards?: MapHazard[];
  route?: { from: Team; to: Incident };
  compact?: boolean;
  fitKey?: string;
};

const NO_HAZARDS: MapHazard[] = [];
const HAZARD_ICON = L.divIcon({ className: "hazard-marker", iconSize: [20, 20], iconAnchor: [10, 10], popupAnchor: [0, -11] });

function hazardPopup(signals: MapHazard[]) {
  const node = document.createElement("div");
  node.className = "hazard-popup";
  for (const signal of signals) {
    const entry = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = signal.title;
    const evidence = document.createElement("div");
    const windowEnd = signal.basis === "Forecast" ? " – " + formatHazardTime(signal.expires_at) : "";
    evidence.textContent = [
      signal.exercise ? "Exercise signal" : "Detected hazard",
      signal.feed, signal.basis, formatHazardTime(signal.starts_at) + windowEnd,
      ...(signal.stale ? ["Last successful check"] : []),
    ].join(" · ");
    const detail = document.createElement("p");
    detail.textContent = signal.detail;
    const source = document.createElement("a");
    source.href = signal.url;
    source.target = "_blank";
    source.rel = "noreferrer";
    source.textContent = "Check source";
    entry.append(title, evidence, detail, source);
    node.append(entry);
  }
  return node;
}

export default function IncidentMap({ incidents, teams, hazards = NO_HAZARDS, route, compact, fitKey = "" }: Props) {
  const element = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const layer = useRef<L.LayerGroup | null>(null);
  const hazardLayer = useRef<L.LayerGroup | null>(null);
  const [heat, setHeat] = useState(false);
  const fitted = useRef<string | null>(null);

  useEffect(() => {
    if (!element.current) return;
    const instance = L.map(element.current, { scrollWheelZoom: false }).setView([18.5204, 73.8567], 12);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(instance);
    layer.current = L.layerGroup().addTo(instance);
    hazardLayer.current = L.layerGroup().addTo(instance);
    map.current = instance;
    fitted.current = null;
    return () => { instance.remove(); map.current = null; };
  }, []);

  useEffect(() => {
    const markers = layer.current;
    if (!markers || !map.current) return;
    let cancelled = false;
    markers.clearLayers();
    const popup = (title: string, detail: string, href?: string) => {
      const node = document.createElement("div");
      const heading = document.createElement(href ? "a" : "strong");
      if (heading instanceof HTMLAnchorElement && href) heading.href = href;
      heading.textContent = title;
      const caption = document.createElement("div");
      caption.textContent = detail;
      node.append(heading, caption);
      return node;
    };
    for (const incident of incidents) {
      const color = COLORS[incident.severity] || COLORS.Pending;
      const simulation = incident.source === "simulation";
      L.circleMarker([incident.latitude, incident.longitude], {
        radius: 8, color, weight: 2, fillColor: color, fillOpacity: simulation ? 0.18 : 0.7,
        dashArray: simulation ? "3 3" : undefined, className: "incident-marker",
      }).bindPopup(popup(incident.title, [
        simulation ? "Simulation" : "Submitted report", incidentId(incident.id), incident.severity,
      ].join(" · "), "/incidents/" + incident.id)).addTo(markers);
    }
    for (const team of teams) {
      L.circleMarker([team.latitude, team.longitude], {
        radius: 5, color: "#75c5ff", weight: 2, fillOpacity: 0.9, className: "team-marker",
      }).bindPopup(popup(team.name, team.status)).addTo(markers);
    }
    if (route) {
      L.polyline([[route.from.latitude, route.from.longitude], [route.to.latitude, route.to.longitude]],
        { color: "#5ce6cb", dashArray: "7 8", weight: 3 })
        .bindTooltip("Direct line to incident").addTo(markers);
    }
    if (heat && incidents.length) {
      import("leaflet.heat").then(() => {
        if (!cancelled) (L as HeatLeaflet).heatLayer(incidents.map(item =>
          [item.latitude, item.longitude, Math.max(0.15, (item.score || 0) / 100)]), { radius: 27, blur: 20 }).addTo(markers);
      }).catch(() => setHeat(false));
    }
    return () => { cancelled = true; };
  }, [heat, incidents, teams, route]);

  useEffect(() => {
    const markers = hazardLayer.current;
    if (!markers) return;
    markers.clearLayers();
    const grouped = new Map<string, MapHazard[]>();
    for (const hazard of hazards) {
      const key = hazard.latitude + "," + hazard.longitude;
      const group = grouped.get(key);
      if (group) group.push(hazard);
      else grouped.set(key, [hazard]);
    }
    for (const group of grouped.values()) {
      const first = group[0];
      const title = group.length === 1 ? first.title : group.length + " hazard signals";
      L.marker([first.latitude, first.longitude], { icon: HAZARD_ICON, title, alt: title })
        .bindPopup(hazardPopup(group)).addTo(markers);
    }
  }, [hazards]);

  useEffect(() => {
    const viewportKey = fitKey + (hazards.length ? ":hazards" : "");
    const points = [...incidents, ...teams, ...hazards];
    if (fitted.current === viewportKey || !map.current || !points.length) return;
    map.current.fitBounds(L.latLngBounds(points.map(item => [item.latitude, item.longitude])), {
      padding: [30, 30], maxZoom: 14,
    });
    fitted.current = viewportKey;
  }, [fitKey, incidents, teams, hazards]);

  return <div className="map-frame">
    <div ref={element} className={compact ? "map compact" : "map"} aria-label="Incident and team location map" />
    <button type="button" className="map-toggle" aria-pressed={heat} onClick={() => setHeat(!heat)}>{heat ? "Hide heatmap" : "Show heatmap"}</button>
  </div>;
}
