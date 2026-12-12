"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { QueryClient, QueryClientProvider, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, ArrowLeft, ChevronRight, ClipboardList, FileText, LayoutDashboard, LocateFixed,
  LogOut, MapPin, Plus, RadioTower, Shield, Siren, UsersRound } from "lucide-react";
import { useEffect, useMemo, useState, type FormEvent } from "react";
import {
  api, ApiError, INCIDENT_TYPES, json, type Account, type Audit, type Detail, type Incident,
  type IncidentSource, type IncidentType, type Team,
} from "../lib/api";
import { incidentId } from "../lib/format.mjs";
import { Dashboard, IncidentTable, Map, MapLegend } from "./dashboard";
import { AccountForm, IncidentForm } from "./forms";
import { useHazardSnapshot, type MapHazard } from "./hazards";
import { Badge, Button, Field } from "./ui";

const navigation = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/incidents", label: "Incidents", icon: ClipboardList },
  { href: "/map", label: "Live map", icon: MapPin },
  { href: "/reports", label: "Reports", icon: FileText },
  { href: "/resources", label: "Response teams", icon: UsersRound },
  { href: "/admin", label: "Administration", icon: Shield },
];

export function Console() {
  const [client] = useState(() => new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: 15000 } } }));
  return <QueryClientProvider client={client}><Workspace /></QueryClientProvider>;
}

function useLive(enabled: boolean) {
  const client = useQueryClient();
  const [connected, setConnected] = useState(false);
  useEffect(() => {
    if (!enabled) return;
    let socket: WebSocket | undefined;
    let timer: ReturnType<typeof setTimeout>;
    let stopped = false;
    function connect() {
      const scheme = window.location.protocol === "https:" ? "wss:" : "ws:";
      socket = new WebSocket(scheme + "//" + window.location.host + "/api/ws");
      socket.onopen = () => {
        setConnected(true);
        void client.invalidateQueries();
      };
      socket.onmessage = ({ data }) => {
        try {
          const { type } = JSON.parse(data);
          if (type === "hazards.updated") void client.invalidateQueries({ queryKey: ["hazards"] });
          else if (type !== "heartbeat") void client.invalidateQueries();
        }
        catch { /* ignore malformed events */ }
      };
      socket.onclose = () => {
        setConnected(false);
        if (!stopped) timer = setTimeout(connect, 3500);
      };
    }
    connect();
    return () => { stopped = true; clearTimeout(timer); socket?.close(); setConnected(false); };
  }, [client, enabled]);
  return connected;
}

function useAction() {
  const client = useQueryClient();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function act(task: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await task();
      void client.invalidateQueries();
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : "The operation failed.");
      return false;
    } finally { setBusy(false); }
  }
  return { busy, error, act };
}

