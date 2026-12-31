"""Catalogue additif des habilitations de confidentialité Keycloak."""

import uuid

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0016_confidentiality_clearances"
down_revision = "0015_keywords"
branch_labels = None
depends_on = None

ROLE_NAMES = {
    "CLEARANCE_RESTRICTED": "Habilitation restreinte",
    "CLEARANCE_CONFIDENTIAL": "Habilitation confidentielle",
    "CLEARANCE_HIGHLY_CONFIDENTIAL": "Habilitation hautement confidentielle",
}


def upgrade() -> None:
    # PostgreSQL doit valider l'extension de l'enum avant son premier usage.
    with op.get_context().autocommit_block():
        for code in ROLE_NAMES:
            op.execute(f"ALTER TYPE rolecode ADD VALUE IF NOT EXISTS '{code}'")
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
    # Conserver les rôles et l'enum pour ne pas invalider les comptes habilités.
    pass
