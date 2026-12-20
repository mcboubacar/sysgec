"""enforce the five-level organisation and document workflow metadata"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0008_business_workflows"
down_revision = "0007_notifications"
branch_labels = None
depends_on = None


def upgrade() -> None:
    uuid = postgresql.UUID(as_uuid=True)

    op.add_column(
        "organizational_units",
        sa.Column("level", sa.Integer(), nullable=False, server_default="1"),
    )
    op.create_check_constraint(
        "ck_organizational_units_level_1_5",
        "organizational_units",
        "level BETWEEN 1 AND 5",
    )

    # Existing installations receive a technical root so every provisioned
    # account has an explicit organisational attachment after the migration.
    op.execute(
        sa.text(
            "INSERT INTO organizational_units (id, name, code, level, is_active) "
            "VALUES ('00000000-0000-0000-0000-000000000005'::uuid, "
            "'Organisation à compléter', 'ORG-ROOT', 1, true) "
            "ON CONFLICT (code) DO NOTHING"
        )
    )
    op.add_column("users", sa.Column("organizational_unit_id", uuid, nullable=True))
    op.add_column(
        "users",
        sa.Column("job_function", sa.String(200), nullable=False, server_default="À définir"),
    )
    op.execute(
        sa.text(
            "UPDATE users SET organizational_unit_id = "
            "(SELECT id FROM organizational_units WHERE code = 'ORG-ROOT') "
            "WHERE organizational_unit_id IS NULL"
        )
    )
    op.alter_column("users", "organizational_unit_id", nullable=False)
    op.create_foreign_key(
        "fk_users_organizational_unit",
        "users",
        "organizational_units",
        ["organizational_unit_id"],
        ["id"],
    )

    op.add_column("incoming_details", sa.Column("scan_document_id", uuid, nullable=True))
    op.add_column("incoming_details", sa.Column("scanned_at", sa.DateTime(timezone=True)))
    op.add_column("incoming_details", sa.Column("scan_archived_at", sa.DateTime(timezone=True)))
    op.create_foreign_key(
        "fk_incoming_details_scan_document",
        "incoming_details",
        "documents",
        ["scan_document_id"],
        ["id"],
    )

    purpose = postgresql.ENUM("INFORMATION", "ACTION", name="assignmentpurpose", create_type=False)
    purpose.create(op.get_bind(), checkfirst=True)
    op.add_column(
        "assignments",
        sa.Column("purpose", purpose, nullable=False, server_default="ACTION"),
    )
    op.add_column("document_versions", sa.Column("scanned_at", sa.DateTime(timezone=True)))
    op.add_column("document_versions", sa.Column("archived_at", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("document_versions", "archived_at")
    op.drop_column("document_versions", "scanned_at")
    op.drop_column("assignments", "purpose")
    sa.Enum(name="assignmentpurpose").drop(op.get_bind(), checkfirst=True)
    op.drop_constraint("fk_incoming_details_scan_document", "incoming_details", type_="foreignkey")
    op.drop_column("incoming_details", "scan_archived_at")
    op.drop_column("incoming_details", "scanned_at")
    op.drop_column("incoming_details", "scan_document_id")
    op.drop_constraint("fk_users_organizational_unit", "users", type_="foreignkey")
    op.drop_column("users", "job_function")
    op.drop_column("users", "organizational_unit_id")
    op.drop_constraint("ck_organizational_units_level_1_5", "organizational_units", type_="check")
    op.drop_column("organizational_units", "level")
