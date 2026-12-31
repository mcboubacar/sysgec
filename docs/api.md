# API phases 1 à 6

| Méthode | Route | Accès |
|---|---|---|
| GET | `/health` | public, diagnostic minimal |
| GET | `/api/v1/me` | OIDC + utilisateur provisionné |
| GET | `/api/v1/organization/units` | OIDC |
| POST | `/api/v1/organization/units` | rôle `FUNCTIONAL_ADMIN` |
| POST | `/api/v1/incoming` | rôle `MAIL_OFFICE` ; `follow_up_to_id` optionnel pour créer dans la même transaction un nouvel entrant lié à un entrant clôturé accessible, sans abaisser sa confidentialité |
| GET | `/api/v1/incoming?offset=0&limit=50` | Courriers adressés au compte courant par ventilation |
| GET | `/api/v1/incoming?vue=entite` | Courriers actuellement sous la responsabilité d’une unité du compte ; rôle de traitement requis et droits individuels/confidentialité toujours appliqués avant pagination, y compris le refus au responsable d’un dossier normal confié nominativement à un collègue |
| GET | `/api/v1/correspondences/{id}` | Bureau du courrier, autorité de ventilation ou destinataire habilité |
| GET | `/api/v1/correspondences/{id}/history?offset=0&limit=50` | habilitation métier et périmètre décrits ci-dessous ; destination exposée, événements techniques de mots-clés et scan masqués avant pagination |
| GET | `/api/v1/tasks/me?offset=0&limit=50` | Files d’intervention selon les rôles, affectations et unités du compte courant |
| POST | `/api/v1/correspondences/{id}/submit-routing` | `MAIL_OFFICE`, après archivage du scan ; l’affectation reste réservée à `ROUTING_AUTHORITY` |
| POST | `/api/v1/correspondences/{id}/assign` | `ROUTING_AUTHORITY` |
| POST | `/api/v1/correspondences/{id}/reassign` | `ROUTING_AUTHORITY` habilité au niveau du courrier ; état `ASSIGNED` ou `IN_PROGRESS`, version attendue, destinataire dans son périmètre |
| POST | `/api/v1/correspondences/{id}/assign-copy` | `ROUTING_AUTHORITY` |
| GET | `/api/v1/correspondences/{id}/eligible-assignees?unit_id={uuid}` | `ROUTING_AUTHORITY` et habilitation du niveau ; candidats actifs avec rôle de traitement et habilitation dans l’unité |

