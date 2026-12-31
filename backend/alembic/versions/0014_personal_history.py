"""Destination des traitements et reprise des opérations métier déjà auditées."""

import sqlalchemy as sa
from alembic import op

revision = "0014_personal_history"
down_revision = "0013_ocr_recovery"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("workflow_events", sa.Column("destination", sa.Text()))
    op.create_index(
        "ix_workflow_events_actor_time", "workflow_events", ["actor_user_id", "created_at", "id"]
    )
    # Seules ces actions réussies n'étaient pas encore dans la chronologie.
    # Le journal d'audit reste intact. On conserve l'identité et la date originales.
    op.execute("""
        INSERT INTO workflow_events (id, correspondence_id, actor_user_id, action, created_at)
        SELECT a.id, c.id, a.actor_user_id, a.action, a.created_at
        FROM audit_logs a JOIN correspondences c ON c.id::text = a.resource_id
        WHERE a.resource_type = 'correspondence' AND a.actor_user_id IS NOT NULL
          AND a.action IN ('COPY_ASSIGNED', 'INSTRUCTION_ADDED', 'INCOMING_SCAN_ARCHIVED',
                           'CORRESPONDENCE_ARCHIVED', 'ARCHIVE_REOPENED')
        UNION ALL
        SELECT a.id, d.correspondence_id, a.actor_user_id, a.action, a.created_at
        FROM audit_logs a JOIN documents d ON d.id::text = a.resource_id
        WHERE a.resource_type = 'document' AND a.actor_user_id IS NOT NULL
          AND a.action = 'ARCHIVE_SCAN_ADDED'
        ON CONFLICT (id) DO NOTHING
    """)
    # Une seule affectation correspondante à la date de l'événement. PostgreSQL
    # utilise le même horodatage de transaction pour les deux insertions.
    op.execute("""
        WITH targets AS (
            SELECT e.id, min(o.name || ' (' || o.code || ')' ||
                CASE WHEN e.action IN ('ASSIGNED','COPY_ASSIGNED')
                     THEN coalesce(' · ' || u.display_name, '') ELSE '' END) AS label
            FROM workflow_events e
            JOIN assignments a ON a.correspondence_id = e.correspondence_id
            JOIN organizational_units o ON o.id = a.organizational_unit_id
            LEFT JOIN users u ON u.id = a.assigned_user_id
            WHERE (e.action IN ('STARTED','CONTRIBUTION_COMPLETED') AND a.kind = 'RESPONSIBLE'
                    AND a.assigned_at <= e.created_at
                    AND (a.ended_at IS NULL OR a.ended_at > e.created_at))
               OR (a.assigned_at = e.created_at AND a.created_by = e.actor_user_id AND (
                       (e.action = 'ASSIGNED' AND a.kind = 'RESPONSIBLE')
                    OR (e.action = 'COPY_ASSIGNED' AND a.kind = 'COPY')
                    OR (e.action = 'CONTRIBUTION_REQUESTED' AND a.kind = 'CONTRIBUTION')))
            GROUP BY e.id HAVING count(*) = 1
        )
        UPDATE workflow_events e SET destination = targets.label FROM targets
        WHERE e.id = targets.id AND e.destination IS NULL
    """)
    op.execute("""
        WITH recipients AS (
            SELECT p.correspondence_id,
                   string_agg(c.name || CASE WHEN coalesce(c.organization,'') = '' THEN ''
                       ELSE ' (' || c.organization || ')' END, ' · ' ORDER BY c.name, c.id) AS label
            FROM correspondence_parties p JOIN contacts c ON c.id = p.contact_id
            WHERE p.role = 'RECIPIENT' GROUP BY p.correspondence_id
        )
        UPDATE workflow_events e SET destination = recipients.label FROM recipients
        WHERE e.correspondence_id = recipients.correspondence_id AND e.action = 'DISPATCHED'
          AND e.destination IS NULL
    """)


def downgrade() -> None:
    # Conserver les événements métier, y compris ceux repris du journal.
    op.drop_index("ix_workflow_events_actor_time", table_name="workflow_events")
    op.drop_column("workflow_events", "destination")
