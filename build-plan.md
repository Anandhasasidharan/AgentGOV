# AgentGov — Granular Build Plan

## Architecture Blueprint

### Directory Structure

```
agentgov/
├── pyproject.toml
├── Dockerfile
├── docker-compose.yml          # FastAPI + Postgres + OPA
├── alembic.ini
├── app/
│   ├── main.py
│   ├── config.py
│   ├── database.py
│   ├── models/                  # SQLAlchemy
│   │   ├── agent.py
│   │   ├── bom_record.py
│   │   ├── drift_event.py
│   │   └── policy_result.py
│   ├── schemas/                 # Pydantic (canonical internal model)
│   │   ├── agent.py
│   │   ├── bom.py               # Internal model + SPDX & CycloneDX converters
│   │   ├── drift.py
│   │   └── compliance.py
│   ├── api/                     # FastAPI routers
│   │   ├── agents.py
│   │   ├── bom.py
│   │   ├── discovery.py
│   │   ├── drift.py
│   │   ├── policies.py
│   │   ├── compliance.py
│   │   └── reports.py
│   ├── services/
│   │   ├── bom_generator.py     # SPDX 3.0 + CycloneDX 1.7 output
│   │   ├── discovery.py         # cdxgen subprocess + A2A ingestion
│   │   ├── drift_detector.py
│   │   ├── risk_scorer.py
│   │   ├── policy_engine.py     # opa-python-client
│   │   ├── compliance.py        # Crosswalk from AIBOM fields
│   │   └── reporting.py         # WeasyPrint PDF + JSON/CSV
│   ├── templates/
│   │   └── reports/
│   │       ├── governance_report.html
│   │       └── compliance_crosswalk.html
│   └── tests/
├── alembic/
├── policies/                    # OPA Rego files
│   ├── aibom_policies.rego
│   └── risk_scoring.rego
└── scripts/
    └── seed_data.py
```

### Key Technical Decisions

| Decision | Choice | Rationale |
|---|---|---|
| **Canonical internal model** | Custom Pydantic model with converters to SPDX & CycloneDX | Both libs have gaps (spdx-tools AI profile experimental; cyclonedx-python-lib lacks modelCard). Building a canonical model + two converters gives us control. |
| **SPDX output** | Manual JSON-LD construction via dict templates, validated with `spdx3-validate` | `spdx-tools` SPDX 3.0 AI support is experimental. We can adopt it later when stable. |
| **CycloneDX output** | `cyclonedx-python-lib` for base BOM, manual `modelCard` construction for ML fields | Lib supports v1.7 output but not `modelCard` struct yet. We add that via dict merge. |
| **Discovery** | Call `cdxgen` via subprocess (or Docker container) | It's Node.js, not Python. Docker container for cdxgen is cleanest. |
| **Policy engine** | OPA sidecar container + `opa-python-client` async client | Matches the build plan spec. OPA runs in docker-compose alongside FastAPI + Postgres. |
| **PDF reports** | Jinja2 HTML + WeasyPrint | Mature, stable, no JS browser dependency. |
| **Risk scoring** | Python function, not OPA | Risk scoring is math/weighted-sum, not policy logic. Keep it in Python, feed results to OPA for policy evaluation. |

### Canonical Internal Model

```
AIBOMRecord:
  agent_id, agent_name, agent_version
  framework (CrewAI/LangGraph/AutoGen/MCP)
  tool_bindings[]  (name, description, permissions)
  delegation_relationships[] (parent_agent, child_agent)

  model:
    name, version, type (transformer/llm/etc)
    download_location, supplier
    licenses (concluded + declared)
    hyperparameters{}
    metrics{}
    training_info, preprocessing[]
    limitations, explainability
    energy_consumption
    safety_risk_assessment
    autonomy_type
    use_sensitive_personal_information
    standard_compliance[]
    domain
    model_card (full structured metadata)

  datasets[]:
    name, version, type, dataset_type
    download_location
    sensitive_data[], anonymization
    known_bias, intended_use
    data_governance, classification
    compositional_data[] (percentage splits)

  discovery_source: (manual/ci_cd/a2a/agentiam)
  last_discovered_at, last_verified_at
```

### API Contract

```
POST   /api/v1/agents                           # Register agent
GET    /api/v1/agents                            # List agents (filterable)
GET    /api/v1/agents/{id}                       # Get agent detail
PUT    /api/v1/agents/{id}                       # Update agent
DELETE /api/v1/agents/{id}                       # Remove agent

POST   /api/v1/agents/{id}/bom                   # Generate AIBOM (triggers both formats)
GET    /api/v1/agents/{id}/bom?format=spdx       # Get latest SPDX AIBOM
GET    /api/v1/agents/{id}/bom?format=cyclonedx  # Get latest CycloneDX AIBOM
GET    /api/v1/agents/{id}/bom/versions          # List all AIBOM versions for agent

POST   /api/v1/discovery/scan                    # Trigger CI/CD pipeline discovery
POST   /api/v1/discovery/a2a                     # Ingest A2A Agent Card
POST   /api/v1/discovery/agentiam                # Ingest from AgentIAM registry

POST   /api/v1/drift/check                       # Trigger drift check for all agents
GET    /api/v1/drift/events                      # List drift events
GET    /api/v1/drift/events/{id}                 # Get drift event detail

POST   /api/v1/policies/evaluate                 # Evaluate policies (input agent_id)
GET    /api/v1/policies                          # List policies
POST   /api/v1/policies                          # Create/upload policy
PUT    /api/v1/policies/{id}                     # Update policy

GET    /api/v1/compliance/{agent_id}             # Get compliance crosswalk
POST   /api/v1/compliance/{agent_id}/generate    # (Re)generate crosswalk

GET    /api/v1/reports/governance                # Full governance report (PDF/JSON/CSV)
GET    /api/v1/reports/compliance                # Compliance crosswalk report
GET    /api/v1/dashboard                         # Dashboard summary data

GET    /api/v1/agents/{id}/risk                  # Risk score for an agent
GET    /api/v1/risk/summary                      # Aggregate risk overview
```

