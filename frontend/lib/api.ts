export type Account = { id: number; email: string; role: "citizen" | "medical" | "operator" | "admin" };
export type IncidentSource = "simulation" | "submitted";
export const INCIDENT_TYPES = ["Flood", "Fire", "Earthquake"] as const;
export type IncidentType = (typeof INCIDENT_TYPES)[number];
export type Report = { summary: string; factors: Record<string, number>; resources: string[]; plan: string[];
  provider: string; observation: { visible_damage: string; visible_people_estimate: number | null; evidence: string; recommended_review: string } | null };
export type Incident = {
  id: number; title: string; description: string; location: string; latitude: number; longitude: number;
  people: number; injuries: number; category: string; severity: string; status: string; score: number | null;
  reported_category: IncidentType | null;
  simulated: boolean; source: IncidentSource; created_at: string; responded_at: string | null;
};
export type Detail = Incident & {
  report: Report | null; images: number[];
  agents: { id: number; node: string; duration_ms: number; outcome: string }[];
  assignments: { id: number; team: string; team_id: number; released: boolean }[];
};
export type Team = { id: number; name: string; kind: string; status: string; latitude: number; longitude: number };
export type Audit = { id: number; action: string; actor_id: number; incident_id: number | null; created_at: string };

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (typeof init.body === "string") headers.set("Content-Type", "application/json");
  const response = await fetch("/api" + path, { ...init, headers, cache: "no-store" });
  if (response.status === 204) return undefined as T;
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    const detail = typeof data?.detail === "string" ? data.detail : Array.isArray(data?.detail)
      ? data.detail.map((entry: { loc: string[]; msg: string }) => entry.loc.at(-1) + " " + entry.msg).join(". ")
      : "The server could not complete this request.";
    throw new ApiError(response.status, detail);
  }
  return response.json();
}

export function json(method: string, value: object) {
  return { method, body: JSON.stringify(value) };
}
