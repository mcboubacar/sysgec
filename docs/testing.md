# Stratégie de test

Les phases 1 à 7 utilisent Pytest et une base SQLite isolée pour les tests API rapides ; les parcours couvrent le workflow entrant, le contrôle de concurrence, le cycle complet du courrier départ, le dépôt sécurisé, la recherche, l’archivage, les notifications, le tableau de bord et les exports CSV/XLSX. La phase 5 utilise un stockage mémoire pour tester le contrat S3 sans dépendre d’un service externe. La migration `0007_notifications` est validée sur PostgreSQL 16 local. La phase 7 ajoute les tests Playwright, les contrôles de démarrage, les scripts de sauvegarde/restauration, l’instrumentation et l’audit des dépendances.

Dernière validation backend : `15 passed` avec Pytest, Ruff sans erreur, PostgreSQL 16 positionné sur `0007_notifications (head)` et `pip-audit` sans vulnérabilité connue. Les tests ajoutés couvrent le cloisonnement organisationnel, la quarantaine documentaire, la signature binaire et la concurrence d’affectation. Le frontend passe `npm run lint`, `npm run typecheck`, `npm run build`, `npm audit --omit=dev` avec zéro vulnérabilité et un test Playwright Chromium. L’exercice réel de sauvegarde/restauration a restauré PostgreSQL et un objet RustFS sentinelle. Pytest signale des avertissements de dépréciation provenant de `pytest-asyncio`, sans échec fonctionnel.

Validation d’intégration locale effectuée le 14 décembre 2026 : PostgreSQL, RustFS, Redis, ClamAV, Keycloak, backend, worker, scheduler, frontend, Prometheus et Grafana ont démarré ; `/health`, `/ready`, `/metrics`, la page frontend, Prometheus et Grafana ont répondu. Caddy a été validé via le port hôte alternatif `8088` (le port 80 était déjà occupé par un autre conteneur local). Le démarrage par défaut reste inchangé sur 80/443 et est configurable par `CADDY_HTTP_PORT`/`CADDY_HTTPS_PORT`. Le test ClamAV réel a détecté `Eicar-Test-Signature` et l’OCR réel de l’image backend a reconnu `SYSGEC COURRIER`; l’export Keycloak concurrent du serveur actif a été refusé par le verrou H2, à retester avec un arrêt contrôlé ou une base PostgreSQL dédiée.

La suite API vérifie la lecture de l’historique des courriers arrivés et départs, la pagination, le refus hors périmètre ou faute d’habilitation, la confidentialité et l’audit des consultations et des refus. Ces tests utilisent la base SQLite isolée.

Les tests de `GET /api/v1/tasks/me` vérifient les affectations nominatives et d’unité, la pagination, l’exclusion des tâches d’un collègue, hors unité ou confidentielles, et la disparition d’une tâche à la clôture du courrier. Ils vérifient aussi la présence d’une demande de contribution ouverte pour l’unité, ainsi que les réponses 401 sans session et 403 pour un rôle non habilité. Le refus métier est contrôlé dans le journal d’audit.

La file commune est vérifiée par rôle, avec un compte cumulant plusieurs rôles pour la pagination et l’absence de doublon sur une même étape. La recette Playwright authentifiée vérifie aussi l’accès au projet depuis la tâche de signature, l’absence de cette tâche chez le bureau du courrier et le retour du dossier dans la liste du responsable après la réponse du contributeur.

Validation de la file commune sur `sysgec`. Les 44 tests backend et les 18 scénarios Playwright Chromium ont réussi. La recette navigateur utilise PostgreSQL 16 et un domaine Keycloak de test local. Ruff, ESLint et la vérification TypeScript ont réussi.

La suite backend a passé ses 30 tests sur SQLite. Les trois tests dédiés à « Mes tâches » et le parcours affectation–clôture ont également passé sur une base PostgreSQL 16 temporaire migrée jusqu’à `0008_business_workflows`, avec des identités de test injectées dans la dépendance d’authentification.

## Chronologie en navigateur avec Keycloak

Sur une pile locale de test, provisionner deux identités Keycloak dans SYSGEC avec le même `oidc_subject` que dans le realm. Fournir les variables suivantes dans l’environnement de Playwright.

| Variables | Données attendues |
|---|---|
| `PLAYWRIGHT_OIDC_USERNAME`, `PLAYWRIGHT_OIDC_PASSWORD` | Compte fictif avec le rôle `MAIL_OFFICE` |
| `PLAYWRIGHT_OIDC_SCOPED_USERNAME`, `PLAYWRIGHT_OIDC_SCOPED_PASSWORD` | Compte fictif avec le rôle `CASE_OFFICER` dans une unité distincte du bureau courrier |
| `PLAYWRIGHT_HISTORY_CONFIDENTIAL_ID` | UUID d’un courrier arrivé confidentiel affecté à l’unité de l’agent, avec au moins 21 événements, dont `REGISTERED` en premier |
| `PLAYWRIGHT_HISTORY_OUTSIDE_SCOPE_ID` | UUID d’un autre courrier arrivé affecté à une unité en dehors du périmètre de l’agent |
| `PLAYWRIGHT_OUTGOING_HISTORY_CONFIDENTIAL_REFERENCE` | Référence d’un départ confidentiel, créé par le bureau du courrier et affecté à l’unité de l’agent. Prévoir au moins 21 événements, en commençant par `OUTGOING_CREATED` puis `SUBMITTED_FOR_APPROVAL`. |
| `PLAYWRIGHT_OUTGOING_HISTORY_OUTSIDE_SCOPE_REFERENCE` | Référence d’un départ de niveau `NORMAL`, créé par le bureau du courrier et affecté à une unité hors du périmètre de l’agent. Les deux départs doivent apparaître dans les 50 premières lignes du registre. |
| `PLAYWRIGHT_BASE_URL`, `PLAYWRIGHT_PORT` | Si nécessaire, URL et port du frontend local. L’URL doit correspondre à celle autorisée par le client Keycloak. |

Le [rejeu de la recherche sous Keycloak](recette-recherche-keycloak-2026-12-26.md) précise les deux unités, les pièces et les variables supplémentaires nécessaires aux contrôles Chromium.