## Ticket-Level Breakdown

### Week 1 — AIBOM Generator Core

| Ticket | Description | Files | Dependencies |
|--------|-------------|-------|-------------|
| **1.1** Scaffold project | FastAPI app, config, docker-compose (FastAPI + Postgres + OPA), pyproject.toml, Alembic init | `main.py`, `config.py`, `docker-compose.yml`, `pyproject.toml`, `alembic/` | None |
| **1.2** Canonical internal model | Pydantic schemas for Agent, AIBOMRecord (model + datasets), tool_bindings, delegation | `schemas/bom.py`, `schemas/agent.py` | 1.1 |
| **1.3** SQLAlchemy models | DB models for agents, bom_records (storing JSON of both formats), drift_events | `models/agent.py`, `models/bom_record.py`, `models/drift_event.py` | 1.2 |
| **1.4** SPDX 3.0 AI Profile serializer | Build `to_spdx()` converter from canonical model to SPDX JSON-LD dict | `services/bom_generator.py` (SPDX section) | 1.2 |
| **1.5** CycloneDX ML-BOM v1.7 serializer | Build `to_cyclonedx()` converter using cyclonedx-python-lib + modelCard | `services/bom_generator.py` (CycloneDX section) | 1.2 |
| **1.6** Agent CRUD API + BOM generation | POST/GET agents, POST generate BOM in both formats | `api/agents.py`, `api/bom.py` | 1.3, 1.4, 1.5 |
| **1.7** Validation tests | Validate SPDX output, CycloneDX output, unit tests | `tests/test_bom_generator.py` | 1.4, 1.5 |

### Week 2 — Agent Extensions + Discovery

| Ticket | Description | Files |
|--------|-------------|-------|
| **2.1** Agent-specific schema extensions | Framework, delegation, tool_bindings | `schemas/bom.py` (extend) |
| **2.2** CI/CD pipeline discovery | cdxgen via Docker subprocess | `services/discovery.py` |
| **2.3** A2A Agent Card ingestion | Parse A2A JSON | `services/discovery.py` |
| **2.4** AgentIAM registry bridge | Pull from AgentIAM endpoint | `services/discovery.py` |
| **2.5** Discovery API endpoints | POST /discovery/* | `api/discovery.py` |
| **2.6** CLI seed script | Sample agents for demo | `scripts/seed_data.py` |

### Week 3 — Drift Detection + Risk Scoring

| Ticket | Description | Files |
|--------|-------------|-------|
| **3.1** Drift detection engine | Compare config vs last AIBOM | `services/drift_detector.py` |
| **3.2** Drift API | POST/GET drift endpoints | `api/drift.py` |
| **3.3** Risk scoring engine | Weighted scoring from AIBOM fields | `services/risk_scorer.py` |
| **3.4** Risk API endpoints | GET risk scores | `api/agents.py` (extend) |
| **3.5** Drift + risk tests | Integration tests | `tests/test_drift.py`, `tests/test_risk.py` |

### Week 4 — Policy Engine + Compliance Crosswalk

| Ticket | Description | Files |
|--------|-------------|-------|
| **4.1** OPA setup + Rego policies | Write Rego files, configure OPA sidecar | `policies/*.rego`, `docker-compose.yml` |
| **4.2** Policy engine service | opa-python-client integration | `services/policy_engine.py` |
| **4.3** Policy CRUD API | Upload/update OPA policies | `api/policies.py` |
| **4.4** Policy evaluation endpoint | POST evaluate | `api/policies.py` |
| **4.5** Compliance crosswalk engine | Map AIBOM fields to EU/NIST/ISO | `services/compliance.py` |
| **4.6** Compliance API | GET/POST compliance | `api/compliance.py` |
| **4.7** Crosswalk tests | Validation tests | `tests/test_compliance.py` |

### Week 5 — Dashboard + Reports + Polish

| Ticket | Description | Files |
|--------|-------------|-------|
| **5.1** Dashboard API | Summary endpoints | `api/bom.py` (extend) |
| **5.2** PDF report templates | Jinja2 HTML templates | `templates/reports/*.html` |
| **5.3** Report generation service | WeasyPrint PDF + JSON/CSV | `services/reporting.py` |
| **5.4** Report API endpoints | GET /reports/* | `api/reports.py` |
| **5.5** README + disclosures | Automation boundary docs | `README.md` |
| **5.6** E2E integration tests | Full workflow test | `tests/test_e2e.py` |
| **5.7** Docker finalization | Health checks, env vars, finalize compose | `docker-compose.yml` |

## Tech Stack

| Component | Choice | Version |
|---|---|---|
| BOM formats | SPDX 3.0 AI Profile + CycloneDX ML-BOM v1.7 | — |
| Discovery model | cdxgen (subprocess/Docker) | 12.7+ |
| Rules engine | OPA (sidecar) | latest |
| Backend | FastAPI + Postgres | FastAPI 0.115+ |
| PDF | WeasyPrint | 69+ |
| Templates | Jinja2 | 3.1+ |
| OPA client | opa-python-client | 2.0+ |
| Testing | pytest + httpx | pytest 8+ |
