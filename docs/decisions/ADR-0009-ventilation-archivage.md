# ADR 0009 — Copies et réarchivage

Décision expérimentée en recette isolée puis [intégrée à la pile principale locale](../integration-e1-e6-2026-12-26.md) le 26 décembre 2026 après validation.

Une transmission pour information crée une copie. La ventilation reste ouverte jusqu’à l’affectation pour action ou au classement autorisé. Les droits de traitement et les niveaux de confidentialité restent inchangés. Une autorité de ventilation peut régulariser un ancien dossier affecté pour information si elle couvre les deux structures. L’affectation antérieure est terminée et l’historique conservé. Aucune réécriture en masse.

Le Bureau du courrier archive le scan original validé de l’arrivée par défaut. La taille et le SHA-256 du fichier lu doivent correspondre aux métadonnées. Un fonds historique dépourvu de scan peut être archivé avec justification, puis complété. L’indisponibilité ou la corruption d’un scan référencé bloque l’archivage.

Lors d’une réouverture exceptionnelle, le courrier reste clôturé. Le Bureau du courrier reçoit une tâche de réarchivage. Le dossier garde une seule fiche d’archive et sa pièce définitive. Les commandes verrouillent le courrier puis la fiche. Chaque réarchivage conserve dans l’audit la date, l’auteur, la règle de conservation, l’emplacement et la référence documentaire antérieurs, ainsi que la date et le motif de réouverture. L’événement de réouverture identifie son auteur. Les motifs restent des données métier et ne doivent contenir aucun secret.

Ce choix réutilise le schéma existant et préserve l’unicité de la fiche. Les anciennes archives ne sont ni rouvertes ni complétées automatiquement. La définition des circuits de traitement au-delà du niveau normal reste une décision métier distincte.