| POST | `/api/v1/correspondences/{id}/start` | `UNIT_MANAGER` ou `CASE_OFFICER` dans le périmètre |
| POST | `/api/v1/correspondences/{id}/instructions` | autorité de ventilation ou unité responsable |
| POST | `/api/v1/correspondences/{id}/request-contribution` | agent ou responsable de l’unité responsable, courrier normal en cours de traitement |
| GET | `/api/v1/correspondences/{id}/contribution` | agent ou responsable habilité sur la demande ouverte |
| GET | `/api/v1/correspondences/{id}/contribution-responses?offset=0&limit=20` | agent ou responsable de l’unité responsable du courrier arrivé, niveau normal |
| POST | `/api/v1/correspondences/{id}/complete-contribution` | mêmes droits que pour la lecture de la demande |
| POST | `/api/v1/correspondences/{id}/prepare-reply` | unité responsable |
| POST | `/api/v1/correspondences/{id}/close-with-reply` | `MAIL_OFFICE`, réponse liée et expédiée par le circuit officiel, autre auteur |
| POST | `/api/v1/correspondences/{id}/close-without-reply` | unité responsable ou ventilation |
| POST | `/api/v1/outgoing` | Création spontanée pour le bureau du courrier, les responsables et agents de traitement. Création de réponse réservée à l’affectation responsable. |
| GET | `/api/v1/outgoing?offset=0&limit=50` | Départs initiés par le compte courant, spontanés ou en réponse |
| POST | `/api/v1/outgoing/{id}/versions` | auteur habilité, état `DRAFT`/`RETURNED`, `expected_row_version` obligatoire |
| POST | `/api/v1/outgoing/{id}/submit` | rédacteur autorisé |
| POST | `/api/v1/outgoing/{id}/approve` | `APPROVER` |
| POST | `/api/v1/outgoing/{id}/reject` | `APPROVER`, commentaire requis |
| POST | `/api/v1/outgoing/{id}/request-signature` | `APPROVER` |
| POST | `/api/v1/outgoing/{id}/sign` | `SIGNATORY` |
| POST | `/api/v1/outgoing/{id}/register` | `MAIL_OFFICE` |
| POST | `/api/v1/outgoing/{id}/dispatch` | `MAIL_OFFICE` |
| POST | `/api/v1/outgoing/{id}/close` | `MAIL_OFFICE` |
| POST | `/api/v1/correspondences/{id}/documents` | lecteur métier autorisé, multipart `file` |
| POST | `/api/v1/correspondences/{id}/attachments` | ajout d’une pièce complémentaire : bureau du courrier ou intervenant responsable sur une arrivée active ; auteur sur un départ en brouillon ou retourné. Refus 403 hors habilitation, 409 hors état autorisé. |
| GET | `/api/v1/correspondences/{id}/documents` | lecteur du courrier, liste paginée des métadonnées sans texte ni clé de stockage ; `exclude_id` facultatif pour masquer la pièce principale déjà affichée |
| GET | `/api/v1/documents/{id}/download` | lecteur du courrier, document propre uniquement |
| GET | `/api/v1/documents/{id}/content` | lecteur du courrier, octets du document propre après contrôle des droits et audit ; réponse privée sans cache |
| GET | `/api/v1/documents/{id}/status` | lecteur du courrier, état OCR et sécurité sans texte extrait, après contrôle des droits et audit |
| POST | `/api/v1/documents/{id}/retry-ocr` | intervenant autorisé sur le courrier |
| GET | `/api/v1/search` | habilitation recherche et périmètre métier. Mot `q` ou filtres combinés, `mode=metadata` (fiche), `mode=documents` (texte extrait), `mode=all` par défaut. |
| POST | `/api/v1/correspondences/{id}/archive` | `MAIL_OFFICE`, courrier clôturé |
| GET | `/api/v1/archive` | `ARCHIVE_READER`, `MAIL_OFFICE` ou `ROUTING_AUTHORITY` |
| POST | `/api/v1/correspondences/{id}/archive/reopen` | `FUNCTIONAL_ADMIN` ou `AUDITOR`, motif requis |
| GET | `/api/v1/notifications?unread_only=true` | utilisateur authentifié, ses notifications uniquement |
| GET | `/api/v1/notifications/unread-count` | nombre entier de notifications visibles non lues, toutes pages confondues |
| POST | `/api/v1/notifications/{id}/read` | destinataire de la notification |
| GET | `/api/v1/dashboard` | reporting global ou périmètre d’entité |
| GET | `/api/v1/reports/correspondences/export?format=csv|xlsx` | reporting global ou périmètre d’entité |

OpenAPI est exposé par FastAPI sous `/docs` et `/openapi.json`. Les commandes de transition exigent `expected_row_version` et refusent les états incompatibles. Les versions signées sont verrouillées. La signature manuscrite est attestée par un dépôt documentaire. SYSGEC ne vérifie pas cryptographiquement la signature manuscrite.

La liste des agents éligibles vérifie aussi l'état du compte et les rôles actuels de chaque candidat dans Keycloak. Les commandes nominatives `assign`, `reassign` et `assign-copy` les revérifient avant écriture. Une indisponibilité de Keycloak retourne 503 et empêche l'affectation ; un compte révoqué ou désactivé est exclu de la liste et refusé par la commande.

Avant l’attribution d’un numéro, `POST /api/v1/outgoing/{id}/register` contrôle la dernière version, son verrouillage, les dates de scan et d’archivage, le rattachement du PDF et la concordance du dépôt avec son signataire. Le serveur relit le fichier validé par l’antivirus, compare taille et SHA-256 et contrôle la lisibilité du PDF. Un dépôt absent ou invalide entraîne un refus HTTP 409 (`REGISTRATION_INVALID_SCAN`). Une indisponibilité du stockage entraîne une réponse HTTP 503 (`REGISTRATION_STORAGE_UNAVAILABLE`). Ces refus sont audités sans attribution de numéro, changement d’état ni notification d’expédition.