La recette des registres personnels utilise aussi `PLAYWRIGHT_PERSONAL_OUTGOING_REFERENCE` (départ initié par l’agent), `PLAYWRIGHT_PERSONAL_REPLY_REFERENCE` (départ rédigé par un autre compte et lié à l’entrant `PLAYWRIGHT_TASKS_FIRST_REFERENCE`) et `PLAYWRIGHT_PERSONAL_EXCLUDED_OUTGOING_ID` (identifiant d’un départ hors périmètre). Elle vérifie la présence du départ de l’agent, l’absence de la réponse rédigée par un autre compte, l’ouverture de la fiche entrante et le refus d’accès direct au départ exclu.

Validation des registres personnels sur `sysgec`. Les 45 tests backend et les 18 scénarios Playwright Chromium ont réussi. Ruff, ESLint et la vérification TypeScript ont également réussi.

La recette « Répondre » utilise `PLAYWRIGHT_TASKS_FIRST_REFERENCE`, un courrier affecté pour suite à donner à l’agent de test et encore à l’état `ASSIGNED`. L’agent prend le courrier en charge, vérifie le formulaire prérempli, crée le projet et retrouve le brouillon dans son registre sortant. La fiche d’origine passe en attente de réponse. Le bureau du courrier peut lire la fiche et reçoit un refus en ouvrant directement le formulaire. Le test API vérifie le lien `REPLY_TO` enregistré, l’absence de projet après un refus et le rejet d’une création après clôture.

## Bannettes en navigateur avec Keycloak

Utiliser le compte `CASE_OFFICER` de la recette de chronologie. Préparer au moins 21 tâches accessibles et une tâche confidentielle affectée au même agent, avec une échéance antérieure aux tâches visibles pour vérifier le filtrage avant pagination. Provisionner aussi un compte fictif `SYSTEM_ADMIN` sans habilitation de traitement.

| Variables | Données attendues |
|---|---|
| `PLAYWRIGHT_TASKS_FIRST_REFERENCE` | Référence de la tâche de traitement visible qui a la première échéance |
| `PLAYWRIGHT_TASKS_CONTRIBUTION_REFERENCE` | Référence d’une contribution ouverte visible sur la première page |
| `PLAYWRIGHT_TASKS_HIDDEN_REFERENCE` | Référence de la tâche confidentielle qui doit rester masquée |
| `PLAYWRIGHT_OIDC_TECHNICAL_USERNAME`, `PLAYWRIGHT_OIDC_TECHNICAL_PASSWORD` | Compte fictif avec le seul rôle applicatif `SYSTEM_ADMIN` |
| `PLAYWRIGHT_CONTRIBUTION_REFERENCE` | Référence d’une autre contribution de niveau `NORMAL` visible sur la première page, dont le texte de demande est `Contribuer à la recette.` |
| `PLAYWRIGHT_CONTRIBUTION_OUTSIDE_SCOPE_ID` | UUID du courrier d’une demande ouverte affectée à une autre unité |
| `PLAYWRIGHT_OIDC_MANAGER_USERNAME`, `PLAYWRIGHT_OIDC_MANAGER_PASSWORD` | Responsable fictif de l’unité en charge du courrier de recette |
| `PLAYWRIGHT_REQUEST_INCOMING_ID` | UUID d’un courrier arrivé de niveau `NORMAL`, en traitement, dont l’affectation responsable active est visible par le responsable de recette |
| `PLAYWRIGHT_REQUEST_TARGET_UNIT_LABEL` | Libellé de l’unité active du contributeur, tel qu’affiché dans le formulaire (`Nom (CODE)`) |

Exécuter `npm --prefix frontend run test:e2e -- --workers=1 --trace=off`. Avec les données du registre, des bannettes et des notifications, vérifier que les scénarios authentifiés ont tous été exécutés. Le scénario de réponse vérifie la disparition de la tâche et le refus d’ouvrir une demande hors périmètre ou terminée. Le parcours complet vérifie que le responsable transmet une demande avec échéance, que le contributeur répond, puis que le responsable voit le texte, l’unité et la date de réponse. Le bureau du courrier conserve l’accès à la fiche et le test vérifie l’absence du formulaire de demande et du texte de réponse pour ce rôle. Le contributeur reçoit un refus sur la fiche hors de son unité. Pour vérifier la pagination, préparer le jeu de sorte que la demande au 15 janvier 2027 apparaisse en deuxième page de la bannette du contributeur. Réinitialiser les courriers et notifications de recette avant une nouvelle exécution. Les scénarios sont ignorés si leurs variables requises manquent. Désactiver les traces évite d’y conserver les identifiants saisis pendant la connexion.

Le test API de lecture des réponses couvre le tri, la pagination, l’exclusion des demandes ouvertes ou annulées, le refus hors unité, le refus par rôle ou confidentialité et l’audit.

Le parcours Playwright authentifié de notification vérifie aussi « Marquer comme lue ». Il substitue l’identifiant de la notification du responsable dans le formulaire du contributeur et vérifie que le serveur refuse la modification. Le responsable marque ensuite sa propre notification comme lue. Le statut « Lue » doit persister après rechargement et le lien vers la fiche reste utilisable. Le jeu de recette doit donc provisionner également le rôle `CASE_OFFICER` du contributeur dans `user_role_scopes` pour qu’il reçoive la notification de demande dans sa propre liste.

Le même parcours ouvre « Non lues » pour le responsable et pour le contributeur. Il vérifie l’isolation par compte, la conservation du filtre après un refus et après un marquage réussi, ainsi que la disparition de la notification lue après rechargement. Le retour à « Toutes » retrouve son statut « Lue » et le lien vers la fiche. Le bureau du courrier sans notification personnelle obtient l’état « Aucune notification non lue ».

Pour la pagination, donner au seul compte technique de recette 53 notifications numérotées de 01 à 53 avec des dates strictement décroissantes. Les notifications 01 à 41 doivent être non lues. Fournir dans `PLAYWRIGHT_NOTIFICATIONS_PAGINATION_PREFIX` le préfixe de leurs titres, suivi dans la base d’un espace et du numéro. Le scénario vérifie la troisième page de « Toutes », le filtre en navigation et après rechargement, puis le retour en deuxième page lorsque le compte marque la 41ᵉ comme lue. Il vérifie aussi qu’un autre compte ne trouve aucune de ces notifications en ouvrant directement cette page filtrée.

