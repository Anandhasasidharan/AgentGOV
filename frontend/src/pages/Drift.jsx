import { useState } from "react";
import { Link } from "react-router-dom";
import { Activity, RefreshCw } from "lucide-react";
import { api } from "../api";
import { useApi } from "../hooks";
import {
  ErrorState,
  LoadingState,
  EmptyState,
  fmtDate,
  truncate,
} from "../components";

export default function Drift() {
  const events = useApi(api.driftEvents);
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState(null);
  const [results, setResults] = useState(null);

  async function checkAll() {
    setRunning(true);
    setRunError(null);
    try {
      const r = await api.driftCheck();
      setResults(r);
      events.reload();
    } catch (e) {
      setRunError(e.message);
    } finally {
      setRunning(false);
    }
  }

  const eventList = events.data ?? [];

  return (
    <div>
      <h1>Drift</h1>
      <p className="page-sub">
        Drift is when an agent no longer matches what its AI BOM says it is —
        e.g. it gained a tool or a data access that wasn't declared. Drifting
        agents can't be trusted to follow policy.
      </p>

      <div className="card">
        <div className="row between">
          <div>
            <div className="card-label">Drift check</div>
            <p style={{ margin: "4px 0 0", color: "var(--text-dim)" }}>
              Re-scans every agent's declared BOM against its actual state and
              records any differences found.
            </p>
          </div>
          <button
            className="btn primary"
            disabled={running}
            onClick={checkAll}
          >
            <RefreshCw size={14} /> {running ? "Scanning…" : "Run drift check"}
          </button>
        </div>
        {runError && (
          <p style={{ color: "var(--bad)", margin: "12px 0 0" }}>
            Check failed: {runError}
          </p>
        )}
      </div>

      {results && results.length > 0 && (
        <div className="card">
          <div className="card-label">Latest check — differences found</div>
          {(Array.isArray(results) ? results : [results]).map((r) => (
            <p key={r.agent_id} className="mono" style={{ margin: "6px 0" }}>
              {truncate(r.agent_id)}: {r.has_drift ? "drift detected" : "clean"}
            </p>
          ))}
        </div>
      )}

      <h2 className="section-title">Drift events</h2>
      {events.loading ? (
        <LoadingState label="Loading drift events…" />
      ) : events.error ? (
        <ErrorState message={events.error.message} onRetry={events.reload} />
      ) : eventList.length === 0 ? (
        <EmptyState
          title="No drift detected"
          hint={
            <>
              Every agent currently matches its declared BOM. Run a drift check
              after you change an agent's capabilities to keep the record
              honest.{" "}
              {eventList.length === 0 && (
                <Link to="/agents">Open an agent</Link>
              )}
            </>
          }
        />
      ) : (
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th>Agent</th>
                <th>Change</th>
                <th>Detected</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {eventList.map((e) => (
                <tr key={e.id}>
                  <td>
                    <Link to={`/agents/${e.agent_id}`}>
                      <strong>{truncate(e.agent_id)}</strong>
                    </Link>
                  </td>
                  <td>
                    {(e.changes ?? []).map((c, i) => (
                      <div key={i} className="mono" style={{ marginBottom: 4 }}>
                        {c.field}: <span style={{ color: "var(--bad)" }}>{c.old_value}</span>
                        {" → "}
                        <span style={{ color: "var(--good)" }}>{c.new_value}</span>
                      </div>
                    ))}
                  </td>
                  <td>{fmtDate(e.detected_at)}</td>
                  <td>
                    <span
                      className={`badge ${e.acknowledged ? "info" : "warn"}`}
                    >
                      {e.acknowledged ? "Acknowledged" : "Open"}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}