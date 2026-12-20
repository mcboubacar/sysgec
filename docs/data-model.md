# Modèle de données

```mermaid
erDiagram
  ORGANIZATIONAL_UNITS ||--o{ ORGANIZATIONAL_UNITS : parent
  USERS ||--o{ USER_ROLE_SCOPES : receives
  ROLES ||--o{ USER_ROLE_SCOPES : grants
  ORGANIZATIONAL_UNITS ||--o{ USER_ROLE_SCOPES : scopes
  USERS ||--o{ AUDIT_LOGS : acts
  ORGANIZATIONAL_UNITS { uuid id PK; string code UK; string name; int level 1_to_5; uuid parent_id FK }
  USERS { uuid id PK; string oidc_subject UK; string email UK; uuid organizational_unit_id FK; string job_function; boolean is_active }
  ROLES { uuid id PK; string code UK; string name }
  USER_ROLE_SCOPES { uuid id PK; uuid user_id FK; uuid role_id FK; uuid organizational_unit_id FK }
  AUDIT_LOGS { uuid id PK; uuid actor_user_id FK; string action; string resource_type; string resource_id; datetime created_at }
  CORRESPONDENCES ||--|| INCOMING_DETAILS : describes
  CORRESPONDENCES ||--o{ CORRESPONDENCE_PARTIES : has
  CONTACTS ||--o{ CORRESPONDENCE_PARTIES : participates
  CORRESPONDENCES ||--o{ WORKFLOW_EVENTS : records
  CORRESPONDENCES { uuid id PK; string type; string reference UK; string subject; string status; string confidentiality; string priority; text closure_reason; int row_version }
  INCOMING_DETAILS { uuid correspondence_id PK; string external_reference; datetime received_at; string channel; uuid scan_document_id FK; datetime scanned_at; datetime scan_archived_at }
  CONTACTS { uuid id PK; string name; string organization }
  CORRESPONDENCE_PARTIES { uuid id PK; uuid correspondence_id FK; uuid contact_id FK; string role }
  WORKFLOW_EVENTS { uuid id PK; uuid correspondence_id FK; string action; string previous_status; string new_status; datetime created_at }
  CORRESPONDENCES ||--o{ ASSIGNMENTS : receives
  CORRESPONDENCES ||--o{ INSTRUCTIONS : has
  CORRESPONDENCES ||--o{ CONTRIBUTION_REQUESTS : requests
  ORGANIZATIONAL_UNITS ||--o{ ASSIGNMENTS : scopes
  ASSIGNMENTS { uuid id PK; uuid correspondence_id FK; uuid organizational_unit_id FK; string kind; string purpose; string status; datetime due_at }
  INSTRUCTIONS { uuid id PK; uuid correspondence_id FK; uuid assignment_id FK; text text; datetime due_at }
  CONTRIBUTION_REQUESTS { uuid id PK; uuid correspondence_id FK; uuid target_unit_id FK; string status; text request_text; text response_text }
  CORRESPONDENCES ||--|| OUTGOING_DETAILS : describes
  CORRESPONDENCES ||--o{ DOCUMENT_VERSIONS : versions
  CORRESPONDENCES ||--o{ APPROVALS : approvals
  CORRESPONDENCES ||--o{ SIGNATURES : signatures
  CORRESPONDENCES ||--o{ DISPATCHES : dispatches
  CORRESPONDENCES ||--o{ CORRESPONDENCE_LINKS : relates
  OUTGOING_DETAILS { uuid correspondence_id PK; string origin; string official_number UK; string reservation_reference UK }
  DOCUMENT_VERSIONS { uuid id PK; uuid correspondence_id FK; int version_number; string kind; boolean is_locked; string storage_key; datetime scanned_at; datetime archived_at }
  APPROVALS { uuid id PK; uuid correspondence_id FK; uuid document_version_id FK; string status; text comment }
  SIGNATURES { uuid id PK; uuid correspondence_id FK; uuid document_version_id FK; string mode; string signed_document_reference }
  DISPATCHES { uuid id PK; uuid correspondence_id FK; string proof_reference; datetime dispatched_at }
  CORRESPONDENCE_LINKS { uuid id PK; uuid source_id FK; uuid target_id FK; string relation }
  CORRESPONDENCES ||--o{ DOCUMENTS : contains
  DOCUMENTS ||--o{ DOCUMENT_VERSIONS : references
  CORRESPONDENCES ||--o| ARCHIVE_RECORDS : archives
  DOCUMENTS { uuid id PK; uuid correspondence_id FK; string original_filename; string mime_type; bigint size_bytes; string sha256 UK; string storage_key UK; string security_status; string ocr_status; text normalized_text }
  ARCHIVE_RECORDS { uuid id PK; uuid correspondence_id UK; datetime archived_at; string retention_rule; string physical_location; uuid final_document_id FK; datetime reopened_at; text reopened_reason }
  USERS ||--o{ NOTIFICATIONS : receives
  CORRESPONDENCES ||--o{ NOTIFICATIONS : concerns
  NOTIFICATIONS { uuid id PK; uuid recipient_user_id FK; uuid correspondence_id FK; string notification_type; string title; string message; string dedupe_key UK; datetime read_at; datetime created_at }
```

Les migrations `0001` à `0008` créent progressivement ces tables. Les UUID sont techniques ; les numéros administratifs sont séparés et séquencés transactionnellement. `DOCUMENTS` conserve les originaux dans l’objet privé ; la base ne contient que les métadonnées, le condensat et le texte OCR normalisé. `NOTIFICATIONS` appartient à l’utilisateur destinataire et sa clé de déduplication protège les tâches périodiques. La migration `0008` trace le scan et l’archivage préalable du courrier arrivé ainsi que du document signé sortant.