Le dépôt limite la taille selon `MAX_UPLOAD_BYTES`, accepte les formats configurés et conserve l’original dans S3/MinIO. Les PDF et images propres sont mis en file OCR ; le texte résultant est indexé après normalisation. La recherche applique les habilitations avant de retourner les résultats.

La recherche dans le texte extrait ne porte que sur les pièces `CLEAN` et `COMPLETED`. Un PDF mixte passe par OCRmyPDF avec conservation des pages déjà textuelles.
Les filtres facultatifs `correspondence_type`, `reference`, `external_reference`, `subject`, `keyword`, `sender`, `recipient`, `unit_id`, `letter_date`, `received_date`, `dispatched_date`, `priority`, `confidentiality` et `status` se combinent par intersection. `keyword` correspond à un mot-clé structuré entier, sans distinction de casse. Les dates désignent des journées UTC au format ISO. Les chaînes de fiche sont cherchées littéralement sans distinction de casse. Le terme `q` doit comporter 2 à 200 caractères. Le mode `documents` exige `q`. Dans les documents indexés, chaque mot de `q` peut être un début de mot (`observat` retrouve `observatoires`) ; les mots sont combinés par intersection et la requête PostgreSQL utilise l’index de recherche textuelle existant. `sort=relevance` classe les correspondances exactes, les références, objets, mots-clés, résumés puis les pièces indexées. `sort=recent` reste la valeur par défaut de l'API ; `oldest` est aussi disponible. Un ordre stable précède `offset` (défaut 0) et `limit` (défaut 50, maximum 100).

Chaque résultat comporte une référence, un objet, un état, `snippet` et `snippet_source` (`metadata` ou `document`). L'extrait d'un document ne provient que d'une pièce validée par l'antivirus, indexée et appartenant à un dossier autorisé. La sélection des dossiers et la pagination interviennent avant la lecture du texte des pièces retenues. Aucun terme de recherche ni extrait n'est écrit dans l'audit.

`GET /api/v1/correspondences/{id}/keywords` donne les mots-clés d'un dossier lisible ; le lecteur d'archives ne peut les lire que pour une archive de son périmètre. `PUT` sur la même route remplace la liste, avec `expected_row_version` et au plus 20 mots-clés de 100 caractères. Le bureau du courrier peut classer les dossiers existants ; l'auteur d'un départ peut aussi classer son brouillon ou sa version retournée. Chaque changement incrémente la version, crée un événement et un audit sans inscrire les termes dans le journal. L'API des archives accepte aussi `keyword` et inclut les mots-clés associés dans la recherche de fiche.

`GET /api/v1/correspondences/{id}/links` donne les liens entrants et sortants, avec le sens de chaque lien. Le serveur vérifie les droits de lecture sur les deux dossiers et masque tout voisin inaccessible. `POST` sur cette route crée `FOLLOW_UP_TO`, `REMINDER_OF` ou `RELATED_TO` à partir de la référence exacte du courrier cible et de `expected_row_version`. Il est réservé au bureau du courrier ou à l'auteur d'un départ en brouillon/retour. `REPLY_TO` reste créé par le circuit de réponse. L'ajout est versionné et audité. Les archives affichent les quatre types de liens lorsque les deux archives sont lisibles.

`POST /api/v1/documents/{id}/retry-ocr` exige les droits de lecture du dossier. Un échec `FAILED` remet le compteur à zéro et renvoie 200 avec le statut `QUEUED` après enregistrement de la relance. Un document déjà en attente renvoie 200 sans nouvelle publication ni réinitialisation du délai. Les autres états renvoient 409, les formats non pris en charge 415 et les documents non validés par l’antivirus 423. La reprise après un incident de publication est [automatique via Celery Beat](decisions/ADR-0006-ocr-recovery.md).

