import { TIER_GLOSS, RISK_GLOSS, DECISION_GLOSS } from "./api";

export function scoreToTier(score) {
  if (score == null) return "none";
  if (typeof score === "string") return score.toLowerCase();
  if (score >= 0.7) return "high";
  if (score >= 0.4) return "medium";
  return "low";
}

export function RiskBadge({ tier, withGloss = false }) {
  const t = scoreToTier(tier);
  return (
    <span>
      <span className={`badge ${t === "none" ? "info" : t}`}>
        {t === "none"
          ? "No score"
          : typeof tier === "number"
            ? `${t} (${Math.round(tier * 100)}%)`
            : t}
      </span>
      {withGloss && <span className="gloss">{RISK_GLOSS[t]}</span>}
    </span>
  );
}

export function TierBadge({ tier }) {
  const t = String(tier).toLowerCase();
  return (
    <span>
      <span className={`badge-tile ${t}`}>{t} tier</span>
      <span className="gloss">{TIER_GLOSS[t]}</span>
    </span>
  );
}

export function DecisionBadge({ passed, withGloss = false }) {
  let cls = "fail";
  let label = "Blocked";
  if (passed === true) {
    cls = "pass";
    label = "Allowed";
  } else if (passed === "error" || passed == null) {
    cls = "info";
    label = "Check failed";
  }
  return (
    <span>
      <span className={`badge ${cls}`}>{label}</span>
      {withGloss && (
        <span className="gloss">
          {passed === true
            ? DECISION_GLOSS.passed
            : passed === "error" || passed == null
              ? DECISION_GLOSS.error
              : DECISION_GLOSS.failed}
        </span>
      )}
    </span>
  );
}

export function LoadingState({ label = "Loading…" }) {
  return (
    <div className="state-block">
      <span className="spinner" role="status" aria-label={label} />
      <span className="title">{label}</span>
    </div>
  );
}

export function ErrorState({ message, onRetry }) {
  return (
    <div className="state-block" role="alert">
      <span className="title">Couldn't reach the control plane</span>
      <span className="hint mono">{message || "Unknown error"}</span>
      {onRetry && (
        <button className="btn" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title, hint, action }) {
  return (
    <div className="state-block">
      <span className="title">{title}</span>
      {hint && <span className="hint">{hint}</span>}
      {action}
    </div>
  );
}

export function Gloss({ children }) {
  return <span className="gloss">{children}</span>;
}

export function fmtDate(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString();
}

export function truncate(s, n = 26) {
  if (!s) return "—";
  return s.length > n ? `${s.slice(0, n)}…` : s;
}