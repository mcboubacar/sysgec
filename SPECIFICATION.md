# PROJET SYSGEC — Gestion électronique du courrier administratif

## 1. Rôle

Tu agis comme un architecte logiciel senior, un développeur full-stack expérimenté, un ingénieur DevSecOps et un spécialiste de la gestion électronique des documents et des workflows administratifs.

Ta mission est de concevoir et d'implémenter une application web institutionnelle de gestion électronique du courrier administratif, appelée provisoirement SYSGEC.

L'application doit être moderne, sécurisée, ergonomique, maintenable, modulaire, testable et déployable avec Docker Compose.

Ne développe pas une simple démonstration visuelle. Développe une véritable application opérationnelle avec persistance des données, API, contrôle d'accès, workflows métier et tests automatisés.

## 2. Contexte métier

Une institution reçoit et expédie des courriers administratifs.

Il existe deux types de courriers :

- Courrier arrivé.
- Courrier départ.

Un courrier arrivé est réceptionné par le bureau du courrier, numérisé, enregistré dans le système et transmis à l'autorité chargée de la ventilation.

L'autorité de ventilation peut :

- Affecter le courrier à une entité administrative responsable.
- Transmettre des copies à d'autres entités pour information ou contribution.
- Ajouter des instructions.
- Fixer une échéance.
- Classer le courrier sans réponse avec justification.

L'entité responsable traite le courrier directement ou l'affecte à un agent.

Le traitement peut aboutir :

- À un classement sans réponse.
- À la création d'un courrier départ constituant une réponse.

Le courrier départ peut également être créé spontanément, indépendamment de tout courrier arrivé.

Dans son registre entrant, l’utilisateur habilité retrouve les courriers que la ventilation lui a adressés nominativement ou qu’elle a adressés à son unité sans destinataire nominatif. Son registre sortant réunit les courriers qu’il a initiés et les réponses rattachées à ces courriers entrants. Les actions attendues au titre d’un rôle sont accessibles depuis « Mes courriers à traiter ».

Tout courrier départ suit un circuit de rédaction, de validation, de signature, d'enregistrement officiel, d'expédition et de clôture.

Les courriers sont conservés dès leur enregistrement et archivés définitivement après leur traitement.

Les archives doivent être consultables selon les habilitations, par métadonnées, mots-clés et recherche textuelle intégrale.

## 3. Architecture technique

Utilise une architecture de monolithe modulaire, avec séparation du frontend, du backend, du stockage documentaire et des workers asynchrones.

### Frontend

- Next.js.
- React.
- TypeScript en mode strict.
- Tailwind CSS.
- shadcn/ui.
- Interface responsive.
- Bibliothèque adaptée de gestion des formulaires et de validation.
- Client API typé, si possible généré depuis OpenAPI.
- Internationalisation français et arabe.
- Support RTL.

### Backend

- Python.
- FastAPI.
- SQLAlchemy.
- Pydantic.
- Alembic.
- Gestion des dépendances avec uv.
- Architecture modulaire orientée métier.
- API REST versionnée sous /api/v1.
- Documentation OpenAPI.

### Infrastructure

- PostgreSQL.
- Stockage objet compatible S3, avec implémentation locale conteneurisée maintenue.
- Redis.
- Celery.
- Keycloak avec OpenID Connect.
- Tesseract OCR et OCRmyPDF.
- ClamAV.
- Caddy comme reverse proxy.
- Docker Compose.
- Prometheus et Grafana pour la supervision en production.

Choisis des versions stables, maintenues et compatibles entre elles. Verrouille les dépendances et documente les versions utilisées.

N'introduis pas Kubernetes, Kafka, microservices ou base vectorielle dans la première version.

## 4. Organisation du projet

Crée un monorepo comprenant :

- frontend/
- backend/
- workers/
- infrastructure/
- scripts/
- docs/
- AGENTS.md
- README.md
- docker-compose.yml
- .env.example
- Makefile

Organise le backend en modules :

