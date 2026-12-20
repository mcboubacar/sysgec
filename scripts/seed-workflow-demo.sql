-- Démonstration des workflows SYSGEC.
-- À exécuter après les migrations et le provisionnement Keycloak.
-- Idempotent et réservé à un environnement de démonstration.
BEGIN;

INSERT INTO organizational_units (id, name, code, parent_id, level, is_active)
VALUES
  ('10000000-0000-0000-0000-000000000005', 'Institution', 'INST', NULL, 1, true),
  ('10000000-0000-0000-0000-000000000001', 'Direction générale', 'DG', '10000000-0000-0000-0000-000000000005', 2, true),
  ('10000000-0000-0000-0000-000000000002', 'Direction administrative et financière', 'DAF', '10000000-0000-0000-0000-000000000001', 3, true),
  ('10000000-0000-0000-0000-000000000003', 'Service budget', 'BUDGET', '10000000-0000-0000-0000-000000000002', 4, true),
  ('10000000-0000-0000-0000-000000000004', 'Cellule engagements', 'ENGAGEMENTS', '10000000-0000-0000-0000-000000000003', 5, true)
ON CONFLICT (code) DO UPDATE SET
  name = EXCLUDED.name,
  parent_id = EXCLUDED.parent_id,
  level = EXCLUDED.level,
  is_active = true;

UPDATE users
SET organizational_unit_id = CASE email
    WHEN 'test-admin@sysgec.test' THEN '10000000-0000-0000-0000-000000000001'::uuid
    WHEN 'test-mail-office@sysgec.test' THEN '10000000-0000-0000-0000-000000000005'::uuid
    ELSE organizational_unit_id
  END,
  job_function = CASE email
    WHEN 'test-admin@sysgec.test' THEN 'Administrateur fonctionnel'
    WHEN 'test-mail-office@sysgec.test' THEN 'Agent du bureau courrier'
    ELSE job_function
  END
WHERE email IN ('test-admin@sysgec.test', 'test-mail-office@sysgec.test');

INSERT INTO roles (id, code, name) VALUES
  ('60000000-0000-0000-0000-000000000001', 'MAIL_OFFICE', 'Bureau courrier'),
  ('60000000-0000-0000-0000-000000000002', 'ROUTING_AUTHORITY', 'Structure de ventilation'),
  ('60000000-0000-0000-0000-000000000003', 'UNIT_MANAGER', 'Responsable de structure'),
  ('60000000-0000-0000-0000-000000000004', 'CASE_OFFICER', 'Agent chargé du dossier'),
  ('60000000-0000-0000-0000-000000000005', 'APPROVER', 'Validateur'),
  ('60000000-0000-0000-0000-000000000006', 'SIGNATORY', 'Signataire'),
  ('60000000-0000-0000-0000-000000000007', 'FUNCTIONAL_ADMIN', 'Administrateur fonctionnel')
ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;

INSERT INTO user_role_scopes (id, user_id, role_id, organizational_unit_id)
SELECT md5(x.email || x.role_code || x.unit_id::text)::uuid, u.id, r.id, x.unit_id
FROM (VALUES
  ('test-mail-office@sysgec.test', 'MAIL_OFFICE', '10000000-0000-0000-0000-000000000005'::uuid),
  ('test-admin@sysgec.test', 'FUNCTIONAL_ADMIN', '10000000-0000-0000-0000-000000000001'::uuid),
  ('test-admin@sysgec.test', 'ROUTING_AUTHORITY', '10000000-0000-0000-0000-000000000001'::uuid)
) AS x(email, role_code, unit_id)
JOIN users u ON u.email = x.email
JOIN roles r ON r.code::text = x.role_code
ON CONFLICT (user_id, role_id, organizational_unit_id) DO NOTHING;

INSERT INTO correspondences (id, type, reference, subject, summary, letter_date, registered_at, priority, confidentiality, status, responsible_unit_id, created_by)
SELECT '20000000-0000-0000-0000-000000000201', 'INCOMING', 'ARR-WF-0001', 'Demande de réunion de coordination', 'À ventiler vers la direction compétente.', now() - interval '2 days', now() - interval '2 days', 'HIGH', 'NORMAL', 'PENDING_ROUTING', NULL, u.id
FROM users u WHERE u.email = 'test-mail-office@sysgec.test'
ON CONFLICT (reference) DO NOTHING;

INSERT INTO incoming_details (correspondence_id, external_reference, received_at, channel)
VALUES ('20000000-0000-0000-0000-000000000201', 'EXT-WF-001', now() - interval '2 days', 'COURRIER')
ON CONFLICT (correspondence_id) DO UPDATE SET external_reference = EXCLUDED.external_reference;

