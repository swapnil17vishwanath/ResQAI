export function elapsedMinutes(record) {
  if (!record.responded_at) return null;
  return Math.max(0, Math.round((Date.parse(record.responded_at) - Date.parse(record.created_at)) / 60000));
}

export function matchesIncident(record, search, severity) {
  const text = [record.title, record.location, record.reported_category, record.category, record.status,
    incidentId(record.id), "RQ-" + record.id].join(" ").toLowerCase();
  return (!severity || severity === record.severity) && text.includes(search.trim().toLowerCase());
}

export function incidentId(id) {
  return "RQ-" + String(id).padStart(4, "0");
}
