"use client";

import Link from "next/link";
import dynamic from "next/dynamic";
import { Activity, ArrowRight, ChevronRight, CircleAlert, Layers3, Radio, UsersRound } from "lucide-react";
import { useState } from "react";
import type { Incident, Team } from "../lib/api";
import { elapsedMinutes, incidentId, matchesIncident } from "../lib/format.mjs";
import { HazardBoard } from "./hazards";
import { Badge } from "./ui";

export const Map = dynamic(() => import("./map"), { ssr: false, loading: () => <div className="map map-loading">Loading map…</div> });
const severities = ["Critical", "High", "Medium", "Low", "Pending"];

export function Dashboard({ incidents, teams }: { incidents: Incident[]; teams: Team[] }) {
  const active = incidents.filter(item => item.status !== "Resolved");
  const available = teams.filter(team => team.status === "Available").length;
  const critical = active.filter(item => item.severity === "Critical");
  const priority = [...active].filter(item => item.score !== null).sort((a, b) => (b.score || 0) - (a.score || 0)).slice(0, 3);
  const metrics = [
    { title: "Total incidents", value: incidents.length, foot: "Latest reported incidents", icon: Layers3, tone: "blue" },
    { title: "Active incidents", value: active.length, foot: "Reported or responding", icon: Activity, tone: "mint" },
    { title: "Critical incidents", value: critical.length, foot: "Active critical priority", icon: CircleAlert, tone: "rose" },
    { title: "Available teams", value: available, foot: teams.length + " registered teams", icon: UsersRound, tone: "purple" },
  ];
  return <>
    <div className="metrics">{metrics.map(({ title, value, foot, icon: Icon, tone }) =>
      <section className="panel metric" key={title}>
        <span className={"metric-icon " + tone}><Icon size={18} /></span>
        <div><div className="metric-label">{title}</div><strong>{value}</strong><small>{foot}</small></div>
      </section>)}</div>
    <HazardBoard />
    <div className="dashboard-grid">
      <section className="panel map-panel">
        <header className="panel-head"><div><h2>Incident map</h2><p>Active incidents and response teams</p></div>
          <Link className="text-link" href="/map">Expand map <ArrowRight size={15} /></Link></header>
        <Map incidents={active} teams={teams} compact />
        <MapLegend />
      </section>
      <section className="panel priority-panel">
        <header className="panel-head"><div><h2>Priority queue</h2><p>Ranked by assessment score</p></div><Radio size={20} className="accent" /></header>
        <div className="priority-list">{priority.map(item =>
          <Link className="priority-item" href={"/incidents/" + item.id} key={item.id}>
            <span className={"priority-icon " + (item.severity === "Critical" ? "rose" : "amber")}><CircleAlert size={17} /></span>
            <span><strong>{item.title}</strong><small>{item.location} · {incidentId(item.id)}</small></span>
            <Badge value={item.severity} />
          </Link>)}
          {priority.length === 0 && <p className="empty">Assessed incidents will appear here.</p>}
        </div>
        <Link href="/incidents" className="queue-link">View incident queue <ArrowRight size={15} /></Link>
      </section>
    </div>
    <IncidentTable incidents={incidents.slice(0, 6)} title="Recent incidents" />
    <Analytics incidents={incidents} teams={teams} />
  </>;
}

export function MapLegend({ showTeams = true, showHazards = false, showIncidentSources = false }: {
  showTeams?: boolean;
  showHazards?: boolean;
  showIncidentSources?: boolean;
}) {
  return <div className="map-legend">{severities.slice(0, 4).map(value =>
    <span key={value} className={"legend-dot tone-" + value.toLowerCase()}><i />{value}</span>)}
    {showIncidentSources && <>
      <span className="legend-dot"><i /> Submitted report</span>
      <span className="legend-dot simulation-legend"><i /> Simulation</span>
    </>}
    {showHazards && <span className="legend-dot hazard-legend"><i /> Detected hazard</span>}
    {showTeams && <span className="legend-dot blue"><i /> Response team</span>}</div>;
}

