const BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (res.status === 204) return null;
  const text = await res.text();
  let body = null;
  try {
    body = text ? JSON.parse(text) : null;
  } catch {
    body = text;
  }
  if (!res.ok) {
    const detail =
      body && typeof body.detail === "string"
        ? body.detail
        : body && typeof body.detail === "object"
          ? JSON.stringify(body.detail)
          : `HTTP ${res.status}`;
    throw new Error(detail);
  }
  return body;
}

export const api = {
  dashboard: () => request("/api/v1/dashboard"),
  health: () => request("/health"),
  riskSummary: () => request("/api/v1/risk/summary"),
  listAgents: () => request("/api/v1/agents"),
  getAgent: (id) => request(`/api/v1/agents/${id}`),
  createAgent: (payload) =>
    request("/api/v1/agents", { method: "POST", body: JSON.stringify(payload) }),
  deleteAgent: (id) => request(`/api/v1/agents/${id}`, { method: "DELETE" }),
  getAgentRisk: (id) => request(`/api/v1/agents/${id}/risk`),
  getAgentBom: (id) => request(`/api/v1/agents/${id}/bom`),
  getBomVersions: (id) => request(`/api/v1/agents/${id}/bom/versions`),
  getCompliance: (id) => request(`/api/v1/compliance/${id}`),
  generateCompliance: (id) =>
    request(`/api/v1/compliance/${id}/generate`, { method: "POST" }),
  listPolicies: () => request("/api/v1/policies"),
  evaluateAgent: (id, opts = {}) => {
    const params = new URLSearchParams();
    params.set("agent_id", id);
    if (opts.approved !== undefined) params.set("approved", String(opts.approved));
    if (opts.hasPrivacyReview !== undefined)
      params.set("has_privacy_review", String(opts.hasPrivacyReview));
    return request(`/api/v1/policies/evaluate?${params}`, { method: "POST" });
  },
  driftCheck: (agentId) =>
    request("/api/v1/drift/check", {
      method: "POST",
      body: JSON.stringify(agentId ? { agent_id: agentId } : {}),
    }),
  driftEvents: () => request("/api/v1/drift/events"),
  reportUrl: (name, format) =>
    `${BASE}/api/v1/reports/${name}?format=${format}`,
};

export const RISK_GLOSS = {
  high: "High risk — this agent could cause serious harm (e.g. data loss, external damage, or dangerous actions). Stronger controls are required before it runs.",
  medium: "Medium risk — the agent takes actions that are sensitive but bounded. It needs review and safeguards before deployment.",
  low: "Low risk — the agent only does safe, well-scoped work. Minimal controls are needed.",
  none: "No risk score yet — generate an AI BOM for this agent to unlock risk assessment.",
};

export const DECISION_GLOSS = {
  passed: "Allowed — the agent's actions and tools comply with the governing policy. It can proceed.",
  failed: "Blocked — the agent's planned actions or tools violate the governing policy. It must not proceed until fixed.",
  error: "Could not be evaluated — the check itself failed. Treat the agent as unverified until the error is resolved.",
};

export const TIER_GLOSS = {
  high: "High risk tier — the strictest controls apply, including human approval for sensitive actions.",
  medium: "Medium risk tier — standard controls apply; sensitive actions require review.",
  low: "Low risk tier — light controls apply; routine actions are allowed.",
};