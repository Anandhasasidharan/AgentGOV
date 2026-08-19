package agentgov

import rego.v1

# Default: deny if no rule explicitly allows
default allow := false

# Hard block: any deny_* violation vetoes allow, regardless of which branch
# below would otherwise grant access. deny_shell_access and
# deny_sensitive_data_exposure are treated as mandatory blocking controls,
# not advisory signals — this is an explicit product decision (see README
# "Policy Semantics" section), not an accidental side effect of rule
# evaluation order.
no_violations if {
	count(deny_shell_access) == 0
	count(deny_sensitive_data_exposure) == 0
}

# An agent's AIBOM must exist and be current
allow if {
	input.bom_exists == true
	input.bom_age_hours < 720 # 30 days
	no_violations
}

# High-risk agents require explicit approval
allow if {
	input.risk_tier == "low"
	no_violations
}

allow if {
	input.risk_tier == "medium"
	input.approved == true
	no_violations
}

allow if {
	input.risk_tier == "high"
	input.approved == true
	input.bom_age_hours < 168 # 7 days for high-risk
	no_violations
}

# Tool-level policies
deny_shell_access contains reason if {
	input.risk_tier == "high"
	some tool in input.tool_bindings
	tool.name == "shell_execute"
	reason := sprintf("High-risk agent %v has shell_execute access", [input.agent_name])
}

deny_sensitive_data_exposure contains reason if {
	input.use_sensitive_personal_information == "yes"
	input.has_privacy_review == false
	reason := sprintf("Agent %v uses sensitive data without privacy review", [input.agent_name])
}