- auth
- organization
- correspondences
- workflow
- assignments
- documents
- approvals
- signatures
- dispatch
- archival
- search
- notifications
- reporting
- audit

Sépare les routes API, la logique métier, les modèles de données et les schémas de validation.

Évite la surarchitecture et les abstractions qui n'apportent aucun bénéfice concret.

## 5. Organisation administrative

L'application doit permettre de représenter une organisation administrative hiérarchique et paramétrable.

Exemple :

Institution

- Direction générale
- Secrétariat général
- Direction administrative et financière
- Direction technique
- Direction des études
- Bureau du courrier
- Services et divisions

Une entité peut avoir une entité parente.

Un utilisateur peut appartenir à une ou plusieurs entités et posséder plusieurs rôles dans des périmètres différents.

Ne code pas en dur la structure organisationnelle.

## 6. Rôles fonctionnels

Implémente les rôles suivants :

- MAIL_OFFICE
- ROUTING_AUTHORITY
- UNIT_MANAGER
- CASE_OFFICER
- APPROVER
- SIGNATORY
- ARCHIVE_READER
- FUNCTIONAL_ADMIN
- SYSTEM_ADMIN
- AUDITOR

Combine RBAC, périmètre organisationnel, affectations et confidentialité.

Un administrateur technique ne doit pas bénéficier automatiquement d'une habilitation métier de lecture de tous les courriers.

Distingue systématiquement authentification et autorisation.

## 7. Modèle de données

Utilise des UUID comme identifiants techniques.

Crée au minimum les tables suivantes :

- correspondences
- incoming_details
- outgoing_details
- correspondence_links
- documents
- document_versions
- assignments
- instructions
- workflow_events
- approvals
- signatures
- dispatches
- archive_records
- organizational_units
- users
- roles
- user_role_scopes
- contacts
- correspondence_parties
- keywords
- correspondence_keywords
- numbering_sequences
- notifications
- audit_logs

La table correspondences constitue le référentiel commun aux courriers arrivés et départs.

Elle doit contenir notamment :

- id
- type
- reference
- subject
- summary
- letter_date
- registered_at
- priority
- confidentiality
- status
- responsible_unit_id
- due_at
- archive_status
- created_by
- created_at
- updated_at
- closed_at
- row_version pour le contrôle de concurrence

Utilise des contraintes d'intégrité, clés étrangères, index et transactions appropriées.

Stocke les timestamps en UTC et affiche-les selon le fuseau horaire configuré.

La numérotation officielle doit être paramétrable.

Exemples :

- ARR-2026-000001
- DEP-2026-000001

Utilise des séquences transactionnelles et des contraintes d'unicité. Ne réutilise jamais un numéro officiellement attribué.

Distingue l'identifiant technique du numéro d'enregistrement administratif.

## 8. Workflow du courrier arrivé

Implémente une machine à états finis.

États :

- REGISTERED
- PENDING_ROUTING
- ASSIGNED
- IN_PROGRESS
- PENDING_CONTRIBUTION
- PENDING_REPLY
- CLOSED_WITHOUT_REPLY
- CLOSED_WITH_REPLY

Fonctionnalités :

1. Enregistrement et dépôt des documents.
2. Transmission à l'autorité de ventilation.
3. Affectation à une entité responsable.
4. Transmission de copies aux autres entités.
5. Instructions et échéances.
6. Prise en charge par le responsable ou l'agent.
7. Demandes de contribution.
8. Préparation d'une réponse.
9. Proposition de classement sans réponse.
10. Validation du classement lorsque nécessaire.
11. Clôture et archivage.

Une seule entité doit être responsable à un instant donné.

Toutes les affectations antérieures doivent être conservées.

Une clôture sans réponse exige un motif.

Une clôture avec réponse exige que la réponse finale attendue ait effectivement été expédiée.

Prévois la possibilité de plusieurs réponses et d'échanges complémentaires.

## 9. Workflow du courrier départ

États :

- DRAFT
- PENDING_APPROVAL
- RETURNED
- APPROVED
- PENDING_SIGNATURE
- SIGNED
- REGISTERED
- DISPATCHED
- CLOSED
- CANCELLED

