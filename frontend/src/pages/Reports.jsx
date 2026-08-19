import { FileText, Download } from "lucide-react";
import { api } from "../api";
import { useApi } from "../hooks";
import { ErrorState, LoadingState, EmptyState } from "../components";

const FORMATS = [
  {
    format: "pdf",
    label: "PDF",
    gloss: "A formatted document, ready to file or send to an auditor.",
  },
  {
    format: "json",
    label: "JSON",
    gloss: "Machine-readable data, useful for automated pipelines.",
  },
  {
    format: "csv",
    label: "CSV",
    gloss: "Spreadsheet-friendly rows for analysis in Excel or similar.",
  },
];

export default function Reports() {
  const { data, loading, error, reload } = useApi(api.dashboard);

  if (loading) return <LoadingState label="Loading reports…" />;
  if (error) return <ErrorState message={error.message} onRetry={reload} />;

  const available = data?.reports_available ?? [];

  return (
    <div>
      <h1>Reports</h1>
      <p className="page-sub">
        Governance documents generated from your agents' BOMs and compliance
        assessments — exportable for auditors, regulators, and stakeholders.
      </p>

      {available.length === 0 ? (
        <EmptyState
          title="No reports available yet"
          hint="Reports become available once the system has data to report on — registered agents with AI BOMs and compliance assessments."
        />
      ) : (
        available.map((name) => (
          <div className="card" key={name}>
            <div className="row between">
              <div className="row">
                <FileText size={18} color="var(--accent)" />
                <div>
                  <h2 style={{ margin: 0, textTransform: "capitalize" }}>
                    {name}
                  </h2>
                  <span className="gloss" style={{ margin: 0 }}>
                    {name === "governance"
                      ? "A consolidated governance report covering your agent inventory, risk posture, and policy decisions."
                      : "A compliance report mapping each agent's evidence against the EU AI Act, NIST AI RMF, and ISO 42001 requirements."}
                  </span>
                </div>
              </div>
              <div className="row">
                {FORMATS.map(({ format, label, gloss }) => (
                  <a
                    key={format}
                    className="btn"
                    href={api.reportUrl(name, format)}
                    target="_blank"
                    rel="noreferrer"
                    title={gloss}
                  >
                    <Download size={13} /> {label}
                  </a>
                ))}
              </div>
            </div>
          </div>
        ))
      )}
    </div>
  );
}