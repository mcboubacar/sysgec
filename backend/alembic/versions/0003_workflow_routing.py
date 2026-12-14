"""phase 3 routing, assignments and treatment"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003_workflow"
down_revision = "0002_incoming"
branch_labels = None
depends_on = None


def _enum(name: str, *values: str) -> postgresql.ENUM:
    result = postgresql.ENUM(*values, name=name, create_type=False)
    result.create(op.get_bind(), checkfirst=True)
    return result


def upgrade() -> None:
    for value in (
        "ASSIGNED",
        "IN_PROGRESS",
        "PENDING_CONTRIBUTION",
        "PENDING_REPLY",
        "CLOSED_WITHOUT_REPLY",
        "CLOSED_WITH_REPLY",
    ):
        op.execute(sa.text(f"ALTER TYPE incomingstatus ADD VALUE IF NOT EXISTS '{value}'"))
    assignment_kind = _enum("assignmentkind", "RESPONSIBLE", "COPY", "CONTRIBUTION")
    assignment_status = _enum("assignmentstatus", "ACTIVE", "ENDED", "COMPLETED")
    contribution_status = _enum("contributionstatus", "REQUESTED", "COMPLETED", "CANCELLED")
    uuid = postgresql.UUID(as_uuid=True)
    op.create_table(
        "assignments",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("correspondence_id", uuid, sa.ForeignKey("correspondences.id"), nullable=False),
        sa.Column(
            "organizational_unit_id",
            uuid,
            sa.ForeignKey("organizational_units.id"),
            nullable=False,
        ),
        sa.Column("assigned_user_id", uuid, sa.ForeignKey("users.id")),
        sa.Column("kind", assignment_kind, nullable=False),
        sa.Column("status", assignment_status, nullable=False, server_default="ACTIVE"),
        sa.Column(
            "assigned_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
        sa.Column("due_at", sa.DateTime(timezone=True)),
        sa.Column("created_by", uuid, sa.ForeignKey("users.id")),
        sa.Index("ix_assignments_correspondence_kind", "correspondence_id", "kind", "status"),
    )
    op.create_table(
        "instructions",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("correspondence_id", uuid, sa.ForeignKey("correspondences.id"), nullable=False),
        sa.Column("assignment_id", uuid, sa.ForeignKey("assignments.id")),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True)),
        sa.Column("created_by", uuid, sa.ForeignKey("users.id")),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_table(
        "contribution_requests",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("correspondence_id", uuid, sa.ForeignKey("correspondences.id"), nullable=False),
        sa.Column("target_unit_id", uuid, sa.ForeignKey("organizational_units.id"), nullable=False),
        sa.Column("request_text", sa.Text(), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True)),
        sa.Column("status", contribution_status, nullable=False, server_default="REQUESTED"),
        sa.Column("response_text", sa.Text()),
        sa.Column("created_by", uuid, sa.ForeignKey("users.id")),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )


def downgrade() -> None:
    op.drop_table("contribution_requests")
    op.drop_table("instructions")
    op.drop_table("assignments")
    for name in ("contributionstatus", "assignmentstatus", "assignmentkind"):
        sa.Enum(name=name).drop(op.get_bind(), checkfirst=True)