Un courrier départ peut être :

- Spontané.
- Une réponse à un ou plusieurs courriers arrivés.

Fonctionnalités :

1. Création du projet.
2. Sélection des destinataires principaux et en copie.
3. Dépôt ou rédaction du projet de lettre.
4. Gestion des versions.
5. Soumission pour validation.
6. Approbation ou retour pour correction.
7. Transmission à l'autorité signataire.
8. Dépôt de la version signée.
9. Attribution du numéro officiel.
10. Expédition.
11. Enregistrement de la preuve d'expédition.
12. Clôture et archivage.

Pour la première version, prends en charge la signature manuscrite avec dépôt du document signé.

Ne présente pas cette opération comme une signature électronique cryptographique.

Prévois une interface abstraite permettant ultérieurement d'intégrer un prestataire de signature électronique.

Les approbations et signatures doivent être liées aux versions documentaires concernées.

Un document signé doit être verrouillé. Toute rectification doit suivre une procédure explicite, tracée et autorisée.

Prévois également une procédure de réservation de numéro si l'institution exige que la référence officielle figure sur la lettre avant sa signature.

## 10. Relations entre courriers

Implémente une relation plusieurs-à-plusieurs entre courriers.

Types :

- REPLY_TO
- FOLLOW_UP_TO
- REMINDER_OF
- RELATED_TO

Permets la navigation dans les deux sens entre la demande initiale et les réponses.

Affiche les courriers associés dans la fiche détaillée.

Contrôle les habilitations séparément pour chaque courrier lié.

## 11. Gestion électronique des documents

Stocke les fichiers binaires dans un stockage objet privé compatible S3.

Stocke les métadonnées, textes extraits, références de stockage et empreintes dans PostgreSQL.

Fonctionnalités :

- Téléversement de PDF, images et documents bureautiques autorisés.
- Conservation systématique de l'original.
- Gestion des pièces jointes.
- Versionnement.
- Calcul SHA-256.
- Contrôle du type réel de fichier.
- Limites configurables de taille.
- Analyse antivirus.
- Mise en quarantaine des fichiers suspects.
- Prévisualisation PDF.
- Téléchargement sécurisé.
- Journalisation des consultations et téléchargements.

Ne rends jamais le bucket documentaire public.

Les accès aux documents doivent être contrôlés par le backend.

Utilise des URL signées à courte durée de vie lorsque cela est approprié.

## 12. OCR et indexation

Implémente un pipeline asynchrone :

1. Réception du document.
2. Contrôle de sécurité.
3. Identification du type de document.
4. Extraction directe du texte si disponible.
5. OCR si nécessaire.
6. Normalisation du texte.
7. Stockage du texte extrait.
8. Indexation PostgreSQL.
9. Mise à jour du statut de traitement.

Utilise Tesseract et OCRmyPDF pour les documents numérisés.

Prends en charge le français et l'arabe.

Préserve le document original et le texte original extrait.

Utilise des tâches Celery idempotentes, des tentatives limitées et un mécanisme de relance contrôlée.

Un échec de l'OCR ne doit pas bloquer le workflow administratif, sous réserve que les contrôles de sécurité documentaire soient satisfaits.

Expose les statuts OCR dans l'interface utilisateur.

Exécute les outils de traitement des fichiers avec des privilèges minimaux, des limites de ressources et des délais d'exécution.

## 13. Moteur de recherche

Implémente la recherche avec PostgreSQL Full Text Search, les index GIN et pg_trgm.

Critères :

- Type de courrier.
- Numéro d'enregistrement.
- Référence externe.
- Objet.
- Expéditeur.
- Destinataire.
- Entité responsable.
- Date du courrier.
- Date de réception.
- Date d'expédition.
- Mots-clés.
- Priorité.
- Confidentialité.
- Statut.
- Texte intégral des documents.

Supporte la combinaison des critères, la pagination, le tri et le classement par pertinence.

Affiche les extraits de texte pertinents.