function Workspace() {
  const pathname = usePathname();
  const router = useRouter();
  const client = useQueryClient();
  const session = useQuery({
    queryKey: ["account"],
    queryFn: async () => {
      try { return await api<Account>("/auth/me"); }
      catch (error) { if (error instanceof ApiError && error.status === 401) return null; throw error; }
    },
    refetchInterval: 60000,
  });
  const user = session.data;
  const signedIn = !!user;
  const live = useLive(signedIn);
  const incidentsQuery = useQuery({ queryKey: ["incidents"], queryFn: () => api<Incident[]>("/incident"), enabled: signedIn, refetchInterval: 30000 });
  const teamsQuery = useQuery({ queryKey: ["teams"], queryFn: () => api<Team[]>("/resources"), enabled: signedIn, refetchInterval: 30000 });
  const config = useQuery({ queryKey: ["config"], queryFn: () => api<{ demo: boolean }>("/config"), enabled: signedIn });
  const incidents = incidentsQuery.data || [];
  const teams = teamsQuery.data || [];
  const { act: accountAction, error: accountError, busy: accountBusy } = useAction();
  if (session.isPending) return <div className="screen-center" role="status">Loading ResQAI…</div>;
  if (!user && session.isError) return <div className="screen-center"><div className="panel login-form">
    <h1>Console unavailable</h1><p>{session.error.message}</p><Button onClick={() => session.refetch()}>Try again</Button>
  </div></div>;
  const accountPage = pathname === "/register" || pathname === "/login";
  if (!user) return <div className="screen-center"><AccountForm key={pathname} register={pathname === "/register"}
    onAuthenticated={account => {
      client.removeQueries({ predicate: query => query.queryKey[0] !== "account" });
      client.setQueryData(["account"], account);
      if (accountPage) router.replace(account.role === "citizen" ? "/incidents" : "/");
    }} /></div>;

  const route = pathname.split("/").filter(Boolean);
  const section = accountPage ? undefined : route[0];
  const canOperate = user.role === "admin" || user.role === "operator";
  const titles: Record<string, [string, string]> = {
    incidents: ["Incidents", "Review reported incidents and track response status."],
    map: ["Live map", "View incident locations and the latest reported team positions."],
    reports: ["Executive reports", "Review assessments and response recommendations."],
    resources: ["Response teams", "Track availability and update team positions."],
    admin: ["Administration", "Manage console access, teams, and activity history."],
  };
  let [title, subtitle] = section && titles[section] || ["Emergency operations", "Monitor incidents and coordinate response teams."];
  let content = <Dashboard incidents={incidents} teams={teams} />;
  if (section === "incidents" && route[1] === "new") {
    [title, subtitle] = ["Report an incident", "Enter the reported conditions and incident location."];
    content = <IncidentForm onCreated={id => { void client.invalidateQueries(); router.push("/incidents/" + id); }} />;
  } else if (section === "incidents" && route[1]) {
    [title, subtitle] = [incidentId(Number(route[1])), "Incident assessment and response tracking."];
    content = /^\d+$/.test(route[1]) ? <IncidentDetail id={Number(route[1])} teams={teams} user={user} /> : <p>Incident not found.</p>;
  } else if (section === "incidents") {
    content = <FilteredIncidentTable title="Incident queue" incidents={incidents} showSimulation={user.role !== "citizen"} />;
  } else if (section === "map") {
    content = <FilteredLiveMap incidents={incidents} teams={teams} showSimulation={user.role !== "citizen"} />;
  } else if (section === "reports") {
    content = <IncidentTable title="Assessed incidents" incidents={incidents.filter(item => item.score !== null)} searchable />;
  } else if (section === "resources") {
    content = user.role === "citizen" ? <p>Team access requires a staff account.</p> : <TeamList teams={teams} editable={canOperate} />;
  } else if (section === "admin") {
    content = user.role === "admin" ? <Admin incidents={incidents} /> : <p>Administrator access is required.</p>;
  } else if (section) {
    [title, subtitle] = ["Page unavailable", "Choose a section from the navigation."];
    content = <Link href="/" className="text-link">Return to overview</Link>;
  }
  return <div className="shell">
    <aside className="sidebar">
      <Link className="brand" href="/"><span className="brand-mark"><Siren size={23} /></span><span><strong>ResQ<span>AI</span></strong><small>OPERATIONS CONSOLE</small></span></Link>
      <div className="nav-label">WORKSPACE</div>
      <nav aria-label="Main navigation">{navigation.filter(item => (item.href !== "/admin" || user.role === "admin") &&
        (item.href !== "/resources" || user.role !== "citizen")).map(({ href, label, icon: Icon }) => {
        const active = href === (section ? "/" + section : "/");
        return <Link className={active ? "active" : ""} aria-current={active ? "page" : undefined} key={href} href={href}><Icon size={18} />{label}</Link>;
      })}</nav>
      <div className="sidebar-bottom">
        {config.data?.demo && <div className="demo-note"><Activity size={16} /> Simulation environment</div>}
        <div className="profile"><span className="avatar">{user.email.slice(0, 2).toUpperCase()}</span>
          <span className="identity"><strong>{user.email}</strong><small>{user.role}</small></span>
          <button aria-label="Sign out" title="Sign out" disabled={accountBusy} onClick={async () => {
            if (await accountAction(() => api("/auth/logout", { method: "POST" }))) {
              client.clear();
              client.setQueryData(["account"], null);
              router.replace("/login");
            }
          }}><LogOut size={16} /></button>
        </div>
      </div>
    </aside>
    <div className="workspace">
      <header className="topbar"><div><RadioTower size={17} /><span>Operations</span><ChevronRight size={13} /><strong>{section ? titles[section]?.[0] || "Workspace" : "Overview"}</strong></div>
        <span className={"live " + (live ? "online" : "")}><i />{live ? "Live updates" : "Polling updates"}</span></header>
      <main>
        <div className="page-head"><div><h1>{title}</h1><p>{subtitle}</p></div><div className="actions">
          {!section && canOperate && config.data?.demo && <Simulator />}
          {route[1] !== "new" && <Button asChild variant="primary"><Link href="/incidents/new"><Plus size={17} /> Report incident</Link></Button>}
        </div></div>
        {(accountError || incidentsQuery.isError || teamsQuery.isError) && <p className="error" role="alert">
          {accountError || incidentsQuery.error?.message || teamsQuery.error?.message}</p>}
        {incidentsQuery.isPending ? <p role="status">Loading incident records…</p> : content}
      </main>
    </div>
  </div>;
}

