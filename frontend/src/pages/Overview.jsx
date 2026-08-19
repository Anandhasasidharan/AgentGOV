import { Link } from "react-router-dom";
import { AlertTriangle, Bot, FileSearch, Activity } from "lucide-react";
import { api, RISK_GLOSS } from "../api";
import { useApi } from "../hooks";
import { ErrorState, LoadingState, RiskBadge, scoreToTier } from "../components";

const RISK_GLOSS_LOOKUP = (score) =>
  RISK_GLOSS[scoreToTier(score)] ?? RISK_GLOSS.none;

export default function Overview() {
  const dash = useApi(api.dashboard);
  const risk = useApi(api.riskSummary);

  if (dash.loading || risk.loading)
    return <LoadingState label="Loading control plane overview…" />;
  if (dash.error) return <ErrorState message={dash.error.message} onRetry={dash.reload} />;
  if (risk.error) return <ErrorState message={risk.error.message} onRetry={risk.reload} />;

  const d = dash.data;
  const scores = risk.data?.scores ?? [];

  const cards = [
    {
      label: "Agents registered",
      value: d.total_agents ?? 0,
      icon: Bot,
      to: "/agents",
      gloss: "Every AI agent the control plane tracks. Agents become governable once they have an AI BOM.",
    },
    {
      label: "High risk",
      value: d.risk_breakdown?.high ?? 0,
      icon: AlertTriangle,
      to: "/agents",
      tone: "bad",
      gloss: "Agents that could cause serious harm. The strictest controls apply and sensitive actions need human approval.",
    },
    {
      label: "Open drift events",
      value: d.drift_events?.open ?? 0,
      icon: Activity,
      to: "/drift",
      tone: "warn",
      gloss: "Detected differences between what an agent's BOM declares and what it actually does. Review them before trusting the agent.",
    },
    {
      label: "Reports available",
      value: (d.reports_available ?? []).length,
      icon: FileSearch,
      to: "/reports",
      gloss: "Ready-to-download governance documents (PDF, JSON, CSV) you can hand to auditors or regulators.",
    },
  ];

  return (
    <div>
      <h1>Overview</h1>
      <p className="page-sub">
        The current state of your AI agents, their risk, and their compliance —
        at a glance.
      </p>

      <div className="card-grid">
        {cards.map(({ label, value, icon: Icon, to, tone, gloss }) => (
          <div className="card" key={label}>
            <div className="card-label row">
              <Icon size={14} color="var(--text-faint)" />
              {label}
            </div>
            <Link to={to}>
              <div
                className={`card-value${tone ? "" : " small"}`}
                style={tone ? { color: `var(--${tone})` } : undefined}
              >
                {value}
              </div>
            </Link>
            <span className="gloss">{gloss}</span>
          </div>
        ))}
      </div>

      <h2 className="section-title">Risk by agent</h2>
      <div className="card">
        {scores.length === 0 ? (
          <p className="gloss" style={{ margin: 0 }}>
            No agents have a risk score yet.{" "}
            <Link to="/agents">Register an agent</Link> and generate its AI BOM
            to see its risk profile here.
          </p>
        ) : (
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr>
                  <th>Agent</th>
                  <th>Overall risk</th>
                  <th>What it means</th>
                </tr>
              </thead>
              <tbody>
                {scores.map((s) => (
                  <tr key={s.agent_id}>
                    <td>
                      <Link to={`/agents/${s.agent_id}`}>
                        <strong>{s.agent_name || s.agent_id}</strong>
                      </Link>
                    </td>
                    <td>
                      <RiskBadge tier={s.overall_risk} />
                    </td>
                    <td className="gloss" style={{ margin: 0 }}>
                      {RISK_GLOSS_LOOKUP(s.overall_risk)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}