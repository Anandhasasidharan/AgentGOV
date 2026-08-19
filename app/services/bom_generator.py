"""AIBOM Generator — canonical model to SPDX 3.0 AI Profile & CycloneDX ML-BOM v1.7."""

import uuid
from datetime import datetime, timezone

from app.schemas.bom import AIBOMRecord, ModelInfo, DatasetInfo, ToolBinding


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _spdx_id(prefix: str, uid: str | None = None) -> str:
    return f"urn:uuid:{uid or uuid.uuid4()}"


def _creation_info() -> dict:
    return {
        "specVersion": "3.0.1",
        "created": _now_iso(),
        "createdBy": [{"type": "Agent", "spdxId": "urn:uuid:agentgov-generator"}],
    }


# ─── SPDX 3.0 AI Profile Serializer ────────────────────────────────────────


def to_spdx(bom: AIBOMRecord) -> dict:
    elements = []

    agent_id = _spdx_id("agent")
    ai_pkg_id = _spdx_id("aipackage")

    # Agent element (as Software Package with primaryPurpose ai)
    agent_elem = {
        "type": "SoftwarePackage",
        "spdxId": agent_id,
        "name": bom.agent.agent_name,
        "packageVersion": bom.agent.agent_version,
        "creationInfo": _creation_info(),
        "primaryPurpose": "ai",
        "downloadLocation": "NOASSERTION",
        "releaseTime": _now_iso(),
        "suppliedBy": {"type": "Agent", "spdxId": "urn:uuid:agentgov"},
    }
    if bom.agent.description:
        agent_elem["description"] = bom.agent.description
    if bom.agent.framework:
        agent_elem["additionalPurpose"] = [bom.agent.framework]
    elements.append(agent_elem)

    # AIPackage element (the AI-specific profile)
    ai_pkg = {
        "type": "AIPackage",
        "spdxId": ai_pkg_id,
        "name": f"{bom.agent.agent_name} AI Profile",
        "packageVersion": bom.agent.agent_version,
        "creationInfo": _creation_info(),
        "primaryPurpose": "ai",
        "downloadLocation": "NOASSERTION",
        "releaseTime": _now_iso(),
        "suppliedBy": {"type": "Agent", "spdxId": "urn:uuid:agentgov"},
    }

    if bom.model:
        model = bom.model
        if model.type_of_model:
            ai_pkg["typeOfModel"] = [model.type_of_model]
        if model.domain:
            ai_pkg["domain"] = model.domain
        if model.limitations:
            ai_pkg["limitation"] = model.limitations
        if model.explainability:
            ai_pkg["modelExplainability"] = model.explainability
        if model.training_info:
            ai_pkg["informationAboutTraining"] = model.training_info
        if model.data_preprocessing:
            ai_pkg["modelDataPreprocessing"] = model.data_preprocessing
        if model.safety_risk_assessment:
            ai_pkg["safetyRiskAssessment"] = model.safety_risk_assessment
        if model.autonomy_type:
            ai_pkg["autonomyType"] = model.autonomy_type
        if model.use_sensitive_personal_information:
            ai_pkg["useSensitivePersonalInformation"] = model.use_sensitive_personal_information
        if model.standard_compliance:
            ai_pkg["standardCompliance"] = model.standard_compliance
        if model.energy_consumption:
            ec = model.energy_consumption
            ai_pkg["energyConsumption"] = {
                "unit": ec.unit,
                "value": ec.value,
            }
        if model.hyperparameters:
            ai_pkg["hyperparameter"] = [
                {"type": "DictionaryEntry", "key": h.name, "value": str(h.value)} for h in model.hyperparameters
            ]
        if model.metrics:
            ai_pkg["metric"] = [
                {"type": "DictionaryEntry", "key": m.name, "value": str(m.value)} for m in model.metrics
            ]
            thresholds = [m for m in model.metrics if m.threshold is not None]
            if thresholds:
                ai_pkg["metricDecisionThreshold"] = [
                    {"type": "DictionaryEntry", "key": m.name, "value": str(m.threshold)} for m in thresholds
                ]

    elements.append(ai_pkg)

    # License element and relationships (mandatory per SPDX 3.0.1 AI Profile)
    if bom.model and (bom.model.license_declared or bom.model.license_concluded):
        license_expressions = []
        if bom.model.license_declared:
            license_expressions.append(bom.model.license_declared)
        if bom.model.license_concluded:
            license_expressions.append(bom.model.license_concluded)
        expr = " AND ".join(license_expressions)
        license_id = _spdx_id("license")
        elements.append({
            "type": "simplelicensing_AnyLicenseInfo",
            "spdxId": license_id,
            "name": expr,
        })
        elements.append({
            "type": "Relationship",
            "spdxId": _spdx_id("rel"),
            "relationshipType": "hasDeclaredLicense",
            "from": ai_pkg_id,
            "to": [license_id],
        })
        elements.append({
            "type": "Relationship",
            "spdxId": _spdx_id("rel"),
            "relationshipType": "hasConcludedLicense",
            "from": ai_pkg_id,
            "to": [license_id],
        })
    else:
        noass_license_id = _spdx_id("license")
        elements.append({
            "type": "simplelicensing_AnyLicenseInfo",
            "spdxId": noass_license_id,
            "name": "NOASSERTION",
        })
        elements.append({
            "type": "Relationship",
            "spdxId": _spdx_id("rel"),
            "relationshipType": "hasDeclaredLicense",
            "from": ai_pkg_id,
            "to": [noass_license_id],
        })
        elements.append({
            "type": "Relationship",
            "spdxId": _spdx_id("rel"),
            "relationshipType": "hasConcludedLicense",
            "from": ai_pkg_id,
            "to": [noass_license_id],
        })

    # Dataset elements
    for ds in bom.datasets:
        ds_id = _spdx_id("dataset")
        ds_elem = {
            "type": "DatasetPackage",
            "spdxId": ds_id,
            "name": ds.name,
            "packageVersion": ds.version,
            "creationInfo": _creation_info(),
            "downloadLocation": ds.download_location or "NOASSERTION",
            "datasetType": ds.dataset_type or "other",
        }
        if ds.sensitive_data:
            ds_elem["hasSensitivePersonalInformation"] = "yes"
            ds_elem["sensitiveDataTypes"] = ds.sensitive_data
        if ds.anonymization_method:
            ds_elem["anonymizationMethodUsed"] = ds.anonymization_method
        if ds.known_bias:
            ds_elem["knownBias"] = ds.known_bias
        if ds.intended_use:
            ds_elem["intendedUse"] = ds.intended_use
        if ds.classification:
            ds_elem["confidentialityLevel"] = ds.classification
        elements.append(ds_elem)

        # Relationship: AI package trained on dataset
        elements.append({
            "type": "Relationship",
            "spdxId": _spdx_id("rel"),
            "relationshipType": "trainedOn",
            "from": ai_pkg_id,
            "to": [ds_id],
        })

    # Tool bindings as software packages with relationships
    for tb in bom.tool_bindings:
        tool_id = _spdx_id("tool")
        elements.append({
            "type": "SoftwarePackage",
            "spdxId": tool_id,
            "name": tb.name,
            "packageVersion": "1.0",
            "creationInfo": _creation_info(),
            "primaryPurpose": "application",
            "downloadLocation": "NOASSERTION",
            "description": tb.description or "",
        })
        elements.append({
            "type": "Relationship",
            "spdxId": _spdx_id("rel"),
            "relationshipType": "usesTool",
            "from": ai_pkg_id,
            "to": [tool_id],
        })

    doc = {
        "@context": "https://spdx.org/rdf/3.0.1/spdx-context.jsonld",
        "type": "SpdxDocument",
        "spdxId": _spdx_id("doc"),
        "creationInfo": _creation_info(),
        "name": f"AIBOM for {bom.agent.agent_name} v{bom.agent.agent_version}",
        "element": [e["spdxId"] for e in elements],
        "@graph": elements,
    }

    return doc