function Simulator() {
  const [open, setOpen] = useState(false);
  const { busy, error, act } = useAction();
  const router = useRouter();
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    await act(async () => {
      const result = await api<Incident[]>("/simulate", json("POST", { category: form.get("category"), count: Number(form.get("count")) }));
      setOpen(false);
      router.push("/incidents/" + result[0].id);
    });
  }
  return <div className="simulator"><Button onClick={() => setOpen(!open)} aria-expanded={open}><Activity size={16} /> Run simulation</Button>
    {open && <form className="panel simulator-pop" onSubmit={submit}>
      <Field label="Scenario"><select name="category">
        {INCIDENT_TYPES.map(type => <option key={type}>{type}</option>)}
      </select></Field>
      <Field label="Incident count"><input name="count" type="number" min={1} max={10} defaultValue={1} required /></Field>
      {error && <p className="error" role="alert">{error}</p>}
      <Button className="primary" disabled={busy}>{busy ? "Running agents…" : "Create simulation"}</Button>
    </form>}</div>;
}

function IncidentDetail({ id, teams, user }: { id: number; teams: Team[]; user: Account }) {
  const router = useRouter();
  const query = useQuery({ queryKey: ["incident", id], queryFn: () => api<Detail>("/incident/" + id), refetchInterval: 30000 });
  const { act, busy, error } = useAction();
  const [teamId, setTeamId] = useState("");
  if (query.isPending) return <p role="status">Loading incident…</p>;
  if (!query.data) return <p className="error" role="alert">{query.error?.message}</p>;
  const item = query.data;
  const operate = user.role === "admin" || user.role === "operator";
  const assigned = teams.find(team => item.assignments.some(value => !value.released && value.team_id === team.id));
  const newTeam = teams.find(team => team.id === Number(teamId) && team.status === "Available");
  const report = item.report;
  return <>
    <Link className="text-link" href="/incidents"><ArrowLeft size={16} /> Back to incidents</Link>
    {error && <p className="error" role="alert">{error}</p>}
    <div className="dashboard-grid detail-grid">
      <section className="panel">
        <header className="panel-head"><div><h2>{item.title}</h2><p>{item.location} · {item.reported_category ? "Reported as " + item.reported_category : item.category}</p></div><Badge value={item.severity} /></header>
        <div className="panel-body"><div className="actions"><Badge value={item.status} />{item.source === "simulation" && <span className="tag">Simulation</span>}</div>
          <p className="description">{item.description}</p>
          <p>{item.people} people affected · {item.injuries} reported injuries</p>
          <p>{item.latitude.toFixed(5)}, {item.longitude.toFixed(5)}</p>
          {!!item.images.length && <div className="photos">{item.images.map(image => <a key={image}
            href={"/api/incident/" + item.id + "/images/" + image} target="_blank" rel="noreferrer">
            {/* Authenticated image paths are served directly by the API. */}
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={"/api/incident/" + item.id + "/images/" + image} alt="Incident photo" /></a>)}</div>}
        </div>
        <Map incidents={[item]} teams={assigned ? [assigned] : newTeam ? [newTeam] : []}
          route={assigned || newTeam ? { from: (assigned || newTeam)!, to: item } : undefined} compact />
      </section>
      <section className="panel">
        <header className="panel-head"><div><h2>Response actions</h2><p>Review and assign teams</p></div></header>
        <div className="panel-body stack">
          {operate && <Button className="primary" disabled={busy} onClick={() => act(() => api("/analyze/" + id, { method: "POST" }))}>
            <Activity size={17} />{busy ? "Working…" : item.report ? "Run analysis again" : "Run analysis"}</Button>}
          {operate && item.status !== "Resolved" && <form className="stack" onSubmit={event => {
            event.preventDefault();
            void act(async () => { await api("/allocate/" + id, json("POST", { team_id: Number(teamId) })); setTeamId(""); });
          }}><Field label="Available teams"><select value={teamId} onChange={event => setTeamId(event.target.value)} required>
            <option value="">Choose team</option>{teams.filter(team => team.status === "Available").map(team =>
              <option key={team.id} value={team.id}>{team.name}{report?.resources.includes(team.kind) ? " · recommended" : ""}</option>)}</select></Field>
            <Button disabled={busy || !newTeam}>Confirm assignment</Button>
            <Button type="button" disabled={busy} onClick={() => act(() => api("/incident/" + id, json("PUT", { status: "Resolved" })))}>
              Mark resolved</Button>
          </form>}
          <div><h3>Assignments</h3>{item.assignments.length ? item.assignments.map(entry =>
            <p key={entry.id}>{entry.team} · {entry.released ? "Released" : "Assigned"}</p>) : <p>No teams assigned.</p>}</div>
          {user.role === "admin" && <Button className="danger" disabled={busy} onClick={async () => {
            if (window.confirm("Permanently delete this incident and its evidence?") &&
              await act(() => api("/incident/" + id, { method: "DELETE" }))) router.push("/incidents");
          }}>Delete incident</Button>}
        </div>
      </section>
    </div>
    <section className="panel report-panel">
      <header className="panel-head"><div><h2>Executive report</h2><p>{report ? "Assessment source · " + report.provider : "Awaiting analysis"}</p></div>
        {report && <Button onClick={() => window.print()}><FileText size={16} /> Print report</Button>}</header>
      {report && <div className="panel-body report-grid">
        <div><h3>{report.summary}</h3><ol>{report.plan.map(step => <li key={step}>{step}</li>)}</ol>
          <h3>Suggested resources</h3><p>{report.resources.join(" · ") || "Operator review required"}</p>
          {report.observation && <><h3>Model observations</h3><p>{report.observation.evidence}</p>
            <p>Visible damage {report.observation.visible_damage} · Visible people estimate {report.observation.visible_people_estimate ?? "Unknown"}</p>
            <p>{report.observation.recommended_review}</p></>}
        </div>
        <div><h3>Severity factors</h3><dl>{Object.entries(report.factors).map(([factor, points]) =>
          <div key={factor}><dt>{factor}</dt><dd>{points} pts</dd></div>)}</dl>
          <h3>Agent execution</h3><dl>{item.agents.map(agent => <div key={agent.id}><dt>{agent.node.replaceAll("_", " ")}</dt>
            <dd>{agent.duration_ms} ms</dd></div>)}</dl></div>
      </div>}
    </section>
  </>;
}