export function IncidentTable({ incidents, title, searchable, filters, showSource, feedback }: {
  incidents: Incident[];
  title: string;
  searchable?: boolean;
  filters?: React.ReactNode;
  showSource?: boolean;
  feedback?: React.ReactNode;
}) {
  const [search, setSearch] = useState("");
  const [severity, setSeverity] = useState("");
  const visible = incidents.filter(item => matchesIncident(item, search, severity));
  return <section className={showSource ? "panel incident-history" : "panel"} aria-label={title}>
    <header className="panel-head"><div><h2>{title}</h2>{!feedback && <p>{visible.length} records in view</p>}</div>
      {searchable ? <div className="filters">
        {filters}
        <input aria-label="Search incidents" placeholder="Search incidents" value={search} onChange={event => setSearch(event.target.value)} />
        <select aria-label="Filter severity" value={severity} onChange={event => setSeverity(event.target.value)}>
          <option value="">All severities</option>{severities.map(value => <option key={value}>{value}</option>)}
        </select>
      </div> : <Link className="text-link" href="/incidents">All incidents <ArrowRight size={15} /></Link>}
    </header>
    {feedback || <><div className="table-scroll"><table><thead><tr><th>Incident</th>{showSource && <th>Source</th>}<th>Location</th><th>Severity</th><th>Status</th><th>Reported</th><th><span className="sr-only">Details</span></th></tr></thead>
      <tbody>{visible.map(item => <tr key={item.id}>
        <td><Link href={"/incidents/" + item.id}><strong>{item.title}</strong><small>{incidentId(item.id)} · {item.reported_category ?? item.category}</small></Link></td>
        {showSource && <td>{item.source === "simulation" ? "Simulation" : "Submitted report"}</td>}
        <td>{item.location}</td><td><Badge value={item.severity} /></td><td><Badge value={item.status} /></td>
        <td>{new Date(item.created_at).toLocaleDateString(undefined, { month: "short", day: "numeric" })}</td>
        <td><Link href={"/incidents/" + item.id} aria-label={"Open " + item.title}><ChevronRight size={17} /></Link></td>
      </tr>)}</tbody></table></div>
    {visible.length === 0 && <p className="empty">No matching incidents.</p>}</>}
  </section>;
}

export function Analytics({ incidents, teams }: { incidents: Incident[]; teams: Team[] }) {
  const days = Array.from({ length: 7 }, (_, index) => {
    const date = new Date();
    date.setDate(date.getDate() - (6 - index));
    return { date, label: date.toLocaleDateString(undefined, { weekday: "short" }),
      count: incidents.filter(item => new Date(item.created_at).toDateString() === date.toDateString()).length };
  });
  const maximum = Math.max(1, ...days.map(day => day.count));
  const minutes = incidents.map(elapsedMinutes).filter((value): value is number => value !== null);
  const average = minutes.length ? Math.round(minutes.reduce((sum, value) => sum + value, 0) / minutes.length) : null;
  return <div className="analytics-grid">
    <section className="panel"><header className="panel-head"><div><h2>Incident trends</h2><p>Reports over seven days</p></div></header>
      <div className="bars">{days.map(day => <div key={day.label} title={day.label + ": " + day.count}>
        <span>{day.count}</span><i style={{ height: (5 + 75 * day.count / maximum) + "px" }} /><small>{day.label}</small>
      </div>)}</div>
    </section>
    <section className="panel"><header className="panel-head"><div><h2>Severity distribution</h2><p>Latest incident records</p></div></header>
      <div className="distribution">{severities.map(value => {
        const count = incidents.filter(item => item.severity === value).length;
        return <div key={value}><span>{value}</span><div><i className={"tone-" + value.toLowerCase()} style={{ width: (100 * count / Math.max(incidents.length, 1)) + "%" }} /></div><strong>{count}</strong></div>;
      })}</div>
    </section>
    <section className="panel"><header className="panel-head"><div><h2>Response times</h2><p>Report to first response status</p></div></header>
      <div className="response-stat"><strong>{average === null ? "—" : average + " min"}</strong><p>Average · {minutes.length} measured</p>
        <p>{teams.filter(team => team.status === "Assigned").length} teams assigned</p></div>
    </section>
  </div>;
}
