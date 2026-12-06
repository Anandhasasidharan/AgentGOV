import { useEffect, useState } from "react";
import { Link, useParams, useNavigate } from "react-router-dom";
import { ArrowLeft, Trash2, RefreshCw, CheckCircle2 } from "lucide-react";
import { api } from "../api";
import { useApi } from "../hooks";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  RiskBadge,
  TierBadge,
  fmtDate,
  truncate,
} from "../components";

const TABS = ["Overview", "BOM", "Risk", "Policy"];

export default function AgentDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [tab, setTab] = useState("Overview");
  const [confirmDelete, setConfirmDelete] = useState(false);

  const agent = useApi(() => api.getAgent(id), [id]);
  const risk = useApi(() => api.getAgentRisk(id), [id]);
  const bom = useApi(() => api.getAgentBom(id), [id]);
  const versions = useApi(() => api.getBomVersions(id), [id]);
  const compliance = useApi(() => api.getCompliance(id), [id]);
  const policies = useApi(() => api.listPolicies(), []);
  const [evaluating, setEvaluating] = useState(false);
  const [evalResult, setEvalResult] = useState(null);
  const [evalError, setEvalError] = useState(null);

  const agentPolicies = (policies.data ?? []).filter(
    (p) => p.agent_id === id,
  );

  async function evaluate() {
    setEvaluating(true);
    setEvalError(null);
    setEvalResult(null);
    try {
      const r = await api.evaluateAgent(id);
      setEvalResult(r);
    } catch (e) {
      setEvalError(e.message);
    } finally {
      setEvaluating(false);
    }
  }

  async function remove() {
    try {
      await api.deleteAgent(id);
      navigate("/agents");
    } catch (e) {
      alert(`Delete failed: ${e.message}`);
    }
  }

  if (agent.loading) return <LoadingState label="Loading agent…" />;
  if (agent.error)
    return (
      <div>
        <p>
          <Link to="/agents">← Back to agents</Link>
        </p>
        <ErrorState message={agent.error.message} onRetry={agent.reload} />
      </div>
    );

  const a = agent.data;

  return (
    <div>
      <div className="detail-head">
        <div>
          <p style={{ margin: "0 0 8px" }}>
            <Link to="/agents">← All agents</Link>
          </p>
          <h1>{a.name}</h1>
          <p className="page-sub" style={{ margin: 0 }}>
            {a.description || "No description."} · registered{" "}
            {fmtDate(a.created_at)}
          </p>
        </div>
        {confirmDelete ? (
          <div className="row">
            <button className="btn danger" onClick={remove}>
              <Trash2 size={14} /> Confirm delete
            </button>
            <button className="btn" onClick={() => setConfirmDelete(false)}>
              Cancel
            </button>
          </div>
        ) : (
          <button className="btn danger" onClick={() => setConfirmDelete(true)}>
            <Trash2 size={14} /> Delete agent
          </button>
        )}
      </div>

      <div className="tabs" role="tablist">
        {TABS.map((t) => (
          <button
            key={t}
            role="tab"
            aria-selected={tab === t}
            className={`tab${tab === t ? " active" : ""}`}
            onClick={() => setTab(t)}
          >
            {t}
          </button>
        ))}
      </div>

      {tab === "Overview" && (
        <div className="card-grid">
          <div className="card">
            <div className="card-label">Agent</div>
            <div className="mono" style={{ wordBreak: "break-all" }}>
              {a.id}
            </div>
            <span className="gloss">
              The agent's unique identifier in the control plane.
            </span>
          </div>
          <div className="card">
            <div className="card-label">Framework</div>
            <div className="mono">{a.framework || "—"}</div>
            <span className="gloss">
              The agent framework the agent is built on, e.g. LangGraph or
              AutoGen.
            </span>
          </div>
          <div className="card">
            <div className="card-label">Capabilities</div>
            <div>
              {(a.tool_bindings ?? []).map((t) => (
                <span key={t.name} className="chip" style={{ marginRight: 6 }}>
                  {t.name}
                </span>
              ))}
              {(a.tool_bindings ?? []).length === 0 && (
                <span className="chip">no tools</span>
              )}
            </div>
            <span className="gloss">
              The tools this agent may call. Tools decide how risky the agent
              is — see the Risk tab for the score.
            </span>
          </div>
          <div className="card">
            <div className="card-label">AI BOM</div>
            <div>
              {bom.data ? (
                <span className="chip" style={{ color: "var(--good)" }}>
                  <CheckCircle2 size={12} /> Generated
                </span>
              ) : (
                <span className="chip">Not generated</span>
              )}
            </div>
            <span className="gloss">
              The AI BOM is the agent's "ingredients list" — the components,
              tools, and data it depends on. Without one, the agent can't be
              risk-assessed.
            </span>
          </div>
        </div>
      )}

      {tab === "BOM" && <BomTab bom={bom} versions={versions} id={id} />}

      {tab === "Risk" && <RiskTab risk={risk} id={id} />}

      {tab === "Policy" && (
        <PolicyTab
          agentPolicies={agentPolicies}
          evaluating={evaluating}
          evalResult={evalResult}
          evalError={evalError}
          onEvaluate={evaluate}
          policiesLoading={policies.loading}
        />
      )}
    </div>
  );
}

