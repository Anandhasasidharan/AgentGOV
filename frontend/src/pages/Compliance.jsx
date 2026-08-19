import { useState } from "react";
import { Link } from "react-router-dom";
import { Scale, RefreshCw } from "lucide-react";
import { api } from "../api";
import { useApi } from "../hooks";
import {
  ErrorState,
  LoadingState,
  EmptyState,
  fmtDate,
  truncate,
} from "../components";

const FRAMEWORKS = [
  {
    key: "eu_ai_act",
    name: "EU AI Act",
    gloss:
      "The EU's regulation for artificial intelligence. High-risk systems must meet strict transparency, oversight, and documentation duties.",
  },
  {
    key: "nist_ai_rmf",
    name: "NIST AI RMF",
    gloss:
      "The US National Institute of Standards and Technology's framework for managing AI risk — a structured approach to govern, map, measure, and manage.",
  },
  {
    key: "iso_42001",
    name: "ISO/IEC 42001",
    gloss:
      "The international management-system standard for AI. It tells organizations how to run an AI management system responsibly.",
  },
];

export default function Compliance() {
  const { data: agents } = useApi(api.listAgents);
  const [selected, setSelected] = useState(null);
  const compliance = useApi(
    () => (selected ? api.getCompliance(selected) : Promise.resolve(null)),
    [selected],
  );
  const [regenerating, setRegenerating] = useState(false);

  const agentList = agents ?? [];

  return (
    <div>
      <h1>Compliance</h1>
      <p className="page-sub">
        How each agent measures up against the major AI governance
        frameworks. Reports are generated from the agent's AI BOM and risk
        profile.
      </p>

      {agentList.length === 0 ? (
        <EmptyState
          title="No agents to assess"
          hint="Register an agent and generate its AI BOM — then a compliance report can be produced for it here."
        />
      ) : (
        <div className="card">
          <div className="card-label">Select an agent</div>
          <div className="row" style={{ flexWrap: "wrap" }}>
            {agentList.map((a) => (
              <button
                key={a.id}
                className={`chip${selected === a.id ? "" : ""}`}
                style={{
                  cursor: "pointer",
                  ...(selected === a.id
                    ? { borderColor: "var(--accent)", color: "var(--accent)" }
                    : {}),
                }}
                onClick={() => setSelected(a.id)}
              >
                {a.name}
              </button>
            ))}
          </div>
        </div>
      )}

      {selected && compliance.loading && (
        <LoadingState label="Assessing compliance…" />
      )}
      {selected && compliance.error && /AIBOM/i.test(compliance.error.message) && (
        <EmptyState
          title="This agent has no AI BOM yet"
          hint="Compliance reports are generated from the agent's AI BOM. Generate one first (POST /api/v1/agents/{id}/bom), then select this agent again."
        />
      )}
      {selected && compliance.error && !/AIBOM/i.test(compliance.error.message) && (
        <ErrorState
          message={compliance.error.message}
          onRetry={compliance.reload}
        />
      )}
      {selected && compliance.data && (
        <ComplianceReport
          data={compliance.data}
          regenerating={regenerating}
          onRegenerate={async () => {
            setRegenerating(true);
            try {
              await api.generateCompliance(selected);
              compliance.reload();
            } finally {
              setRegenerating(false);
            }
          }}
        />
      )}
    </div>
  );
}

function ComplianceReport({ data, regenerating, onRegenerate }) {
  const pct = data.overall_compliance_pct ?? 0;
  const fillCls = pct >= 80 ? "good" : pct >= 50 ? "warn" : "bad";

  return (
    <>
      <div className="card" style={{ marginTop: 16 }}>
        <div className="row between">
          <div>
            <div className="card-label">Overall compliance</div>
            <div className="row" style={{ gap: 14 }}>
              <span className="card-value">{pct}%</span>
              <div className="progress-track" style={{ width: 220 }}>
                <div
                  className={`progress-fill ${fillCls}`}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
            <span className="gloss">
              How much of the assessed requirements this agent currently
              satisfies, across all three frameworks. Generated{" "}
              {fmtDate(data.generated_at)}.
            </span>
          </div>
          <button className="btn" disabled={regenerating} onClick={onRegenerate}>
            <RefreshCw size={14} /> {regenerating ? "Regenerating…" : "Regenerate"}
          </button>
        </div>
      </div>

      {FRAMEWORKS.map(({ key, name, gloss }) => {
        const reqs = data[key] ?? [];
        const passed = reqs.filter((r) => r.status === "present").length;
        return (
          <div className="card" key={key}>
            <div className="row between">
              <div>
                <h2>{name}</h2>
                <span className="gloss">{gloss}</span>
              </div>
              <span className="chip">
                {passed}/{reqs.length} satisfied
              </span>
            </div>
            {reqs.length === 0 ? (
              <p className="gloss" style={{ margin: "12px 0 0" }}>
                No requirements assessed yet for this framework.
              </p>
            ) : (
              <div className="table-wrap" style={{ marginTop: 12 }}>
                <table className="data">
                  <thead>
                    <tr>
                      <th>Requirement</th>
                      <th>Status</th>
                      <th>Evidence</th>
                    </tr>
                  </thead>
                  <tbody>
                    {reqs.map((r) => (
                      <tr key={r.requirement_id}>
                        <td>
                          <strong>{r.requirement_name}</strong>
                          <span className="gloss">
                            {r.requirement_id} · Evidence: {r.evidence_field} ={" "}
                            {r.evidence_value ?? "—"}
                          </span>
                        </td>
                        <td>
                          <span
                            className={`badge ${r.status === "present" ? "pass" : "fail"}`}
                          >
                            {r.status === "present" ? "Satisfied" : "Not satisfied"}
                          </span>
                        </td>
                        <td className="mono">{r.notes || "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        );
      })}
    </>
  );
}