"""Record the Keycloak account state separately from local activation."""

import sqlalchemy as sa
from alembic import op

revision = "0012_keycloak_account_status"
down_revision = "0011_oidc_role_sync"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("keycloak_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column("users", sa.Column("keycloak_disabled_at", sa.BigInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "keycloak_disabled_at")
    op.drop_column("users", "keycloak_enabled")