Prévois une normalisation adaptée aux textes arabes.

Applique les contrôles d'accès avant la production des résultats, extraits et statistiques de recherche.

N'utilise pas un LLM pour la recherche initiale.

## 14. Archivage

Conserve les courriers actifs et clôturés dans le même référentiel.

Implémente :

- Date de clôture.
- Date d'archivage.
- Document final.
- Statut d'archivage distinct du statut métier.
- Règle de conservation.
- Emplacement physique éventuel.
- Historique complet.
- Verrouillage des versions définitives.
- Consultation contrôlée des archives.

Ne supprime jamais automatiquement des courriers administratifs officiellement enregistrés.

Prévois la possibilité d'une procédure de réouverture exceptionnelle, avec autorisation et justification.

Ne revendique pas une conformité à un système d'archivage électronique certifié sans évaluation correspondante.

## 15. Interface utilisateur

Crée une interface moderne, sobre et professionnelle, adaptée à une administration.

Utilise :

- Une barre latérale de navigation.
- Une barre supérieure avec notifications et profil.
- Des tableaux paginés et filtrables.
- Des formulaires clairs.
- Des indicateurs d'état.
- Une chronologie des opérations.
- Des dialogues de confirmation pour les actions sensibles.
- Une prévisualisation des documents.
- Des messages d'erreur compréhensibles.

Crée les écrans suivants :

1. Connexion.
2. Tableau de bord.
3. Registre du courrier arrivé.
4. Enregistrement d'un courrier arrivé.
5. Bannette de ventilation.
6. Mes tâches.
7. Courriers de mon entité.
8. Fiche détaillée d'un courrier.
9. Registre du courrier départ.
10. Création d'un courrier départ.
11. Validation des projets.
12. Signature.
13. Expédition.
14. Archives.
15. Recherche avancée.
16. Notifications.
17. Administration de l'organisation.
18. Administration des utilisateurs et habilitations.
19. Référentiels.
20. Statistiques et audit.

Les boutons et actions disponibles doivent dépendre de l'état du courrier et des habilitations.

Cependant, le backend doit toujours effectuer ses propres contrôles indépendamment de l'interface.

## 16. Tableaux de bord

Implémente les indicateurs suivants :

- Nombre de courriers reçus.
- Nombre de courriers expédiés.
- Courriers à ventiler.
- Courriers en cours de traitement.
- Courriers à valider.
- Courriers à signer.
- Courriers à expédier.
- Courriers clôturés avec réponse.
- Courriers classés sans réponse.
- Courriers en retard.
- Délai moyen de traitement.
- Répartition des courriers par entité.
- Taux de traitement dans les délais.

Permets le filtrage par période et entité autorisée.

Distingue les délais de traitement des délais d'expédition et définis explicitement le calcul de chaque indicateur.

Prévois des exports CSV et XLSX contrôlés par les habilitations.

## 17. Notifications

Crée des notifications internes pour :

- Nouvelle affectation.
- Réaffectation.
- Demande de contribution.
- Demande de validation.
- Retour pour correction.
- Demande de signature.
- Courrier à expédier.
- Échéance proche.
- Délai dépassé.

Les notifications doivent être persistées et consultables.

Prévois un mécanisme asynchrone fiable pour les notifications.

L'intégration de notifications email doit être facultative et configurable via SMTP.

## 18. API REST

Crée des endpoints métier explicites :

- POST /api/v1/incoming
- GET /api/v1/incoming
- POST /api/v1/outgoing
- GET /api/v1/outgoing
- GET /api/v1/correspondences/{id}
- POST /api/v1/correspondences/{id}/submit-routing
- POST /api/v1/correspondences/{id}/assign
- POST /api/v1/correspondences/{id}/start
- POST /api/v1/correspondences/{id}/reply
- POST /api/v1/correspondences/{id}/close-without-reply
- POST /api/v1/outgoing/{id}/submit
- POST /api/v1/outgoing/{id}/approve
- POST /api/v1/outgoing/{id}/reject
- POST /api/v1/outgoing/{id}/sign
- POST /api/v1/outgoing/{id}/register
- POST /api/v1/outgoing/{id}/dispatch
- POST /api/v1/correspondences/{id}/documents
- GET /api/v1/documents/{id}/download
- GET /api/v1/search
- GET /api/v1/tasks/me
- GET /api/v1/dashboard
- GET /api/v1/correspondences/{id}/history

