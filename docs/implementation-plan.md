# Plan d’implémentation

## Extension de confidentialité — qualifiée sur la pile locale

La matrice de traitement des courriers `RESTRICTED`, `CONFIDENTIAL` et `HIGHLY_CONFIDENTIAL` est [validée](confidentialite-arbitrage.md). Le code ajoute des rôles de niveau Keycloak, une migration additive `0016`, l’affectation nominative obligatoire pour les unités et le filtrage des lectures, recherches et étapes métier. La [recette locale sous Keycloak](recette-confidentialite-keycloak-2026-12-29.md) couvre les trois niveaux, le cloisonnement interunités, les recherches et le circuit de réponse. Les contributions interunités sensibles restent bloquées. La validation par des pilotes précède la mise en service.

## Phase 1 — livrée dans ce lot

- structure monorepo et configuration ;
- modèle organisationnel hiérarchique, utilisateurs, rôles et scopes ;
- vérification OIDC (signature JWKS, issuer, audience) ;
- provisioning local requis pour `/me` ;
- contrôle `FUNCTIONAL_ADMIN` sur la création d’entités ;
- audit minimal et migrations Alembic ;
- tests API et compose de développement.

## Phase 2 — livrée dans ce lot

- référentiel commun des correspondances et détails du courrier arrivé ;
- enregistrement sécurisé par le bureau du courrier ;
- métadonnées de réception, priorité, confidentialité et référence ;
- expéditeur, destinataires et événements d’enregistrement ;
- consultation protégée du registre et d’une fiche courrier ;
- migration `0002_incoming` et tests API.

Le dépôt binaire et l’analyse documentaire ne sont pas simulés : ils restent dans la phase 5, lorsque le stockage objet privé, l’antivirus et le pipeline OCR seront disponibles.

## Phase 3 — livrée dans ce lot

- transmission du courrier à la ventilation ;
- affectation responsable historisée et copies ;
- instructions et échéances ;
- demandes et clôtures de contribution ;
- prise en charge, préparation de réponse et classement motivé sans réponse ;
- contrôle de concurrence par `row_version` et verrouillage transactionnel ;
- migrations `0003_workflow` et `0004_closure_reason`, avec tests des transitions.

## Phase 4 — livrée dans ce lot

- création de courriers départ spontanés ou liés à des courriers arrivés ;
- versions de rédaction textuelles et retour pour correction ;
- approbation ou rejet avec commentaire ;
- demande de signature et dépôt manuscrit référencé ;
- verrouillage de la version signée ;
- enregistrement officiel, séquence `DEP-AAAA-000001`, expédition et clôture ;
- migrations `0005_outgoing` et tests du parcours complet.

Le stockage binaire privé, le contrôle MIME réel, l’antivirus et les URL signées restent dans la phase documentaire. La référence déposée par la phase 4 n’est pas présentée comme une signature électronique cryptographique.

## Phase 5 — livrée dans ce lot

- dépôt des pièces dans un stockage objet S3/MinIO privé avec clé non devinable et chiffrement serveur demandé ;
- contrôle de taille, extension, type MIME et signature binaire, calcul SHA-256 et conservation du nom original ;
- analyse ClamAV avec mise en quarantaine en cas d’indisponibilité ou de détection ;
- traitement OCR asynchrone via Celery/Redis, Tesseract et OCRmyPDF en français/arabe, avec échec non bloquant ;
- recherche protégée sur les métadonnées et le texte normalisé OCR, avec index PostgreSQL GIN/trigramme ;
- téléchargement par URL présignée après contrôle d’accès et validation antivirus ;
- archivage, règle de conservation, emplacement, document final, historique et réouverture exceptionnelle ;
- migration `0006_documents_archive` et tests API de dépôt, téléchargement, recherche et archivage.

