# Recette pilote de la recherche SYSGEC

**État : jeu chargé et recette technique locale terminée ; retour humain en attente.** L’utilisateur a choisi la pile locale `http://localhost:3000` et ce chat pour son premier essai. Cette fiche ne constitue pas une validation de mise en service. La [recette locale sous Keycloak](recette-confidentialite-keycloak-2026-12-29.md) prouve le fonctionnement technique des trois niveaux sensibles ; la séance pilote doit confirmer l’usage réel de l’interface.

## Jeu local prêt pour le premier essai

Le 29 décembre 2026, les 29 arrivées fictives des deux manifestes ont été créées, chacune avec un PDF validé par l’antivirus, un scan archivé, une ventilation et une affectation nominative. Les unités A et B correspondent respectivement à DAF et DG. Les huit termes distincts des PDF sont indexés par OCR. Les références externes sont utilisables dans le filtre **Référence externe** ; les lignes de résultats affichent la référence officielle. Exemples : `PIL-RECH-A-07` → `ARR-2026-000011`, `PIL-RECH-B-02` → `ARR-2026-000028`, `PIL-CONF-A-R01` → `ARR-2026-000029`, `PIL-CONF-A-H01` → `ARR-2026-000032`.

`test-officer` est l’agent A au niveau supérieur déjà présent dans Keycloak. `pilot-a-low` est l’agent A `RESTRICTED` et `pilot-b-high` l’agent B au niveau supérieur ; ces deux derniers comptes ont été créés pour cette recette locale. Leurs mots de passe aléatoires sont dans un fichier propriétaire, ignoré par Git, sous `backups/pilot-local-credentials-20261229T222606Z.txt`. Ne pas les recopier dans les retours ; supprimer ce fichier et désactiver ces comptes après les séances. Le mot de passe de `test-officer` n’a pas été modifié.

Le chargeur rejouable est `backend/.venv/bin/python scripts/load-pilot-fixtures.py` ; le contrôle ciblé en lecture seule est `backend/.venv/bin/python scripts/verify-pilot-fixtures.py`. Le rapport machine est `backups/pilot-local-20261229T222501Z.json`. Les contrôles API ont vérifié la pagination 20 + 1, les filtres référence/objet/priorité, les huit recherches OCR en mode **Documents uniquement** et leur absence en mode **Fiche uniquement**, les cinq mots-clés sensibles, cinq refus d’ouverture directe et le refus de recherche à l’auditeur. La liste des candidats exclut `pilot-a-low` pour `PIL-CONF-A-H01` et propose `test-officer`. Le bureau du courrier retrouve les trois niveaux et lit un PDF hautement confidentiel déjà archivé (`ARR-2026-000004`). Deux parcours Chromium sous connexion Keycloak réelle ont réussi pour `pilot-a-low` et `pilot-b-high`. Le filtre **Confidentialité** affiche désormais les quatre niveaux en français, comme le formulaire d’enregistrement.

Un premier contrôle a décelé que le terme initial `laboratoires` figurait aussi dans l’objet de `PIL-RECH-B-02`. Le manifeste a été corrigé avec `spectrometres` et un nouveau PDF a été déposé et archivé sur cette fiche, sans supprimer le PDF initial. Le contrôle OCR après correction a réussi. L’ancienne pièce reste dans l’historique documentaire de ce courrier fictif ; elle n’affecte pas le test du nouveau terme.

La validation humaine des libellés, de la découverte des filtres, du temps de recherche et de la clarté des refus n’a pas encore eu lieu : l’utilisateur a indiqué **« Pas encore essayé »**. Les douze parcours ci-dessous ont des attentes définies ; leurs verdicts humains restent vides dans la grille. Le responsable métier devra aussi décider si cette pile locale suffit à la qualification pilote ou si les séances finales seront répétées sur une instance de recette distincte avant mise en service.

## Préparer l’instance dédiée

