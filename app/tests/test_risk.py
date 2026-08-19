"""Tests for the risk scoring engine."""

from app.services.risk_scorer import compute_risk


class TestRiskScoring:
    def test_low_risk_minimal_agent(self):
        risk = compute_risk({
            "agent": {"framework": "unknown", "description": ""},
            "tool_bindings": [{"name": "file_reader", "permissions": ["read"]}],
            "model": {
                "safety_risk_assessment": "low",
                "autonomy_type": "none",
                "explainability": "full",
                "limitations": "documented",
                "use_sensitive_personal_information": "no",
            },
            "datasets": [],
        })
        assert risk.overall < 0.4

    def test_high_risk_agent(self):
        risk = compute_risk({
            "agent": {"framework": "AutoGen", "description": "critical security agent"},
            "tool_bindings": [
                {"name": "shell_execute", "permissions": ["read", "write", "execute"]},
                {"name": "network_scanner", "permissions": ["read", "execute"]},
            ],
            "model": {
                "safety_risk_assessment": "high",
                "autonomy_type": "autonomous",
                "explainability": "",
                "limitations": "",
                "use_sensitive_personal_information": "yes",
            },
            "datasets": [
                {"sensitive_data": ["PII"], "classification": "confidential"},
            ],
        })
        assert risk.overall >= 0.5
        assert risk.tool_risk > 0
        assert risk.data_risk > 0
        assert risk.model_risk > 0

    def test_edge_case_no_data(self):
        risk = compute_risk({
            "agent": {"framework": None, "description": None},
            "tool_bindings": [],
            "model": None,
            "datasets": None,
        })
        assert risk.overall >= 0.0
        assert risk.tool_risk == 0.0
        assert risk.data_risk == 0.0
        assert risk.model_risk == 0.3  # Missing explainability + limitations

    def test_all_dimensions_scored(self):
        risk = compute_risk({
            "agent": {"framework": "CrewAI", "description": "test"},
            "tool_bindings": [
                {"name": "web_search", "permissions": ["read"]},
                {"name": "shell_exec", "permissions": ["read", "write"]},
            ],
            "model": {
                "safety_risk_assessment": "medium",
                "autonomy_type": "semiAutonomous",
                "explainability": "partial",
                "limitations": "some",
                "use_sensitive_personal_information": "no",
            },
            "datasets": [],
        })
        assert risk.identity_risk >= 0
        assert risk.tool_risk >= 0
        assert risk.data_risk >= 0
        assert risk.model_risk >= 0
        assert 0 <= risk.overall <= 1