function TeamList({ teams, editable }: { teams: Team[]; editable: boolean }) {
  const [chosen, setChosen] = useState(0);
  const team = teams.find(item => item.id === chosen);
  const { act, busy, error } = useAction();
  return <section className="panel"><header className="panel-head"><div><h2>Team roster</h2><p>{teams.length} response teams</p></div></header>
    <div className="table-scroll"><table><thead><tr><th>Team</th><th>Type</th><th>Status</th><th>Position</th>{editable && <th>Actions</th>}</tr></thead>
      <tbody>{teams.map(item => <tr key={item.id}><td><strong>{item.name}</strong></td><td>{item.kind}</td><td><Badge value={item.status} /></td>
        <td>{item.latitude.toFixed(4)}, {item.longitude.toFixed(4)}</td>{editable && <td><Button onClick={() => setChosen(item.id)}>Update</Button></td>}</tr>)}</tbody></table></div>
    {team && <form className="panel-body form-grid" key={team.id} onSubmit={async event => {
      event.preventDefault();
      const data = Object.fromEntries(new FormData(event.currentTarget));
      if (await act(() => api("/resources/" + team.id, json("PUT", { ...data, latitude: Number(data.latitude), longitude: Number(data.longitude) })))) setChosen(0);
    }}>
      <Field label="Latitude"><input name="latitude" type="number" step="any" min={-90} max={90} required defaultValue={team.latitude} /></Field>
      <Field label="Longitude"><input name="longitude" type="number" step="any" min={-180} max={180} required defaultValue={team.longitude} /></Field>
      <Field label="Team status"><select name="status" defaultValue={team.status}>{(team.status === "Assigned" ? ["Assigned"] : ["Available", "Offline"])
        .map(status => <option key={status}>{status}</option>)}</select></Field>
      <div className="actions"><Button disabled={busy} className="primary">Save team</Button>
        <Button type="button" onClick={() => setChosen(0)}>Cancel</Button></div>
      {error && <p className="error wide" role="alert">{error}</p>}
    </form>}
    {!teams.length && <p className="empty">No response teams registered.</p>}
  </section>;
}