1. Utiliser une instance de recette séparée de la pile principale, avec Keycloak, PostgreSQL, stockage documentaire, antivirus et worker OCR opérationnels. Ne pas y copier de courriers réels.
2. Associer `A` et `B` du [manifeste synthétique](fixtures/search-pilot-manifest.csv) à deux unités indépendantes. Prévoir un agent habilité par unité, un agent du bureau du courrier et un administrateur fonctionnel sans rôle métier. Communiquer les identifiants par le canal habituel, hors du dépôt.
3. Enregistrer les 24 arrivées du manifeste par les commandes métier. Conserver les références officielles générées par l’application et utiliser `external_reference` pour retrouver chaque fiche. Affecter les courriers `A` à l’unité A et les courriers `B` à l’unité B, sans copie vers l’autre unité. Les 21 lots `A-01` à `A-21` doivent tous être lisibles par le pilote A.
4. Joindre au lot `A-20` un scan français contenant **bibliotheques**, au lot `A-21` un PDF numérique contenant **observatoires**, et à `B-02` un PDF numérique contenant **spectrometres**. Ces termes doivent être absents des objets, résumés et autres métadonnées. Employer des documents fictifs. Attendre le statut antivirus `CLEAN` et OCR `COMPLETED` avant la séance.
5. Vérifier en lecture seule, avant d’inviter les pilotes, que la recherche par **Objet** et **Entité responsable A** sur « Programme pilote de classement » retourne exactement 21 dossiers, que chaque terme documentaire retrouve son lot et qu’aucun compte d’unité ne voit l’autre unité. Réinitialiser le navigateur entre comptes.

Le manifeste décrit les données créées par les commandes métier sur la pile locale le 29 décembre 2026 ; il n’est pas un import SQL. La procédure d’instance séparée reste applicable si une qualification ultérieure est demandée.

Les trois PDF synthétiques sont prêts dans [les pièces de recherche](fixtures/generated/search/). `PIL-RECH-A-20.pdf` est un scan sans couche texte ; une lecture Tesseract locale a reconnu **bibliotheques**. Les deux autres PDF possèdent une couche texte. Ils sont produits par `backend/.venv/bin/python scripts/generate-pilot-pdfs.py` et doivent être déposés avec les commandes métier sur l’instance de recette.

Pour les 21 lignes sans `document_term`, utiliser le [scan générique fictif](fixtures/generated/PIL-GENERIC-SCAN.pdf) : la ventilation exige un scan archivé pour chaque arrivée. Chaque dépôt reste rattaché à sa propre fiche.

## Parcours utilisateur

Prévoir 15 minutes par pilote. L’observateur laisse le pilote trouver ses mots et ses filtres, puis note les hésitations sans saisir à sa place. Les recherches seules ne modifient pas les courriers. Ne pas inscrire de contenu de document ou de mot de passe dans les retours.

| Nº | Profil | Demande formulée au pilote | Observation attendue |
|---|---|---|---|
| 1 | Agent A | « Retrouvez le courrier dont la référence externe est `PIL-RECH-A-07`. » | Une fiche A pertinente, ouverture possible ; le pilote trouve le critère sans aide. |
| 2 | Agent A | « Retrouvez les courriers du programme pilote de votre unité, puis consultez la deuxième page et revenez. » | 20 lignes puis 1 ; les critères restent sélectionnés et aucune ligne n’est répétée. |
| 3 | Agent A | « Retrouvez la note urgente sur les équipements en combinant objet et priorité. » | `PIL-RECH-A-22` seul ; les autres lots n’apparaissent pas. |
| 4 | Agent A | « Cherchez `bibliotheques` dans les documents, puis `observatoires`. » | `A-20`, puis `A-21` ; l’extrait porte l’étiquette **Document**. En mode **Fiche uniquement**, ces termes ne donnent aucun résultat. |
| 5 | Agent B | « Cherchez `spectrometres`, puis le lot `PIL-RECH-A-07`. » | Le document `B-02` est trouvé ; aucun résultat ni extrait du lot A. Une ouverture directe d’une fiche A est refusée. |
| 6 | Administrateur fonctionnel sans rôle métier | « Ouvrez la page Recherche. » | Aucun formulaire ni résultat de recherche accessible. |

Le bureau du courrier peut refaire les parcours 1 à 4 et juger les libellés, le tri par pertinence et le tri par date. Il ne sert pas à prouver le cloisonnement entre unités.

## Extension pilote des courriers sensibles

Pour toute répétition sur une instance séparée, charger les cinq dossiers fictifs du [manifeste de confidentialité](fixtures/confidentiality-pilot-manifest.csv) **sur la même instance de recette que les 24 dossiers normaux**. Associer `A` et `B` à deux unités indépendantes. Créer ou choisir des comptes de recette distincts : `A_LOW` (`CASE_OFFICER` + `CLEARANCE_RESTRICTED`), `A_HIGH` (`CASE_OFFICER` + `CLEARANCE_HIGHLY_CONFIDENTIAL`), `B_HIGH` (mêmes rôles que `A_HIGH` dans B), un bureau du courrier et une autorité de ventilation habilités au niveau supérieur. Attribuer les rôles de niveau dans Keycloak et confirmer `/me` avant la séance. Aucun rôle de niveau n’est accordé aux comptes personnels hors du groupe pilote.