Pour le scénario de notification, provisionner également dans `user_role_scopes` le rôle `UNIT_MANAGER` du compte responsable pour son unité de rattachement. Le parcours authentifié vérifie l’absence de notification de clôture avant la réponse et sa réception en un seul exemplaire pour le responsable. Il clique sur le lien vers la fiche et vérifie l’URL ainsi que l’affichage de la réponse. Les comptes du contributeur hors unité responsable et du bureau du courrier sans rôle de traitement ne reçoivent ni la notification ni son lien. L’ouverture directe de la même fiche reste refusée pour le contributeur, et le bureau du courrier peut consulter la fiche avec un accès restreint aux réponses. Le test API couvre aussi l’exclusion des comptes désactivés ou rattachés à une autre unité et le refus de marquer la notification comme lue depuis un compte tiers.


Les tests d’administration utilisent `PLAYWRIGHT_OIDC_FUNCTIONAL_USERNAME` et `PLAYWRIGHT_OIDC_FUNCTIONAL_PASSWORD` pour un compte dont le seul rôle métier est `FUNCTIONAL_ADMIN`. Ils vérifient les refus explicites sur les écrans de courrier, la création d’une unité de recette et l’accès aux périmètres. Utiliser une base de recette, car le scénario y ajoute une unité. Le compte `PLAYWRIGHT_OIDC_AUDITOR_USERNAME` et `PLAYWRIGHT_OIDC_AUDITOR_PASSWORD` porte le rôle `AUDITOR` et vérifie la lecture du journal ainsi que le refus d’accès aux périmètres.

La recette d’administration vérifie que les raccourcis utilisateurs et rôles ouvrent la console dans un onglet distinct et que le tableau de bord SYSGEC reste accessible après fermeture. Le scénario SSO dédié utilise `PLAYWRIGHT_OIDC_CONSOLE_ADMIN_USERNAME` et `PLAYWRIGHT_OIDC_CONSOLE_ADMIN_PASSWORD` pour un compte disposant des droits `query-users`, `manage-users`, `view-realm` et `manage-realm` dans le domaine SYSGEC. Il se connecte une fois à SYSGEC, puis vérifie que les commandes de création d’utilisateur et de rôle sont visibles dans Keycloak sans saisie supplémentaire. Sur l’instance locale, définir `PLAYWRIGHT_BASE_URL=http://localhost:3000` pour réutiliser l’application en cours d’exécution.

### Création d’un compte et première connexion

Exécuter `npm --prefix frontend run test:e2e -- --workers=1 --trace=off keycloak-user-lifecycle.spec.ts` avec un domaine Keycloak et une base PostgreSQL locaux jetables.

- Configurer `SYSGEC_OIDC_ISSUER` et `PLAYWRIGHT_BASE_URL` pour la pile de recette. L’émetteur doit pointer vers un domaine temporaire. Le client OIDC doit autoriser l’URL de rappel du frontend de recette.
- Fournir les identifiants de `test-admin` dans `PLAYWRIGHT_OIDC_CONSOLE_ADMIN_USERNAME` et `PLAYWRIGHT_OIDC_CONSOLE_ADMIN_PASSWORD`. La recette requiert les mêmes droits de gestion du domaine que le scénario SSO, avec `query-groups` en plus pour ouvrir le formulaire de création.
- Appliquer les migrations sur la base de recette, préparer deux unités actives, chacune avec un courrier entrant ventilé vers elle, et un compte SYSGEC pour l’administrateur. Fournir le code et le nom de l’unité initiale via `PLAYWRIGHT_PROVISIONING_UNIT_CODE` et `PLAYWRIGHT_PROVISIONING_UNIT_NAME`. Fournir ceux de l’unité d’arrivée via `PLAYWRIGHT_REASSIGNMENT_UNIT_CODE` et `PLAYWRIGHT_REASSIGNMENT_UNIT_NAME`. Indiquer les deux références dans `PLAYWRIGHT_REASSIGNMENT_SOURCE_REFERENCE` et `PLAYWRIGHT_REASSIGNMENT_TARGET_REFERENCE`.
- Configurer le profil et le mapping Keycloak de recette avec `python3 scripts/configure-keycloak-provisioning.py --realm NOM_DU_DOMAINE`.

Playwright crée une identité `CASE_OFFICER` avec un code inconnu, vérifie le refus, puis corrige le code. Il contrôle l’accès au courrier de l’unité d’origine. Après modification du code dans Keycloak et reconnexion, il vérifie que le courrier de la nouvelle unité est visible, que l’ancienne fiche est refusée et que l’ancien jeton conflictuant est rejeté. **Rôles et accès** doit afficher un seul périmètre d’agent pour le compte, dans l’unité d’arrivée. Retirer le domaine et la base temporaires après la recette.

Les tests backend couvrent le code absent, inconnu, inactif ou multivalué, le jeton d’un autre client, l’absence de rôle métier, la collision d’adresse électronique, la création unique et le refus de réactiver automatiquement un compte désactivé.

Les tests backend du transfert vérifient aussi qu’un périmètre déjà présent dans l’unité d’arrivée ne produit aucun doublon, qu’un code ou client non autorisé ne déplace pas le compte et qu’un jeton plus ancien ou daté de la même seconde ne peut pas inverser le transfert.

Le même scénario ajoute ensuite `ARCHIVE_READER` dans Keycloak et vérifie l’ouverture d’**Archives** et l’apparition du rôle dans **Rôles et accès**, dans la même unité. Après le retrait, il vérifie le refus d’ouvrir **Archives** dans une nouvelle session et dans celle qui disposait du rôle. Il vérifie aussi que l’accès au courrier et le périmètre `CASE_OFFICER` sont toujours disponibles.

Les tests backend couvrent également le retrait du dernier rôle, les périmètres révoqués hors de l’unité de rattachement et la synchronisation d’un compte historique dépourvu de code d’unité.

Sur `sysgec`, les 49 tests backend et le parcours Playwright Chromium ont réussi sur PostgreSQL 16 et Keycloak 26.0 en local.