function useFilteredIncidents(filterPath: string | null) {
  return useQuery({
    queryKey: ["incidents", filterPath],
    queryFn: () => api<Incident[]>(filterPath ?? "/incident"),
    enabled: filterPath !== null,
    refetchInterval: 30000,
  });
}

function incidentFilterPath(source: IncidentSource | "", type: IncidentType | "") {
  const params = new URLSearchParams();
  if (source) params.set("source", source);
  if (type) params.set("incident_type", type);
  return params.size > 0 ? "/incident?" + params : null;
}

function IncidentSourceSelect({ value, onChange }: {
  value: IncidentSource | "";
  onChange: (source: IncidentSource | "") => void;
}) {
  return <select aria-label="Incident source" value={value}
    onChange={event => onChange(event.target.value as IncidentSource | "")}>
    <option value="">All incident sources</option>
    <option value="submitted">Submitted reports only</option>
    <option value="simulation">Simulations only</option>
  </select>;
}

function IncidentTypeSelect({ value, onChange, simulationOnly = false }: {
  value: IncidentType | "";
  onChange: (type: IncidentType | "") => void;
  simulationOnly?: boolean;
}) {
  return <select aria-label={simulationOnly ? "Simulation type" : "Incident type"} value={value}
    onChange={event => onChange(event.target.value as IncidentType | "")}>
    <option value="">{simulationOnly ? "All simulation types" : "All incident types"}</option>
    {INCIDENT_TYPES.map(type => <option key={type}>{type}</option>)}
  </select>;
}

