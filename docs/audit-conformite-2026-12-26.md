# SYSGEC — Audit de conformité du 26 décembre 2026

**Avis proposé — reporter la mise en service institutionnelle.** Le circuit nominal avec réponse fonctionne sur des données fictives. Six écarts ont été reproduits dans des parcours courants ou exceptionnels. Le traitement des dossiers non ordinaires, la couverture du cahier des charges et les conditions d’exploitation restent à valider. Cet avis concerne l’ouverture aux utilisateurs institutionnels. Le développement et les essais isolés peuvent continuer.

Référence fonctionnelle et technique — [SPECIFICATION.md](../SPECIFICATION.md), sections 1 à 26, complétée par les [règles métier](business-rules.md) et les [décisions](decisions/). L’audit porte sur le répertoire local de travail, révision de base `0ad02e0`, avec 58 fichiers suivis modifiés et 67 fichiers non suivis avant rédaction du rapport. Les migrations de 0009 à 0014, le contrôle de session et le dossier institutionnel figurent notamment parmi les fichiers non suivis. Le seul commit de base ne reproduit donc pas la version évaluée.

## Décision à prendre

| Ordre | Action et responsable proposé | Preuve attendue pour lever la réserve |
|---|---|---|
| 1 | Métier, gestion des habilitations et développement — traiter E1 à E3 et fixer le circuit confidentiel | Chaque choix du formulaire est accepté ou retiré. Chaque arrivée possède une suite autorisée. Les témoins hors périmètre restent exclus. |
| 2 | Bureau du courrier, archives et développement — traiter E4 à E6 | Les pièces historiques sont préservées. Chaque cycle d’archivage reste traçable. Le refus de modifier une signature est audité. |
| 3 | Maîtrise d’ouvrage — statuer sur les exigences partielles de la matrice | Fonctionnalités livrées avec tests ou dérogations explicites, datées, avec responsable et échéance. Aucun report implicite. |
| 4 | Exploitation et sécurité — constituer et qualifier la version institutionnelle | Sources et images reproductibles, tests de préproduction, restauration et retour arrière documentés, supervision et alertes démontrées. |
| 5 | Responsables métier — conduire la recette pilote avec les profils réels | Procès-verbal couvrant les scénarios A à I, les deux langues, les profils et les cas de confidentialité. Décision formelle de mise en service. |

Les responsables et l’ordre ci-dessus sont des recommandations. Les sections 25 et 26 du cahier des charges encadrent la méthode et la première instruction d’exécution. Elles ne réduisent pas le périmètre fonctionnel final à la phase 1.

## Six écarts reproduits

Chaque essai PostgreSQL a utilisé une copie neuve du schéma migré. Les comptes et les PDF étaient fictifs. L’identité et le stockage étaient substitués dans les tests API. Les observations de l’interface proviennent du code de la copie locale. Aucune donnée ni habilitation de la pile principale n’a été utilisée pour ces essais.

### E1 — Trois options du formulaire d’arrivée sont refusées

