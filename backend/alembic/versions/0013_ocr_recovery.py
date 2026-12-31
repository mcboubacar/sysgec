"""Persist OCR attempts and claim expiration for crash recovery."""

import sqlalchemy as sa
from alembic import op

revision = "0013_ocr_recovery"
down_revision = "0012_keycloak_account_status"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "documents", sa.Column("ocr_attempts", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column("documents", sa.Column("ocr_lease_until", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("documents", "ocr_lease_until")
    op.drop_column("documents", "ocr_attempts")
