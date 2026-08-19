package agentgov.risk

import rego.v1

# Risk tier classification based on overall score
risk_tier := "high" if {
    input.overall_risk >= 0.7
}

risk_tier := "medium" if {
    input.overall_risk >= 0.4
    input.overall_risk < 0.7
}

risk_tier := "low" if {
    input.overall_risk < 0.4
}

# Flag requiring review
requires_review if {
    input.tool_risk >= 0.5
}

requires_review if {
    input.model_risk >= 0.5
}

requires_review if {
    input.data_risk >= 0.5
}
