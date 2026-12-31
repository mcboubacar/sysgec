# ADR-0007 — Numérotation annuelle et concurrence sur les courriers

## Contexte

Deux enregistrements simultanés pouvaient constater ensemble l’absence du compteur annuel. Deux onglets pouvaient aussi modifier un brouillon sans changer la version du courrier, puis soumettre un texte différent de celui affiché.

## Décision

PostgreSQL sérialise l’attribution du numéro par couple préfixe et année UTC. Une insertion avec mise à jour sur conflit et retour de la valeur attribuée crée ou incrémente le compteur dans la transaction du courrier. Les contraintes d’unicité existantes protègent le compteur, les références, les numéros officiels et les versions documentaires. Une annulation avant validation annule aussi l’incrément. Un numéro déjà attribué ne peut pas être remplacé par la commande d’enregistrement.

L’arrivée reçoit son numéro à la création. Le départ conserve une référence provisoire jusqu’à l’enregistrement de la version signée. Les préfixes par défaut sont `ARR` et `DEP`. Ils se configurent via `INCOMING_NUMBER_PREFIX` et `OUTGOING_NUMBER_PREFIX` avec deux à huit lettres majuscules distinctes par circuit. La partie numérique comporte au moins six chiffres. La borne du compteur SQL est 2 147 483 647. L’épuisement renvoie 409.

À l’initialisation ou en cas de collision, le compteur reprend après le plus grand suffixe décimal de six à dix chiffres pour le préfixe et l’année considérés. Les anciennes références d’arrivée à suffixe hexadécimal de douze caractères sont préservées. Pour un import hors API, synchroniser le compteur avec le maximum importé dans la même transaction, car un numéro isolé supérieur au prochain candidat ne déclenche pas immédiatement le rattrapage.

Les commandes de rédaction verrouillent le courrier et vérifient la version affichée avant l’écriture. Chaque révision ajoute un document, incrémente `row_version` et inscrit un événement et une entrée d’audit sans changer l’état métier. Les commandes qui renvoient la fiche la construisent sous verrou et ne la renvoient qu’après validation de la transaction. SQLite utilise une écriture neutre pour sérialiser les commandes départ en l’absence de verrou de ligne.

## Conséquences

Deux sauvegardes d’une même version, ou une sauvegarde et une soumission concurrentes, ne peuvent pas toutes deux réussir. Le client doit comparer les modifications après un conflit. Aucun nouvel objet de base de données ni réécriture des anciens courriers n’est nécessaire.
