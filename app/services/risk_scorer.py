"""Risk scoring engine — computes weighted risk from AIBOM fields."""

from dataclasses import dataclass


@dataclass
class RiskScore:
    overall: float
    identity_risk: float
    tool_risk: float
    data_risk: float
    model_risk: float


HIGH_RISK_TOOLS = {"shell_execute", "shell_exec", "sql_executor", "network_scanner"}
HIGH_RISK_PERMISSIONS = {"execute", "admin", "write"}


def compute_risk(canonical: dict) -> RiskScore:
    identity_risk = _identity_risk(canonical)
    tool_risk = _tool_risk(canonical)
    data_risk = _data_risk(canonical)
    model_risk = _model_risk(canonical)

    overall = round(
        identity_risk * 0.15
        + tool_risk * 0.35
        + data_risk * 0.25
        + model_risk * 0.25,
        2,
    )

    return RiskScore(
        overall=overall,
        identity_risk=round(identity_risk, 2),
        tool_risk=round(tool_risk, 2),
        data_risk=round(data_risk, 2),
        model_risk=round(model_risk, 2),
    )


def _identity_risk(canonical: dict) -> float:
    score = 0.0
    agent = canonical.get("agent", {})
    framework = agent.get("framework", "")

    high_risk_frameworks = {"autogen", "autoGen", "AutoGen"}
    med_risk_frameworks = {"crewai", "CrewAI", "mcp", "MCP"}

    if framework in high_risk_frameworks:
        score += 0.6
    elif framework in med_risk_frameworks:
        score += 0.3
    else:
        score += 0.1

    if agent.get("description"):
        desc_lower = agent.get("description", "").lower()
        if any(word in desc_lower for word in ["security", "critical", "production"]):
            score += 0.2

    return min(score, 1.0)


def _tool_risk(canonical: dict) -> float:
    score = 0.0
    tools = canonical.get("tool_bindings", [])
    if not tools:
        return 0.0

    high_risk_count = 0
    execute_count = 0
    total = len(tools)

    for tool in tools:
        name = tool.get("name", "")
        perms = set(tool.get("permissions", []))

        if name in HIGH_RISK_TOOLS:
            high_risk_count += 1

        if perms & HIGH_RISK_PERMISSIONS:
            execute_count += 1

    score += high_risk_count / max(total, 1) * 0.5
    score += execute_count / max(total, 1) * 0.3

    if total > 5:
        score += 0.2

    return min(score, 1.0)


def _data_risk(canonical: dict) -> float:
    score = 0.0
    model = canonical.get("model", {}) or {}
    datasets = canonical.get("datasets", []) or []

    sensitive = model.get("use_sensitive_personal_information", "no")
    if sensitive == "yes":
        score += 0.5
    elif sensitive == "noAssertion":
        score += 0.3

    for ds in datasets:
        if ds.get("sensitive_data"):
            score += 0.2
            break
        if ds.get("classification") in ("confidential", "restricted", "sensitive"):
            score += 0.3
            break

    if datasets and len(datasets) > 3:
        score += 0.1

    return min(score, 1.0)


def _model_risk(canonical: dict) -> float:
    score = 0.0
    model = canonical.get("model", {}) or {}

    safety = model.get("safety_risk_assessment", "")
    if safety == "high":
        score += 0.6
    elif safety == "medium":
        score += 0.3

    if model.get("autonomy_type") in ("autonomous", "fullAutonomous"):
        score += 0.3

    if not model.get("explainability"):
        score += 0.2

    if not model.get("limitations"):
        score += 0.1

    return min(score, 1.0)