function FilteredLiveMap({ incidents, teams, showSimulation }: {
  incidents: Incident[];
  teams: Team[];
  showSimulation: boolean;
}) {
  const [source, setSource] = useState<IncidentSource | "">("");
  const [type, setType] = useState<IncidentType | "">("");
  const [showHazards, setShowHazards] = useState(true);
  const monitor = useHazardSnapshot();
  const snapshot = monitor.data;
  const hazards = useMemo<MapHazard[]>(() => {
    if (!snapshot || snapshot.mode === "off" || monitor.isError) return [];
    return snapshot.feeds.flatMap(feed => feed.signals
      .filter(signal => new Date(signal.expires_at).getTime() > Date.now())
      .map(signal => ({ ...signal, feed: feed.label, stale: feed.status === "stale", exercise: snapshot.mode === "exercise" })));
  }, [snapshot, monitor.isError]);
  const visibleHazards = showHazards ? hazards : [];
  const activeSource = showSimulation ? source : "";
  const filterPath = incidentFilterPath(activeSource, type);
  const filtered = useFilteredIncidents(filterPath);
  const visibleIncidents = filterPath ? filtered.data || [] : incidents;
  const recordType = activeSource === "simulation" ? "simulation"
    : activeSource === "submitted" ? "submitted report" : "incident";
  return <section className="panel map-panel">
    <header className="panel-head">
      <div className="filters">
        {showSimulation && <IncidentSourceSelect value={activeSource} onChange={setSource} />}
        <IncidentTypeSelect value={type} onChange={setType} />
      </div>
      {filterPath && (filtered.isError
        ? <p className="error" role="alert">{filtered.error.message}</p>
        : <p role="status">{filtered.isPending ? "Loading " + recordType + "s…"
          : visibleIncidents.length === 0 ? "No matching " + recordType + "s."
          : visibleIncidents.length + " " + recordType + (visibleIncidents.length === 1 ? " shown" : "s shown")}</p>)}
    </header>
    <div className="map-overlay-controls">
      <label className="map-layer-toggle"><input type="checkbox" checked={showHazards}
        onChange={event => setShowHazards(event.target.checked)} /> Detected hazards</label>
      {showHazards && <span role="status">
        {monitor.isError ? "Hazard monitoring status unavailable."
          : monitor.isPending ? "Checking hazard feeds…"
          : snapshot?.mode === "off" ? "Automatic monitoring is off."
          : hazards.length ? hazards.length + (hazards.length === 1 ? " signal" : " signals") + (snapshot?.mode === "exercise" ? " · Exercise mode" : "")
          : snapshot?.feeds.some(feed => feed.status === "waiting") ? "Checking hazard feeds…"
          : snapshot?.feeds.some(feed => feed.status === "current") ? "No active signals in the checked feeds."
          : "No hazard feed could be verified."}
      </span>}
    </div>
    <Map incidents={visibleIncidents} teams={filterPath ? [] : teams} hazards={visibleHazards} fitKey={filterPath ?? ""} />
    <MapLegend showTeams={!filterPath} showHazards={showHazards} showIncidentSources />
  </section>;
}

function FilteredIncidentTable({ title, incidents, showSource = false, showSimulation = true }: {
  title: string;
  incidents: Incident[];
  showSource?: boolean;
  showSimulation?: boolean;
}) {
  const [source, setSource] = useState<IncidentSource | "">("");
  const [type, setType] = useState<IncidentType | "">("");
  const activeSource = showSimulation ? source : "";
  const filterPath = incidentFilterPath(activeSource, type);
  const filteredIncidents = useFilteredIncidents(filterPath);
  return <IncidentTable title={title} searchable showSource={showSource}
    incidents={filterPath ? filteredIncidents.data || [] : incidents}
      filters={<>
        {showSimulation && <IncidentSourceSelect value={activeSource} onChange={nextSource => {
          setSource(nextSource);
          if (showSource && nextSource !== "simulation") setType("");
        }} />}
        <IncidentTypeSelect value={type} simulationOnly={showSource} onChange={nextType => {
          setType(nextType);
          if (nextType && showSource) setSource("simulation");
        }} />
      </>}
      feedback={filterPath && (filteredIncidents.isError
        ? <p className="error" role="alert">{filteredIncidents.error.message}</p>
        : filteredIncidents.isPending && <p className="empty" role="status">Loading incidents…</p>)} />;
}