La recette de la signature utilise `PLAYWRIGHT_OIDC_SIGNATORY_USERNAME`, `PLAYWRIGHT_OIDC_SIGNATORY_PASSWORD` et `PLAYWRIGHT_SIGNATURE_PENDING_REFERENCE` (courrier à l’état `PENDING_SIGNATURE`). Le scénario ouvre le formulaire de dépôt PDF depuis « Mes courriers à traiter », vérifie que les autres états sont exclus et que le bureau du courrier reçoit un refus sur l’adresse directe de la file de signature. Pour vérifier aussi le lien vers le dépôt de scan, fournir `PLAYWRIGHT_TASKS_SCAN_REFERENCE` avec la référence d’un courrier entrant enregistré qui attend son scan et figure parmi les 20 premières tâches du bureau du courrier.

## Reprise OCR et Celery

Depuis la racine, lancer les tests isolés avec `uv run --project backend pytest backend/tests/test_ocr_api.py backend/tests/test_ocr_worker.py backend/tests/test_document_services.py backend/tests/test_phase1.py`. Ils couvrent la publication, les relances, les livraisons concurrentes, les erreurs de stockage, les interruptions, la mise en quarantaine et le filtrage de la recherche.

Pour la recette, utiliser une base PostgreSQL dédiée migrée jusqu’à `0013_ocr_recovery`, un Redis isolé et les services API, worker et scheduler configurés sur la même base et le même Redis. Compose active Celery et impose le nom réseau `redis` sur les trois services. Hors Compose, définir `CELERY_ENABLED=true` côté API pour la publication immédiate. Un seul scheduler Beat suffit.

1. Déposer une image et un PDF mixte contenant une mention absente des métadonnées. Vérifier que la recherche retrouve cette mention après passage à `COMPLETED`.
2. Simuler une erreur de publication initiale sur une pièce de test. Vérifier la conservation de `QUEUED`, puis laisser Beat déclencher la reprise sans action manuelle.
3. Livrer deux fois le même message. Vérifier un seul incrément de `ocr_attempts`. Simuler une interruption après la prise en charge et vérifier la reprise après expiration du délai de dix minutes.
4. Vérifier que les documents en quarantaine restent exclus et qu’une relance de document en échec produit un seul événement `DOCUMENT_OCR_RETRIED`.

## Numérotation et modifications concurrentes

Les tests de `backend/tests/test_transactional_workflow.py` vérifient les conflits, la reprise de compteurs, les imports historiques et l’annulation d’une commande interrompue pendant l’audit.

Pour les six scénarios PostgreSQL de ce fichier, utiliser une base PostgreSQL **jetable** dédiée, migrée à la dernière révision. Renseigner `SYSGEC_TEST_POSTGRES_URL` avec son URL SQLAlchemy `postgresql+psycopg`. Ces tests ajoutent des données synthétiques et sont ignorés sans cette variable. Ils ne reprennent pas automatiquement `DATABASE_URL`.

```bash
uv run --project backend pytest backend/tests/test_transactional_workflow.py -v
```

Chaque paire de requêtes attend que deux connexions PostgreSQL distinctes soient ouvertes. Les essais couvrent les premières attributions annuelles en arrivée et au départ, la double validation d’un même départ, la double affectation, deux sauvegardes et une sauvegarde concurrente avec la soumission. Une double expédition vérifie aussi le décompte unique par entité.

Pour Playwright, fournir les identifiants de recette habituels `PLAYWRIGHT_OIDC_USERNAME` et `PLAYWRIGHT_OIDC_PASSWORD` et renseigner `PLAYWRIGHT_DRAFT_ID` avec l’UUID d’un brouillon de test modifiable par ce compte. Le scénario ajoute une révision de test et contrôle que le second onglet conserve son texte sans remplacer la révision enregistrée.

### Expiration Keycloak pendant la rédaction d’un départ

Utiliser une instance locale jetable avec une base dédiée et un domaine Keycloak `sysgec-cycle` ou `sysgec-cycle-…`. Les tests créent des courriers et soumettent un projet pour approbation. Préparer `test-officer` (agent) et `test-manager` (responsable) et fournir leur secret de recette par `PLAYWRIGHT_DEMO_PASSWORD`. Définir `PLAYWRIGHT_SESSION_TEST=1`, `PLAYWRIGHT_BASE_URL` et `SYSGEC_OIDC_ISSUER` pour cette instance.

1. Régler la durée de vie du jeton d’accès à 25 secondes dans le domaine jetable, avec une session SSO plus longue. Définir `PLAYWRIGHT_SESSION_EXPIRY_SECONDS=25` et `PLAYWRIGHT_SESSION_INCOMING_ID` avec l’UUID d’un nouvel entrant en traitement confié à l’agent. Exécuter `npm --prefix frontend run test:e2e -- outgoing-session.spec.ts --grep "expiration réelle" --workers=1`. Vérifier la récupération des sept champs, la confirmation manuelle et l’unique réponse liée.
2. Rétablir la durée habituelle du jeton. Exécuter `npm --prefix frontend run test:e2e -- outgoing-session.spec.ts --grep "cookie|brouillon|autre compte" --workers=1`. Contrôler le refus d’un autre compte, la reprise après disparition des cookies, l’unicité du texte, la version suivante et le retour à la ligne en lecture seule.

```bash
npm --prefix frontend run test:e2e -- --grep "conserve la saisie"
```

## Notifications et statistiques

```bash
uv run --project backend pytest backend/tests/test_deadline_notifications.py backend/tests/test_reporting_notifications.py -v
```

Avec la même variable `SYSGEC_TEST_POSTGRES_URL` sur la base jetable migrée, le test de concurrence lance deux exécutions de la tâche de rappel sur des connexions indépendantes dans un schéma isolé. Il vérifie les notifications persistées et le nombre de créations annoncé par chaque exécution. Les autres essais couvrent notamment les affectations, les relances, les lectures répétées, les périodes et la cohérence des exports avec le tableau de bord.

### Recette intégrée des rappels

Utiliser une base PostgreSQL migrée, un Redis et un domaine Keycloak isolés. Importer le domaine SYSGEC et configurer le secret d’introspection du client API. Garder le même nom d’hôte pour l’URI de retour enregistrée, le navigateur et Next.js (`localhost` en développement). Lancer FastAPI, Next.js et le worker Celery.

