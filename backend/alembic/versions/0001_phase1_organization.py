"""phase 1 organization and audit tables"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_phase1"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    role_code = postgresql.ENUM(
        "MAIL_OFFICE",
        "ROUTING_AUTHORITY",
        "UNIT_MANAGER",
        "CASE_OFFICER",
        "APPROVER",
        "SIGNATORY",
        "ARCHIVE_READER",
        "FUNCTIONAL_ADMIN",
        "SYSTEM_ADMIN",
        "AUDITOR",
        name="rolecode",
        create_type=False,
    )
    role_code.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "organizational_units",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("code", sa.String(50), nullable=False, unique=True),
        sa.Column(
            "parent_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizational_units.id")
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("oidc_subject", sa.String(255), nullable=False, unique=True),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("display_name", sa.String(200), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_table(
        "roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", role_code, nullable=False, unique=True),
        sa.Column("name", sa.String(200), nullable=False),
    )
    op.create_table(
        "user_role_scopes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False
        ),
        sa.Column(
            "role_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("roles.id"), nullable=False
        ),
        sa.Column(
            "organizational_unit_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizational_units.id"),
        ),
        sa.UniqueConstraint("user_id", "role_id", "organizational_unit_id"),
    )
    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id")),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(100), nullable=False),
        sa.Column("resource_id", sa.String(100)),
        sa.Column("metadata_json", sa.Text()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("user_role_scopes")
    op.drop_table("roles")
    op.drop_table("users")
    op.drop_table("organizational_units")
    sa.Enum(name="rolecode").drop(op.get_bind(), checkfirst=True)