Le tableau de bord et les exports CSV/XLSX utilisent le même périmètre et les mêmes bornes inclusives en UTC. Une période inversée renvoie 422. La date de référence est celle de la première expédition valide (`dispatched_at` dans les exports) ou, à défaut, `registered_at`.

- `sent` compte une fois chaque départ expédié ou clôturé avec une preuve renseignée et une date d’expédition passée ou présente. `to_dispatch` compte les départs au statut `REGISTERED`.
- `average_dispatch_days` mesure le délai entre le premier enregistrement officiel et la première expédition valide. `average_processing_days` mesure le délai entre enregistrement et clôture des arrivées. Les moyennes excluent les intervalles incomplets ou négatifs.
- `on_time_rate` indique le pourcentage des arrivées clôturées dans les délais parmi les arrivées clôturées avec une échéance et un intervalle valide.

L’enregistrement officiel d’un départ déclenche `READY_TO_DISPATCH`. Celery Beat lance la vérification des échéances toutes les 15 minutes. Chaque destinataire habilité peut recevoir un rappel dans les 24 heures précédant l’échéance, puis un avis de retard après son dépassement. Voir [ADR 0008](decisions/ADR-0008-notifications-reporting.md).

`POST /api/v1/notifications/{id}/read` conserve la date de première lecture en cas de répétition et renvoie la notification mise à jour. Le backend vérifie le destinataire à chaque appel. Un identifiant inexistant ou appartenant à un autre compte renvoie 404.

La liste des notifications filtre toujours sur le destinataire authentifié. Avec `unread_only=true`, elle retourne uniquement ses notifications dont `read_at` est nul. Avec `unread_only=false` ou sans ce paramètre, elle retourne ses notifications lues et non lues. La pagination s’applique après ces filtres avec `offset` (0 par défaut) et `limit` (50 par défaut, entre 1 et 100). Les notifications sont triées par date de création décroissante puis par identifiant décroissant en cas d’égalité.

L’historique renvoie les événements de workflow du courrier arrivé ou départ, triés par date croissante puis par identifiant. Chaque événement indique l’action, l’identifiant de l’acteur, la date et les états avant et après l’opération. La pagination accepte un décalage positif ou nul et une limite comprise entre 1 et 100.

Le bureau du courrier et l’autorité de ventilation accèdent à l’historique des arrivées. Pour les départs, l’historique suit les droits de l’auteur et les tâches de rôle en cours. Pour `UNIT_MANAGER` et `CASE_OFFICER`, l’historique suit le périmètre des registres personnels et le niveau de confidentialité `NORMAL`. Un accès métier refusé renvoie 403. Un identifiant inexistant renvoie 404. Les lectures et les refus d’accès métier sont journalisés avec l’identifiant de l’acteur et du courrier.

### Enregistrement d’une révision

`POST /api/v1/outgoing/{id}/versions` attend par exemple `{"expected_row_version": 3, "content_text": "Texte corrigé"}`. Reprendre le champ `row_version` renvoyé par la fiche. Le numéro documentaire `current_version_number` suit uniquement les versions du document et peut être différent.

La réponse 201 contient la nouvelle fiche et sa version incrémentée. Le serveur renvoie 422 si la version est absente ou inférieure à 1 et 409 si elle est périmée. Une soumission fondée sur une ancienne version est également refusée. Relire la fiche et comparer les textes avant de renouveler la commande. Aucun remplacement automatique n’est effectué.

Les nouvelles arrivées et les départs officiellement enregistrés utilisent une [numérotation transactionnelle annuelle](decisions/ADR-0007-transactional-numbering.md). Les références déjà enregistrées sont conservées.

### Habilitations sur les courriers

Les rôles de traitement `CASE_OFFICER` et `UNIT_MANAGER` exigent au moins une unité pour accéder aux registres et créer un départ. La recherche, les pièces jointes et l’historique appliquent les mêmes droits de lecture. Les rapports d’unité appliquent aussi ces droits avant les agrégations et les exports. Les rôles de reporting global conservent leur périmètre.

