// The address bar's half of "where you are": #/projects/workflow/<step>, #/projects/catalog,
// #/library, #/prompts. A hash, so every relative asset URL and the server's 404s stay as they are.

export function formatRoute({ place, view, stage }) {
  if (place === "library") return "#/library";
  if (place === "prompts") return "#/prompts";
  if (view === "catalog") return "#/projects/catalog";
  return stage ? `#/projects/workflow/${stage}` : "#/projects/workflow";
}

// Null for a hash that names nothing known, so the caller falls back to resuming.
export function parseRoute(hash, stepNames) {
  const parts = String(hash || "").replace(/^#\/?/, "").split("/").filter(Boolean);
  if (parts[0] === "library" && parts.length === 1) return { place: "library", view: "workflow", stage: null };
  if (parts[0] === "prompts" && parts.length === 1) return { place: "prompts", view: "workflow", stage: null };
  if (parts[0] !== "projects") return null;
  if (parts[1] === "catalog" && parts.length === 2) return { place: "projects", view: "catalog", stage: null };
  if (parts[1] === "workflow" && parts.length <= 3) {
    if (parts.length === 2) return { place: "projects", view: "workflow", stage: null };
    return stepNames.includes(parts[2]) ? { place: "projects", view: "workflow", stage: parts[2] } : null;
  }
  return null;
}
