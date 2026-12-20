# Plan d’implémentation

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

Les tests OCR réels et l’exécution complète des services objets/ClamAV restent des vérifications d’intégration de la phase 7 ; les tests unitaires utilisent un stockage mémoire isolé.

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

Les contrôles automatisés de cloisonnement, quarantaine, signature binaire, reprise OCR et concurrence sont couverts. Un contrôle réel ClamAV et un OCR réel dans l’image backend ont également été exécutés. La restauration d’un realm Keycloak réel et le déploiement TLS de production restent des validations d’environnement à planifier avec les secrets et certificats de l’institution.

Chaque phase doit inclure migration, tests pertinents, documentation et rapport vérifiable avant validation de la suivante.

## Mise à jour métier — organisation et workflows

- migration `0008_business_workflows` : niveaux 1 à 5, rattachement et fonction des utilisateurs, nature des affectations, traçabilité du scan et de l’archivage ;
- ventilation limitée au périmètre hiérarchique de la structure de ventilation ;
- route explicite `/api/v1/incoming/{id}/scan-archive` avant la mise à disposition pour ventilation ;
- validation finale du courrier sortant (enregistrement officiel, après l’approbation administrative déjà validée) bloquée tant que la version signée n’est pas verrouillée, scannée et archivée ;
- jeu de démonstration complet dans `scripts/seed-workflow-demo.sql`.