Pour traiter un arrivé de niveau `NORMAL`, l’agent ou le responsable doit avoir une affectation `RESPONSIBLE` active pour `ACTION`, à son nom ou ouverte à son unité responsable. Cette règle couvre la prise en charge, les instructions, la demande de contribution, la préparation et le rattachement d’une réponse et la clôture sans réponse. L’autorité de ventilation conserve ses droits d’instruction et de clôture sans réponse. Le rattachement d’un numéro de réponse absent ou hors du registre personnel renvoie 404.

Seul l’auteur habilité peut enregistrer une nouvelle version ou soumettre son brouillon. Pour un agent ou responsable sans rôle de bureau du courrier, le départ doit être de niveau `NORMAL`. Les refus sont audités et précèdent les contrôles de version et d’état.

### Registres personnels

`GET /api/v1/incoming` sélectionne les courriers ayant une affectation de ventilation responsable ou en copie, active ou terminée. Lorsque l’affectation désigne un utilisateur, elle ne concerne que ce destinataire. Une affectation sans destinataire nominatif concerne les utilisateurs habilités de l’unité. Une affectation retirée et une demande de contribution ne comptent pas comme une transmission par ventilation. Pour un agent ou un responsable d’unité sans rôle global entrant, seuls les courriers de niveau `NORMAL` sont accessibles.

La fiche présente l’état actuel de l’arrivée. Les champs `can_handle`, `can_create_reply` et `can_read_contributions` pilotent les actions. Une simple copie permet de consulter la fiche et les pièces. La prise en charge, le dépôt documentaire et la relance OCR exigent une habilitation d’intervention.

`GET /api/v1/outgoing` filtre par auteur avant pagination, quelle que soit l’origine du départ. Un lien `REPLY_TO` ne donne aucun droit sur la réponse aux autres destinataires de l’arrivée. Le rattachement manuel reste limité aux réponses de l’auteur habilité. La consultation ciblée par `correspondence_id`, l’historique, la recherche et les pièces permettent également les interventions en cours selon le rôle. Les habilitations propres au reporting global et aux archives continuent de s’appliquer.

La soumission met fin aux tâches de traitement et aux rappels de l’affectation responsable. Sur une arrivée en attente de réponse, `closing_reply_numbers` fournit uniquement au bureau du courrier les numéros officiels admissibles pour la clôture. La commande vérifie à nouveau l’auteur, le lien, le statut, la date, le justificatif d’expédition et la version de l’arrivée. Elle reste possible après archivage du départ.

Les listes acceptent `etat` avec un code d’état du courrier. La liste entrante accepte aussi `priority` (`NORMAL`, `HIGH` ou `URGENT`) et la liste sortante accepte `origin` (`SPONTANEOUS` ou `REPLY`). Le serveur combine les filtres avec le périmètre de lecture avant d’appliquer `offset` et `limit`. Les filtres du registre sortant s’appliquent à la liste personnelle. La fiche ciblée et la file de signature utilisent leurs propres critères.

### Historique personnel des traitements

`GET /api/v1/tasks/me/history` utilise le compte authentifié et les mêmes habilitations d’entrée que `GET /api/v1/tasks/me`. Le serveur sélectionne uniquement les actions métier effectuées par ce compte. Les consultations et refus d’accès restent au journal d’audit.

Les paramètres facultatifs `date_from` et `date_to` désignent des journées UTC inclusives au format ISO. Les filtres `reference` et `destination` recherchent une sous-chaîne littérale sans distinction de casse. `action` désigne un code métier exact. Une période inversée ou un code inconnu renvoie 422. Les résultats sont ordonnés par date puis identifiant décroissants avant pagination (`offset` à partir de zéro, `limit` de 1 à 100).

Chaque ligne fournit `id`, `created_at`, `action`, `correspondence_type`, `reference`, `destination`, `status` et `correspondence_id`. L’état actuel vaut `ARCHIVED` pour un courrier archivé. L’identifiant du courrier est nul lorsque la fiche ne peut plus être ouverte. Les critères de recherche ne portent que sur les valeurs affichables. Voir la [décision sur les habilitations](decisions/ADR-0005-correspondence-access.md).

