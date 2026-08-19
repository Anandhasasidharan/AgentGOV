"""Tests for the AIBOM generator — SPDX and CycloneDX output validation."""

import json
from datetime import datetime
from pathlib import Path

import jsonschema

from cyclonedx.schema._res import __DIR as _SCHEMA_DIR

from app.schemas.bom import (
    AIBOMRecord, ModelInfo, DatasetInfo, ToolBinding,
    AgentMetadata, EnergyConsumption, HyperParameter, ModelMetric,
    DataGovernance, CompositionalData,
)
from app.services.bom_generator import to_spdx, to_cyclonedx


def _make_cyclonedx_validator():
    """Build a jsonschema validator for CycloneDX 1.7 with local ref resolution."""
    import referencing
    from referencing import Registry, Resource

    schema_dir = Path(_SCHEMA_DIR)
    main_schema = json.loads((schema_dir / "bom-1.7.SNAPSHOT.schema.json").read_text())
    base_uri = main_schema["$id"]  # http://cyclonedx.org/schema/bom-1.7.schema.json

    contents = {}
    for p in schema_dir.glob("*.schema.json"):
        doc = json.loads(p.read_text())
        canonical = doc.get("$id")
        # Register under canonical $id and under resolved relative filename
        contents[canonical] = doc
        # Also register under relative filename path (for $ref usage like "spdx.SNAPSHOT.schema.json")
        from urllib.parse import urljoin
        rel_url = urljoin(base_uri, p.name)
        contents[rel_url] = doc

    registry = Registry(retrieve=lambda uri: Resource.from_contents(contents[uri]))
    cls = jsonschema.validators.validator_for(main_schema)
    return cls(main_schema, registry=registry)


_CDX_VALIDATOR = None


def _validate_cyclonedx(cyc: dict) -> None:
    global _CDX_VALIDATOR
    if _CDX_VALIDATOR is None:
        _CDX_VALIDATOR = _make_cyclonedx_validator()
    _CDX_VALIDATOR.validate(cyc)


def _make_minimal_bom() -> AIBOMRecord:
    return AIBOMRecord(
        agent=AgentMetadata(
            agent_id="test-001",
            agent_name="TestAgent",
            agent_version="1.0.0",
            framework="CrewAI",
            description="A test agent",
        ),
        model=ModelInfo(
            name="minimal-model",
            version="1.0",
            type_of_model="llm",
        ),
        tool_bindings=[
            ToolBinding(name="file_reader", description="Reads files", permissions=["read"]),
        ],
    )


def _make_full_bom() -> AIBOMRecord:
    return AIBOMRecord(
        agent=AgentMetadata(
            agent_id="test-002",
            agent_name="FullAgent",
            agent_version="2.0.0",
            framework="LangGraph",
            description="A full-featured test agent",
        ),
        tool_bindings=[
            ToolBinding(name="shell_exec", description="Executes shell commands", permissions=["read", "write", "execute"]),
            ToolBinding(name="web_search", description="Searches the web", permissions=["read"]),
        ],
        model=ModelInfo(
            name="gpt-4o",
            version="2024-08-06",
            type_of_model="transformer",
            download_location="https://api.openai.com/v1/models/gpt-4o",
            supplier="OpenAI",
            license_declared="MIT",
            hyperparameters=[
                HyperParameter(name="temperature", value=0.7),
                HyperParameter(name="max_tokens", value=4096),
            ],
            metrics=[
                ModelMetric(name="accuracy", value=0.95, threshold=0.90),
            ],
            training_info="Trained on diverse web data",
            data_preprocessing=["tokenization", "filtering"],
            limitations="May produce inaccurate information",
            explainability="Attention-based explanations available",
            energy_consumption=EnergyConsumption(unit="kWh", value=0.5),
            safety_risk_assessment="medium",
            autonomy_type="semiAutonomous",
            use_sensitive_personal_information="no",
            standard_compliance=["EU AI Act", "NIST AI RMF"],
            domain="general-assistance",
        ),
        datasets=[
            DatasetInfo(
                name="common-crawl",
                version="2024-01",
                dataset_type="text",
                download_location="https://commoncrawl.org",
                known_bias="English-heavy",
                intended_use="Training data",
                classification="public",
                governance=DataGovernance(
                    custodians=["OpenAI"],
                    access_controls=["internal-only"],
                ),
                compositional_data=[
                    CompositionalData(name="english", percentage=60.0),
                    CompositionalData(name="code", percentage=40.0),
                ],
            ),
        ],
        discovery_source="manual",
        last_verified_at=datetime(2025, 1, 1),
    )


