# API phases 1 à 6

| Méthode | Route | Accès |
|---|---|---|
| GET | `/health` | public, diagnostic minimal |
| GET | `/api/v1/me` | OIDC + utilisateur provisionné |
| GET | `/api/v1/organization/units` | OIDC |
| POST | `/api/v1/organization/units` | rôle `FUNCTIONAL_ADMIN` |
| POST | `/api/v1/incoming` | rôle `MAIL_OFFICE` |
| GET | `/api/v1/incoming?offset=0&limit=50` | `MAIL_OFFICE` ou `ROUTING_AUTHORITY` |
| GET | `/api/v1/correspondences/{id}` | `MAIL_OFFICE` ou `ROUTING_AUTHORITY` |
| POST | `/api/v1/correspondences/{id}/submit-routing` | `ROUTING_AUTHORITY` |
| POST | `/api/v1/correspondences/{id}/assign` | `ROUTING_AUTHORITY` |
| POST | `/api/v1/correspondences/{id}/assign-copy` | `ROUTING_AUTHORITY` |
| POST | `/api/v1/correspondences/{id}/start` | `UNIT_MANAGER` ou `CASE_OFFICER` dans le périmètre |
| POST | `/api/v1/correspondences/{id}/instructions` | autorité de ventilation ou unité responsable |
| POST | `/api/v1/correspondences/{id}/request-contribution` | unité responsable |
| POST | `/api/v1/correspondences/{id}/complete-contribution` | unité contributrice |
| POST | `/api/v1/correspondences/{id}/prepare-reply` | unité responsable |
| POST | `/api/v1/correspondences/{id}/close-without-reply` | unité responsable ou ventilation |
| POST | `/api/v1/outgoing` | `MAIL_OFFICE`, `UNIT_MANAGER` ou `CASE_OFFICER` |
| GET | `/api/v1/outgoing?offset=0&limit=50` | rôles courrier départ |
| POST | `/api/v1/outgoing/{id}/versions` | rédacteur autorisé, état `DRAFT`/`RETURNED` |
| POST | `/api/v1/outgoing/{id}/submit` | rédacteur autorisé |
| POST | `/api/v1/outgoing/{id}/approve` | `APPROVER` |
| POST | `/api/v1/outgoing/{id}/reject` | `APPROVER`, commentaire requis |
| POST | `/api/v1/outgoing/{id}/request-signature` | `APPROVER` |
| POST | `/api/v1/outgoing/{id}/sign` | `SIGNATORY` |
| POST | `/api/v1/outgoing/{id}/register` | `MAIL_OFFICE` |
| POST | `/api/v1/outgoing/{id}/dispatch` | `MAIL_OFFICE` |
| POST | `/api/v1/outgoing/{id}/close` | `MAIL_OFFICE` |
| POST | `/api/v1/correspondences/{id}/documents` | lecteur métier autorisé, multipart `file` |
| GET | `/api/v1/documents/{id}/download` | lecteur du courrier, document propre uniquement |
| POST | `/api/v1/documents/{id}/retry-ocr` | lecteur du courrier |
| GET | `/api/v1/search?q=...` | habilitation recherche et périmètre métier |
| POST | `/api/v1/correspondences/{id}/archive` | `MAIL_OFFICE` ou `ROUTING_AUTHORITY`, courrier clôturé |
| GET | `/api/v1/archive` | `ARCHIVE_READER`, `MAIL_OFFICE` ou `ROUTING_AUTHORITY` |
| POST | `/api/v1/correspondences/{id}/archive/reopen` | `FUNCTIONAL_ADMIN` ou `AUDITOR`, motif requis |
| GET | `/api/v1/notifications?unread_only=true` | utilisateur authentifié, ses notifications uniquement |
| POST | `/api/v1/notifications/{id}/read` | destinataire de la notification |
| GET | `/api/v1/dashboard` | reporting global ou périmètre d’entité |
| GET | `/api/v1/reports/correspondences/export?format=csv|xlsx` | reporting global ou périmètre d’entité |

OpenAPI est exposé par FastAPI sous `/docs` et `/openapi.json`. Les commandes de transition exigent `expected_row_version` et refusent les états incompatibles. Les versions signées sont verrouillées. La référence fournie à la signature est un pointeur de dépôt à contrôler par le stockage objet privé de la phase documentaire ; elle ne constitue pas une signature électronique cryptographique.

Le dépôt limite la taille selon `MAX_UPLOAD_BYTES`, accepte les formats configurés et conserve l’original dans S3/MinIO. Les PDF et images propres sont mis en file OCR ; le texte résultant est indexé après normalisation. La recherche applique les habilitations avant de retourner les résultats.

Le tableau de bord calcule les indicateurs sur `registered_at`, `closed_at` et `due_at` ; les exports reprennent le même périmètre d’accès. Les échéances sont notifiées par une tâche Celery Beat toutes les 15 minutes avec déduplication.

