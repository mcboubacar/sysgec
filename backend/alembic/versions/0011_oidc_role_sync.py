"""Track the newest accepted OIDC role claims for each account."""

import sqlalchemy as sa
from alembic import op

revision = "0011_oidc_role_sync"
down_revision = "0010_oidc_unit_sync"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("oidc_roles_iat", sa.BigInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "oidc_roles_iat")
