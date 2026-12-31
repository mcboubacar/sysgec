# Confidentialité des courriers — matrice validée

La décision antérieure de reporter les niveaux sensibles est remplacée par la matrice validée par le maître d’ouvrage. La conception est décrite dans [ADR-0010](decisions/ADR-0010-sensitive-unit-processing.md).

| Opération | `NORMAL` | `RESTRICTED` à `HIGHLY_CONFIDENTIAL` |
| --- | --- | --- |
| Lecture et traitement par unité | Rôle métier et unité couverte | Rôle métier, unité couverte, affectation nominative active et habilitation Keycloak suffisante |
| Bureau du courrier, ventilation, approbation, signature, archives | Rôle métier | Rôle métier et habilitation Keycloak suffisante |
| Recherche métadonnées, mots-clés et OCR, pièces, tâches, rapports | Même périmètre que la fiche | Même périmètre que la fiche, filtré avant pagination et extraction |
| Réponse liée | Autorisation sur l’arrivée | Autorisation sur l’arrivée ; le départ hérite du niveau le plus élevé des arrivées liées |

Les habilitations `CLEARANCE_RESTRICTED`, `CLEARANCE_CONFIDENTIAL` et `CLEARANCE_HIGHLY_CONFIDENTIAL` sont cumulatives par niveau : la plus haute couvre les niveaux inférieurs. Elles ne sont attribuées à aucun compte automatiquement. La ventilation sensible refuse les destinations collectives et contrôle le rôle métier, le niveau et l’unité de l’agent choisi.

Les contributions interunités des courriers sensibles restent fermées : le circuit collectif actuel ne permet pas une désignation nominative du contributeur. Les demandes existantes ne doivent pas ouvrir ces dossiers. Aucun déclassement de confidentialité n’est proposé par l’API.

L’import JSON Keycloak concerne les nouveaux domaines. Pour un domaine local existant, exécuter `scripts/provision-keycloak-clearances.py` après sauvegarde. La migration additive `0016_confidentiality_clearances` enrichit le catalogue PostgreSQL. Attribuer ensuite les niveaux dans Keycloak aux seuls agents validés. L’accès effectif croise le jeton et les rôles courants Keycloak ; une révocation bloque immédiatement la lecture, même si la liste des candidats à la ventilation attend encore la prochaine synchronisation du compte.
