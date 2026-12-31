"""Mots-clés structurés des courriers existants et futurs."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0015_keywords"
down_revision = "0014_personal_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    uuid = postgresql.UUID(as_uuid=True)
    op.create_table(
        "keywords",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("label", sa.String(100), nullable=False),
        sa.Column("normalized_label", sa.String(100), nullable=False),
        sa.UniqueConstraint("normalized_label", name="uq_keywords_normalized_label"),
    )
    op.create_table(
        "correspondence_keywords",
        sa.Column("correspondence_id", uuid, sa.ForeignKey("correspondences.id"), primary_key=True),
        sa.Column("keyword_id", uuid, sa.ForeignKey("keywords.id"), primary_key=True),
    )
    op.create_index(
        "ix_correspondence_keywords_keyword_id", "correspondence_keywords", ["keyword_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_correspondence_keywords_keyword_id", table_name="correspondence_keywords")
    op.drop_table("correspondence_keywords")
    op.drop_table("keywords")