1. Ouvrir trois sessions Chromium distinctes via Keycloak pour provisionner un agent et un responsable de la même entité, puis un agent d’une autre entité. Vérifier les trois compteurs initiaux à zéro.
2. Préparer trois arrivées normales en cours de traitement, avec expéditeur, détails de réception et affectation responsable active pour action. Prévoir une échéance collective proche, une autre nominative pour le premier agent dans une heure, et une troisième au-delà de 24 heures.
3. Démarrer un seul Celery Beat. En recette accélérée, limiter à ce processus la réduction de l’intervalle de 900 à 6 secondes et placer l’échéance collective à environ 30 secondes. Laisser Beat publier lui-même les tâches. Comparer ses publications, les résultats du worker et les lignes de notification.

| Étape | Agent | Responsable | Autre entité | Notifications en base |
|---|---:|---:|---:|---:|
| Premier passage | 2 | 1 | 0 | 3 |
| Nouveau passage avant échéance | 2 | 1 | 0 | 3 |
| Dépassement collectif | 3 | 2 | 0 | 5 |
| Redémarrage de Beat | 3 | 2 | 0 | 5 |
| Lecture du rappel nominatif | 2 | 2 | 0 | 5 |

Les trois colonnes de comptes indiquent les non-lues. Depuis le rappel nominatif, ouvrir la fiche et vérifier son objet. Marquer le rappel comme lu, vérifier les filtres « Toutes » et « Non lues », puis recharger après un passage supplémentaire. Contrôler la persistance de la lecture et un seul événement d’audit `NOTIFICATION_READ`. Ne conserver aucun secret ni jeton dans le compte rendu.

**Résultat du 24 décembre 2026.** Sur Keycloak 26.0.8, PostgreSQL 16 et Redis 7 avec Chromium, les 17 publications de rappel de Beat ont donné 17 exécutions réussies. Une tâche a créé trois rappels, une autre deux avis de retard et les quinze autres aucune notification. Après redémarrage de Beat et lecture du rappel nominatif, la base contenait cinq clés distinctes, une notification lue et une trace de lecture associée au bon destinataire. Le test a utilisé des courriers synthétiques préparés en base et une cadence de six secondes. La durée réelle du cycle de quinze minutes reste à vérifier.

### Profils de démonstration et accès directs

Les tests de `backend/tests/test_profile_permissions.py` vérifient le périmètre des trois profils, les refus d’accès directs et leur traçabilité. Pour la recette Chromium, définir `PLAYWRIGHT_BASE_URL` avec l’adresse locale de SYSGEC et fournir `PLAYWRIGHT_DEMO_PASSWORD` via l’environnement sécurisé du processus de test.

```bash
npm --prefix frontend run test:e2e -- demo-permissions.spec.ts --workers=2
```

Les tests contrôlent les dix lignes de profils affichées, les accès directs au formulaire de départ et aux archives, puis l’ouverture du formulaire de création d’utilisateur dans Keycloak par `test-system`. Ils exigent que le champ « Code unité SYSGEC » soit modifiable. Le scénario s’arrête avant la soumission de ce formulaire.

### Cycle de vie d’un compte avec test-system

Utiliser une pile locale jetable, sans activité concurrente, avec PostgreSQL migré, une unité DAF active, l’API et le frontend reliés au même domaine Keycloak temporaire `sysgec-cycle` ou `sysgec-cycle-<suffixe>`. Configurer le profil administrateur « Code unité SYSGEC », le mapping `sysgec_unit_code`, l’introspection et le droit `view-users` du client de contrôle selon `scripts/configure-keycloak-provisioning.py`. Activer les événements de connexion et d’administration Keycloak sans conserver les représentations des requêtes.

Préparer les profils de démonstration `test-system` (SYSTEM_ADMIN, INST, droits Keycloak `query-users`, `manage-users`, `query-groups`) et `test-auditor` (AUDITOR, DG). Fournir leur mot de passe de recette via `PLAYWRIGHT_DEMO_PASSWORD`, l’adresse locale du frontend via `PLAYWRIGHT_BASE_URL` et l’émetteur visible du navigateur via `SYSGEC_OIDC_ISSUER`.

```bash
PLAYWRIGHT_DEMO_LIFECYCLE=1 PLAYWRIGHT_PROVISIONING_UNIT_CODE=DAF \
  npm --prefix frontend run test:e2e -- --workers=1 --trace=off keycloak-demo-lifecycle.spec.ts
```

Le test crée une identité aléatoire depuis **Utilisateurs et rôles**, vérifie la valeur enregistrée du champ d’unité, contrôle la première connexion et compare la lecture des archives avant et après attribution puis retrait de `ARCHIVE_READER`. Avant toute reconnexion, il exige le refus des archives, l’accès aux tâches de l’agent et les deux synchronisations de rôles dans le journal. Il vérifie ensuite les deux sessions, la désactivation, la tentative de reconnexion et les événements visibles par l’auditeur. Il supprime uniquement l’identité Keycloak créée. La base de recette conserve les traces et le compte local désactivé.

Pour recouper les deux journaux, rechercher dans Keycloak les opérations de `test-system` visant l’UUID affiché par le test. Cet UUID correspond à `users.oidc_subject` dans PostgreSQL. Vérifier les événements SYSGEC avec l’identifiant local `users.id` dans `audit_logs.actor_user_id` et comparer les listes de rôles avant et après chaque changement. L’auteur de l’opération administrative se lit dans Keycloak. SYSGEC identifie le compte dont il a synchronisé les droits.

**Résultats du 24 décembre 2026** — Deux parcours complets sous Chromium, Keycloak 26.0.8 et PostgreSQL 16. La première connexion a créé un seul compte local `CASE_OFFICER` en DAF. Les traces montrent deux synchronisations de rôles et une seule désactivation malgré les refus répétés. Le journal SYSGEC était accessible à `test-auditor` et refusé à `test-system`. Keycloak a enregistré les actions de `test-system` et rejeté la nouvelle connexion avec `user_disabled`. Aucune identité fictive de ces essais ne restait dans Keycloak.