# ─── CycloneDX ML-BOM v1.7 Serializer ──────────────────────────────────────


def to_cyclonedx(bom: AIBOMRecord) -> dict:
    components = []
    ext_refs = []

    # Serial number
    serial = f"urn:uuid:{uuid.uuid4()}"

    # Model component
    model_bom_ref = None
    if bom.model:
        model = bom.model
        model_bom_ref = f"pkg:ai/{bom.agent.agent_name.replace(' ', '-')}/{model.name.replace(' ', '-')}@{model.version}"
        model_cmp = {
            "type": "machine-learning-model",
            "name": model.name,
            "version": model.version,
            "bom-ref": model_bom_ref,
            "description": bom.agent.description or "",
        }
        if model.supplier:
            model_cmp["supplier"] = {"name": model.supplier}
        if model.download_location:
            model_cmp["externalReferences"] = [{
                "type": "distribution",
                "url": model.download_location,
            }]
        if model.license_concluded or model.license_declared:
            licenses = []
            if model.license_declared:
                licenses.append({"license": {"id": model.license_declared}})
            if model.license_concluded:
                licenses.append({"license": {"id": model.license_concluded}})
            model_cmp["licenses"] = licenses

        model_card = {}
        model_params = {}
        if model.type_of_model:
            model_params["architectureFamily"] = model.type_of_model
        if model_params:
            model_card["modelParameters"] = model_params

        if model.metrics:
            model_card["quantitativeAnalysis"] = {
                "performanceMetrics": [
                    {"type": m.name, "value": str(m.value)}
                    for m in model.metrics
                ]
            }

        considerations = {}
        if model.limitations:
            considerations["technicalLimitations"] = [model.limitations]
        if model.domain:
            considerations["useCases"] = [model.domain]
        if model.explainability:
            considerations["ethicalConsiderations"] = [
                {"name": "explainability", "mitigationStrategy": model.explainability}
            ]
        if considerations:
            model_card["considerations"] = considerations

        props = []
        if model.hyperparameters:
            for hp in model.hyperparameters:
                props.append({"name": hp.name, "value": str(hp.value)})
        if model.training_info:
            props.append({"name": "trainingInfo", "value": model.training_info})
        if model.energy_consumption:
            props.append({"name": "energyConsumption", "value": str(model.energy_consumption.value)})
        if model.safety_risk_assessment:
            props.append({"name": "safetyRiskAssessment", "value": model.safety_risk_assessment})
        if model.autonomy_type:
            props.append({"name": "autonomyType", "value": model.autonomy_type})
        if model.use_sensitive_personal_information:
            props.append({"name": "useSensitivePersonalInformation", "value": model.use_sensitive_personal_information})
        if model.standard_compliance:
            for sc in model.standard_compliance:
                props.append({"name": "standardCompliance", "value": sc})
        if props:
            model_card["properties"] = props

        if model_card:
            model_cmp["modelCard"] = model_card

        # Dataset references
        if bom.datasets:
            model_cmp["data"] = []
            for ds in bom.datasets:
                ds_ref = f"pkg:data/{ds.name.replace(' ', '-')}@{ds.version}"
                ds_data = {
                    "bom-ref": ds_ref,
                    "type": "dataset",
                    "name": ds.name,
                    "classification": ds.classification or "unknown",
                }
                if ds.sensitive_data:
                    ds_data["sensitiveData"] = ds.sensitive_data
                if ds.compositional_data:
                    ds_data["contents"] = {
                        "properties": [
                            {"name": cd.name, "value": str(cd.percentage)}
                            for cd in ds.compositional_data
                        ]
                    }
                if ds.governance:
                    ds_data["governance"] = {
                        "custodians": [
                            {"organization": {"name": c}} if isinstance(c, str) else c
                            for c in ds.governance.custodians
                        ],
                    }
                model_cmp["data"].append(ds_data)

        components.append(model_cmp)

    # Dataset components
    for ds in bom.datasets:
        ds_bom_ref = f"pkg:data/{ds.name.replace(' ', '-')}@{ds.version}"
        ds_cmp = {
            "type": "data",
            "name": ds.name,
            "version": ds.version,
            "bom-ref": ds_bom_ref,
        }
        if ds.download_location:
            ds_cmp["externalReferences"] = [{
                "type": "distribution",
                "url": ds.download_location,
            }]
        if ds.known_bias:
            ds_cmp.setdefault("properties", []).append(
                {"name": "knownBias", "value": ds.known_bias}
            )
        if ds.intended_use:
            ds_cmp.setdefault("properties", []).append(
                {"name": "intendedUse", "value": ds.intended_use}
            )
        if ds.anonymization_method:
            ds_cmp.setdefault("properties", []).append(
                {"name": "anonymizationMethod", "value": ds.anonymization_method}
            )
        components.append(ds_cmp)

    # Tool binding components
    for tb in bom.tool_bindings:
        tool_bom_ref = f"pkg:tool/{tb.name.replace(' ', '-')}"
        tool_cmp = {
            "type": "application",
            "name": tb.name,
            "version": "1.0",
            "bom-ref": tool_bom_ref,
            "description": tb.description or "",
        }
        if tb.permissions:
            tool_cmp["properties"] = [
                {"name": "permission", "value": p} for p in tb.permissions
            ]
        components.append(tool_cmp)

    # Metadata
    metadata = {
        "timestamp": _now_iso(),
        "tools": {
            "components": [
                {"type": "application", "name": "AgentGov", "version": "0.1.0"}
            ]
        },
        "properties": [
            {"name": "agentId", "value": bom.agent.agent_id},
            {"name": "framework", "value": bom.agent.framework or "unknown"},
            {"name": "discoverySource", "value": bom.discovery_source},
        ],
    }
    if bom.agent.description:
        metadata["properties"].append(
            {"name": "description", "value": bom.agent.description}
        )

    # Dependencies
    dependencies = []
    if model_bom_ref:
        dep_refs = []
        for ds in bom.datasets:
            dep_refs.append(f"pkg:data/{ds.name.replace(' ', '-')}@{ds.version}")
        for tb in bom.tool_bindings:
            dep_refs.append(f"pkg:tool/{tb.name.replace(' ', '-')}")
        if dep_refs:
            dependencies.append({
                "ref": model_bom_ref,
                "dependsOn": dep_refs,
            })

    doc = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.7",
        "serialNumber": serial,
        "version": 1,
        "metadata": metadata,
        "components": components,
    }
    if dependencies:
        doc["dependencies"] = dependencies

    return doc


# ─── Canonical Builder ──────────────────────────────────────────────────────


def build_canonical(
    agent_id: str,
    agent_name: str,
    agent_version: str,
    framework: str | None = None,
    description: str | None = None,
    tool_bindings: list[ToolBinding] | None = None,
    delegation_relationships: list | None = None,
    model: ModelInfo | None = None,
    datasets: list[DatasetInfo] | None = None,
    discovery_source: str = "manual",
) -> AIBOMRecord:
    from app.schemas.bom import AgentMetadata
    return AIBOMRecord(
        agent=AgentMetadata(
            agent_id=agent_id,
            agent_name=agent_name,
            agent_version=agent_version,
            framework=framework,
            description=description,
        ),
        tool_bindings=tool_bindings or [],
        delegation_relationships=delegation_relationships or [],
        model=model,
        datasets=datasets or [],
        discovery_source=discovery_source,
    )
