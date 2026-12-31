# ADR-0005 — Habilitations par courrier

## Contexte

Une unité peut comporter plusieurs agents. Une affectation nominative, une copie ou une demande de contribution n’accordent pas les mêmes droits. Un contrôle limité au rôle et à l’unité pouvait permettre à un collègue de modifier le courrier ou de retrouver ses données via une pièce jointe ou un export.

## Décision

L’API vérifie les droits sur le dossier avant les transitions et filtre les lectures en SQL avant pagination ou agrégation. Le traitement d’un entrant exige une affectation responsable active pour action. Une copie ou une affectation terminée peut conserver un droit de lecture. La copie seule ne permet ni dépôt de pièce ni relance OCR. Le registre départ filtre sur l’auteur, y compris pour une réponse à un entrant collectif. Le lien entre courriers ne transfère aucun droit de lecture du départ. Les intervenants spécialisés y accèdent pour leurs tâches en cours. Un brouillon de départ reste sous le contrôle de son auteur habilité. Les rôles spécialisés conservent leurs propres étapes du circuit. Les [règles de l’API](../api.md#habilitations-sur-les-courriers) détaillent les exceptions.

Le refus est journalisé avec l’acteur, l’action et l’identifiant disponible, sans contenu du courrier. Les notifications liées à un dossier sont filtrées à chaque consultation pour tenir compte d’un retrait d’affectation.

### Passage de la rédaction à la clôture

La soumission d’une réponse met fin à l’intervention de l’affectation responsable sur l’arrivée, y compris en cas d’affectation collective. Un retour pour correction réactive uniquement le brouillon de son auteur. La consultation reste possible selon les droits du compte.

La clôture avec réponse et l’archivage relèvent du bureau du courrier. L’auteur ne peut pas sélectionner sa propre réponse pour clôturer l’arrivée, même s’il cumule les rôles. L’API détermine les numéros éligibles à partir du lien et de la preuve d’expédition, indépendamment de l’archivage du départ. Cette règle s’applique aux dossiers existants sans réécrire leur historique. Les droits de consultation des archives sont distincts de la commande d’archivage.

### Historique personnel

L’acteur d’une intervention est distinct du titulaire de la tâche suivante. L’historique sélectionne les événements métier du compte connecté et recalcule le droit d’ouverture de chaque dossier. Une tâche spécialisée terminée sur un départ normal conserve un résumé sans lien si le compte possède encore le rôle correspondant. Une contribution terminée nécessite encore une affectation correspondante dans le périmètre actuel. En cas de perte de périmètre, seuls la date, le type de courrier et l’action personnelle restent visibles. Les filtres ne permettent pas de retrouver les valeurs masquées.

La migration `0014_personal_history` ajoute une destination et un index par acteur et date. Elle reprend uniquement les opérations métier réussies qui figuraient exclusivement dans l’audit. Les anciennes affectations sont rapprochées lorsqu’une seule correspondance est identifiable. Les intitulés historiques proviennent alors des noms disponibles lors de la reprise. Les nouvelles destinations sont enregistrées dans la transaction du traitement. Une file collective est désignée par sa fonction. Les courriels, les téléphones et le contenu des courriers ne sont pas copiés.

## Conséquences

Un agent sans unité perd l’accès au registre départ. Un dossier sans affectation responsable valide nécessite une régularisation par l’autorité compétente. Les données historiques restent intactes. Les scénarios de non-régression se trouvent dans `backend/tests/test_correspondence_access.py` et `backend/tests/test_tasks.py`.
