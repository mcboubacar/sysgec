# Recette métier des registres personnels SYSGEC

Ouvrir [la démo SYSGEC](http://localhost:55475) sur le poste de recette. Prévoir 15 à 20 minutes par participant. La démo locale est accessible depuis ce poste.

Utiliser le mot de passe commun de démonstration communiqué séparément. Ouvrir une fenêtre privée distincte pour chaque compte ou se déconnecter avant de changer de profil. Les dossiers fictifs de cette session ont le préfixe `REC-4420ACBA`. Pour permettre le passage de plusieurs participants sur le même jeu, ouvrir les dossiers et observer les boutons sans enregistrer de modification.

| Compte | Usage à valider |
|---|---|
| `test-officer` | Trier les arrivées à traiter et suivre ses propres départs |
| `test-manager` | Retrouver le travail collectif de l’unité et ses dossiers personnels |
| `test-signatory` | Retrouver un projet dans la file de signature |

## Parcours à jouer

| Nº | Situation | Action | Résultat attendu |
|---|---|---|---|
| 1 | Identifier la priorité du jour | Avec `test-officer`, ouvrir **Courrier entrant**. Filtrer sur **Affecté** et **Urgente**. Ouvrir la fiche. | **Confirmer la participation à la réunion budgétaire** apparaît seul, avec la référence `REC-4420ACBA-ARR-URG`. La fiche affiche **Affecté** et propose **Prendre en charge**. |
| 2 | Examiner un lot d’arrivées | Garder **Affecté**, choisir **Haute**, puis cliquer sur **Page suivante**. Recharger la page, revenir en arrière et effacer les filtres. | 20 résultats sur la première page et 1 sur la seconde, `REC-4420ACBA-ARR-L21`. Les deux filtres restent sélectionnés après rechargement. **Effacer les filtres** rétablit la première page et remet les sélecteurs à zéro. |
| 3 | Retrouver un projet personnel avant de reprendre sa rédaction | Ouvrir **Courrier sortant**. Choisir **Brouillon** et **Spontané**, puis passer à la deuxième page. Revenir à la première, choisir **En réponse** et appliquer. | La deuxième page contient `REC-4420ACBA-DEP-L21`. Le filtre **En réponse** affiche **Réponse sur la ventilation des crédits** (`REC-4420ACBA-DEP-REP`) seule. |
| 4 | Suivre un départ transmis au circuit | Dans le registre départ, choisir **En attente d’approbation** et **Spontané**. | **Soumettre la note de suivi budgétaire** (`REC-4420ACBA-DEP-APP`) apparaît avec l’état en français. |
| 5 | Revoir les arrivées collectives et distinguer une copie | Avec `test-manager`, filtrer les arrivées sur **En cours de traitement** et **Normale**. Avec `test-officer`, ouvrir [l’arrivée reçue en copie](http://localhost:55475/registre/8d2cb1b0-74c5-407c-9e1e-70a148500e5e). | Le responsable retrouve **Préparer le point mensuel de la DAF** (`REC-4420ACBA-ARR-COL`). L’agent peut lire la copie. Le bouton **Prendre en charge** est absent de cette fiche. |
| 6 | Vérifier le périmètre personnel | Avec `test-manager`, ouvrir directement [l’arrivée nominative de l’agent](http://localhost:55475/registre/2415a9b7-e83a-4d1c-baab-591c92cee618) puis [son brouillon de réponse](http://localhost:55475/sortant?ouvrir=1&courrier=1c422051-fbe4-44af-990e-b213d1e8aee6). Revenir au registre sortant et filtrer **Brouillon** et **Spontané**. | Les deux accès directs sont refusés. Le responsable retrouve son propre brouillon **Préparer le compte rendu de coordination** (`REC-4420ACBA-DEP-RESP`). |
| 7 | Préparer la signature | Avec `test-signatory`, ouvrir **Courrier sortant**, puis **Mes courriers en attente de signature**. | **Signer la notification de calendrier budgétaire** (`REC-4420ACBA-DEP-SIG`) est visible dans la file de signature. Ce départ est absent du registre personnel du signataire. |

## Retour à recueillir

Pour chaque parcours, noter **Conforme**, **Écart** ou **Suggestion**. En cas d’écart, préciser le compte, le numéro du parcours, les filtres choisis et la référence du courrier. Pour une suggestion, indiquer l’information utilisée au quotidien et le filtre ou le libellé qui aurait permis de la retrouver plus vite.

| Parcours | Résultat | Observation ou filtre souhaité |
|---|---|---|
| 1 |  |  |
| 2 |  |  |
| 3 |  |  |
| 4 |  |  |
| 5 |  |  |
| 6 |  |  |
| 7 |  |  |