**Anomalies initiales** — La session ouverte gardait la lecture des archives après retrait du rôle jusqu’à la synchronisation par une nouvelle connexion. Le formulaire de la démo ne proposait pas le champ « Code unité SYSGEC ».

**Contre-vérification du 24 décembre 2026** — Deux exécutions complètes du scénario renforcé ont confirmé le refus au premier rechargement des archives et le maintien des tâches de l’agent. Dans PostgreSQL, les deux synchronisations correspondent à l’ajout puis au retrait de `ARCHIVE_READER`. La seconde précède `LIST_ARCHIVE_DENIED` puis `MY_TASKS_READ`. Keycloak a attribué les modifications à `test-system`. La désactivation a bloqué l’accès et une nouvelle connexion. Les identités créées pour ces essais ont été supprimées de Keycloak.

Le nouvel import du domaine a été vérifié directement dans Keycloak puis dans la démo redémarrée. Les 20 scénarios Chromium des profils ont réussi, dont la vérification du champ modifiable avec `test-system`. Les 202 tests backend ont réussi avec PostgreSQL dédié pour les tests concurrents. Ce contrôle a utilisé l’environnement Python existant. L’installation locale de `pikepdf` reste bloquée par l’absence de l’en-tête `qpdf/Constants.h`. La conversion réelle des PDF n’a pas été testée pendant cette recette.

## Historique personnel des traitements

Les tests de `backend/tests/test_personal_history.py` couvrent la séparation des acteurs, les destinations nominatives, les changements de droits, le maintien d’un résumé après archivage, la recherche littérale, les limites des journées UTC et la pagination. Exécuter `uv run --project backend pytest backend/tests/test_personal_history.py`.

Sur une instance de test isolée, appliquer `0014_personal_history`. Pour le scénario de `frontend/tests/e2e/authenticated.spec.ts`, préparer une arrivée en traitement de référence `ARR-SESSION-…` pour l’agent de recette avec 23 événements `INSTRUCTION_ADDED` de cet agent le 6 mai 2026 UTC, à destination de « Direction administrative (DAF) ». Fournir la référence dans `PLAYWRIGHT_TASKS_FIRST_REFERENCE`, le compte agent dans `PLAYWRIGHT_OIDC_SCOPED_USERNAME` et le compte bureau dans `PLAYWRIGHT_OIDC_USERNAME`, avec les secrets de recette habituels. Utiliser `npm --prefix frontend run test:e2e -- authenticated.spec.ts --grep "historique personnel des traitements" --trace=off`. Le test vérifie les cinq filtres combinés, les deux pages, l’état vide, la période inversée, le retour au dossier sur mobile et l’absence de ces traitements chez le second compte.

### Recette sur la pile principale

Le 25 décembre 2026, après application de `0014_personal_history`, les contrôles manuels authentifiés ont été réalisés sur la pile Compose principale à `http://localhost:3000`, en consultation des dossiers existants.

| Compte | Écran | Résultat observé |
|---|---|---|
| `test-officer` | Mes traitements effectués | Le titre de la vue est « Mes traitements effectués ». Quatre interventions sont affichées pour `ARR-WF-0001` (prise en charge, préparation de la réponse, réponse rattachée et clôture avec réponse). La colonne « État actuel » indique « Archivé » sur les quatre lignes. |
| `test-officer` | Courrier sortant | Le filtre « Étape du circuit » est visible. Le registre affiche « Aucun courrier sortant » sans filtre actif. |
| `test-mail-office` | Courrier sortant | Le départ `DEP-2026-000001` figure dans le registre de son auteur, avec le numéro officiel `DEP-2026-000001` et l’état « Archivé ». |

La validation de l’historique et du libellé d’archivage est terminée sur la pile principale. Aucun courrier n’a été modifié pendant ces contrôles.

## Restauration et contrôle des dépôts signés

Le 25 décembre 2026, l’[exercice de restauration](restauration.md) a porté sur PostgreSQL 16 à la révision `0014_personal_history`, RustFS avec chiffrement AES-256 et le domaine Keycloak de développement.

- Sur la copie isolée, `test-officer` a retrouvé ses quatre interventions sur `ARR-WF-0001`. Les archives et une arrivée hors périmètre lui ont été refusées. `test-mail-office` a consulté les deux dossiers liés et téléchargé leurs PDF de 7 529 et 1 101 octets. Les empreintes concordaient avec PostgreSQL et les lectures figuraient dans l’audit.
- Deux références fictives antérieures à la sauvegarde ont été corrigées en premier sur la copie. Après restauration sur de nouveaux volumes, les 24 tables correspondaient au dump corrigé. Les quatre objets étaient lisibles, sans clé manquante ni objet orphelin. La session du Bureau du courrier a retrouvé les deux dossiers.
- Sur la pile principale, le dump initial a été restauré sur une base temporaire et les objets chiffrés ont été relus sur un volume séparé. L’export hors ligne de la copie H2 a retrouvé huit identités et huit clients. La simulation des rectifications a été annulée sans changement des tables.
- À la bascule, le scan fictif de `ARR-WF-0001` a été rattaché à un objet du même dossier identique au PDF final et contrôlé par ClamAV. `DEP-WF-0002`, sans dépôt de signature, est revenu au brouillon sans numéro. Les actions `DEMO_SCAN_REPAIRED` et `DEMO_FALSE_SIGNATURE_CORRECTED` sont tracées. Les archives, la numérotation, les quatre objets et les volumes initiaux sont préservés. Le dump corrigé a été restauré sur une base vide et ses 24 tables comparées.
- Après bascule, le client de service Keycloak, les identifiants des deux comptes actifs, les refus anonymes, la disponibilité de l’API et la réponse du worker ont été vérifiés. Les parcours authentifiés ci-dessus ont été réalisés sur la copie isolée.

La suite backend a réussi 230 tests, dont 18 cas de refus dans `backend/tests/test_registration.py`. Le scénario du dépôt fictif renvoyait 200 sur la version témoin et renvoie 409 après correction. Pour rejouer les contrôles ciblés, utiliser `uv run --project backend pytest backend/tests/test_registration.py backend/tests/test_transactional_workflow.py` en configurant `SYSGEC_TEST_POSTGRES_URL` sur une base de test migrée et réservée aux essais concurrents.