INSERT INTO documents (id, correspondence_id, original_filename, mime_type, size_bytes, sha256, storage_key, security_status, ocr_status, created_by)
SELECT '30000000-0000-0000-0000-000000000201', '20000000-0000-0000-0000-000000000201', 'arrive-0001.pdf', 'application/pdf', 1, repeat('a', 64), 'demo/arrive-0001.pdf', 'CLEAN', 'COMPLETED', u.id
FROM users u WHERE u.email = 'test-mail-office@sysgec.test'
ON CONFLICT (id) DO NOTHING;

UPDATE incoming_details
SET scan_document_id = '30000000-0000-0000-0000-000000000201', scanned_at = now() - interval '1 day', scan_archived_at = now() - interval '1 day'
WHERE correspondence_id = '20000000-0000-0000-0000-000000000201';

INSERT INTO correspondences (id, type, reference, subject, summary, letter_date, registered_at, priority, confidentiality, status, responsible_unit_id, created_by)
SELECT '20000000-0000-0000-0000-000000000202', 'INCOMING', 'ARR-WF-0002', 'Transmission du rapport annuel', 'Courrier reçu pour suite à donner.', now() - interval '5 days', now() - interval '5 days', 'NORMAL', 'NORMAL', 'IN_PROGRESS', '10000000-0000-0000-0000-000000000003', u.id
FROM users u WHERE u.email = 'test-mail-office@sysgec.test'
ON CONFLICT (reference) DO NOTHING;

INSERT INTO incoming_details (correspondence_id, external_reference, received_at, channel, scanned_at, scan_archived_at)
VALUES ('20000000-0000-0000-0000-000000000202', 'EXT-WF-002', now() - interval '5 days', 'EMAIL', now() - interval '4 days', now() - interval '4 days')
ON CONFLICT (correspondence_id) DO UPDATE SET scan_archived_at = EXCLUDED.scan_archived_at;

INSERT INTO assignments (id, correspondence_id, organizational_unit_id, kind, purpose, status, created_by)
SELECT '40000000-0000-0000-0000-000000000201', '20000000-0000-0000-0000-000000000202', '10000000-0000-0000-0000-000000000003', 'RESPONSIBLE', 'ACTION', 'ACTIVE', u.id
FROM users u WHERE u.email = 'test-mail-office@sysgec.test'
ON CONFLICT (id) DO NOTHING;

INSERT INTO correspondences (id, type, reference, subject, summary, letter_date, registered_at, priority, confidentiality, status, created_by)
SELECT '20000000-0000-0000-0000-000000000203', 'OUTGOING', 'DEP-WF-0001', 'Réponse à la demande de réunion', 'Brouillon modifiable avant validation.', now() - interval '1 day', now() - interval '1 day', 'NORMAL', 'NORMAL', 'DRAFT', u.id
FROM users u WHERE u.email = 'test-mail-office@sysgec.test'
ON CONFLICT (reference) DO NOTHING;
INSERT INTO outgoing_details (correspondence_id, origin) VALUES ('20000000-0000-0000-0000-000000000203', 'REPLY') ON CONFLICT DO NOTHING;
INSERT INTO document_versions (id, correspondence_id, version_number, kind, content_text, mime_type, created_by)
SELECT '50000000-0000-0000-0000-000000000201', '20000000-0000-0000-0000-000000000203', 1, 'DRAFT', 'Projet de réponse à modifier avant validation.', 'text/plain', u.id
FROM users u WHERE u.email = 'test-mail-office@sysgec.test'
ON CONFLICT (correspondence_id, version_number) DO NOTHING;

INSERT INTO correspondences (id, type, reference, subject, summary, letter_date, registered_at, priority, confidentiality, status, created_by)
SELECT '20000000-0000-0000-0000-000000000204', 'OUTGOING', 'DEP-WF-0002', 'Invitation institutionnelle', 'Document signé scanné et archivé, prêt à être enregistré.', now() - interval '3 days', now() - interval '3 days', 'HIGH', 'NORMAL', 'SIGNED', u.id
FROM users u WHERE u.email = 'test-admin@sysgec.test'
ON CONFLICT (reference) DO NOTHING;
INSERT INTO outgoing_details (correspondence_id, origin) VALUES ('20000000-0000-0000-0000-000000000204', 'SPONTANEOUS') ON CONFLICT DO NOTHING;
INSERT INTO document_versions (id, correspondence_id, version_number, kind, content_text, storage_key, mime_type, is_locked, scanned_at, archived_at, created_by)
SELECT '50000000-0000-0000-0000-000000000202', '20000000-0000-0000-0000-000000000204', 1, 'SIGNED', 'Invitation signée.', 'demo/signe-0002.pdf', 'application/pdf', true, now() - interval '1 day', now() - interval '1 day', u.id
FROM users u WHERE u.email = 'test-admin@sysgec.test'
ON CONFLICT (correspondence_id, version_number) DO NOTHING;

COMMIT;
