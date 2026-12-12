import { elapsedMinutes, incidentId, matchesIncident } from "../../lib/format.mjs";

const incident = {
  id: 42, title: "River flooding", location: "Pune", severity: "High", category: "Flood", status: "Reported",
  created_at: "2026-01-01T01:00:00Z", responded_at: null,
};

test("filters by location, case-insensitive title, severity, and display ID", () => {
  expect(incidentId(42)).toBe("RQ-0042");
  expect(matchesIncident(incident, " Pune ", "High")).toBe(true);
  expect(matchesIncident(incident, "RIVER", "")).toBe(true);
  expect(matchesIncident(incident, "rq-0042", "")).toBe(true);
  expect(matchesIncident(incident, "Pune", "Low")).toBe(false);
  expect(matchesIncident(incident, "Mumbai", "")).toBe(false);
});

test("measures response time and handles missing or out-of-order timestamps", () => {
  expect(elapsedMinutes(incident)).toBeNull();
  expect(elapsedMinutes({ ...incident, responded_at: "2026-01-01T01:08:20Z" })).toBe(8);
  expect(elapsedMinutes({ ...incident, responded_at: "2026-01-01T00:40:00Z" })).toBe(0);
});
