# Préparation production

Cette checklist constitue la porte de sortie avant toute mise en production. Les valeurs sensibles ne doivent pas être ajoutées au dépôt.

## Conformité fonctionnelle

L’[audit du 26 décembre 2026](audit-conformite-2026-12-26.md) recommandait de reporter la mise en service. Ses six écarts applicatifs ont ensuite été [corrigés et intégrés localement](integration-e1-e6-2026-12-26.md). La [clôture du périmètre fonctionnel retenu](cloture-fonctionnelle-2026-12-30.md) distingue ces preuves techniques des validations humaines et institutionnelles encore nécessaires. Conserver une preuve datée pour chaque réserve levée.

- [x] Aligner les choix de priorité et de confidentialité et valider la [matrice des habilitations](confidentialite-arbitrage.md) par unité et niveau, qualifiée localement sous Keycloak.
- [x] Rétablir une suite de traitement après ventilation pour information et exiger un motif de classement effectif : [E2 et E3](integration-e1-e6-2026-12-26.md).
- [x] Vérifier la pièce finale dès l’archivage, le réarchivage après réouverture et la trace du refus de modifier un signé : [E4 à E6](integration-e1-e6-2026-12-26.md).
- [x] Statuer sur la recherche avancée, livrée et qualifiée localement, et sur l’interface arabe avec affichage de droite à gauche, ajoutée ensuite en aperçu local avec terminologie approuvée par le maître d’ouvrage.
- [ ] Reconstituer la version candidate depuis des sources identifiées, y compris migrations et configuration institutionnelle sans secrets. Rejouer les scénarios A à I.

Un [gel source local vérifié](qualification-candidat-keycloak-2026-12-30.md) couvre l'archive, ses empreintes, la migration courante et sept tests ciblés depuis une extraction séparée. La case reste ouverte : reconstruction complète, configuration réelle sans secrets dans le dépôt et scénarios A à I sur l'instance institutionnelle ne sont pas encore observés.

Un [candidat français et arabe plus récent](qualification-candidat-arabe-2026-12-31.md) ajoute la reconstruction des images backend et frontend et leur démarrage élémentaire isolé. La case reste ouverte jusqu'aux scénarios et vérifications sur l'environnement institutionnel.

## Identité et secrets

- [ ] Créer le realm Keycloak institutionnel, ses clients OIDC, rôles et groupes.
- [ ] Enregistrer la redirection frontend `/api/auth/callback` et vérifier les origines autorisées.
- [ ] Remplacer tous les secrets de développement par un gestionnaire de secrets.
- [ ] Configurer la rotation des secrets S3, Redis, PostgreSQL et OIDC.
- [ ] Configurer les domaines autorisés, CORS et certificats TLS réels.

## Données et exploitation

- [ ] Utiliser PostgreSQL managé ou durci, avec chiffrement et politique de rétention.
- [ ] Utiliser un bucket S3 privé avec versioning, chiffrement KMS et lifecycle.
- [ ] Planifier `scripts/backup.sh` et tester `scripts/restore.sh` périodiquement.
- [ ] Exporter/restaurer Keycloak sur une instance arrêtée ou une base externe compatible.
- [ ] Définir les seuils d’alerte Prometheus/Grafana et la destination des alertes.
- [ ] Centraliser les journaux sans enregistrer de tokens, secrets ou contenu documentaire.

## Déploiement

- [ ] Revoir les versions et signatures des images Docker avant chaque release.
- [ ] Publier uniquement Caddy ; garder `/metrics`, PostgreSQL, Redis et le stockage sur réseau privé.
- [ ] Exécuter les migrations dans une étape contrôlée avant le démarrage applicatif.
- [ ] Vérifier les tests de restauration et le plan de retour arrière.
- [ ] Faire valider les parcours authentifiés, les niveaux de confidentialité et les rôles par le responsable métier.

Les pipelines CI exécutent les tests et contrôles statiques, mais ne déploient pas. Le déploiement reste une décision opérateur avec approbation explicite.