**Sections 7, 15 et 19.** Les valeurs du [formulaire](../frontend/app/registre/nouveau/page.tsx#L70) ont été soumises séparément à `POST /api/v1/incoming` avec les autres champs valides. La priorité `LOW` et les niveaux `SENSITIVE` et `SECRET` renvoient 422. Les priorités `NORMAL`, `HIGH`, `URGENT` et les niveaux `NORMAL` et `RESTRICTED` renvoient 201. Les choix exigés `CONFIDENTIAL` et `HIGHLY_CONFIDENTIAL` sont absents du formulaire. Le [modèle](../backend/app/models.py#L86) définit les quatre niveaux attendus.

**Critère de levée.** Aligner les choix et les libellés sur le contrat OpenAPI. Faire approuver les libellés de confidentialité et vérifier la persistance de chaque valeur. Ne jamais rabattre silencieusement un niveau sur `NORMAL`.

### E2 — La ventilation « Pour information » peut immobiliser une arrivée

**Sections 2, 8, 15 et 17.** Le [formulaire de ventilation](../frontend/app/registre/[id]/page.tsx#L71) propose `INFORMATION` sur l’affectation responsable. La [commande](../backend/app/main.py#L1249) passe à `ASSIGNED`. Dans les essais, le destinataire ne reçoit aucune tâche et sa prise en charge renvoie 403. La ventilation obtient 409 en réaffectant pour action ou en tentant de classer. Le [contrôle de responsabilité](../backend/app/main.py#L568) exige `ACTION`. Une copie n’assure pas la responsabilité du traitement.

**Critère de levée.** Décider si l’information doit être une copie avec responsable distinct ou suivre un classement spécifique. Empêcher l’état sans suite, prévoir une régularisation tracée des dossiers existants et tester la conservation d’un seul responsable actif. Ne pas élargir les droits des destinataires en copie.

### E3 — Un motif composé uniquement d’espaces suffit au classement

**Sections 8 et 20.** Sur une arrivée en cours de traitement, trois espaces dans `reason` ont donné 200 et `CLOSED_WITHOUT_REPLY`. Le [schéma](../backend/app/schemas.py#L245) vérifie la longueur avant tout retrait des espaces et la [commande](../backend/app/main.py#L1818) reprend la valeur reçue.

**Critère de levée.** Refuser un motif vide après normalisation, sans modifier l’état ni la version. Vérifier séparément le motif de réouverture. Faire préciser quand une validation de la proposition de classement est requise.

### E4 — L’archive d’arrivée peut être créée sans pièce finale malgré un scan disponible

**Sections 8, 11, 14 et 22 B.** Après dépôt et validation du scan, ventilation, prise en charge et classement motivé, l’archivage avec la règle de conservation seule a renvoyé 200. La liste renvoie `final_document_id = null` et la lecture du document final renvoie 404. Le [formulaire](../frontend/app/registre/[id]/page.tsx#L50) envoie cette demande. La [sélection automatique](../backend/app/main.py#L2327) concerne le départ. Le test avec choix explicite du scan a réussi. Le scan original reste conservé. Le dépôt complémentaire géré par le Bureau du courrier est une possibilité de régularisation déjà testée.

**Critère de levée.** Proposer le scan d’origine validé ou exiger une sélection explicite avec contrôle du dossier et de la pièce. Rendre tout cas exceptionnel sans pièce visible et justifié. Tester la lecture immédiate et l’égalité SHA-256, sans écraser d’archive existante.

### E5 — Après réouverture, le réarchivage échoue

**Sections 14, 18 et 20.** Sur un départ clôturé et archivé, la [réouverture motivée](../backend/app/main.py#L2539) réussit. Le nouvel archivage crée une deuxième ligne alors que [le modèle](../backend/app/models.py#L427) impose l’unicité du dossier. Résultats observés sur les environnements isolés, erreur HTTP 500 avec SQLite et violation PostgreSQL `23505` sur `archive_records_correspondence_id_key`. Le test existant se termine après la réouverture.

**Critère de levée.** Définir le cycle autorisé, le sort du document définitif et la conservation de chaque motif. Tester deux cycles complets, la concurrence et les doubles soumissions. Une transition interdite doit produire une réponse métier maîtrisée. Conserver les pièces et les événements précédents.

### E6 — Le verrou protège le signé mais la tentative refusée ne laisse pas de trace métier

**Sections 9, 20 et 22 G.** Avec l’auteur du départ et la version courante, une demande de nouvelle version après signature a renvoyé 409. Aucune version n’a été ajoutée. Les variations des effectifs de `audit_logs` et de `workflow_events` sont toutes deux nulles. Le [contrôle d’état](../backend/app/main.py#L2696) intervient avant la création de version. Ce cas diffère du refus d’un auteur non habilité.

**Critère de levée.** Conserver le refus et enregistrer une trace dédiée, avec acteur, dossier, date et motif technique, sans texte du courrier. Tester l’absence de modification de la version signée, de la pièce et de son empreinte.

## Confidentialité et organisation — décision métier indispensable

À périmètre identique, les essais avec un agent de traitement standard ont donné les résultats suivants après ventilation.

| Niveau et objet | Tâches de l’agent | Prise en charge |
|---|---:|---:|
| NORMAL, pour action | 1 | 200 |
| NORMAL, pour information | 0 | 403 |
| RESTRICTED, pour action | 0 | 403 |
| CONFIDENTIAL, pour action | 0 | 403 |
| HIGHLY_CONFIDENTIAL, pour action | 0 | 403 |

Le refus d’un agent ordinaire peut être légitime. La réserve porte sur l’existence d’un circuit complet pour un destinataire **spécifiquement habilité**. Le [traitement](../backend/app/main.py#L585) exige actuellement le niveau normal. Définir qui peut recevoir, consulter, traiter, signer, classer et archiver chaque niveau. Vérifier les cas positifs et les refus, y compris recherche, export, notification et pièces jointes. Maintenir les restrictions tant que cette matrice n’est pas validée.

Les dix rôles sont présents après migration. Le modèle prévoit des périmètres par rôle. Le [contexte de session](../backend/app/security.py#L359) fournit une seule unité et l’[ADR 0002](decisions/ADR-0002-oidc-authorization.md) décrit un rattachement principal. Démontrer le cas d’une personne exerçant deux fonctions dans deux unités avec des droits différents, sans cumul indu entre les périmètres. Le tableau des [habilitations](../frontend/app/administration/habilitations/page.tsx#L25) limite l’affichage aux vingt premières entrées.

## Matrice de couverture du cahier des charges

« Partiel » signale un écart au texte ou une preuve insuffisante. Une différence technologique peut faire l’objet d’une décision d’architecture. Le décompte des tables, des routes ou des tests ne mesure pas un pourcentage global de conformité.

| Sections | Acquis vérifiables | Écarts ou preuves à fournir |
|---|---|---|
| 1–4 · Architecture et organisation | [Monolithe FastAPI et Next.js](architecture.md), React, TypeScript strict, SQLAlchemy, Alembic, uv, Celery, OpenAPI et Compose. | Partiel. Le worker est dans `backend/app/worker.py`. Le [module principal](../backend/app/main.py) de 3 434 lignes combine routes et logique métier. CSS et formulaires spécifiques, sans Tailwind, shadcn/ui ni bibliothèque dédiée dans le [manifeste](../frontend/package.json). Documenter les choix. Le client typé manuel diverge déjà de l’API en E1. |
| 5–6 · Organisation et rôles | Hiérarchie à cinq niveaux, dix rôles, filtrage par affectation, refus à l’administrateur technique et tests de révocation. | Partiel. Multi-rattachement et traitement confidentiel à valider ci-dessus. Après migration vierge, une racine technique « Organisation à compléter » est créée. Préparer le vrai référentiel avant l’ouverture. |
| 7 · Données et numérotation | Colonnes du référentiel commun présentes, UUID, version, préfixes, concurrence et [numérotation annuelle](decisions/ADR-0007-transactional-numbering.md) testés. | 22 des 24 tables nommées sont présentes. Il manque `keywords` et `correspondence_keywords`. Les deux autres tables observées sont `contribution_requests` et `alembic_version`. Affichage UTC ou par défaut selon les écrans, sans fuseau institutionnel commun démontré. |
| 8 · Arrivées | Scan avant ventilation, affectation, instruction, contribution, réponse et clôtures. Historique et [règles de passage au Bureau du courrier](decisions/ADR-0005-correspondence-access.md). | E1 à E4. L’API propose copie, agent et échéance. Le formulaire de ventilation limite la sélection aux enfants directs et ne propose pas ces trois options. Réaffectation après `ASSIGNED`, délégation par un responsable et validation conditionnelle du classement à compléter ou arbitrer. |
| 9 · Départs | Brouillon versionné, correction, approbation, dépôt manuscrit verrouillé, [contrôle du PDF avant numérotation](../backend/app/registration.py), justificatif, expédition et clôture. | E5 et E6. La [création](../frontend/app/sortant/nouveau/page.tsx#L21) envoie un seul destinataire, aucune copie et au plus une arrivée malgré le contrat plus large. État `CANCELLED` déclaré sans commande de parcours identifiée. Procédure de rectification des signés et interface de prestataire à formaliser. La réservation avant signature dépend d’une décision de l’institution. |
| 10 · Relations | Le modèle plusieurs-à-plusieurs et l’API acceptent plusieurs arrivées pour une réponse. Liens de réponse lisibles dans les deux sens dans les archives selon les droits. | Seul `REPLY_TO` est exploité dans les commandes identifiées. Compléter `FOLLOW_UP_TO`, `REMINDER_OF`, `RELATED_TO` et la navigation depuis chaque fiche, avec droits indépendants. |
| 11–12 · Documents et OCR | Originaux privés, empreintes, ClamAV, quarantaine, téléchargements signés, OCR français et arabe, reprise et tests d’intégrité. | [Contrôle des formats](../backend/app/document_services.py#L106) essentiellement par en-tête pour les pièces ordinaires. DOCX et XLSX partagent le contrôle de signature ZIP. Vérifier le format interne. Rendre accessibles pièces multiples, prévisualisation, état et relance OCR. Le [Dockerfile](../backend/Dockerfile) et le [modèle institutionnel](../infrastructure/institution/compose.yaml) ne démontrent pas un utilisateur OCR non privilégié et des plafonds mémoire et CPU. Les délais d’exécution existent. |
| 13 · Recherche | Deux index GIN, plein texte PostgreSQL et trigrammes. Recherche par référence, objet, résumé et contenu OCR, filtrage avant pagination. | La [recherche](../backend/app/main.py#L2237) prend `q`, `offset` et `limit`. Le tri suit la dernière modification et l’extrait reprend le résumé ou l’objet. Ajouter critères combinables des parties, référence externe, dates, type, unité, mots-clés, priorité, confidentialité et état, puis pertinence, extrait contextualisé et pagination dans l’[écran](../frontend/app/recherche/page.tsx). |
| 14 · Archives | Statut distinct, date, règle de conservation, emplacement et réouverture motivée par API. | E4 et E5. La [liste d’archives](../backend/app/main.py#L2392) charge toutes les lignes autorisées. Ajouter pagination, filtres et recherche documentaire dans le périmètre du lecteur d’archives. Aucune certification d’archivage n’est conclue. |
| 15 · Interface | Connexion, registres, tâches, historique, contributions, actions de départ, archives, notifications, administration et audit existent. Plusieurs étapes sont regroupées dans le dossier. | [Langue fixée au français](../frontend/app/layout.tsx#L11). Interface arabe et RTL à livrer, indépendamment de l’OCR. Vérifier sur mobile les vingt usages demandés, dont vue de l’entité, référentiels, confirmations sensibles, prévisualisation, recherche avancée et statistiques. Une page dédiée par usage n’est pas indispensable. |
| 16 · Pilotage | [Indicateurs, délais, ventilation par unité et exports CSV/XLSX](../backend/app/main.py#L3213) côté API. Les calculs sont décrits dans [docs/api.md](api.md). | L’[accueil](../frontend/app/page.tsx#L88) affiche une partie des indicateurs. Exposer la sélection de période, l’entité autorisée, les délais, le taux et les exports dans l’interface. |
| 17 · Notifications | Notifications internes transactionnelles, compteurs et lecture, rappels périodiques individualisés et dédupliqués. | Vérifier la réaffectation effective, distincte de la copie. Le type `REASSIGNMENT` est utilisé pour la copie. Les paramètres SMTP existent, aucun envoi opérationnel identifié. Canal facultatif. La cadence réelle de quinze minutes reste à mesurer. |
| 18 · API | 50 opérations sous `/api/v1`. 21 des 22 couples méthode et chemin prescrits sont présents après normalisation des noms de paramètres. Commandes dédiées et contrôle de version. | `POST /api/v1/correspondences/{id}/reply` est remplacé fonctionnellement par `prepare-reply`, la création d’un départ lié et `attach-reply`. Faire accepter le contrat ou fournir la route. Tester les doubles envois sur créations, dépôts et transitions, au-delà de l’unicité des numéros. |
| 19–20 · Sécurité et audit | OIDC, contrôle des rôles, filtrage métier, événements transactionnels, traces de refus et tests de concurrence. | E6 et matrice de confidentialité. Produire les preuves institutionnelles de droits sur le journal, de rotation des secrets, de gestion des sessions et de contrôle des origines. Vérifier la confidentialité des journaux et la politique des images. Voir [sécurité](security.md). |
| 21 · Exploitation | Compose local complet, profils Caddy et supervision. Modèle institutionnel distinct, contrôles statiques et restauration locale documentés. | Le [modèle cible](deployment.md#préparation-institutionnelle) suppose des services externes. Aucun démarrage institutionnel, essai TLS réel, validation de la supervision ou test de restauration de l’identité institutionnelle pendant cet audit. |
| 22 · Recette | Scénarios détaillés ci-dessous. | Les échecs fonctionnels observés doivent devenir des tests de non-régression. La [recette métier des registres](recette-registres-metier.md) reste reportée. |
| 23 · Démonstration | [Profils de test et deux jeux SQL](../scripts/README.md) disponibles. | Le décompte statique des deux scripts donne au total quatre arrivées et quatre départs distincts, pour un minimum de 30 et 20. Compléter les volumes, liens et documents bilingues. Les scripts n’ont pas été chargés sur la pile principale. |
| 24–26 · Documentation et méthode | Les dix documents demandés, huit ADR, les diagrammes Mermaid et les consignes projet existent. Les sept phases figurent au [plan](implementation-plan.md). | Rapprocher les mentions « livrée » des résultats ci-dessus. La [CI](../.github/workflows/ci.yml) ne configure ni PostgreSQL de test pour les scénarios conditionnels ni Playwright. Une version reproductible reste à constituer avant livraison. |

## Preuves de recette A à I

| Scénario | Conclusion pour la version évaluée |
|---|---|
| A · Arrivée avec réponse | **Réussi par API sous conditions.** Cinq comptes fictifs distincts pour réception et clôture, ventilation, rédaction, approbation et signature. Les deux PDF sont lisibles après archivage avec choix explicite du scan. Le parcours écran reste concerné par E4. |
| B · Sans réponse | **Partiel.** Clôture motivée réussie. Les contrôles complémentaires ont reproduit E2, E3 et E4. |
| C · Départ spontané | **Réussi jusqu’à la première réouverture** dans [test_phase1.py](../backend/tests/test_phase1.py#L269), y compris retour, version révisée, signature, numéro, expédition et archive. Le réarchivage supplémentaire échoue en E5. |
| D · Recherche documentaire | Les [essais locaux précédents](testing.md#recherche-documentaire-et-reprise-ocr) ont retrouvé PDF natif et scan. Huit recherches arabes réussies sur [un imprimé net](testing.md#scan-en-arabe). Les critères avancés restent partiels. |
| E · Cloisonnement | Les [tests d’accès](../backend/tests/test_correspondence_access.py) et de périmètre ont réussi. Compléter le cas positif des habilitations confidentielles, avec revérification des refus. |
| F · Concurrence | Les [tests PostgreSQL](../backend/tests/test_transactional_workflow.py) d’affectation, de numérotation, de brouillon et d’expédition concurrentes ont réussi. |
| G · Intégrité | **Partiel.** Verrouillage confirmé. Trace de la tentative refusée manquante en E6. |
| H · Résilience | Les [essais de reprise](testing.md#recherche-documentaire-et-reprise-ocr) ont confirmé la deuxième tentative et l’intégrité après redémarrage. La réconciliation avait été déclenchée explicitement. Valider aussi le déclenchement périodique autonome. |
| I · Restauration | [Exercice local du 26 décembre](testing.md#intégration-des-optimisations-sur-la-pile-principale) documenté sur les 24 tables observées, les quatre objets chiffrés et la copie d’identité. La preuve de reprise sur la cible institutionnelle reste à constituer. |

## Périmètre des vérifications

**Rejoué pendant cet audit.** Migration PostgreSQL 16 sur base éphémère jusqu’à `0014_personal_history`, confrontation du schéma et d’OpenAPI à la spécification, 245 tests backend réussis, Ruff et formatage sur 54 fichiers, TypeScript, ESLint et cinq tests Chromium de [home.spec.ts](../frontend/tests/e2e/home.spec.ts) sur copie isolée sans session. Les contrôles supplémentaires E1 à E6 et A ont utilisé des scénarios temporaires dérivés des fixtures de test. Ils ne font pas partie du décompte des 245 tests. Un script de constat qui reproduit une erreur ne vaut pas validation du comportement.

**Preuves reprises des recettes précédentes.** Les mesures de charge, les essais de vrais services documentaires, la compilation de production, la restauration, la révocation de rôles dans Keycloak et les contrôles sur la pile principale sont détaillés dans [testing.md](testing.md). Ils n’ont pas été rejoués sur cette pile pendant l’audit.

**Limites.** Revue locale de conformité au cahier des charges, sans certification de sécurité, d’archivage ou de conformité réglementaire. La validation des utilisateurs, les objectifs de reprise et de performance, le dimensionnement, la supervision et les conditions institutionnelles doivent être consignés dans la [liste de préparation](production-readiness.md) avec un responsable et une preuve datée. Aucun service principal modifié, aucune migration de ses données, aucun déploiement.
