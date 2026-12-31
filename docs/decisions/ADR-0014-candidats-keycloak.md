# ADR-0014 — Vérification Keycloak des destinataires nominatifs

Statut : accepté pour la pile locale.

## Décision

La liste des agents éligibles conserve le périmètre d'unité et les rôles locaux synchronisés, puis vérifie en direct dans Keycloak que chaque compte est actif et porte encore le rôle de traitement et l'habilitation du niveau du courrier. Les commandes d'affectation, de réaffectation et de copie nominatives répètent cette vérification au moment de l'écriture. Un rôle de niveau supérieur couvre les niveaux inférieurs. Une affectation normale nominative exige aussi le rôle de traitement dans l'unité.

Le jeton du client de service peut être réutilisé brièvement ; l'état du compte et ses rôles ne sont pas mis en cache. Si Keycloak ne répond pas, la liste et la commande nominative échouent avec 503 et l'échec est audité. L'interface distingue cet échec d'une unité sans agent éligible.

## Motif et limites

La révocation d'un rôle Keycloak bloque déjà la session de l'intéressé. Sans contrôle du destinataire, son nom pouvait toutefois rester dans la liste jusqu'à sa prochaine connexion. Le contrôle direct ferme cet écart sans créer de deuxième autorité d'identité. Il ajoute deux lectures Keycloak par candidat et peut ralentir les grandes listes. Un rôle nouvellement attribué peut encore nécessiter la synchronisation locale du compte lors de sa connexion avant d'apparaître comme candidat.
