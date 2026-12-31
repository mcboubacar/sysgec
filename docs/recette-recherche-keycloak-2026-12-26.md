# Recette fonctionnelle sous Keycloak du 26 décembre 2026

Après l’[intégration E1–E6](integration-e1-e6-2026-12-26.md), les trois modes de recherche et le cloisonnement entre deux unités ont réussi sur les données synthétiques décrites ici.

## Environnement

L’API utilisait l’image E1–E6 et les sources intégrées montées en lecture seule. Next.js servait une copie de l’interface. Les six conteneurs temporaires comprenaient aussi PostgreSQL 16, Redis, RustFS avec chiffrement AES256 et un worker Celery. Le réseau privé de recette donnait accès à Keycloak et ClamAV de `sysgec-pra-2219`. Un relais local du navigateur a conservé l’adresse de retour OIDC enregistrée tout en dirigeant les requêtes vers la copie temporaire. Aucun résultat de recherche ni aucune session n’a été simulé.

Chaque série a utilisé huit comptes éphémères répartis entre DAF et DT, deux unités indépendantes. Le Bureau du courrier, la ventilation, le traitement, l’approbation, la signature et l’administration fonctionnelle étaient représentés. Chaque unité avait son propre agent et sa propre autorité de ventilation.

## Résultats observés

