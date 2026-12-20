# Préparation production

Cette checklist constitue la porte de sortie avant toute mise en production. Les valeurs sensibles ne doivent pas être ajoutées au dépôt.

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