function Admin({ incidents }: { incidents: Incident[] }) {
  const accounts = useQuery({ queryKey: ["users"], queryFn: () => api<Account[]>("/users") });
  const audit = useQuery({ queryKey: ["audit"], queryFn: () => api<Audit[]>("/audit") });
  const { act, busy, error } = useAction();
  return <>
    {(error || accounts.isError || audit.isError) && <p className="error" role="alert">{error || accounts.error?.message || audit.error?.message}</p>}
    <FilteredIncidentTable title="Incident history" incidents={incidents} showSource />
    <div className="dashboard-grid">
      <form className="panel form-panel" onSubmit={async event => {
        event.preventDefault();
        const form = event.currentTarget;
        const data = Object.fromEntries(new FormData(form));
        if (await act(() => api("/users", json("POST", data)))) form.reset();
      }}>
        <h2>Create account</h2>
        <Field label="Account email"><input name="email" type="email" required /></Field>
        <Field label="Initial password"><input name="password" type="password" minLength={12} autoComplete="new-password" required /></Field>
        <Field label="Account role"><select name="role"><option value="citizen">Citizen</option><option value="operator">Operator</option>
          <option value="medical">Medical team</option><option value="admin">Administrator</option></select></Field>
        <Button className="primary" disabled={busy}>Create account</Button>
      </form>
      <form className="panel form-panel" onSubmit={async event => {
        event.preventDefault();
        const form = event.currentTarget;
        const data = new FormData(form);
        const params = new URLSearchParams({ name: String(data.get("name")), kind: String(data.get("kind")) });
        if (await act(() => api("/resources?" + params, json("POST", { status: "Available",
          latitude: Number(data.get("latitude")), longitude: Number(data.get("longitude")) })))) form.reset();
      }}>
        <h2>Register response team</h2>
        <Field label="Team name"><input name="name" required minLength={2} maxLength={100} /></Field>
        <Field label="Resource type"><select name="kind">{["Ambulance", "Fire Truck", "Medical Team", "Rescue Team"].map(kind => <option key={kind}>{kind}</option>)}</select></Field>
        <div className="form-grid"><Field label="Latitude"><input name="latitude" required type="number" step="any" min={-90} max={90} /></Field>
          <Field label="Longitude"><input name="longitude" required type="number" step="any" min={-180} max={180} /></Field></div>
        <Button className="primary" disabled={busy}>Register team</Button>
      </form>
    </div>
    <section className="panel"><header className="panel-head"><h2>Accounts</h2></header>
      <div className="table-scroll"><table><thead><tr><th>Email</th><th>Role</th></tr></thead><tbody>{accounts.data?.map(account =>
        <tr key={account.id}><td>{account.email}</td><td>{account.role}</td></tr>)}</tbody></table></div></section>
    <section className="panel"><header className="panel-head"><h2>Recent activity</h2></header>
      <div className="table-scroll"><table><thead><tr><th>Action</th><th>Actor</th><th>Incident</th><th>Time</th></tr></thead>
        <tbody>{audit.data?.map(entry => <tr key={entry.id}><td>{entry.action}</td><td>{entry.actor_id}</td>
          <td>{entry.incident_id ? incidentId(entry.incident_id) : "—"}</td><td>{new Date(entry.created_at).toLocaleString()}</td></tr>)}</tbody></table></div></section>
  </>;
}
