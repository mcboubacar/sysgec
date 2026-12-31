"""Annuaire de contacts explicitement partagé, sans reprise des parties des courriers."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0017_directory_contacts"
down_revision = "0016_confidentiality_clearances"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "directory_contacts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column("organization", sa.String(300)),
        sa.Column("email", sa.String(320)),
        sa.Column("phone", sa.String(50)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_directory_contacts_name", "directory_contacts", ["name"])


def downgrade() -> None:
    op.drop_index("ix_directory_contacts_name", table_name="directory_contacts")
    op.drop_table("directory_contacts")