## Charge de Keycloak et de l’API

Le 25 décembre 2026, les essais locaux ont utilisé Keycloak 26.0.8 avec H2 en mode développement sur une machine Docker partagée. Le p95 correspond au délai sous lequel 95 % des requêtes ont abouti, arrondi à la milliseconde.

**Keycloak seul.** Deux séries de vagues synchronisées, une croissante et une décroissante, ont donné 512 connexions OIDC et 1 280 contrôles de session et de rôles sans échec. À 1, 4, 8 puis 16 sessions, le p95 des connexions atteint respectivement 149, 318, 355 et 750 ms. Le p95 des contrôles atteint 26, 73, 137 et 283 ms.

**API avec contrôle actif des rôles.** Une instance temporaire de l’image backend principale a utilisé une copie PostgreSQL du dump corrigé. Les comptes synthétiques `CASE_OFFICER` de la DAF ont ouvert des sessions OIDC distinctes. Chaque client a lu en boucle `/api/v1/me`, `/api/v1/tasks/me`, `/api/v1/tasks/me/history` et `/api/v1/dashboard`, sans pause, avec une seule requête en vol par client. Chaque palier a duré 25 secondes, plus la fin des requêtes en cours. Les connexions et la chauffe sont exclues.

| Sessions | Requêtes | Requêtes/s | Médiane | p95 | p99 | Erreurs |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 638 | 25,50 | 35 ms | 69 ms | 88 ms | 0 |
| 4 | 969 | 38,67 | 93 ms | 160 ms | 249 ms | 0 |
| 8 | 842 | 33,44 | 221 ms | 384 ms | 500 ms | 0 |
| 16 | 797 | 31,30 | 483 ms | 800 ms | 988 ms | 0 |

Les 3 246 réponses ont passé les contrôles de statut et de contenu. Les identités correspondaient aux sessions, les bannettes et historiques des nouveaux comptes étaient vides et le tableau de bord contenait le compteur des arrivées. Hors mesure, l’API a renvoyé 401 sans jeton, 403 sur les archives sans habilitation et 401 à la réutilisation du jeton après déconnexion.

Entre quatre et seize sessions, le débit baisse de 19 % et le p95 est multiplié par cinq. Les essais Keycloak et API utilisent des rythmes différents. Ces mesures ne permettent pas d’isoler le coût de PostgreSQL, de Keycloak ou du CPU, ni de fixer une capacité de production. Rejouer avec des historiques fournis, un volume représentatif et les objectifs de service de l’institution.

## Recherche documentaire et reprise OCR

Le 25 décembre 2026, le scénario D a été vérifié sur une copie isolée avec un compte temporaire du Bureau du courrier. Deux arrivées synthétiques distinctes ont reçu chacune une pièce nommée `piece.pdf`. Le PDF numérique contenait « observatoires ». Le PDF scanné était une image à 300 ppp sans couche texte et contenait « bibliotheques ». Les deux termes étaient absents des métadonnées.

1. Vérifier que les deux recherches sont vides. Déposer les PDF via l’API avec le worker arrêté. ClamAV doit accepter les fichiers et chaque dépôt doit passer à `CLEAN / QUEUED`. Vérifier de nouveau l’absence de résultats.
2. Démarrer le worker Celery avec Redis et les langues `fra+ara`. Contrôler l’extraction native et le passage du scan par OCRmyPDF et Tesseract. Les deux pièces ont atteint `COMPLETED` en une tentative chacune.
3. Rechercher chaque terme par `GET /api/v1/search`. Chaque recherche a retrouvé uniquement le dossier attendu. Les deux téléchargements par URL présignée depuis RustFS ont conservé l’empreinte SHA-256 du dépôt.

L’essai a utilisé des textes français. La qualité de reconnaissance d’un scan arabe reste à évaluer séparément.

**Scénario H, échec puis reprise.** Sur un troisième scan, un worker temporaire configuré avec une langue absente a provoqué l’échec de la première extraction. La pièce est restée `CLEAN / QUEUED` avec une tentative enregistrée et un délai de reprise d’une minute. Après remplacement de ce worker par celui configuré en `fra+ara` et redémarrage de l’API de test, ces valeurs étaient inchangées.

La tâche de réconciliation a été appelée explicitement avant puis après l’échéance. Elle a publié zéro, puis une tâche. Le worker a terminé la deuxième tentative et la réconciliation suivante n’a rien republié. La recherche de « municipales » a retrouvé le bon dossier et le téléchargement a conservé son empreinte. Cet essai vérifie la reprise sans modification manuelle de la base. Il ne mesure pas la cadence de Celery Beat.

**Isolation.** Les 19 comptes éphémères des essais API et documentaires, précontrôle compris, ont été retirés de Keycloak et les sept conteneurs de test supprimés. Les empreintes des 24 tables PostgreSQL de chacune des deux piles existantes concordaient avant et après les essais. Les identifiants, dates de démarrage et montages des neuf services principaux étaient inchangés.

## Optimisation du contrôle Keycloak et de l’API

Le 25 décembre 2026, deux copies PostgreSQL du même dump ont servi à comparer l’image principale et le code candidat sur le réseau isolé. Chaque série a repris les quatre routes et les paliers de 25 secondes décrits plus haut, avec 16 identités temporaires distinctes par série. La première tentative de connexion à l’API témoin a échoué pendant le démarrage. Elle a été écartée avant toute mesure, puis relancée après contrôle de disponibilité.

| Sessions | Lectures avant / après | Débit avant / après en requêtes/s | p95 avant / après en ms |
|---:|---:|---:|---:|
| 1 | 639 / 898 | 25,55 / 35,90 | 65 / 45 |
| 4 | 970 / 1 167 | 38,73 / 46,64 | 176 / 129 |
| 8 | 949 / 1 057 | 37,76 / 42,13 | 355 / 288 |
| 16 | 802 / 942 | 31,65 / 37,40 | 814 / 652 |

Les 3 360 lectures témoins et les 4 064 lectures candidates ont réussi. À 16 sessions, le débit progresse de 18,2 % et le p95 baisse de 19,9 %. Un seul passage par version, dans cet ordre, sur la même machine et le même Keycloak de développement limite la précision de la comparaison. L’essai mesure le coût des requêtes authentifiées, sans mesurer une nouvelle fois le temps de connexion interactive.