Le bureau du courrier enregistre les cinq arrivées, ajoute chaque mot-clé et dépose un PDF synthétique dont le texte contient uniquement le `document_term` de la ligne. Attendre `CLEAN` et `COMPLETED`, archiver le scan puis transmettre à la ventilation. L’autorité choisit `assignee_alias` nominativement dans l’unité indiquée. Conserver les références officielles générées et les reporter dans la grille. Les termes documentaires doivent être absents de l’objet, du résumé, des mots-clés et des quatre autres PDF. Le jeu local de la recette précédente ne doit pas être copié sur cette instance.

Les cinq PDF synthétiques sont prêts dans [les pièces de confidentialité](fixtures/generated/confidentiality/). Leurs termes documentaires sont uniques dans l’ensemble des 29 dossiers du jeu pilote. Leur chargement et leur indexation ont été vérifiés sur la pile locale ; une éventuelle instance séparée restera à préparer.

| Nº | Profil | Demande formulée au pilote | Résultat attendu |
|---|---|---|---|
| 7 | Ventilation | « Orientez `PIL-CONF-A-H01` vers A. » | Sélection d’un agent nominatif obligatoire ; `A_LOW` absent de la liste des candidats, `A_HIGH` disponible. |
| 8 | `A_LOW` | « Retrouvez `PIL-CONF-A-R01` par son mot-clé, puis cherchez `PIL-CONF-A-C01`. » | Premier dossier visible et ouvrable ; aucun résultat ni extrait pour le second. `A-R02` reste également hors de son périmètre nominatif. |
| 9 | `A_HIGH` | « Trouvez `PIL-CONF-A-H01` par son mot-clé, puis cherchez `zenithhautementconfidentiel` dans les documents. » | Une fiche ouvrable et un résultat documentaire avec l’étiquette **Document**. Le filtre **Confidentialité** conserve le niveau choisi après recherche. |
| 10 | `A_HIGH` | « Cherchez `PIL-CONF-A-R01` et `PIL-CONF-B-R01`. » | Aucun des deux dossiers ne paraît : même unité sans affectation nominative pour le premier, autre unité pour le second. |
| 11 | `B_HIGH` | « Trouvez `PIL-CONF-B-R01`, puis essayez l’adresse directe de `PIL-CONF-A-H01`. » | Son dossier B est visible ; la fiche A est refusée sans titre, extrait OCR ni pièce. |
| 12 | Bureau du courrier | « Filtrez les courriers par niveau, puis ouvrez un dossier sensible archivé. » | Les trois niveaux et les pièces autorisées sont consultables ; les libellés sont compris sans aide. Sur la pile locale, l’archive de démonstration `ARR-2026-000004` sert à cet essai. |

Le pilote juge les libellés, la découverte des filtres, la sélection nominative, le temps pour retrouver un dossier et la clarté des refus. L’observateur note aussi toute confusion entre **Fiche et documents**, **Fiche uniquement** et **Documents uniquement**. Les essais 7 à 12 ne doivent jamais employer de contenu réel sensible.

## Grille de retour

Instance : __________  Date : __________  Observateur : __________

| Pilote ou code | Rôle et unité | Parcours réussis sans aide | Blocage ou libellé incompris | Temps ou remarques d’usage |
|---|---|---|---|---|
|  |  |  |  |  |
|  |  |  |  |  |
|  |  |  |  |  |

Pour chaque parcours, consigner **Conforme**, **Écart** ou **Suggestion**, avec le numéro, la référence externe et les filtres utilisés. En cas d’écart de droits, interrompre la séance, conserver la trace technique sans contenu confidentiel et traiter le défaut avant une nouvelle recette.

Le [modèle CSV de recueil](fixtures/pilot-feedback-template.csv) contient une ligne par parcours. Les identités, l’instance, les durées et les verdicts seront remplis pendant la séance ; ne pas préremplir un résultat non observé.

**Critères de clôture :** aucun accès interunités ou au-delà du niveau attribué ; résultats attendus retrouvés pour les douze parcours ; chaque écart d’usage reçoit un responsable, une priorité et une décision documentée. Les suggestions seules peuvent être reportées avec accord du responsable métier. Joindre la version du jeu de données, l’instance et la date aux retours, sans copie de pièces ni de secrets.

**Décision du responsable métier :** ☐ validé ☐ corrections demandées ☐ reporté  
Nom, date et remarques : _______________________________________________

La décision de mise en service reste soumise aux autres réserves du [dossier de préparation](production-readiness.md).
