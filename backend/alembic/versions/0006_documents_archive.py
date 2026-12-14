"""phase 5 documents, OCR and archive records"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0006_documents"
down_revision = "0005_outgoing"
branch_labels = None
depends_on = None


def _enum(name: str, *values: str) -> postgresql.ENUM:
    result = postgresql.ENUM(*values, name=name, create_type=False)
    result.create(op.get_bind(), checkfirst=True)
    return result


def upgrade() -> None:
    security_status = _enum("documentsecuritystatus", "PENDING", "CLEAN", "QUARANTINED", "REJECTED")
    ocr_status = _enum("ocrstatus", "NOT_REQUESTED", "QUEUED", "PROCESSING", "COMPLETED", "FAILED")
    uuid = postgresql.UUID(as_uuid=True)
    op.create_table(
        "documents",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("correspondence_id", uuid, sa.ForeignKey("correspondences.id"), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("mime_type", sa.String(100), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("storage_key", sa.String(500), nullable=False, unique=True),
        sa.Column("security_status", security_status, nullable=False, server_default="PENDING"),
        sa.Column("ocr_status", ocr_status, nullable=False, server_default="NOT_REQUESTED"),
        sa.Column("extracted_text", sa.Text()),
        sa.Column("normalized_text", sa.Text()),
        sa.Column("failure_reason", sa.String(500)),
        sa.Column("created_by", uuid, sa.ForeignKey("users.id")),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("quarantined_at", sa.DateTime(timezone=True)),
        sa.Index("ix_documents_correspondence", "correspondence_id"),
        sa.Index("ix_documents_ocr_status", "ocr_status"),
    )
    op.add_column(
        "document_versions", sa.Column("document_id", uuid, sa.ForeignKey("documents.id"))
    )
    op.create_table(
        "archive_records",
        sa.Column("id", uuid, primary_key=True),
        sa.Column(
            "correspondence_id",
            uuid,
            sa.ForeignKey("correspondences.id"),
            unique=True,
            nullable=False,
        ),
        sa.Column(
            "archived_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("retention_rule", sa.String(200), nullable=False),
        sa.Column("physical_location", sa.String(300)),
        sa.Column("final_document_id", uuid, sa.ForeignKey("documents.id")),
        sa.Column("reopened_at", sa.DateTime(timezone=True)),
        sa.Column("reopened_reason", sa.Text()),
        sa.Column("created_by", uuid, sa.ForeignKey("users.id")),
    )
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute(
        "CREATE INDEX ix_documents_normalized_text_trgm ON documents "
        "USING gin (normalized_text gin_trgm_ops)"
    )
    op.execute(
        "CREATE INDEX ix_documents_normalized_text_fts ON documents USING gin "
        "(to_tsvector('simple', coalesce(normalized_text, '')))"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_documents_normalized_text_fts")
    op.execute("DROP INDEX IF EXISTS ix_documents_normalized_text_trgm")
    op.drop_table("archive_records")
    op.drop_table("documents")
    op.drop_column("document_versions", "document_id")
    for name in ("ocrstatus", "documentsecuritystatus"):
        sa.Enum(name=name).drop(op.get_bind(), checkfirst=True)
