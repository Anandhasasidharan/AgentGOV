import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Plus } from "lucide-react";
import { api } from "../api";
import { useApi } from "../hooks";
import {
  ErrorState,
  LoadingState,
  EmptyState,
  fmtDate,
} from "../components";

const TOOL_PRESETS = {
  web_search: "web_search",
  shell_execute: "shell_execute",
  file_read: "file_read",
  data_query: "data_query",
  email_send: "email_send",
};

const TOOL_PERMS = ["read", "write", "execute"];

export default function Agents() {
  const { data, loading, error, reload } = useApi(api.listAgents);
  const [showCreate, setShowCreate] = useState(false);
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState({
    name: "",
    description: "",
    framework: "generic",
    tools: [],
  });
  const [formError, setFormError] = useState(null);
  const navigate = useNavigate();

  async function create(e) {
    e.preventDefault();
    setFormError(null);
    setCreating(true);
    try {
      const created = await api.createAgent({
        name: form.name.trim(),
        description: form.description.trim(),
        framework: form.framework.trim() || null,
        tool_bindings: form.tools.map((t) => ({
          name: t,
          permissions: t === "shell_execute" ? ["read", "write", "execute"] : ["read"],
        })),
      });
      reload();
      setShowCreate(false);
      navigate(`/agents/${created.id}`);
    } catch (err) {
      setFormError(err.message);
    } finally {
      setCreating(false);
    }
  }

  if (loading) return <LoadingState label="Loading agents…" />;
  if (error) return <ErrorState message={error.message} onRetry={reload} />;

  const agents = data ?? [];

  return (
    <div>
      <div className="row between">
        <div>
          <h1>Agents</h1>
          <p className="page-sub">
            Every AI agent in your estate. Open an agent to see its AI BOM,
            risk profile, and policy decisions.
          </p>
        </div>
        <button className="btn primary" onClick={() => setShowCreate((v) => !v)}>
          <Plus size={15} />
          Register agent
        </button>
      </div>

      {showCreate && (
        <div className="card" style={{ marginBottom: 16 }}>
          <h2>Register a new agent</h2>
          <form onSubmit={create} style={{ display: "grid", gap: 12 }}>
            <div>
              <label className="card-label" htmlFor="agent-name">
                Name
              </label>
              <input
                id="agent-name"
                required
                style={inputStyle}
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="e.g. Research Assistant"
              />
            </div>
            <div>
              <label className="card-label" htmlFor="agent-desc">
                Description
              </label>
              <textarea
                id="agent-desc"
                style={{ ...inputStyle, minHeight: 60, resize: "vertical" }}
                value={form.description}
                onChange={(e) =>
                  setForm({ ...form, description: e.target.value })
                }
                placeholder="What does this agent do?"
              />
            </div>
            <div>
              <label className="card-label" htmlFor="agent-framework">
                Framework
              </label>
              <input
                id="agent-framework"
                style={inputStyle}
                value={form.framework}
                onChange={(e) =>
                  setForm({ ...form, framework: e.target.value })
                }
                placeholder="e.g. LangGraph, AutoGen, CrewAI"
              />
            </div>
            <div>
              <span className="card-label">Capabilities (tools)</span>
              <div className="row" style={{ flexWrap: "wrap" }}>
                {Object.entries(TOOL_PRESETS).map(([k, v]) => (
                  <label key={k} className="chip" style={{ cursor: "pointer" }}>
                    <input
                      type="checkbox"
                      checked={form.tools.includes(v)}
                      onChange={(e) =>
                        setForm({
                          ...form,
                          tools: e.target.checked
                            ? [...form.tools, v]
                            : form.tools.filter((t) => t !== v),
                        })
                      }
                    />
                    {v}
                  </label>
                ))}
              </div>
              <span className="gloss">
                The tools an agent can call decide how risky it is. Agents that
                can execute shell commands or send email need tighter controls.
              </span>
            </div>
            {formError && (
              <p className="gloss" style={{ color: "var(--bad)" }}>
                {formError}
              </p>
            )}
            <div className="row">
              <button className="btn primary" disabled={creating}>
                {creating ? "Registering…" : "Register"}
              </button>
              <button
                type="button"
                className="btn"
                onClick={() => setShowCreate(false)}
              >
                Cancel
              </button>
            </div>
          </form>
        </div>
      )}

      {agents.length === 0 ? (
        <EmptyState
          title="No agents registered yet"
          hint="Register your first agent to start governing it — you'll then be able to generate its AI BOM, measure risk, and evaluate it against policy."
          action={
            <button className="btn primary" onClick={() => setShowCreate(true)}>
              <Plus size={15} /> Register agent
            </button>
          }
        />
      ) : (
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th>Agent</th>
                <th>Framework</th>
                <th>Description</th>
                <th>Capabilities</th>
                <th>Created</th>
              </tr>
            </thead>
            <tbody>
              {agents.map((a) => (
                <tr key={a.id}>
                  <td>
                    <Link to={`/agents/${a.id}`}>
                      <strong>{a.name}</strong>
                    </Link>
                  </td>
                  <td className="mono">{a.framework || "—"}</td>
                  <td style={{ maxWidth: 360 }}>{a.description || "—"}</td>
                  <td className="mono">
                    {(a.tool_bindings ?? []).map((t) => t.name).join(", ") ||
                      "none"}
                  </td>
                  <td>{fmtDate(a.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

const inputStyle = {
  width: "100%",
  background: "var(--surface-raised)",
  border: "1px solid var(--border-strong)",
  borderRadius: 6,
  color: "var(--text)",
  padding: "8px 10px",
  fontFamily: "var(--font-ui)",
  fontSize: 13,
};