### Mes tâches

`GET /api/v1/tasks/me` réunit les étapes en attente des files de rôle et les affectations actives pour suite à donner. Pour les affectations, le courrier arrivé doit être de niveau `NORMAL` et l’affectation doit être nominative au compte ou ouverte à l’une de ses unités. Lorsqu’une contribution est demandée, elle figure dans la file du contributeur jusqu’à la transmission de sa réponse. Le dossier reprend alors sa place chez le responsable.

| Rôle | Valeurs de `kind` |
| --- | --- |
| `CASE_OFFICER`, `UNIT_MANAGER` avec unité | `RESPONSIBLE`, `CONTRIBUTION`, `DRAFTING` pour les projets créés par l’utilisateur |
| `MAIL_OFFICE` | `SCAN`, `DRAFTING` pour les projets créés par l’utilisateur, `REGISTRATION`, `DISPATCH`, `CLOSURE`, `CLOSE_WITH_REPLY`, `ARCHIVAL` |
| `ROUTING_AUTHORITY` | `SUBMIT_ROUTING`, `ROUTING` |
| `APPROVER` | `APPROVAL`, `REQUEST_SIGNATURE` |
| `SIGNATORY` | `SIGNATURE` |

Chaque entrée contient `assignment_id` (nul pour une étape issue du workflow), `correspondence_id`, `correspondence_type` (`INCOMING` ou `OUTGOING`), `reference`, `subject`, `kind`, `status`, `priority`, `assigned_at` et `due_at`. Pour une étape du workflow, `assigned_at` correspond à la dernière mise à jour du courrier. Les tâches sont triées par échéance croissante (les tâches sans échéance viennent à la fin), puis par date et par identifiants. `offset` est positif ou nul et `limit` est compris entre 1 et 100. Une liste vide renvoie 200. L’absence de session renvoie 401 et l’absence d’habilitation d’intervention renvoie 403. Les consultations et refus métier sont audités.

Un lien vers un départ peut utiliser `GET /api/v1/outgoing?correspondence_id={id}` pour cibler le dossier avant pagination. Le paramètre se combine avec le filtre `signature_only`.

### Création d’un projet de réponse

`POST /api/v1/outgoing` accepte `origin: "REPLY"` avec les UUID des courriers entrants dans `reply_to_ids`. Chaque entrant doit être de niveau `NORMAL`, en traitement (`IN_PROGRESS`) ou déjà en attente de réponse (`PENDING_REPLY`). Le compte doit porter le rôle `CASE_OFFICER` ou `UNIT_MANAGER` dans l’unité responsable et disposer de l’affectation active pour suite à donner, nominative à son nom ou ouverte à son unité.

Le projet sortant est créé à l’état `DRAFT`, avec un lien `REPLY_TO` pour chaque entrant concerné. Les entrants encore en traitement passent à `PENDING_REPLY` dans la même transaction. La fiche entrante expose `can_create_reply` pour indiquer si l’action est disponible. Un refus d’habilitation renvoie 403 et est audité. Un état incompatible renvoie 409. Une incohérence entre l’origine et la présence de liens renvoie 422.

### Demande de contribution

La création attend `target_unit_id` (unité active), `request_text` (1 à 10 000 caractères après retrait des espaces de début et de fin), `expected_row_version` et, facultativement, `due_at`. Elle exige le rôle `CASE_OFFICER` ou `UNIT_MANAGER` dans l’unité responsable d’un courrier arrivé de niveau `NORMAL` et à l’état `IN_PROGRESS`. Le succès renvoie la fiche mise à jour à l’état `PENDING_CONTRIBUTION`. L’affectation de contribution et la demande sont créées dans la même transaction. Un refus métier renvoie 403 et est audité. Une version ou un état incompatible renvoie 409.

