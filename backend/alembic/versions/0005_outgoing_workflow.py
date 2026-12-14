"""phase 4 outgoing workflow"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005_outgoing"
down_revision = "0004_closure_reason"
branch_labels = None
depends_on = None


def _enum(name: str, *values: str) -> postgresql.ENUM:
    result = postgresql.ENUM(*values, name=name, create_type=False)
    result.create(op.get_bind(), checkfirst=True)
    return result


def upgrade() -> None:
    for value in (
        "DRAFT",
        "PENDING_APPROVAL",
        "RETURNED",
        "APPROVED",
        "PENDING_SIGNATURE",
        "SIGNED",
        "REGISTERED",
        "DISPATCHED",
        "CLOSED",
        "CANCELLED",
    ):
        op.execute(sa.text(f"ALTER TYPE incomingstatus ADD VALUE IF NOT EXISTS '{value}'"))
    origin = _enum("outgoingorigin", "SPONTANEOUS", "REPLY")
    version_kind = _enum("documentversionkind", "DRAFT", "SIGNED")
    approval_status = _enum("approvalstatus", "APPROVED", "REJECTED")
    signature_mode = _enum("signaturemode", "MANUSCRIPT_DEPOSIT")
    uuid = postgresql.UUID(as_uuid=True)
    op.create_table(
        "outgoing_details",
        sa.Column("correspondence_id", uuid, sa.ForeignKey("correspondences.id"), primary_key=True),
        sa.Column("origin", origin, nullable=False),
        sa.Column("official_number", sa.String(100), unique=True),
        sa.Column("reservation_reference", sa.String(100), unique=True),
    )
    op.create_table(
        "correspondence_links",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("source_id", uuid, sa.ForeignKey("correspondences.id"), nullable=False),
        sa.Column("target_id", uuid, sa.ForeignKey("correspondences.id"), nullable=False),
        sa.Column("relation", sa.String(30), nullable=False),
        sa.Column("created_by", uuid, sa.ForeignKey("users.id")),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("source_id", "target_id", "relation"),
    )
    op.create_table(
        "document_versions",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("correspondence_id", uuid, sa.ForeignKey("correspondences.id"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("kind", version_kind, nullable=False),
        sa.Column("content_text", sa.Text()),
        sa.Column("storage_key", sa.String(500)),
        sa.Column("mime_type", sa.String(100)),
        sa.Column("is_locked", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_by", uuid, sa.ForeignKey("users.id")),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("correspondence_id", "version_number"),
    )
    op.create_table(
        "approvals",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("correspondence_id", uuid, sa.ForeignKey("correspondences.id"), nullable=False),
        sa.Column(
            "document_version_id", uuid, sa.ForeignKey("document_versions.id"), nullable=False
        ),
        sa.Column("actor_user_id", uuid, sa.ForeignKey("users.id")),
        sa.Column("status", approval_status, nullable=False),
        sa.Column("comment", sa.Text()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_table(
        "signatures",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("correspondence_id", uuid, sa.ForeignKey("correspondences.id"), nullable=False),
        sa.Column(
            "document_version_id", uuid, sa.ForeignKey("document_versions.id"), nullable=False
        ),
        sa.Column("signer_user_id", uuid, sa.ForeignKey("users.id")),
        sa.Column("mode", signature_mode, nullable=False),
        sa.Column("signed_document_reference", sa.String(500), nullable=False),
        sa.Column(
            "signed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_table(
        "dispatches",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("correspondence_id", uuid, sa.ForeignKey("correspondences.id"), nullable=False),
        sa.Column("proof_reference", sa.String(500), nullable=False),
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", uuid, sa.ForeignKey("users.id")),
    )
    op.create_table(
        "numbering_sequences",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("prefix", sa.String(10), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("last_value", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("prefix", "year"),
    )


def downgrade() -> None:
    op.drop_table("numbering_sequences")
    op.drop_table("dispatches")
    op.drop_table("signatures")
    op.drop_table("approvals")
    op.drop_table("document_versions")
    op.drop_table("correspondence_links")
    op.drop_table("outgoing_details")
    for name in ("signaturemode", "approvalstatus", "documentversionkind", "outgoingorigin"):
        sa.Enum(name=name).drop(op.get_bind(), checkfirst=True)
