"""phase 2 incoming correspondence registry"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002_incoming"
down_revision = "0001_phase1"
branch_labels = None
depends_on = None


def _enum(name: str, *values: str) -> sa.Enum:
    result = postgresql.ENUM(*values, name=name, create_type=False)
    result.create(op.get_bind(), checkfirst=True)
    return result


def upgrade() -> None:
    correspondence_type = _enum("correspondencetype", "INCOMING", "OUTGOING")
    incoming_status = _enum(
        "incomingstatus",
        "REGISTERED",
        "PENDING_ROUTING",
        "ASSIGNED",
        "IN_PROGRESS",
        "PENDING_CONTRIBUTION",
        "PENDING_REPLY",
        "CLOSED_WITHOUT_REPLY",
        "CLOSED_WITH_REPLY",
    )
    priority = _enum("priority", "NORMAL", "URGENT", "HIGH")
    confidentiality = _enum(
        "confidentialitylevel", "NORMAL", "RESTRICTED", "CONFIDENTIAL", "HIGHLY_CONFIDENTIAL"
    )
    uuid = postgresql.UUID(as_uuid=True)
    op.create_table(
        "correspondences",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("type", correspondence_type, nullable=False),
        sa.Column("reference", sa.String(100), nullable=False, unique=True),
        sa.Column("subject", sa.String(500), nullable=False),
        sa.Column("summary", sa.Text()),
        sa.Column("letter_date", sa.DateTime(timezone=True)),
        sa.Column(
            "registered_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("priority", priority, nullable=False, server_default="NORMAL"),
        sa.Column("confidentiality", confidentiality, nullable=False, server_default="NORMAL"),
        sa.Column("status", incoming_status, nullable=False, server_default="REGISTERED"),
        sa.Column("responsible_unit_id", uuid, sa.ForeignKey("organizational_units.id")),
        sa.Column("due_at", sa.DateTime(timezone=True)),
        sa.Column("archive_status", sa.String(30), nullable=False, server_default="ACTIVE"),
        sa.Column("created_by", uuid, sa.ForeignKey("users.id")),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("closed_at", sa.DateTime(timezone=True)),
        sa.Column("row_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Index("ix_correspondences_type_status", "type", "status"),
        sa.Index("ix_correspondences_registered_at", "registered_at"),
    )
    op.create_table(
        "incoming_details",
        sa.Column("correspondence_id", uuid, sa.ForeignKey("correspondences.id"), primary_key=True),
        sa.Column("external_reference", sa.String(200)),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("channel", sa.String(50)),
    )
    op.create_table(
        "contacts",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column("organization", sa.String(300)),
        sa.Column("email", sa.String(320)),
        sa.Column("phone", sa.String(50)),
    )
    op.create_table(
        "correspondence_parties",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("correspondence_id", uuid, sa.ForeignKey("correspondences.id"), nullable=False),
        sa.Column("contact_id", uuid, sa.ForeignKey("contacts.id"), nullable=False),
        sa.Column("role", sa.String(30), nullable=False),
        sa.UniqueConstraint("correspondence_id", "contact_id", "role"),
    )
    op.create_table(
        "workflow_events",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("correspondence_id", uuid, sa.ForeignKey("correspondences.id"), nullable=False),
        sa.Column("actor_user_id", uuid, sa.ForeignKey("users.id")),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("previous_status", sa.String(50)),
        sa.Column("new_status", sa.String(50)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Index("ix_workflow_events_correspondence", "correspondence_id", "created_at"),
    )


def downgrade() -> None:
    op.drop_table("workflow_events")
    op.drop_table("correspondence_parties")
    op.drop_table("contacts")
    op.drop_table("incoming_details")
    op.drop_table("correspondences")
    for name in ("confidentialitylevel", "priority", "incomingstatus", "correspondencetype"):
        sa.Enum(name=name).drop(op.get_bind(), checkfirst=True)
