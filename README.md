# AgentGov

Agent governance platform that generates real, standards-compliant AI Bills of Materials (AIBOMs) — **SPDX 3.0 AI Profile** for external/regulatory use, **CycloneDX ML-BOM v1.7** for internal CI/CD-generated inventory — with automated drift detection, agent-specific registry discovery, and compliance crosswalks against EU AI Act Annex IV, NIST AI RMF, and ISO 42001.

## What AgentGov does (for non-technical readers)

AI agents are increasingly doing real work in organizations: reviewing code, moving data, running searches, even sending email. The problem is that until now there was no standard way to answer two basic questions: **what is this agent actually built from, and is it safe to let it run?** AgentGov answers both.

- **AI BOMs — an "ingredients list" for agents.** Just like a nutrition label lists what is in food, AgentGov generates an AI BOM (Bill of Materials) for every agent: the models it uses, the tools it can call, the data it can touch, and how they fit together. These BOMs use the industry-standard SPDX and CycloneDX formats, so your existing procurement, audit, and supply-chain tooling can read them.
- **Agent inventory.** Every AI agent your organization runs is registered in one place — whether it was found by scanning your CI/CD pipelines, ingested from an agent card, or added by hand — with a full history of its versions.
- **Policy enforcement.** AgentGov checks each agent's BOM against your governance policies using Open Policy Agent (OPA). It can *block* an agent — for example, one that wants shell access while classified as high-risk — and it records every decision for the audit trail.
- **Drift detection.** Agents change over time. When an agent's actual configuration no longer matches its declared BOM (a new tool was added, a model was swapped), AgentGov flags the difference so the change can't silently go ungoverned.
- **Risk scoring.** Each agent gets a risk score across four dimensions — identity, tools, data, and model — so you can see at a glance which agents need the most oversight.
- **Compliance reports.** AgentGov maps each agent's evidence against the EU AI Act (Annex IV), the NIST AI Risk Management Framework, and ISO/IEC 42001, and exports ready-to-submit PDF/JSON/CSV reports for auditors and regulators.

**Who is this for?** Platform and security engineers who want guardrails around agents, and the compliance, risk, and audit people who need to *prove* the controls are working. The web dashboard (started with `npm run dev` in `frontend/` and pointed at a running backend at `http://localhost:8000`) surfaces all of the above — with plain-language explanations of every risk level and policy decision.

## Why not a bespoke schema?

A governance tool with its own inventory schema doesn't help an auditor or a procurement team — they need SPDX or CycloneDX, because that's what their own tooling reads. AgentGov generates real, standards-compliant AIBOMs, extended with agent-specific fields for tool bindings and delegation.

## Features

- **AIBOM Generator** — SPDX 3.0 AI Profile + CycloneDX ML-BOM v1.7 output from a canonical internal model
- **Agent Discovery** — CI/CD pipeline scan (cdxgen), A2A Agent Card ingestion, AgentIAM registry bridge
- **Drift Detection** — Flags config divergence from last recorded AIBOM (tool additions/removals, model swaps, version changes)
- **Risk Scoring** — Weighted scoring across identity, tool, data, and model risk dimensions, computed from AIBOM fields
- **Policy Engine** — OPA-based YAML/Rego policy evaluation against AIBOM fields
- **Compliance Crosswalk** — Maps AIBOM fields to EU AI Act Annex IV, NIST AI RMF, and ISO 42001
- **Governance Dashboard + Reports** — PDF/JSON/CSV export of AIBOM and compliance crosswalk

## Honesty: Automation Boundaries

**This is not fully automated end-to-end.** No AIBOM generator is in 2026 — provider-side model documentation still has to be merged with deployer-side use-case documentation, and that merge step currently needs a human.

| Pipeline Step | Automation Status | Notes |
|---|---|---|
| CI/CD pipeline scanning | ✅ Automated | cdxgen discovers models/datasets from pipeline artifacts |
| A2A Agent Card ingestion | ✅ Automated | Parses standard Agent Card format |
| SPDX/CycloneDX generation | ✅ Automated | From canonical internal model |
| Drift detection | ✅ Automated | Compares current config vs last BOM |
| Risk scoring | ✅ Automated | Computed from AIBOM fields |
| Policy evaluation | ✅ Automated | OPA rules against AIBOM data |
| Compliance crosswalk | ✅ Automated | Field mapping to regulatory frameworks |
| Provider/deployer doc merge | ❌ Needs human | Provider-side model cards still require manual reconciliation |
| Output interpretation | ⚠️ Semi-automated | Reports highlight gaps; review required before audit submission |

## Quick Start

### Docker (production stack — Postgres 17 + OPA + app)

Requires only Docker. The `migrate` service applies Alembic migrations before
the app serves traffic; the app also runs `alembic upgrade head` at startup.