| Parcours | Résultat |
|---|---|
| Chromium | Quatre scénarios réussis en 2,1 minutes. Connexion, registre et déconnexion, navigation vers la recherche, refus à l’administrateur fonctionnel, puis comparaison des deux agents dans des contextes distincts. |
| Mots-clés de la fiche | Référence, objet avec casse différente et résumé retrouvés par API. Le navigateur a vérifié la référence et le mot-clé de l’objet. Aucun résultat en mode documents pour le mot-clé propre à la fiche. |
| PDF numérique et scan français | Les deux termes étaient absents des fiches. Avant démarrage du worker, aucun résultat documentaire. Après indexation, « observatoires » a retrouvé le PDF numérique de DT et « bibliotheques » le scan de DAF. Les modes combiné et documentaire retrouvent chaque dossier, le mode fiche l’exclut. « bibliotheques planification » a aussi réussi par API. Les fichiers téléchargés sont identiques aux originaux. |
| Scan arabe | Le [scan de référence](fixtures/ocr-arabe.png) a été converti en PDF image à 300 ppp. Les huit requêtes du [protocole arabe](testing.md#scan-en-arabe), dont `الكُتُب` et `المدرسية التقرير`, ont retrouvé le dossier par API après affectation. Aucun résultat pour l’autre unité ni dans les métadonnées. L’agent destinataire ne voyait pas la pièce avant affectation. Téléchargement identique. |
| Périmètre | Pour les deux dossiers français, chaque agent a pu ouvrir sa fiche. Dans l’autre unité, les recherches ont renvoyé une liste vide et la fiche a affiché un refus. L’API a renvoyé huit refus 403 pour la fiche, l’historique, le téléchargement et la prise en charge dans les deux sens. La ventilation vers une unité hors périmètre a aussi reçu 403. |
| Administration et confidentialité | Le profil fonctionnel sans rôle métier n’avait ni lien ni formulaire, avec deux refus API 403. Le Bureau du courrier a retrouvé trois arrivées non affectées de niveaux restreint, confidentiel et très confidentiel. Les deux agents ne pouvaient ni les rechercher ni les lire. Cet essai ne distingue pas l’effet du niveau de celui de l’absence d’affectation. |
| Circuits métier par API | Arrivée avec réponse, arrivée avec copie puis classement motivé, départ spontané corrigé, signé et expédié. Deux réouvertures suivies de réarchivages ont conservé le PDF. Les tentatives de modification du signé ont reçu 409. |

Le premier script attendait 200 pour la clôture avec réponse. L’API a renvoyé le 204 prévu. Après correction du script, les trois circuits ont réussi. Les totaux de la base jetable incluent le départ déjà archivé lors de ce premier essai.

Les neuf pièces ont été validées par l’antivirus et traitées en une tentative. Les sept événements d’archivage correspondent à cinq fiches distinctes, deux arrivées et trois départs, dont chaque pièce finale appartient au bon courrier. Les trois refus de modification du signé contenaient l’identifiant de version et le motif technique, sans le texte proposé. L’audit a enregistré 117 recherches exécutées et deux refus, sans métadonnées de requête. Ces nombres incluent les appels de vérification de l’indexation.

Les quatre séries ont retiré leurs huit comptes temporaires chacune. Les six conteneurs de test ont été retirés après contrôle des files Redis. La comparaison avant et après recette n’a révélé aucun écart pour les neuf services applicatifs principaux, les deux volumes PostgreSQL et RustFS, les 24 tables ou les quatre objets chiffrés de `sysgec`.

## Rejouer les contrôles Chromium

Utiliser une base de recette et un client OIDC dont l’adresse de retour correspond à `PLAYWRIGHT_BASE_URL`. Préparer deux arrivées normales, chacune affectée à une seule unité sans copie. Attendre les statuts `CLEAN` et `COMPLETED`. Chaque mot-clé doit être unique dans l’objet, chaque terme documentaire unique dans le contenu et absent des fiches.

| Variables Playwright | Valeurs attendues |
|---|---|
| `PLAYWRIGHT_OIDC_USERNAME`, `PLAYWRIGHT_OIDC_PASSWORD` | Bureau du courrier |
| `PLAYWRIGHT_OIDC_FUNCTIONAL_USERNAME`, `PLAYWRIGHT_OIDC_FUNCTIONAL_PASSWORD` | Administrateur fonctionnel sans rôle métier |
| `PLAYWRIGHT_OIDC_SCOPED_USERNAME`, `PLAYWRIGHT_OIDC_SCOPED_PASSWORD` | Agent destinataire du scan |
| `PLAYWRIGHT_OTHER_USERNAME`, `PLAYWRIGHT_OTHER_PASSWORD` | Agent de l’autre unité destinataire du PDF numérique |
| `PLAYWRIGHT_SCAN_REFERENCE`, `PLAYWRIGHT_SCAN_KEYWORD`, `PLAYWRIGHT_SCAN_TERM` | Référence, mot-clé de l’objet et terme OCR |
| `PLAYWRIGHT_PDF_REFERENCE`, `PLAYWRIGHT_PDF_KEYWORD`, `PLAYWRIGHT_PDF_TERM` | Référence, mot-clé de l’objet et terme extrait du PDF numérique |

Injecter ces variables hors dépôt. Avec la pile de recette déjà accessible, exécuter depuis la racine

```bash
npm --prefix frontend run test:e2e -- authenticated.spec.ts --workers=1 --trace=off \
  --grep 'la navigation ouvre la recherche|les recherches par fiche|la recherche est refusée|se connecte via Keycloak, ouvre le registre'
```

Vérifier que les quatre tests ont réellement été exécutés. En l’absence des paramètres nécessaires, les scénarios concernés sont ignorés. Le test interunités vérifie des listes contenant une seule ligne de données dans les cas positifs.

## Limites

Les écrans de recherche ont été testés dans Chromium. Les transitions métier et les recherches arabes ont été exercées via l’API authentifiée. À la date de cette recette, la pagination au-delà de 50 dossiers, les extraits OCR et le classement par pertinence restaient à traiter. La validation des utilisateurs pilotes et les règles de traitement des courriers sensibles restent ouvertes.

## Complément : recherche avancée

La recherche avancée ajoute les filtres combinables de la fiche, la pagination et le tri par pertinence ou date. Les résultats documentaires présentent un extrait du texte OCR uniquement après contrôle des habilitations. La requête documentaire PostgreSQL utilise l’index plein texte existant et ne retient que les documents antivirus `CLEAN` et OCR `COMPLETED`.

Contrôles observés après ce complément : 55 tests API ciblés réussis, dont les droits et l’OCR ; un test dédié réussi sur PostgreSQL 16 jetable migré à la dernière révision ; TypeScript, ESLint et Ruff réussis. Sur la pile locale, `/ready` a répondu `ready`, OpenAPI a exposé les filtres de recherche et l’accès anonyme à `/api/v1/search` a répondu 401. Les parcours Chromium sous Keycloak décrits plus haut n’ont pas été rejoués, car leurs scénarios métier étaient déjà validés ; une recette utilisateur des nouveaux filtres et de la pagination reste à faire.

Le contrôle Chromium ciblé `frontend/tests/e2e/search-advanced.spec.ts` a ensuite réussi sur un serveur Next et une API simulée isolés, avec une session jetable : combinaison du terme documentaire, de l’objet et de l’unité ; affichage de l’extrait OCR ; conservation des critères entre les deux pages ; retrait du droit `search` sans nouveau résultat. La base principale ne contient que neuf courriers et aucun compte de recette Keycloak n’a été fourni pour ce complément. La pagination réelle au-delà de 20 résultats sous Keycloak reste donc à faire avec un jeu de données de recette dédié. La recette Keycloak précédente des trois modes et du cloisonnement interunités reste valable.

Commande de reprise du seul contrôle d’écran isolé :

```bash
(
  export CI=1 PLAYWRIGHT_PORT=56971 PLAYWRIGHT_BASE_URL=http://127.0.0.1:56971
  export SYSGEC_INTERNAL_API_URL=http://127.0.0.1:56972
  export SYSGEC_OIDC_ISSUER=http://127.0.0.1:1/realms/isolated
  export SYSGEC_SESSION_SECRET="$(openssl rand -hex 32)"
  export PLAYWRIGHT_INCOMING_SECRET="$SYSGEC_SESSION_SECRET"
  npm --prefix frontend run test:e2e -- search-advanced.spec.ts --workers=1 --retries=0 --trace=off
)
```
