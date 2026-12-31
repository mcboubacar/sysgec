"""Complete the business-role catalogue used by OIDC provisioning."""

import uuid

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0009_provisioning_roles"
down_revision = "0008_business_workflows"
branch_labels = None
depends_on = None

ROLE_NAMES = {
    "MAIL_OFFICE": "Bureau du courrier",
    "ROUTING_AUTHORITY": "Autorité de ventilation",
    "UNIT_MANAGER": "Responsable d’unité",
    "CASE_OFFICER": "Agent chargé de dossier",
    "APPROVER": "Approbateur",
    "SIGNATORY": "Signataire",
    "ARCHIVE_READER": "Lecteur des archives",
    "FUNCTIONAL_ADMIN": "Administrateur fonctionnel",
    "SYSTEM_ADMIN": "Administrateur technique",
    "AUDITOR": "Auditeur",
}


def upgrade() -> None:
    role_table = sa.table(
        "roles",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("code", postgresql.ENUM(*ROLE_NAMES, name="rolecode", create_type=False)),
        sa.column("name", sa.String()),
    )
    statement = postgresql.insert(role_table)
    op.get_bind().execute(
        statement.on_conflict_do_nothing(index_elements=[role_table.c.code]),
        [{"id": uuid.uuid4(), "code": code, "name": name} for code, name in ROLE_NAMES.items()],
    )


def downgrade() -> None:
    # Retain catalogue entries because accounts provisioned since upgrade may reference them.
    pass