```bash
docker compose up --build -d        # db (healthy) + migrate (one-shot) + opa + app
docker compose ps                   # all services healthy
curl -s http://localhost:8181/health    # -> {}            (OPA)
curl -s http://localhost:8000/health    # -> {"status":"ok",...}   (app)
docker compose exec db psql -U agentgov -d agentgov -c '\dt'          # AgentGov tables + alembic_version
docker compose exec db psql -U agentgov -d agentgov -c 'SELECT * FROM alembic_version;'
```

One end-to-end policy evaluation against the live stack:

```bash
# 1. Register an agent
AGENT=$(curl -s -X POST http://localhost:8000/api/v1/agents \
  -H "Content-Type: application/json" \
  -d '{"name":"MyAgent","version":"1.0.0","framework":"CrewAI",
       "description":"demo agent","tool_bindings":[{"name":"web_search","permissions":["read"]}]}')
AGENT_ID=$(echo "$AGENT" | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")

# 2. Generate its AIBOM (SPDX 3.0 + CycloneDX ML-BOM)
curl -s -X POST "http://localhost:8000/api/v1/agents/$AGENT_ID/bom"

# 3. Evaluate policy against real OPA
curl -s -X POST "http://localhost:8000/api/v1/policies/evaluate?agent_id=$AGENT_ID"
# -> {"risk_tier":"low","bom_exists":true,"violations":[],"policies":[{"passed":true,...}],"opa_healthy":true}
```

### Local dev (SQLite)

```bash
# Create a virtual environment
python3.12 -m venv .venv
source .venv/bin/activate

# Install
pip install -e ".[dev]"

# Run (tests use in-memory SQLite; the app itself uses ./agentgov.db)
uvicorn app.main:app --reload
```

Migrations are managed by Alembic (never `create_all` in production):

```bash
make migrate                    # .venv/bin/alembic -c app/alembic.ini upgrade head
.venv/bin/alembic -c app/alembic.ini revision --autogenerate -m "describe change"
```

### Web dashboard (React SPA)

The dashboard runs against the backend above (set `VITE_API_BASE_URL` if the
backend isn't on `http://localhost:8000`):

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173
```

## API

All endpoints are under `/api/v1`. Key routes:

| Method | Path | Description |
|---|---|---|
| POST | `/api/v1/agents` | Register an agent |
| GET | `/api/v1/agents` | List agents |
| POST | `/api/v1/agents/{id}/bom` | Generate AIBOM (SPDX + CycloneDX) |
| GET | `/api/v1/agents/{id}/bom?format=spdx` | Get latest SPDX AIBOM |
| GET | `/api/v1/agents/{id}/bom?format=cyclonedx` | Get latest CycloneDX AIBOM |
| POST | `/api/v1/discovery/scan` | CI/CD pipeline discovery |
| POST | `/api/v1/discovery/a2a` | Ingest A2A Agent Card |
| POST | `/api/v1/drift/check` | Check drift across agents |
| GET | `/api/v1/agents/{id}/risk` | Risk score for an agent |
| GET | `/api/v1/risk/summary` | Aggregate risk overview |
| POST | `/api/v1/policies/evaluate` | Evaluate policies |
| GET | `/api/v1/compliance/{id}` | Compliance crosswalk |
| GET | `/api/v1/reports/governance?format=pdf` | Governance report |
| GET | `/api/v1/dashboard` | Dashboard summary |

## Policy Semantics

`deny_shell_access` and `deny_sensitive_data_exposure` are **hard blocks**
on `allow` — any violation they report vetoes access regardless of risk
tier, approval status, or BOM freshness. This is an intentional product
decision (Stage 5, Aug 2026): these rules exist to catch specific
high-severity conditions (unreviewed sensitive-data use, shell access on
high-risk agents) that no combination of "the BOM is fresh" or "someone
clicked approve" should be able to override silently.

Violations are surfaced in the `/api/v1/policies/evaluate` response under
`violations` so a reviewer can see *why* access was denied; `passed` reflects
the final decision after the veto applies.

## Tech Stack

- **Backend**: FastAPI + SQLAlchemy (async) + Postgres
- **BOM formats**: SPDX 3.0 AI Profile, CycloneDX ML-BOM v1.7
- **Policy engine**: OPA (sidecar)
- **PDF**: WeasyPrint + Jinja2
- **Discovery**: cdxgen (subprocess/Docker)
- **Tests**: pytest + httpx

## Architecture

```
Agents (CI/CD scan, A2A Agent Card, or AgentIAM registry)
    |
    v
AIBOM Generator (SPDX 3.0 AI Profile + CycloneDX ML-BOM v1.7)
    |
    +---> Drift Detector
    +---> Risk Scoring Engine
    +---> Policy Engine (OPA)
    +---> Compliance Crosswalk (EU AI Act, NIST AI RMF, ISO 42001)
    |
    v
Governance Dashboard + Reports (PDF/JSON/CSV)
```

## License

MIT
