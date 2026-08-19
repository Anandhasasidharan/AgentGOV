"""add on delete cascade to child tables

Revision ID: c1f2a3b4d5e6
Revises: bd02a182b648
Create Date: 2026-08-18

Deleting an agent now cascades to its BOM records, drift events, and policy
results (and BOM deletion cascades to drift events / policy results that
reference that BOM). Without this, DELETE /api/v1/agents/{id} fails with a
foreign-key violation on Postgres whenever the agent has any children.
"""

from alembic import op

revision = "c1f2a3b4d5e6"
down_revision = "bd02a182b648"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("bom_records_agent_id_fkey", "bom_records", type_="foreignkey")
    op.create_foreign_key(
        "bom_records_agent_id_fkey",
        "bom_records",
        "agents",
        ["agent_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.drop_constraint("drift_events_agent_id_fkey", "drift_events", type_="foreignkey")
    op.create_foreign_key(
        "drift_events_agent_id_fkey",
        "drift_events",
        "agents",
        ["agent_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.drop_constraint("drift_events_bom_id_fkey", "drift_events", type_="foreignkey")
    op.create_foreign_key(
        "drift_events_bom_id_fkey",
        "drift_events",
        "bom_records",
        ["bom_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.drop_constraint("policy_results_agent_id_fkey", "policy_results", type_="foreignkey")
    op.create_foreign_key(
        "policy_results_agent_id_fkey",
        "policy_results",
        "agents",
        ["agent_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.drop_constraint("policy_results_bom_id_fkey", "policy_results", type_="foreignkey")
    op.create_foreign_key(
        "policy_results_bom_id_fkey",
        "policy_results",
        "bom_records",
        ["bom_id"],
        ["id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint("policy_results_bom_id_fkey", "policy_results", type_="foreignkey")
    op.create_foreign_key(
        "policy_results_bom_id_fkey", "policy_results", "bom_records", ["bom_id"], ["id"]
    )

    op.drop_constraint("policy_results_agent_id_fkey", "policy_results", type_="foreignkey")
    op.create_foreign_key(
        "policy_results_agent_id_fkey", "policy_results", "agents", ["agent_id"], ["id"]
    )

    op.drop_constraint("drift_events_bom_id_fkey", "drift_events", type_="foreignkey")
    op.create_foreign_key(
        "drift_events_bom_id_fkey", "drift_events", "bom_records", ["bom_id"], ["id"]
    )

    op.drop_constraint("drift_events_agent_id_fkey", "drift_events", type_="foreignkey")
    op.create_foreign_key(
        "drift_events_agent_id_fkey", "drift_events", "agents", ["agent_id"], ["id"]
    )

    op.drop_constraint("bom_records_agent_id_fkey", "bom_records", type_="foreignkey")
    op.create_foreign_key(
        "bom_records_agent_id_fkey", "bom_records", "agents", ["agent_id"], ["id"]
    )
