import { useState } from "react";
import { Link } from "react-router-dom";
import { ShieldCheck, Filter } from "lucide-react";
import { api } from "../api";
import { useApi } from "../hooks";
import {
  ErrorState,
  LoadingState,
  EmptyState,
  DecisionBadge,
  fmtDate,
  truncate,
} from "../components";

const FILTERS = ["All", "Allowed", "Blocked"];

export default function Policies() {
  const { data, loading, error, reload } = useApi(api.listPolicies);
  const [filter, setFilter] = useState("All");

  if (loading) return <LoadingState label="Loading policy decisions…" />;
  if (error) return <ErrorState message={error.message} onRetry={reload} />;

  const policies = data ?? [];
  const shown = policies.filter((p) => {
    if (filter === "Allowed") return p.passed === true;
    if (filter === "Blocked") return p.passed !== true;
    return true;
  });

  return (
    <div>
      <h1>Policy decisions</h1>
      <p className="page-sub">
        Every decision the policy engine (OPA) has made about your agents.
        These form the audit trail: who was allowed to do what, when.
      </p>

      <div className="row" style={{ marginBottom: 16 }}>
        <Filter size={15} color="var(--text-faint)" />
        {FILTERS.map((f) => (
          <button
            key={f}
            className={`btn${filter === f ? " primary" : ""}`}
            style={{ padding: "5px 14px", fontSize: 12 }}
            onClick={() => setFilter(f)}
          >
            {f}
          </button>
        ))}
      </div>

      {shown.length === 0 ? (
        <EmptyState
          title={
            policies.length === 0
              ? "No policy decisions yet"
              : `No ${filter.toLowerCase()} decisions`
          }
          hint={
            policies.length === 0
              ? "Evaluations appear here automatically. Open an agent and run its policy evaluation to create the first decision."
              : "Try a different filter."
          }
        />
      ) : (
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th>Decision</th>
                <th>Agent</th>
                <th>Policy</th>
                <th>Detail</th>
                <th>Evaluated</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((p) => (
                <tr key={p.id}>
                  <td>
                    <DecisionBadge passed={p.passed} />
                  </td>
                  <td>
                    {p.agent_id ? (
                      <Link to={`/agents/${p.agent_id}`}>
                        <strong>{truncate(p.agent_id)}</strong>
                      </Link>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td>
                    <strong>{p.policy_name}</strong>
                  </td>
                  <td className="mono" style={{ maxWidth: 320 }}>
                    {p.detail || "—"}
                  </td>
                  <td>{fmtDate(p.evaluated_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}