Les tests unitaires utilisent un stockage mémoire isolé. La [recette documentaire sur Docker](testing.md#recherche-documentaire-et-reprise-ocr) couvre le dépôt, le contrôle par ClamAV, le stockage chiffré RustFS, le traitement par Celery et la recherche dans PostgreSQL.

## Phase 6 — livrée dans ce lot

- notifications internes persistées, filtrables par état de lecture et marquables comme lues ;
- notifications sur affectation, copie, contribution, validation, retour, signature et expédition ;
- tâche Celery périodique pour les échéances proches et dépassées, avec clé d’idempotence ;
- tableau de bord filtrable par période et entité autorisée ;
- indicateurs de réception, expédition, ventilation, traitement, validation, signature, expédition, clôture, retards, délai moyen et respect des délais ;
- exports CSV et XLSX des correspondances après contrôle RBAC/périmètre ;
- migration `0007_notifications`, worker Celery Beat et tests API.

Le canal email SMTP est configurable mais reste désactivé par défaut ; les notifications internes persistées sont le canal de référence de cette phase.

## Phase 7 — livrée dans ce lot

- headers de sécurité, CORS restrictif, Trusted Host, readiness et limitation de débit Redis configurable ;
- métriques Prometheus et profils Compose Caddy, Prometheus et Grafana ;
- test Playwright Chromium, typecheck et build frontend ;
- scripts de sauvegarde/restauration PostgreSQL, objets S3-compatible, configuration et export Keycloak optionnel ;
- clé de confirmation obligatoire pour les restaurations destructives ;
- mise à jour de Next.js vers 16.5.1 pour supprimer les vulnérabilités npm détectées ;
- ADR sur le remplacement de l’image locale MinIO indisponible par RustFS, sans changement du contrat S3.

Les contrôles automatisés de cloisonnement, quarantaine, signature binaire, reprise OCR et concurrence sont couverts. Un contrôle réel ClamAV et un OCR réel dans l’image backend ont également été exécutés. La [restauration locale](restauration.md) a été vérifiée avec le domaine Keycloak de développement, PostgreSQL et RustFS. Le [scan arabe et le PDF mixte](testing.md#scan-en-arabe) ont été contrôlés après correction du sens de lecture. Le [dossier institutionnel](deployment.md#préparation-institutionnelle) a été vérifié hors ligne. La validation de l’environnement institutionnel reste à planifier.

Chaque phase doit inclure migration, tests pertinents, documentation et rapport vérifiable avant validation de la suivante.

## Mise à jour métier — organisation et workflows

- migration `0008_business_workflows` : niveaux 1 à 5, rattachement et fonction des utilisateurs, nature des affectations, traçabilité du scan et de l’archivage ;
- ventilation limitée au périmètre hiérarchique de la structure de ventilation ;
- route explicite `/api/v1/incoming/{id}/scan-archive` avant la mise à disposition pour ventilation ;
- validation finale du courrier sortant (enregistrement officiel, après l’approbation administrative déjà validée) conditionnée à une version verrouillée, scannée, archivée et liée à un dépôt signé dont le PDF est lisible et intègre ;
- jeu de démonstration complet dans `scripts/seed-workflow-demo.sql`.

## Reprise du développement

- Consultation de la chronologie des courriers arrivés et départs par l’API `GET /api/v1/correspondences/{id}/history`, avec pagination, habilitations et audit. La route réutilise les événements de workflow existants.
- Affichage de la chronologie dans la fiche du courrier arrivé, avec pagination et messages adaptés aux refus d’accès. Les scénarios Playwright authentifiés couvrent la consultation, le refus de l’historique confidentiel et le refus de la fiche hors périmètre.
- Affichage de la chronologie dans le dossier du courrier départ, avec chargement à la demande, pagination et refus d’accès appliqués par l’API. Les scénarios Playwright authentifiés couvrent la consultation et les refus pour confidentialité et hors périmètre.
- API « Mes tâches » pour les affectations actives de traitement et de contribution, avec filtrage par rôle, unité, destinataire et confidentialité. La route réutilise les tables existantes. La page `/bannettes` utilise cette API et présente les échéances, la pagination et les états d’accès distincts.
- File « Mes courriers à traiter » commune aux circuits entrant et sortant, avec l’action attendue et un accès direct au dossier pour chaque rôle habilité.
- Registres personnels filtrés avant pagination selon les affectations de ventilation pour les entrants, et selon l’auteur pour les sortants spontanés ou en réponse.
- Action « Répondre » sur la fiche du courrier entrant pris en charge. Le formulaire crée le projet sortant et le rattache à l’entrant dans la même transaction que son passage en attente de réponse.
- Accès aux demandes de contribution et transmission d’une réponse depuis la bannette. La lecture et la clôture appliquent les mêmes habilitations, et la tâche terminée disparaît de la liste.
- Création d’une demande de contribution depuis la fiche du courrier arrivé. L’API vérifie l’unité responsable, le rôle, la confidentialité et la version du courrier avant de créer la tâche pour l’unité contributrice.
- Lecture paginée des réponses terminées dans la fiche du courrier arrivé, réservée aux agents et responsables de l’unité responsable pour les courriers de niveau normal.
- Notification interne aux agents et responsables actifs habilités de l’unité responsable lors de la clôture d’une contribution, dans la transaction du workflow. La notification « Contribution reçue » fournit un lien direct vers la fiche du courrier arrivé.
- Action « Marquer comme lue » dans la liste des notifications, via l’API personnelle de lecture, avec actualisation du statut et du compteur.
- Filtre « Non lues » dans la liste des notifications, via le paramètre `unread_only` de l’API. La vue sélectionnée est conservée après le marquage.
- Pagination à 20 notifications, avec filtre conservé et retour à la page précédente si le marquage vide une page de « Non lues ».
- Écrans d’administration opérationnels pour la création d’unités, la lecture des périmètres et la consultation du journal d’audit selon le rôle. Les identités et rôles de connexion restent administrés dans Keycloak.
- La restauration du domaine et de la base Keycloak de l’institution ainsi que l’essai TLS restent à valider dans un environnement dédié.

### Suivi de la recette métier des registres personnels

**Report validé.** La recette métier des registres personnels reprendra lorsque la démo sera mise à disposition des premiers utilisateurs pilotes. Le développement se poursuit avec les tests de non-régression et les vérifications en démo. La [fiche de recette](recette-registres-metier.md) servira à recueillir les retours et à prioriser les ajustements des filtres et des libellés.

### Recette du cycle de vie des comptes Keycloak

**Deux réserves levées le 24 décembre 2026.** Le [parcours avec test-system](testing.md#cycle-de-vie-dun-compte-avec-test-system) a confirmé sur une pile isolée la première connexion en DAF, le retrait du droit de lecture des archives dès la requête suivante sans reconnexion, le maintien des tâches de l’agent, la désactivation et les traces dans Keycloak et SYSGEC. Le formulaire de la démo propose désormais le champ « Code unité SYSGEC » aux administrateurs.

Le 25 décembre 2026, les [mesures de charge sur la pile isolée](testing.md#charge-de-keycloak-et-de-lapi) ont couvert jusqu’à 16 sessions simultanées. À ce palier, le p95 atteint 283 ms pour le contrôle des rôles seul et 800 ms pour les lectures de l’API. Après [optimisation du jeton de service](testing.md#optimisation-du-contrôle-keycloak-et-de-lapi), le p95 à 16 sessions est passé de 814 à 652 ms sur deux séries comparables. Le débit maximal observé sur l’API se situe à quatre sessions. Avant le dimensionnement institutionnel, fixer les objectifs de latence et reproduire la mesure sur une plateforme représentative.

### Suite du développement fonctionnel

Les correctifs E1 à E6 et la recherche avancée figurent dans les rapports de recette dédiés. La consultation des archives est désormais filtrable par fiche ou texte documentaire, paginée avant lecture des liens et limitée au périmètre du compte. La page Rapports expose période, entité, délais et exports CSV/XLSX déjà calculés par l'API ; les cellules textuelles sont protégées contre l'interprétation de formules. Le formulaire de départ accepte plusieurs destinataires et copies. Ces ajouts sont actifs sur la pile locale ; ils n'emportent aucune migration ni modification des volumes de données.

Les mots-clés structurés disposent désormais des tables `keywords` et `correspondence_keywords`, d'une commande de modification auditée et d'un filtre sur les courriers et les archives. Les quatre types de relations entre courriers sont accessibles dans les deux sens avec contrôle de lecture de chaque dossier ; la création des relations hors réponse utilise la table existante. L'interface arabe avec direction droite vers gauche, initialement reportée, dispose maintenant d'un [aperçu des écrans applicatifs](version-arabe-2026-12-30.md). Le traitement par les unités des niveaux confidentiels au-delà de `NORMAL` est [qualifié sur la pile locale](recette-confidentialite-keycloak-2026-12-29.md). La [recette pilote](recette-recherche-pilotes.md) sur une instance dédiée précède la qualification institutionnelle.

La [réaffectation](decisions/ADR-0011-reaffectation.md) des courriers entrants affectés ou en cours de traitement dispose d’une commande transactionnelle distincte : une seule responsabilité reste active, l’ancienne affectation est conservée, et le nouvel agent reprend le courrier depuis l’état « Affecté ». La chronologie, les notifications et les contrôles de confidentialité suivent ce transfert. Aucun schéma de données n’a été modifié pour cette étape.

La vue « Courriers de mon entité » filtre le registre entrant aux dossiers actuellement sous la responsabilité d’une unité du compte. Elle conserve les droits de lecture existants, y compris l’affectation nominative des dossiers sensibles. La [décision métier ADR 0012](decisions/ADR-0012-visibilite-courriers-entite.md) confirme qu’un courrier normal nominativement affecté à un collègue n’est pas ouvert au responsable par la seule appartenance à l’unité.

Le référentiel des unités est accessible dans l’administration. Le répertoire partagé des contacts dispose d’un écran de consultation et de gestion, et ses entrées peuvent préremplir l’expéditeur d’un courrier entrant ou le destinataire d’un départ. Les données historiques des courriers ne sont pas reprises dans ce répertoire afin de préserver les périmètres et la confidentialité. Le schéma est étendu par la migration additive `0017_directory_contacts`. Les échanges postérieurs à la clôture se font sous forme d’un nouveau courrier lié, sans réouverture de l’ancien dossier. La clôture motivée directe est conservée et les contributions sensibles entre unités restent reportées.

La [création guidée d’un nouvel entrant de suivi](decisions/ADR-0013-suivi-courrier-cloture.md) relie le nouveau dossier à l’entrant clôturé dans la transaction d’enregistrement. Elle ne modifie ni le dossier d’origine ni le schéma et refuse toute baisse de confidentialité.

La [clôture de la qualification fonctionnelle locale](cloture-fonctionnelle-2026-12-30.md) réunit les preuves disponibles, les reports explicites et la liste priorisée des améliorations. Elle ne vaut pas décision de mise en service institutionnelle. Après cette clôture du périmètre français, un [aperçu arabe des écrans applicatifs](version-arabe-2026-12-30.md) a été ajouté, puis sa terminologie a été approuvée par le maître d'ouvrage. Les exports reportés et les contenus métier inconnus conservent leur langue d'origine.