Le compteur `sysgec_keycloak_service_token_requests_total` a relevé deux demandes sur l’instance candidate, chauffe et contrôles inclus. L’ancienne version demandait un jeton de service après chaque introspection valide. Un essai séparé a confirmé le refus 403 dès la requête suivant le retrait du dernier rôle en session ouverte et le refus 401 après déconnexion. Le test concurrent vérifie 17 introspections et 17 lectures de rôles pour une seule émission de jeton technique. Les métriques HTTP utilisent désormais le modèle de route, sans UUID de document.

Les 51 identités éphémères de l’ensemble de ces essais, échecs initiaux et contrôles documentaires compris, ont été retirées et les huit conteneurs de test supprimés. Les empreintes des 24 tables PostgreSQL de chaque pile existante et les identifiants, montages et dates de démarrage des neuf services principaux sont restés identiques.

## Scan en arabe

Le [scan synthétique de référence](fixtures/ocr-arabe.png) contient cinq lignes imprimées. Pour le rejouer, enregistrer cette image dans un PDF à 300 ppp sans couche texte et déposer le PDF dans une arrivée de test sans mots arabes dans les métadonnées. Utiliser ClamAV, RustFS chiffré, Redis, Celery et les langues `fra+ara`.

Lors du premier passage, l’extraction de la couche PDF par pypdf a inversé les lettres de chaque mot arabe malgré le statut `COMPLETED`. La version corrigée utilise le texte UTF-8 produit directement par OCRmyPDF et réinsère les pages numériques ignorées dans l’ordre initial. Un nouveau dépôt du même scan a donné les 17 mots attendus en une tentative. Le contrôle antivirus et le téléchargement par URL présignée avec comparaison SHA-256 ont réussi.

Les huit recherches `المدرسية`, `السنوي`, `البريد`, `للمكتبات`, `والتعليم`, `التقرير`, `الكُتُب` et `المدرسية التقرير` ont retrouvé uniquement le nouveau dossier. Un PDF mixte de quatre pages a conservé ses deux pages numériques initiales, son scan arabe et sa page numérique finale. La suite backend a réussi 245 tests avec PostgreSQL 16 temporaire, y compris les cas de pages ignorées et de correspondance incohérente.

Ce résultat concerne un imprimé net. La lecture de manuscrits et de scans dégradés reste à qualifier. Les anciennes extractions déjà marquées `COMPLETED` ne sont pas recalculées par cette correction. Évaluer leur qualité avant toute éventuelle réindexation autorisée.

## Intégration des optimisations sur la pile principale

Le 26 décembre 2026, avant la bascule locale, le dump PostgreSQL a été restauré sur une base temporaire et les 24 empreintes de tables ont été comparées. Les quatre objets restaurés sur un volume distinct ont été déchiffrés et vérifiés par taille et SHA-256. L’export hors ligne de la copie H2 a retrouvé huit identités et huit clients Keycloak. Le manifeste de reprise couvre 18 fichiers.

Le backend, le worker et le planificateur ont reçu les six fichiers Python validés sur leurs images précédentes, sans changement des dépendances ni migration. Le frontend utilise le fichier OIDC testé sur une copie de compilation. Les 245 tests backend ont réussi avec PostgreSQL temporaire. Ruff, TypeScript, ESLint et la compilation Webpack des 19 pages ont réussi.

Après la bascule, les neuf services étaient actifs. Les volumes, les 24 empreintes de tables et les quatre objets AES256 sont restés identiques. Aucun objet orphelin ni document manquant. La disponibilité de l’API, les métriques, le worker, le planificateur et les files Redis ont été contrôlés.

- Deux contextes Chromium vierges ont atteint le formulaire Keycloak avec PKCE S256 et le retour attendu. Le client de service a lu les rôles de `test-officer` et de `test-mail-office`. Un essai dans le conteneur backend a partagé une émission de jeton entre 16 demandes concurrentes. L’historique et les archives ont refusé les requêtes anonymes.
- Les quatre interventions de l’agent sur `ARR-WF-0001`, l’archivage de `DEP-2026-000001` et son dépôt signé valide ont été confirmés en lecture seule. `DEP-WF-0002` reste au brouillon sans numéro ni dépôt valide.
- Le worker a extrait dans l’ordre les quatre pages d’un PDF mixte synthétique avec un scan arabe. Le test a traité la pièce en mémoire sans dépôt dans la pile principale.

Les contrôles navigateur se sont arrêtés avant la saisie des identifiants. La mesure de charge et les essais de retrait de droits restent ceux de la pile isolée. Aucun retraitement des extractions historiques ni déploiement institutionnel n’a été effectué.

## Régressions E1 à E6

Avec une base PostgreSQL jetable migrée réservée aux tests et `SYSGEC_TEST_POSTGRES_URL` configurée, lancer `uv run --project backend pytest backend/tests`. Les tests de concurrence utilisent des connexions distinctes et exigent un seul succès par paire de requêtes de réouverture ou de réarchivage. Les parcours dans `test_phase1.py` contrôlent les PDF, les événements et les refus. `test_incoming_contract.py` couvre les douze combinaisons de saisie et la régularisation des affectations historiques.

Pour le parcours Chromium, arrêter tout autre serveur sur les deux ports de test. Le serveur Next démarre une session fictive avec une clé éphémère et une API locale simulée. Aucun compte Keycloak de démonstration n’est utilisé.

```bash
(
  export CI=1 PLAYWRIGHT_PORT=56971 PLAYWRIGHT_BASE_URL=http://127.0.0.1:56971
  export SYSGEC_INTERNAL_API_URL=http://127.0.0.1:56972
  export SYSGEC_OIDC_ISSUER=http://127.0.0.1:1/realms/isolated
  export SYSGEC_SESSION_SECRET="$(openssl rand -hex 32)"
  export PLAYWRIGHT_INCOMING_SECRET="$SYSGEC_SESSION_SECRET"
  npm --prefix frontend run test:e2e -- home.spec.ts incoming.spec.ts --workers=1 --retries=0 --trace=off
)
```