class TestSPDXGenerator:
    def test_minimal_bom_has_required_fields(self):
        bom = _make_minimal_bom()
        doc = to_spdx(bom)

        assert doc["@context"] == "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
        assert doc["type"] == "SpdxDocument"
        assert "TestAgent" in doc["name"]
        assert len(doc["@graph"]) >= 4

    def test_spdx_requires_creation_info(self):
        bom = _make_minimal_bom()
        doc = to_spdx(bom)

        for element in doc["@graph"]:
            if element["type"] not in ("Relationship", "simplelicensing_AnyLicenseInfo"):
                assert "creationInfo" in element, f"{element['type']} missing creationInfo"
                assert "created" in element["creationInfo"]

    def test_full_bom_includes_ai_properties(self):
        bom = _make_full_bom()
        doc = to_spdx(bom)

        ai_packages = [e for e in doc["@graph"] if e["type"] == "AIPackage"]
        assert len(ai_packages) == 1
        ai = ai_packages[0]

        assert ai["typeOfModel"] == ["transformer"]
        assert ai["domain"] == "general-assistance"
        assert ai["limitation"] == "May produce inaccurate information"
        assert ai["safetyRiskAssessment"] == "medium"
        assert ai["autonomyType"] == "semiAutonomous"
        assert "EU AI Act" in ai.get("standardCompliance", [])
        assert "hyperparameter" in ai
        assert "metric" in ai

    def test_full_bom_includes_datasets(self):
        bom = _make_full_bom()
        doc = to_spdx(bom)

        datasets = [e for e in doc["@graph"] if e["type"] == "DatasetPackage"]
        assert len(datasets) == 1
        ds = datasets[0]
        assert ds["name"] == "common-crawl"
        assert ds["datasetType"] == "text"
        assert ds.get("knownBias") == "English-heavy"

    def test_full_bom_includes_relationships(self):
        bom = _make_full_bom()
        doc = to_spdx(bom)

        rels = [e for e in doc["@graph"] if e["type"] == "Relationship"]
        assert len(rels) >= 1
        types = {r["relationshipType"] for r in rels}
        assert "trainedOn" in types
        assert "usesTool" in types

    def test_license_relationships_present(self):
        bom = _make_full_bom()
        doc = to_spdx(bom)

        rels = [e for e in doc["@graph"] if e["type"] == "Relationship"]
        rel_types = {r["relationshipType"] for r in rels}
        assert "hasDeclaredLicense" in rel_types
        assert "hasConcludedLicense" in rel_types

        license_elems = [e for e in doc["@graph"] if e["type"] == "simplelicensing_AnyLicenseInfo"]
        assert len(license_elems) >= 1

    def test_hyperparameter_is_dictionary_entry(self):
        bom = _make_full_bom()
        doc = to_spdx(bom)

        ai = [e for e in doc["@graph"] if e["type"] == "AIPackage"][0]
        for hp in ai.get("hyperparameter", []):
            assert hp["type"] == "DictionaryEntry"
            assert "key" in hp
            assert "value" in hp

    def test_metric_is_dictionary_entry(self):
        bom = _make_full_bom()
        doc = to_spdx(bom)

        ai = [e for e in doc["@graph"] if e["type"] == "AIPackage"][0]
        for m in ai.get("metric", []):
            assert m["type"] == "DictionaryEntry"
            assert "key" in m
            assert "value" in m


