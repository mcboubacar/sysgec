"""phase 6 notifications"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0007_notifications"
down_revision = "0006_documents"
branch_labels = None
depends_on = None


def upgrade() -> None:
    uuid = postgresql.UUID(as_uuid=True)
    op.create_table(
        "notifications",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("recipient_user_id", uuid, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("correspondence_id", uuid, sa.ForeignKey("correspondences.id")),
        sa.Column("notification_type", sa.String(50), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("message", sa.String(1000), nullable=False),
        sa.Column("dedupe_key", sa.String(255), unique=True),
        sa.Column("read_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index(
        "ix_notifications_recipient_created",
        "notifications",
        ["recipient_user_id", "created_at"],
    )
    op.create_index(
        "ix_notifications_correspondence",
        "notifications",
        ["correspondence_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_notifications_correspondence", table_name="notifications")
    op.drop_index("ix_notifications_recipient_created", table_name="notifications")
    op.drop_table("notifications")
