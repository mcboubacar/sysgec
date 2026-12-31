"""Track the newest accepted OIDC unit claim for each managed account."""

import sqlalchemy as sa
from alembic import op

revision = "0010_oidc_unit_sync"
down_revision = "0009_provisioning_roles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("oidc_unit_iat", sa.BigInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "oidc_unit_iat")