class TestCycloneDXGenerator:
    def test_minimal_bom_has_required_fields(self):
        bom = _make_minimal_bom()
        doc = to_cyclonedx(bom)

        assert doc["bomFormat"] == "CycloneDX"
        assert doc["specVersion"] == "1.7"
        assert doc["serialNumber"].startswith("urn:uuid:")

    def test_minimal_bom_includes_components(self):
        bom = _make_minimal_bom()
        doc = to_cyclonedx(bom)

        assert len(doc["components"]) >= 1
        assert doc["components"][0]["type"] == "machine-learning-model"
        assert doc["components"][0]["name"] == "minimal-model"

    def test_full_bom_includes_model_card(self):
        bom = _make_full_bom()
        doc = to_cyclonedx(bom)

        model = doc["components"][0]
        assert "modelCard" in model
        assert "modelParameters" in model["modelCard"]
        assert "quantitativeAnalysis" in model["modelCard"]
        assert "considerations" in model["modelCard"]
        assert "properties" in model["modelCard"]

        props = {p["name"]: p["value"] for p in model["modelCard"]["properties"]}
        assert props["safetyRiskAssessment"] == "medium"
        assert props["autonomyType"] == "semiAutonomous"

    def test_quantitative_analysis_is_object(self):
        bom = _make_full_bom()
        doc = to_cyclonedx(bom)

        qa = doc["components"][0]["modelCard"]["quantitativeAnalysis"]
        assert isinstance(qa, dict)
        assert "performanceMetrics" in qa
        assert isinstance(qa["performanceMetrics"], list)
        assert len(qa["performanceMetrics"]) == 1

    def test_full_bom_includes_dataset_components(self):
        bom = _make_full_bom()
        doc = to_cyclonedx(bom)

        datasets = [c for c in doc["components"] if c["type"] == "data"]
        assert len(datasets) == 1
        assert datasets[0]["name"] == "common-crawl"

    def test_full_bom_includes_dependencies(self):
        bom = _make_full_bom()
        doc = to_cyclonedx(bom)

        assert "dependencies" in doc
        assert len(doc["dependencies"]) >= 1

    def test_tool_bindings_as_applications(self):
        bom = _make_full_bom()
        doc = to_cyclonedx(bom)

        tools = [c for c in doc["components"] if c["type"] == "application"]
        assert len(tools) == 2
        names = {t["name"] for t in tools}
        assert "shell_exec" in names
        assert "web_search" in names

    def test_metadata_tools_object_form(self):
        bom = _make_minimal_bom()
        doc = to_cyclonedx(bom)

        tools = doc["metadata"]["tools"]
        assert isinstance(tools, dict)
        assert "components" in tools
        assert tools["components"][0]["name"] == "AgentGov"


class TestSerializationRoundTrip:
    def test_spdx_json_serializable(self):
        bom = _make_full_bom()
        doc = to_spdx(bom)
        json.dumps(doc)

    def test_cyclonedx_json_serializable(self):
        bom = _make_full_bom()
        doc = to_cyclonedx(bom)
        json.dumps(doc)

    def test_both_formats_have_same_agent_name(self):
        bom = _make_full_bom()
        spdx = to_spdx(bom)
        cdx = to_cyclonedx(bom)

        assert "FullAgent" in spdx["name"]
        meta_props = {p["name"]: p["value"] for p in cdx.get("metadata", {}).get("properties", [])}
        assert "agentId" in meta_props
        assert meta_props["agentId"] == "test-002"

    def test_cyclonedx_schema_validation(self):
        bom = _make_full_bom()
        doc = to_cyclonedx(bom)
        _validate_cyclonedx(doc)

    def test_cyclonedx_minimal_schema_validation(self):
        bom = _make_minimal_bom()
        doc = to_cyclonedx(bom)
        _validate_cyclonedx(doc)
