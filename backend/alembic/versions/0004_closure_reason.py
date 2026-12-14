"""persist motivated no-reply closure"""

import sqlalchemy as sa
from alembic import op

revision = "0004_closure_reason"
down_revision = "0003_workflow"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("correspondences", sa.Column("closure_reason", sa.Text()))


def downgrade() -> None:
    op.drop_column("correspondences", "closure_reason")