function BomTab({ bom, versions, id }) {
  const data = bom.data;
  const graph = data?.["@graph"];
  const elements = Array.isArray(graph) ? graph : [];

  const nameOf = (ref) => {
    const el = elements.find((e) => e.spdxId === ref);
    return el?.name || ref;
  };

  const packages = elements.filter((e) => e.type === "SoftwarePackage");
  const relationships = elements.filter(
    (e) => e.type === "Relationship",
  );

  return (
    <div>
      {bom.loading ? (
        <LoadingState label="Loading AI BOM…" />
      ) : bom.error && /AIBOM/i.test(bom.error.message) ? (
        <EmptyState
          title="No AI BOM for this agent yet"
          hint="The AI BOM is this agent's ingredient list. Generate it from the backend (POST /api/v1/agents/{id}/bom) and its components, risk, and compliance will appear here."
        />
      ) : bom.error ? (
        <div>
          <ErrorState message={bom.error.message} onRetry={bom.reload} />
        </div>
      ) : (
        <>
          <div className="card">
            <div className="row between">
              <div>
                <div className="card-label">AI BOM — SPDX 3.0.1</div>
                <div className="mono" style={{ wordBreak: "break-all" }}>
                  {data?.spdxId}
                </div>
              </div>
              <span className="chip">{packages.length} components</span>
            </div>
            <span className="gloss">
              An AI BOM (bill of materials) lists every ingredient this agent
              is built from — like a nutrition label for software. Regulators
              and auditors use it to verify what the agent really contains.
            </span>
          </div>
          <h2 className="section-title">Components</h2>
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr>
                  <th>Component</th>
                  <th>Type</th>
                  <th>Version</th>
                </tr>
              </thead>
              <tbody>
                {packages.map((p) => (
                  <tr key={p.spdxId}>
                    <td>
                      <strong>{p.name}</strong>
                    </td>
                    <td className="mono">
                      {p.primaryPurpose || p.type || "—"}
                    </td>
                    <td className="mono">{p.packageVersion || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {relationships.filter((r) => r.relationshipType === "usesTool")
            .length > 0 && (
            <>
              <h2 className="section-title">Tool usage</h2>
              <div className="table-wrap">
                <table className="data">
                  <thead>
                    <tr>
                      <th>Tool</th>
                      <th>Relationship</th>
                    </tr>
                  </thead>
                  <tbody>
                    {relationships
                      .filter((r) => r.relationshipType === "usesTool")
                      .map((r, i) => (
                        <tr key={i}>
                          <td>
                            <strong>
                              {(r.to ?? []).map(nameOf).join(", ") ||
                                nameOf(r.from)}
                            </strong>
                          </td>
                          <td className="mono">{r.relationshipType}</td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
          <h2 className="section-title">BOM versions</h2>
          {versions.loading ? (
            <LoadingState label="Loading versions…" />
          ) : versions.error ? (
            <ErrorState
              message={versions.error.message}
              onRetry={versions.reload}
            />
          ) : (versions.data ?? []).length === 0 ? (
            <EmptyState title="No version history yet" />
          ) : (
            <div className="table-wrap">
              <table className="data">
                <thead>
                  <tr>
                    <th>Version</th>
                    <th>Generated</th>
                    <th>Components</th>
                  </tr>
                </thead>
                <tbody>
                  {versions.data.map((v) => (
                    <tr key={v.id}>
                      <td className="mono">v{v.version}</td>
                      <td>{fmtDate(v.generated_at)}</td>
                      <td className="mono">
                        {v.cyclonedx_summary?.components ?? "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}

function RiskTab({ risk, id }) {
  const data = risk.data;
  const rows = [
    { label: "Identity", key: "identity_risk", gloss: "How risky the agent's identity and authentication posture is." },
    { label: "Tools", key: "tool_risk", gloss: "How risky the tools the agent can call are — shell access is riskier than search." },
    { label: "Data", key: "data_risk", gloss: "How sensitive the data the agent can touch is." },
    { label: "Model", key: "model_risk", gloss: "How risky the underlying model or system is." },
  ];
  return (
    <div>
      {risk.loading ? (
        <LoadingState label="Computing risk…" />
      ) : risk.error && /AIBOM/i.test(risk.error.message) ? (
        <EmptyState
          title="No risk score yet"
          hint="Risk is computed from the agent's AI BOM. Generate a BOM first (POST /api/v1/agents/{id}/bom), then this agent's risk profile will appear here."
        />
      ) : risk.error ? (
        <ErrorState message={risk.error.message} onRetry={risk.reload} />
      ) : (
        <>
          <div className="card">
            <div className="card-label">Overall risk</div>
            <div className="row">
              <span className="card-value small">
                <RiskBadge tier={data.overall} />
              </span>
            </div>
            <span className="gloss">
              The highest-risk dimension dominates the overall score: if any
              single area is high, the whole agent is high.
            </span>
          </div>
          <div className="table-wrap" style={{ marginTop: 16 }}>
            <table className="data">
              <thead>
                <tr>
                  <th>Dimension</th>
                  <th>Score</th>
                  <th>What it means</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.key}>
                    <td>
                      <strong>{r.label}</strong>
                    </td>
                    <td>
                      <RiskBadge tier={data[r.key]} />
                    </td>
                    <td className="gloss" style={{ margin: 0 }}>
                      {r.gloss}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

function PolicyTab({ agentPolicies, evaluating, evalResult, evalError, onEvaluate, policiesLoading }) {
  const r = evalResult;
  return (
    <div>
      <div className="card">
        <div className="row between">
          <div>
            <div className="card-label">Evaluate against policy</div>
            <p style={{ margin: "4px 0 0", color: "var(--text-dim)" }}>
              Runs this agent's declared capabilities through the governing
              policies (via OPA) to decide whether it may proceed.
            </p>
          </div>
          <button className="btn primary" disabled={evaluating} onClick={onEvaluate}>
            <RefreshCw size={14} /> {evaluating ? "Evaluating…" : "Run evaluation"}
          </button>
        </div>
      </div>

      {evalError && (
        <div className="card">
          <p style={{ color: "var(--bad)", margin: 0 }}>Evaluation failed: {evalError}</p>
        </div>
      )}

      {r && (
        <>
          <div className="card">
            <div className="card-label">Result</div>
            <div className="row" style={{ flexWrap: "wrap" }}>
              <TierBadge tier={r.risk_tier} />
              <span className="chip">
                BOM present: {r.bom_exists ? "yes" : "no"}
              </span>
              <span className="chip">
                OPA healthy: {r.opa_healthy ? "yes" : "no"}
              </span>
            </div>
          </div>
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr>
                  <th>Policy</th>
                  <th>Decision</th>
                  <th>Detail</th>
                </tr>
              </thead>
              <tbody>
                {(r.policies ?? []).map((p) => (
                  <tr key={p.id}>
                    <td>
                      <strong>{p.policy_name}</strong>
                      <span className="gloss">
                        {p.passed
                          ? "This policy is satisfied — no violations found."
                          : "This policy found violations — the agent must not proceed until they're fixed."}
                      </span>
                    </td>
                    <td>
                      <DecisionBadgeTile passed={p.passed} />
                    </td>
                    <td className="mono">{p.detail || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      <h2 className="section-title">Decision history</h2>
      {policiesLoading ? (
        <LoadingState label="Loading decisions…" />
      ) : agentPolicies.length === 0 ? (
        <EmptyState
          title="No decisions recorded yet"
          hint="Run an evaluation above and the decision will be stored here for the audit trail."
        />
      ) : (
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th>Policy</th>
                <th>Decision</th>
                <th>Detail</th>
                <th>Evaluated</th>
              </tr>
            </thead>
            <tbody>
              {agentPolicies.map((p) => (
                <tr key={p.id}>
                  <td>
                    <strong>{p.policy_name}</strong>
                  </td>
                  <td>
                    <DecisionBadgeTile passed={p.passed} />
                  </td>
                  <td className="mono">{p.detail || "—"}</td>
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

function DecisionBadgeTile({ passed }) {
  if (passed === true) return <span className="badge pass">Allowed</span>;
  return <span className="badge fail">Blocked</span>;
}