La consultation renvoie uniquement `reference`, `subject`, `request_text`, `due_at` et `row_version`. La consultation et la clôture exigent un rôle `CASE_OFFICER` ou `UNIT_MANAGER`, une demande ouverte dans le périmètre de l’utilisateur et une affectation active de contribution pour suite à donner. L’affectation doit être à son nom ou ouverte à son unité. Le courrier arrivé doit être en attente de contribution et de niveau `NORMAL`. Une demande indisponible ou hors habilitation renvoie le même statut 403.

La commande de clôture attend `response_text` et `expected_row_version`. Un succès retourne désormais 204 sans corps. Le courrier revient en traitement et la demande ainsi que l’affectation sont terminées dans la même transaction. Une version obsolète sur une demande encore accessible renvoie 409 et une réponse vide ou trop longue renvoie 422. Les consultations, refus métier et clôtures sont audités.

La clôture enregistre dans la même transaction une notification interne non lue de type `CONTRIBUTION_COMPLETED` pour chaque compte actif rattaché à l’unité responsable et disposant d’un rôle `CASE_OFFICER` ou `UNIT_MANAGER` provisionné dans cette unité. En cas d’affectation nominative, seul le responsable désigné et habilité est notifié. La notification contient la référence du courrier. Le frontend utilise le champ `correspondence_id` de la notification pour construire le lien vers la fiche du courrier arrivé. La fiche et la réponse restent soumises à leurs propres habilitations. Une nouvelle tentative de clôture d’une demande déjà terminée ne crée aucun doublon. La liste et le marquage vérifient le destinataire et les droits actuels sur le courrier. Une demande de contribution ouverte reste visible pour son contributeur habilité sans ouvrir la fiche complète.

La lecture des réponses terminées exige le rôle `CASE_OFFICER` ou `UNIT_MANAGER` dans l’unité actuellement responsable du courrier arrivé de niveau `NORMAL` et une affectation responsable pour action active ou terminée, nominative ou ouverte à cette unité. Elle renvoie `id`, `unit_name`, `response_text` et `completed_at` pour chaque réponse enregistrée. Le tri va de la clôture la plus récente à la plus ancienne, puis par identifiant. Les dates de clôture absentes sont placées à la fin. `offset` est positif ou nul et `limit` est compris entre 1 et 100. La route renvoie 403 pour un courrier inaccessible ou absent. La lecture et les refus métier sont audités.


## Traçabilité des archives

`GET /api/v1/archive` applique d'abord le rôle et le périmètre de lecture des archives, puis les filtres `q`, `mode` (`all`, `metadata`, `documents`), `reference`, `keyword`, `correspondence_type` et `unit_id`. Le mode documentaire cherche seulement dans les pièces `CLEAN` et `COMPLETED`. L'ordre par date et identifiant d'archivage est stable avant `offset` et `limit` (maximum 100). Les liens entre archives restent visibles même lorsque le dossier lié se trouve sur une autre page, seulement si ce dossier est lui aussi accessible au compte.

La consultation de la liste enregistre `ARCHIVE_LISTED` avec l’acteur authentifié. Les refus de liste, de téléchargement, d’archivage, de dépôt de scan et de réouverture enregistrent respectivement `LIST_ARCHIVE_DENIED`, `DOWNLOAD_ARCHIVED_DOCUMENT_DENIED`, `ARCHIVE_CORRESPONDENCE_DENIED`, `ADD_ARCHIVED_SCAN_DENIED` et `REOPEN_ARCHIVE_DENIED`. La trace inclut l’identifiant du courrier lorsqu’il figure dans la route.

Un document absent ou hors périmètre produit la même réponse 404 et la trace `ARCHIVE_DOCUMENT_UNAVAILABLE`. Un fichier bloqué par le contrôle de sécurité produit une réponse 423 et la trace `ARCHIVE_DOCUMENT_BLOCKED`. Le téléchargement réussi enregistre `ARCHIVE_DOCUMENT_READ`.

## Administration

- `GET /api/v1/admin/role-scopes` liste les périmètres enregistrés pour les comptes actifs et exige le rôle `FUNCTIONAL_ADMIN`. Les rôles de connexion proviennent toujours de Keycloak.
- `GET /api/v1/admin/audit` exige le rôle `AUDITOR`. Il renvoie uniquement la date, l’action, le type d’objet et l’identifiant de l’auteur de chaque événement. Les consultations du journal sont auditées et leurs propres entrées sont écartées de cette vue.
- Les deux listes utilisent `offset` et `limit` pour leur pagination. Un compte authentifié sans le rôle requis reçoit 403.

