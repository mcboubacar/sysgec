# Opérations de sauvegarde

Les scripts sauvegardent la base PostgreSQL au format custom, les objets du stockage S3-compatible RustFS, la configuration non secrète et, si `KEYCLOAK_EXPORT_FILE` est fourni, l’export de realm Keycloak.

Pour un domaine Keycloak local déjà importé, `python3 scripts/provision-keycloak-clearances.py --baseline backups/<point-de-reprise>/keycloak-roles-before.json` ajoute les trois rôles de confidentialité sans les attribuer. Appliquer d’abord la migration additive `0016_confidentiality_clearances` à PostgreSQL après sauvegarde ; l’attribution des rôles aux personnes autorisées se fait ensuite dans Keycloak.

```bash
AWS_CLI_IMAGE=amazon/aws-cli:2.27.28 \
AWS_CLI_NETWORK=sysgec_default \
AWS_ENDPOINT_URL=http://object-storage:9000 \
./scripts/backup.sh ./backups
```

Le miroir S3 contient les fichiers déchiffrés par le service. Protéger ce répertoire et contrôler le chiffrement à destination. Le script `restore.sh` utilise `pg_restore --clean` et synchronise les objets avec le bucket indiqué. **Ne jamais reprendre les paramètres de la source pour la restauration.** Changer seulement `PGDATABASE` laisserait RustFS sur la pile principale.

Pour un exercice, préparer une base dédiée et un bucket vide sur un stockage isolé. Vérifier les valeurs de `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `AWS_ENDPOINT_URL`, `AWS_BUCKET` et, en mode Docker, `AWS_CLI_NETWORK`. Fournir les secrets de la cible hors de la ligne de commande. Le script requiert `CONFIRM_RESTORE=YES` après ces contrôles.

`backup.sh` copie un export Keycloak seulement si `KEYCLOAK_EXPORT_FILE` est fourni. Il ne copie pas les secrets de `.env`. Pour restaurer les identités, la configuration et les volumes chiffrés, suivre la [procédure de restauration coordonnée](../docs/restauration.md).

## Démonstration locale

Après le démarrage de Compose, les données de démonstration peuvent être chargées dans la base locale :

```bash
docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U sysgec -d sysgec < scripts/seed-demo-data.sql
```

La seed est idempotente et alimente les comptes locaux `test-mail-office` et `test-admin` avec des courriers entrants, des courriers sortants et des notifications. Elle ne doit pas être exécutée sur une base de production.

Dans le jeu distinct `seed-workflow-demo.sql`, déposer le scan de `ARR-WF-0001` avant ventilation. Le départ `DEP-WF-0002` démarre au brouillon et suit le circuit de signature.

Le [parcours de démonstration ARR-WF-0001 et DEP-2026-000001](../docs/workflow.md#ancienne-démonstration-locale--arr-wf-0001-et-dep-2026-000001) décrit les deux circuits, les rôles et le résultat dans les Archives.

### Profils de recette complémentaires

Depuis la racine du dépôt, après les migrations et la configuration du code unité Keycloak décrite ci-dessous, lancer la commande suivante sur la pile de démonstration locale.

```bash
python3 scripts/provision-demo-accounts.py
```

La commande demande au terminal le mot de passe à définir pour les nouveaux comptes. Elle complète les deux profils de base `test-admin` et `test-mail-office` en provisionnant huit comptes dans Keycloak et synchronise leur code unité et leur rattachement PostgreSQL. La DG accueille `test-routing`, `test-approver`, `test-signatory` et `test-auditor`. La DAF accueille `test-manager` et `test-officer`. Les comptes `test-archive` et `test-system` sont rattachés à INST. Seul `test-system` reçoit de cette commande les rôles clients `query-users`, `manage-users` et `query-groups` de `realm-management` pour la gestion des utilisateurs. Elle conserve par défaut les mots de passe des comptes déjà présents. L’option `--reset-passwords` applique aussi le mot de passe saisi aux profils existants parmi ces huit comptes. Utiliser cette commande uniquement sur la pile Docker de démonstration locale.

## Provisionnement à la première connexion

Les nouveaux imports du domaine local incluent le champ **Code unité SYSGEC** réservé aux administrateurs, son mapping sur le jeton d’accès de `sysgec-frontend` et le droit de lecture `view-users` du compte de service `sysgec-api`.

Pour mettre à niveau un domaine Compose existant ou initialiser le secret d’introspection, exécuter depuis la racine, après les migrations et le démarrage de Keycloak local, `python3 scripts/configure-keycloak-provisioning.py --realm sysgec --lifecycle-env .env`. La commande est réutilisable. Elle complète le profil, configure le mapping et le droit de lecture, puis inscrit le secret du client dans le fichier local protégé. Recréer le backend si sa configuration a changé. Garder ce fichier hors du dépôt. Pour une recette isolée, adapter le nom du domaine et le chemin du fichier.

Un compte doit avoir un rôle métier Keycloak et le code d’une unité active de SYSGEC. Le code **Code unité SYSGEC** se renseigne depuis la fiche utilisateur dans Keycloak. La migration `0010_oidc_unit_sync` permet aussi de transférer un compte existant dès sa prochaine connexion avec le nouveau code.