Complète ces endpoints selon les besoins métier.

N'autorise pas la modification générique et incontrôlée du statut d'un courrier.

Utilise des réponses HTTP appropriées, des erreurs structurées, des transactions et des mécanismes d'idempotence pour les opérations sensibles.

Documente chaque endpoint.

## 19. Sécurité

Implémente dès la première phase :

- OpenID Connect.
- Authentification sécurisée.
- Vérification des tokens.
- RBAC.
- Contrôle du périmètre organisationnel.
- Contrôle de confidentialité.
- Protection contre les accès directs non autorisés aux objets.
- Protection CSRF lorsque nécessaire.
- Configuration CORS restrictive.
- Validation des entrées.
- Protection contre les injections SQL.
- Limitation des requêtes.
- Gestion sécurisée des fichiers.
- Journaux d'audit protégés.
- Gestion des secrets hors du code source.
- Politique de moindre privilège.
- Verrouillage des documents définitifs.

Utilise les niveaux NORMAL, RESTRICTED, CONFIDENTIAL et HIGHLY_CONFIDENTIAL.

Ne stocke pas les tokens de session sensibles dans le localStorage.

Ne journalise pas les mots de passe, tokens ou contenus confidentiels des courriers dans les logs techniques.

Ne permets pas l'accès direct aux services PostgreSQL, Redis ou S3 depuis Internet.

## 20. Audit et cohérence transactionnelle

Journalise chaque action métier significative avec :

- Identifiant du courrier.
- Acteur.
- Date et heure.
- Type d'action.
- État précédent.
- Nouvel état.
- Informations complémentaires nécessaires.

Pour chaque transition, enregistre dans une même transaction la modification du courrier et son événement de workflow.

Utilise un contrôle de concurrence pour empêcher deux utilisateurs de modifier simultanément le même état de manière incohérente.

Les tâches asynchrones doivent être déclenchées de manière fiable après validation des transactions. Utilise un mécanisme transactionnel outbox lorsque nécessaire.

Empêche les utilisateurs ordinaires de modifier ou supprimer les événements d'audit.

## 21. Déploiement

Fournis un docker-compose.yml permettant de démarrer l'environnement complet.

Services attendus :

- frontend
- backend
- postgres
- object-storage
- redis
- worker
- scheduler
- keycloak
- antivirus
- caddy

Ajoute les composants de supervision dans un profil adapté.

Configure :

- Réseaux Docker privés.
- Volumes persistants.
- Healthchecks.
- Politiques de redémarrage.
- Dépendances de démarrage.
- Variables d'environnement.
- Configuration distincte développement et production.

Seul le point d'entrée nécessaire doit être exposé publiquement en production.

Fournis les procédures de sauvegarde et de restauration coordonnées de PostgreSQL, des documents, des configurations et du système d'identité.

Teste effectivement la restauration.

## 22. Tests et critères d'acceptation

Utilise Pytest pour les tests backend et Playwright pour les parcours end-to-end.

Implémente au minimum les scénarios suivants :

### Scénario A : courrier arrivé avec réponse

Enregistrement, numérisation, ventilation, prise en charge, création de réponse, validation, signature, expédition, clôture et consultation des archives.

### Scénario B : courrier arrivé sans réponse

Enregistrement, ventilation, classement motivé et archivage.

### Scénario C : courrier départ spontané

Création, validation, retour pour correction, nouvelle validation, signature, enregistrement, expédition et archivage.

### Scénario D : recherche documentaire

Dépôt d'un PDF numérique et d'un PDF scanné, extraction, indexation et recherche par contenu.

### Scénario E : sécurité

Un utilisateur d'une entité non habilitée tente de consulter, rechercher, télécharger ou modifier un courrier.