`GET /api/v1/me` expose `can_create_outgoing`, calculé selon la même règle que la création d’un départ. La création d’une réponse requiert aussi `can_create_reply` sur la fiche du courrier entrant. La réponse de `/me` contient également le champ `access` pour la navigation du compte courant. Les champs `incoming`, `tasks`, `outgoing`, `archives`, `search`, `organization`, `identities` et `audit` indiquent l’accès à une rubrique. La consultation ou la modification d’un dossier reste soumise à l’autorisation de la route correspondante et au périmètre du dossier.

Le paramètre `signature_only=true` de `GET /api/v1/outgoing` est réservé au rôle `SIGNATORY`. Il sélectionne les dossiers `PENDING_SIGNATURE` avant l’application de `offset` et `limit`. Les autres rôles reçoivent 403 sur cette vue.

## Ventilation et archivage après l’audit du 26 décembre 2026

- Les priorités d’arrivée sont `NORMAL`, `HIGH`, `URGENT`. La confidentialité accepte `NORMAL`, `RESTRICTED`, `CONFIDENTIAL`, `HIGHLY_CONFIDENTIAL`.
- `assign` réserve la responsabilité à `ACTION`. Pour information, utiliser `assign-copy` avec `purpose=INFORMATION`. Fournir la version courante dans `expected_row_version` pour contrôler une copie. Une copie identique active renvoie 409. La copie conserve l’état et la version.
- Pour un courrier sensible, `assign` et `assign-copy` exigent `assigned_user_id` (422 sinon) et revérifient l’unité, le rôle métier et l’habilitation de niveau de cet agent. Un niveau Keycloak supérieur couvre les niveaux inférieurs. Les lectures, recherches OCR/mots-clés, pièces, tâches, rapports et étapes du circuit sortant appliquent ce niveau. Une réponse liée reprend le niveau le plus élevé de ses arrivées.
- Si `needs_routing_repair` vaut vrai sur la fiche, la ventilation peut régulariser l’ancienne affectation avec `assign` pour action. Le remplacement est tracé par `INFORMATION_ASSIGNMENT_REPAIRED`.
- `close-without-reply` et `archive/reopen` retirent les espaces en début et fin du motif. Un motif blanc renvoie 422.
- `archive` reprend le scan validé de l’arrivée si `final_document_id` est omis. Sans scan ni pièce sélectionnée, fournir `missing_document_reason` de 1 à 500 caractères. Un scan inaccessible renvoie 503 et une incohérence d’intégrité renvoie 409. La justification est conservée dans l’audit.
- Après réouverture, la même commande réarchive la fiche et conserve la pièce. Une double réouverture, un double archivage ou le remplacement d’une pièce définitive renvoie 409. Les métadonnées de l’archive précédente sont conservées avec `CORRESPONDENCE_ARCHIVED`.
- Une demande de version par l’auteur habilité sur un signé verrouillé renvoie 409 et produit `LOCKED_VERSION_CHANGE_DENIED`. La trace contient l’identifiant de version et le motif technique. Aucun texte soumis ne figure dans cette trace.

Voir [ADR 0009](decisions/ADR-0009-ventilation-archivage.md).
# Répertoire partagé des contacts

`GET /api/v1/directory/contacts?q=&offset=0&limit=50` et `GET /api/v1/directory/contacts/{id}` sont réservés aux comptes pouvant rédiger un courrier ou aux administrateurs fonctionnels. `POST /api/v1/directory/contacts` et `PUT /api/v1/directory/contacts/{id}` sont réservés au bureau du courrier et aux administrateurs fonctionnels. Le corps reprend `name`, `organization`, `email` et `phone` de `ContactInput`. Les consultations, créations, modifications et refus d’accès sont audités. Le répertoire est volontairement distinct des contacts contenus dans les courriers.

