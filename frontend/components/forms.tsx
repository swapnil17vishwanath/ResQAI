"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { LocateFixed } from "lucide-react";
import { api, INCIDENT_TYPES, json, type Account, type Incident } from "../lib/api";
import { Button, Field } from "./ui";

export function IncidentForm({ onCreated }: { onCreated: (id: number) => void }) {
  const [coords, setCoords] = useState({ latitude: "", longitude: "" });
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [savedId, setSavedId] = useState<number | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setNote("");
    try {
      const file = form.get("image");
      if (file instanceof File && file.size > 5 * 1024 * 1024) throw new Error("Choose an image smaller than 5 MB.");
      let id = savedId;
      if (!id) {
        const incident = await api<Incident>("/incident", json("POST", {
          title: form.get("title"), location: form.get("location"), description: form.get("description"),
          reported_category: form.get("reported_category") || null,
          latitude: Number(coords.latitude), longitude: Number(coords.longitude),
          ...Object.fromEntries(["people", "injuries", "location_risk", "weather", "damage"].map(key => [key, Number(form.get(key))])),
        }));
        id = incident.id;
        setSavedId(id);
      }
      if (file instanceof File && file.size) {
        const body = new FormData();
        body.append("image", file);
        await api("/incident/" + id + "/images", { method: "POST", body });
      }
      onCreated(id);
    } catch (error) {
      setNote(error instanceof Error ? error.message : "Reporting failed.");
    } finally { setBusy(false); }
  }

  function locate() {
    if (!navigator.geolocation) { setNote("Location services are unavailable."); return; }
    navigator.geolocation.getCurrentPosition(
      ({ coords: position }) => { setCoords({ latitude: position.latitude.toFixed(6), longitude: position.longitude.toFixed(6) }); setNote(""); },
      () => setNote("Location could not be read. Enter coordinates manually."),
      { timeout: 10000 });
  }

  return <form className="panel form-panel" onSubmit={submit}>
    {savedId === null ? <fieldset disabled={busy}>
      <legend>Incident information</legend>
      <div className="form-grid">
        <Field label="Title"><input name="title" required minLength={3} maxLength={120} /></Field>
        <Field label="Location name"><input name="location" required minLength={2} maxLength={160} /></Field>
        <Field label="Incident type (optional)"><select name="reported_category">
          <option value="">Not specified</option>
          {INCIDENT_TYPES.map(type => <option key={type}>{type}</option>)}
        </select></Field>
        <div className="wide"><Field label="Description"><textarea name="description" required minLength={10} maxLength={4000} rows={4} /></Field></div>
        <Field label="Latitude"><input type="number" step="any" min={-90} max={90} required value={coords.latitude}
          onChange={event => setCoords({ ...coords, latitude: event.target.value })} /></Field>
        <Field label="Longitude"><input type="number" step="any" min={-180} max={180} required value={coords.longitude}
          onChange={event => setCoords({ ...coords, longitude: event.target.value })} /></Field>
        <div className="wide"><Button type="button" onClick={locate}><LocateFixed size={16} /> Use my location</Button></div>
        <Field label="People affected"><input name="people" type="number" min={0} max={1000000} defaultValue={0} required /></Field>
        <Field label="Reported injuries"><input name="injuries" type="number" min={0} max={1000000} defaultValue={0} required /></Field>
        {Object.entries({ location_risk: "Location risk", weather: "Weather impact", damage: "Infrastructure damage" }).map(([key, label]) =>
          <Field key={key} label={label + " (0–5)"}><input name={key} type="number" min={0} max={5} defaultValue={0} required /></Field>)}
      </div>
    </fieldset> : <p role="status">Incident saved. Retry the photo upload or open the incident.</p>}
    <Field label="Photo · optional · JPEG, PNG or WebP"><input name="image" type="file" accept="image/jpeg,image/png,image/webp" disabled={busy} /></Field>
    {note && <p className="error" role="alert">{note}</p>}
    <div className="actions"><Button type="submit" className="primary" disabled={busy}>{busy ? "Saving…" : savedId ? "Retry photo upload" : "Submit incident"}</Button>
      {savedId && <Button type="button" onClick={() => onCreated(savedId)}>Open incident</Button>}</div>
  </form>;
}

export function AccountForm({ register, onAuthenticated }: {
  register: boolean;
  onAuthenticated: (account: Account) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const action = register ? "Create account" : "Sign in";
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const password = values.get("password");
    if (register && password !== values.get("confirmation")) {
      setError("The passwords do not match.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const account = await api<Account>(register ? "/auth/register" : "/auth/login",
        json("POST", { email: values.get("email"), password }));
      onAuthenticated(account);
    }
    catch (err) { setError(err instanceof Error ? err.message : "The request could not be completed."); }
    finally { setBusy(false); }
  }
  return <form className="panel login-form" onSubmit={submit}>
    <span className="brand-mark"><LocateFixed size={24} /></span>
    <h1>{register ? "Create a citizen account" : "Sign in to ResQAI"}</h1>
    <p>{register ? "Submit incidents and track the reports you make." : "Access the disaster response console."}</p>
    <Field label="Email"><input name="email" type="email" maxLength={254} autoComplete="username" required /></Field>
    <Field label={register ? "Password (at least 12 characters)" : "Password"}>
      <input name="password" type="password" minLength={register ? 12 : 8} maxLength={128}
        autoComplete={register ? "new-password" : "current-password"} required /></Field>
    {register && <Field label="Confirm password"><input name="confirmation" type="password"
      minLength={12} maxLength={128} autoComplete="new-password" required /></Field>}
    {error && <p className="error" role="alert">{error}</p>}
    <Button className="primary" disabled={busy}>{busy ? (register ? "Creating account…" : "Signing in…") : action}</Button>
    <p className="account-switch">
      {register ? "Already have an account? " : "New to ResQAI? "}
      <Link className="text-link" href={register ? "/login" : "/register"}>{register ? "Sign in" : "Create account"}</Link>
    </p>
    {register && <p className="account-help">For staff access, contact your ResQAI administrator.</p>}
  </form>;
}