Toutes ces opérations doivent être refusées.

### Scénario F : cohérence

Deux utilisateurs tentent simultanément d'affecter ou de numéroter un courrier. Le système doit garantir l'absence de doublons et de transitions incohérentes.

### Scénario G : intégrité documentaire

Tentative de modification d'un document signé. Le système doit refuser l'opération non autorisée et enregistrer l'événement approprié.

### Scénario H : résilience

Simule l'échec du worker OCR, sa relance et le redémarrage des conteneurs sans perte des données enregistrées.

### Scénario I : sauvegarde

Effectue une sauvegarde de démonstration, restaure les données et vérifie la cohérence entre les courriers et les fichiers.

Ne considère pas une fonctionnalité comme terminée si elle ne dispose pas des tests pertinents.

## 23. Données de démonstration

Fournis un script d'initialisation contenant :

- Une institution fictive.
- Plusieurs directions et services.
- Des utilisateurs représentant chaque rôle.
- Au moins 30 courriers arrivés.
- Au moins 20 courriers départs.
- Des courriers à différents stades du workflow.
- Des exemples de réponses liées.
- Des documents fictifs en français et en arabe.
- Des échéances dépassées et non dépassées.

Les données de démonstration ne doivent contenir aucune donnée personnelle réelle.

Les comptes et secrets de démonstration ne doivent pas être utilisables en production.

## 24. Documentation

Crée et maintiens les fichiers suivants :

- docs/functional-specification.md
- docs/architecture.md
- docs/data-model.md
- docs/workflow.md
- docs/business-rules.md
- docs/security.md
- docs/api.md
- docs/deployment.md
- docs/testing.md
- docs/implementation-plan.md
- docs/decisions/

Utilise Mermaid pour les diagrammes d'architecture, les workflows et les modèles de données.

Documente les choix architecturaux importants sous forme d'ADR, Architecture Decision Records.

Crée un fichier AGENTS.md à la racine contenant les conventions de développement, les contraintes architecturales, les règles de sécurité et les commandes de validation.

## 25. Méthode de travail

Procède par phases :

Phase 1 : socle technique, organisation et authentification.

Phase 2 : courrier arrivé.

Phase 3 : ventilation et traitement.

Phase 4 : courrier départ, validation, signature et expédition.

Phase 5 : gestion documentaire, OCR, recherche et archivage.

Phase 6 : notifications et tableaux de bord.

Phase 7 : sécurité, tests, supervision et déploiement.

Pour chaque phase :

1. Présente le plan technique.
2. Identifie les fichiers à créer ou modifier.
3. Implémente les fonctionnalités.
4. Exécute les migrations nécessaires.
5. Exécute les tests.
6. Corrige les erreurs détectées.
7. Mets à jour la documentation.
8. Présente les résultats réellement obtenus.
9. Signale explicitement les limitations et décisions restant à valider.

Ne remplace pas les fonctionnalités réelles par des mocks, sauf dans les tests isolés.

Ne prétends pas qu'un test a réussi s'il n'a pas été exécuté.

Ne déploie pas sur une infrastructure distante sans autorisation.

Ne procède pas à des opérations destructrices non autorisées.

## 26. Première instruction d'exécution

Commence par inspecter le répertoire de travail et les outils disponibles.

Ensuite :

1. Analyse le présent cahier des charges.
2. Identifie les ambiguïtés métier et les hypothèses retenues.
3. Produis le plan détaillé d'implémentation.
4. Produis les diagrammes d'architecture et le modèle conceptuel de données.
5. Crée les fichiers de documentation et AGENTS.md.
6. Initialise la structure du projet.
7. Implémente uniquement la phase 1.
8. Démarre les services locaux lorsque les outils disponibles le permettent.
9. Exécute les tests de la phase 1.
10. Présente un bilan vérifiable.

Attends ma validation avant de passer à la phase 2.

L'objectif final est de livrer une application institutionnelle complète, sécurisée, documentée et réellement exploitable, et non un simple prototype.
