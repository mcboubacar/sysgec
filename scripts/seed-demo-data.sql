-- Données de démonstration locales SYSGEC.
-- Idempotent : les références et clés de déduplication sont stables.
-- Ne pas utiliser ce jeu de données en production.

BEGIN;

INSERT INTO organizational_units (id, name, code, is_active)
VALUES
  ('10000000-0000-0000-0000-000000000001', 'Direction générale', 'DG', true),
  ('10000000-0000-0000-0000-000000000002', 'Direction administrative et financière', 'DAF', true)
ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name, is_active = EXCLUDED.is_active;

INSERT INTO correspondences (
  id, type, reference, subject, summary, letter_date, registered_at, priority,
  confidentiality, status, responsible_unit_id, created_by
)
SELECT
  '20000000-0000-0000-0000-000000000001', 'INCOMING',
  'ARR-DEMO-0001', 'Demande de réunion de coordination',
  'Proposition de réunion entre les directions.', now() - interval '2 days',
  now() - interval '2 days', 'HIGH', 'NORMAL', 'PENDING_ROUTING',
  '10000000-0000-0000-0000-000000000001', u.id
FROM users u WHERE u.email = 'test-mail-office@sysgec.test'
ON CONFLICT (reference) DO NOTHING;

INSERT INTO incoming_details (correspondence_id, external_reference, received_at, channel)
VALUES ('20000000-0000-0000-0000-000000000001', 'EXT-DEMO-001', now() - interval '2 days', 'COURRIER')
ON CONFLICT (correspondence_id) DO NOTHING;

INSERT INTO correspondences (
  id, type, reference, subject, summary, letter_date, registered_at, priority,
  confidentiality, status, responsible_unit_id, created_by
)
SELECT
  '20000000-0000-0000-0000-000000000002', 'INCOMING',
  'ARR-DEMO-0002', 'Transmission du rapport annuel',
  'Rapport annuel transmis pour examen.', now() - interval '5 days',
  now() - interval '5 days', 'NORMAL', 'NORMAL', 'IN_PROGRESS',
  '10000000-0000-0000-0000-000000000002', u.id
FROM users u WHERE u.email = 'test-mail-office@sysgec.test'
ON CONFLICT (reference) DO NOTHING;

INSERT INTO incoming_details (correspondence_id, external_reference, received_at, channel)
VALUES ('20000000-0000-0000-0000-000000000002', 'EXT-DEMO-002', now() - interval '5 days', 'EMAIL')
ON CONFLICT (correspondence_id) DO NOTHING;

INSERT INTO correspondences (
  id, type, reference, subject, summary, letter_date, registered_at, priority,
  confidentiality, status, created_by
)
SELECT
  '20000000-0000-0000-0000-000000000101', 'OUTGOING',
  'DEP-DEMO-0001', 'Réponse à la demande de réunion',
  'Projet de réponse en cours de préparation.', now() - interval '1 day',
  now() - interval '1 day', 'NORMAL', 'NORMAL', 'DRAFT', u.id
FROM users u WHERE u.email = 'test-mail-office@sysgec.test'
ON CONFLICT (reference) DO NOTHING;

INSERT INTO outgoing_details (correspondence_id, origin)
VALUES ('20000000-0000-0000-0000-000000000101', 'SPONTANEOUS')
ON CONFLICT (correspondence_id) DO NOTHING;

INSERT INTO document_versions (
  id, correspondence_id, version_number, kind, content_text, mime_type, created_by
)
SELECT
  '30000000-0000-0000-0000-000000000101',
  '20000000-0000-0000-0000-000000000101', 1, 'DRAFT',
  'Madame, Monsieur,\n\nNous accusons réception de votre demande et vous proposons une réunion de coordination.',
  'text/plain', u.id
FROM users u WHERE u.email = 'test-mail-office@sysgec.test'
ON CONFLICT (correspondence_id, version_number) DO NOTHING;

INSERT INTO correspondences (
  id, type, reference, subject, summary, letter_date, registered_at, priority,
  confidentiality, status, created_by
)
SELECT
  '20000000-0000-0000-0000-000000000102', 'OUTGOING',
  'DEP-DEMO-0002', 'Invitation à la réunion de coordination',
  'Invitation prête pour validation.', now() - interval '3 days',
  now() - interval '3 days', 'HIGH', 'NORMAL', 'PENDING_APPROVAL', u.id
FROM users u WHERE u.email = 'test-admin@sysgec.test'
ON CONFLICT (reference) DO NOTHING;

INSERT INTO outgoing_details (correspondence_id, origin)
VALUES ('20000000-0000-0000-0000-000000000102', 'SPONTANEOUS')
ON CONFLICT (correspondence_id) DO NOTHING;

INSERT INTO document_versions (
  id, correspondence_id, version_number, kind, content_text, mime_type, created_by
)
SELECT
  '30000000-0000-0000-0000-000000000102',
  '20000000-0000-0000-0000-000000000102', 1, 'DRAFT',
  'Madame, Monsieur,\n\nVous êtes cordialement invité à participer à la réunion de coordination.',
  'text/plain', u.id
FROM users u WHERE u.email = 'test-admin@sysgec.test'
ON CONFLICT (correspondence_id, version_number) DO NOTHING;

INSERT INTO workflow_events (id, correspondence_id, actor_user_id, action, new_status)
SELECT '40000000-0000-0000-0000-000000000001', '20000000-0000-0000-0000-000000000001', u.id, 'DEMO_REGISTERED', 'PENDING_ROUTING'
FROM users u WHERE u.email = 'test-mail-office@sysgec.test'
ON CONFLICT (id) DO NOTHING;

INSERT INTO workflow_events (id, correspondence_id, actor_user_id, action, new_status)
SELECT '40000000-0000-0000-0000-000000000002', '20000000-0000-0000-0000-000000000002', u.id, 'DEMO_REGISTERED', 'IN_PROGRESS'
FROM users u WHERE u.email = 'test-mail-office@sysgec.test'
ON CONFLICT (id) DO NOTHING;

INSERT INTO notifications (
  id, recipient_user_id, correspondence_id, notification_type, title, message, dedupe_key
)
SELECT
  '50000000-0000-0000-0000-000000000001', u.id,
  '20000000-0000-0000-0000-000000000001', 'DEMO_ASSIGNMENT',
  'Courrier à examiner', 'Le courrier ARR-DEMO-0001 attend une orientation.', 'demo-assignment-test-mail-office'
FROM users u WHERE u.email = 'test-mail-office@sysgec.test'
ON CONFLICT (dedupe_key) DO NOTHING;

INSERT INTO notifications (
  id, recipient_user_id, correspondence_id, notification_type, title, message, dedupe_key
)
SELECT
  '50000000-0000-0000-0000-000000000002', u.id,
  '20000000-0000-0000-0000-000000000102', 'DEMO_APPROVAL',
  'Courrier à valider', 'Le courrier DEP-DEMO-0002 attend une validation.', 'demo-approval-test-admin'
FROM users u WHERE u.email = 'test-admin@sysgec.test'
ON CONFLICT (dedupe_key) DO NOTHING;

COMMIT;
