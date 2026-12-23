# AgentGOV

AgentGOV is an AI agent governance application. Register agents, generate versioned AI Bills of Materials (AI BOMs), check configuration drift, score declared risk, and record policy decisions from [Open Policy Agent](https://www.openpolicyagent.org/). A React dashboard displays the inventory, BOMs, risk scores, decisions, and governance reports.

## OWASP Top 10 for Agentic Applications (2026)

This project addresses selected risks from the [OWASP Top 10 for Agentic Applications 2026](https://genai.owasp.org/top-10-for-agentic-applications-2026/). The mapping describes scoped controls and assessment capabilities, not OWASP certification or complete prevention.

| OWASP risk | Coverage type | Project capability and evidence |
| --- | --- | --- |
| [ASI03: Identity and Privilege Abuse](https://genai.owasp.org/agentic-applications-2026/asi03-identity-and-privilege-abuse/) | Supporting control | Declared identity and permission risk plus recorded OPA policy decisions support least-privilege review. [Policy evaluation API](app/api/policies.py). |
| [ASI04: Agentic Supply Chain Vulnerabilities](https://genai.owasp.org/agentic-applications-2026/asi04-agentic-supply-chain-vulnerabilities/) | Governance / assessment | Versioned SPDX and CycloneDX AI BOMs inventory declared agent components and tool bindings; [BOM generation](app/api/bom.py) and [drift checks](app/api/drift.py) support review of changes. |
| [ASI10: Rogue Agents](https://genai.owasp.org/agentic-applications-2026/asi10-rogue-agents/) | Supporting control | Configuration drift and recorded policy decisions provide oversight signals for investigation of agents operating outside their declared configuration. [Drift API](app/api/drift.py). |

**Scope and limitations:** BOMs reflect supplied metadata rather than independent artifact attestation. Policy results must be enforced by the calling system; drift is not proof of compromise and this does not verify an entire supply chain.

## What it does

| Feature | Behavior |
| --- | --- |
| Agent inventory | Register agents through the dashboard or API and import A2A Agent Cards through the API. AgentIAM and cdxgen discovery require additional configuration. |
| AI BOMs | Generate and retrieve versioned SPDX 3.0.1 JSON-LD and CycloneDX 1.7 JSON from registered agent metadata and declared tool permissions. |
| Risk and drift | Score identity, tool, data, and model risk from the BOM. Compare recorded agent configuration with the latest BOM and log differences such as tool additions or removals. |
| Policy evaluation | Run Rego rules against declared agent data and store the decision. A calling application must use that decision to enforce access at runtime. |
| Compliance and reporting | Map available fields to EU AI Act Annex IV, NIST AI RMF, and ISO/IEC 42001. Export governance and compliance reports as PDF, JSON, or CSV for review. |

The BOM reflects data supplied to AgentGOV. Verify provider-side model and dataset details against the original evidence. The compliance crosswalk helps reviewers find evidence and gaps.

## Run locally

Run these commands from the repository root in Linux or WSL. You need Docker, Python 3.12, `uv`, and Node.js 22.12 or later in the 22.x line, or a newer supported LTS version. PDF generation requires Pango and Cairo. On Ubuntu, the relevant packages are `libpango-1.0-0`, `libpangocairo-1.0-0`, and `libcairo2`.

Start PostgreSQL and OPA. The published ports are restricted to localhost.

```bash
docker run -d --name agentgov-local-db \
  -p 127.0.0.1:5433:5432 \
  -e POSTGRES_USER=agentgov -e POSTGRES_PASSWORD=agentgov \
  -e POSTGRES_DB=agentgov \
  -v agentgov-local-pgdata:/var/lib/postgresql/data postgres:17-alpine

docker run -d --name agentgov-local-opa \
  -p 127.0.0.1:8181:8181 \
  --mount "type=bind,source=$PWD/policies,target=/policies,readonly" \
  openpolicyagent/opa:1.19.1 run --server --addr=0.0.0.0:8181 /policies

docker exec agentgov-local-db pg_isready -U agentgov -d agentgov
curl -fsS http://localhost:8181/health
```

Once both services are ready, install and start the API. Alembic applies the PostgreSQL schema on startup. The explicit `psycopg2` driver matches the installed migration dependency. The test suite uses SQLite in memory, while the application startup migrations require PostgreSQL.

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r pyproject.toml --extra dev

export AGENTGOV_DATABASE_URL=postgresql+asyncpg://agentgov:agentgov@127.0.0.1:5433/agentgov
export AGENTGOV_DATABASE_URL_SYNC=postgresql+psycopg2://agentgov:agentgov@127.0.0.1:5433/agentgov
export AGENTGOV_OPA_HOST=127.0.0.1
export AGENTGOV_OPA_PORT=8181

.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

In another terminal, start the dashboard.

```bash
cd frontend
npm ci
VITE_API_BASE_URL=http://localhost:8001 npm run dev -- --host 127.0.0.1 --port 5173
```

Open the [dashboard](http://localhost:5173/) or [interactive API docs](http://localhost:8001/docs). This development setup uses local credentials and serves the API on loopback.

## Try a complete workflow

This records a sample agent, generates both BOM formats, evaluates policy, and downloads a report. The policy response includes `opa_healthy` and the recorded decision. Open the sample agent in the dashboard to inspect its BOM and risk score.

```bash
API=http://localhost:8001
curl -fsS "$API/health"

AGENT_ID=$(
  curl -fsS -X POST "$API/api/v1/agents" \
    -H 'Content-Type: application/json' \
    -d '{"name":"Documentation Agent","version":"1.0.0","framework":"CrewAI","tool_bindings":[{"name":"document_lookup","permissions":["read"]}]}' |
    python3 -c 'import json, sys; print(json.load(sys.stdin)["id"])'
)

curl -fsS -X POST "$API/api/v1/agents/$AGENT_ID/bom"
curl -fsS "$API/api/v1/agents/$AGENT_ID/bom?format=cyclonedx"
curl -fsS -X POST "$API/api/v1/policies/evaluate?agent_id=$AGENT_ID"
curl -fsS "$API/api/v1/compliance/$AGENT_ID"
curl -fsS "$API/api/v1/reports/governance?format=pdf" -o governance.pdf
```

## Verify the application

With OPA running, run the backend suite and build the dashboard.

```bash
AGENTGOV_OPA_HOST=127.0.0.1 AGENTGOV_OPA_PORT=8181 .venv/bin/python -m pytest -q
npm --prefix frontend run build
```

The backend suite covers registration, BOM generation and versioning, drift, risk, policy evaluation, compliance mapping, and export. Live testing with PostgreSQL and OPA also verified allow and deny decisions, drift after a tool change, and PDF and CSV exports.

## Project layout

- [`app/`](app/) contains the FastAPI routes, SQLAlchemy models, Alembic migrations, governance services, and tests.
- [`frontend/`](frontend/) contains the React dashboard.
- [`policies/`](policies/) contains the Rego rules OPA evaluates.

## License

MIT
