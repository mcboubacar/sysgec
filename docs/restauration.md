# Sauvegarde et restauration de SYSGEC

Cette procédure concerne la pile locale Compose `sysgec` avec PostgreSQL 16, RustFS et Keycloak 26 en mode développement. Une restauration d’essai utilise un projet, un réseau, des ports, des volumes et une copie du frontend distincts. Laisser les volumes d’origine en place et ne jamais lancer `down -v` sur la source.

## Préparer le point de reprise

1. Relever les identifiants des conteneurs, les montages, les images, la révision Alembic, les effectifs et les empreintes par table. Inventorier chaque objet S3 par clé, taille et SHA-256 du contenu relu. Garder les identifiants des images précédentes et une copie des sources, y compris les modifications locales.
2. Avec `umask 077`, créer un répertoire dédié hors Git, accessible au seul propriétaire. Conserver la configuration effective, les secrets OIDC et la clé SSE de RustFS sous protection. En exploitation, conserver les clés séparément dans un coffre et chiffrer les sauvegardes. Ne jamais afficher la sortie complète de `docker compose config`, les fichiers d’environnement ou les exports d’identité.
3. Suspendre les dépôts et les écritures. Arrêter le planificateur, laisser finir les tâches, puis arrêter le worker et l’API. Vérifier qu’aucun autre client ne modifie la base ou les objets. La copie des données métier ne sauvegarde pas les tâches Redis en attente. Les recenser avant l’arrêt.
4. Laisser PostgreSQL fonctionner et produire un dump cohérent. Depuis la racine du projet, avec `SAUVEGARDE` défini sur un répertoire neuf et privé, exécuter la commande suivante.

   ```bash
   docker compose -p sysgec exec -T postgres pg_dump -U sysgec -Fc --no-owner sysgec > "${SAUVEGARDE:?}/database.dump"
   ```

5. Après arrêt propre de RustFS, archiver le volume de données complet monté en lecture seule, y compris les métadonnées et les propriétaires numériques. Conserver la version de l’image et la clé SSE d’origine. La copie physique `rustfs.tar` conserve les objets chiffrés.
6. Arrêter proprement Keycloak avant la copie H2. Sur cette pile, H2 réside dans le conteneur. Copier `/opt/keycloak/data/h2/keycloakdb.mv.db` avant toute recréation. Faire l’export `kc.sh export --dir /tmp/export --realm sysgec --users realm_file` sur une copie hors ligne avec la même image. Conserver le JSON avec ses utilisateurs et ses clients. Pour une base Keycloak externe, utiliser la procédure de sauvegarde de ce moteur.
7. Vérifier les archives, les empreintes et la stabilité des tables. Redémarrer les mêmes conteneurs sources, stockage et identité en premier, puis API, worker et planificateur. Contrôler `/ready` et la découverte OIDC. Conserver un manifeste SHA-256 des fichiers de reprise.

## Restaurer sur une cible vide

1. Vérifier le manifeste et les versions d’images. Préparer un projet distinct, sans accès aux services sources. Vérifier chaque montage avec `docker inspect`. Changer uniquement le nom du projet ne suffit pas pour séparer les ports et les répertoires montés. Limiter l’accès au navigateur à la boucle locale et désactiver les envois externes.
2. Démarrer PostgreSQL sur un volume neuf. Confirmer que le schéma public est vide. Utiliser le nom vérifié du conteneur cible. Choisir un seul dump correspondant au point de reprise.

   ```bash
   case "${PG_CIBLE:?}" in sysgec-pra-*-postgres-1) ;; *) exit 1 ;; esac
   docker exec -i "$PG_CIBLE" pg_restore --exit-on-error --single-transaction \
     --no-owner -U sysgec -d sysgec < "${DUMP:?}"
   ```

   Comparer la révision Alembic et les empreintes avant toute migration. Ne pas rejouer les scripts de démonstration sur une base restaurée.
3. Restaurer `rustfs.tar` dans un volume vide avec `volume.nocopy: true`, avant de démarrer RustFS. Préserver les droits du compte du service. Charger la clé SSE initiale. Un inventaire de clés seul ne valide pas le déchiffrement.
4. Pour Keycloak, choisir une seule méthode. Soit remettre la copie H2 hors ligne sur un volume neuf accessible en écriture à l’UID de Keycloak et démarrer sans import, soit importer le domaine exporté dans une instance vierge avec ses utilisateurs. Le domaine initial du dépôt ne contient pas les comptes restaurés. Contrôler les identifiants OIDC, les rôles, les unités et le client de service.
5. Démarrer Redis, ClamAV, le backend et le frontend de la cible. Configurer l’émetteur public, les URL internes et le retour public exact `/api/auth/callback`. L’adresse de retour déclarée chez Keycloak et celle utilisée pour échanger le code doivent être identiques, même si le port interne de Next.js diffère. Reprendre les tâches asynchrones après contrôle de la cible.

## Critères de réussite

- Comparer les tables et les séquences de numérotation au point choisi. Pour chaque clé de `documents`, `document_versions` et `signatures`, vérifier la présence de l’objet, son rattachement au bon dossier, sa taille, son chiffrement et son empreinte. Examiner séparément les objets sans référence. Ne jamais déduire une signature de la seule présence d’un PDF.
- Pour chaque archive, contrôler la pièce finale, le statut antivirus et la lisibilité. Maintenir les objets en quarantaine hors des téléchargements utilisateurs.
- Tester le refus anonyme, l’historique personnel et le refus hors périmètre avec un agent, puis la consultation des archives et le téléchargement avec le Bureau du courrier. Comparer les PDF téléchargés aux empreintes de la base et retrouver les lectures et refus dans l’audit.
- Sur une base de test, confirmer que la validation d’un départ sans dépôt valable échoue sans numéro, notification ni changement d’état. Vérifier aussi un dépôt valide et une panne du stockage.

## Choisir le point de reprise et revenir en arrière

Le 25 décembre 2026, `database.dump` a été pris avant l’intégration, `avant-bascule.dump` immédiatement avant les deux rectifications et `apres-correction.dump` juste après. Les deux premiers contiennent encore les références fictives. Pour retrouver le jeu corrigé, utiliser le dernier avec les sources corrigées. Les quatre objets RustFS ont conservé leurs empreintes. Les dumps supplémentaires concernent PostgreSQL uniquement.

En cas d’échec, suspendre les écritures et conserver une nouvelle copie de l’état courant. Pour une régression applicative, reprendre les images précédentes et le frontend correspondant. Pour une anomalie de données, restaurer d’abord sur une cible distincte et rapprocher les écritures intervenues depuis la sauvegarde avant toute bascule autorisée. Ne pas écraser la base active pour annuler deux rectifications.

Les [scripts de copie logique](../scripts/README.md) utilisent un répertoire `documents/`. Ils ne restaurent ni l’archive physique RustFS ni Keycloak. Les [résultats de recette](testing.md#restauration-et-contrôle-des-dépôts-signés) distinguent les contrôles sur la copie et sur la pile principale.

## Point de reprise du 26 décembre 2026

Le dossier privé local `backups/sysgec-avant-optimisation-20261226T0000Z` correspond à l’état principal après les rectifications du 25 décembre et avant la bascule des optimisations. Contrôler `SHA256SUMS` depuis ce dossier. Utiliser ensemble `database.dump`, `rustfs.tar`, les éléments d’identité, la configuration protégée et la clé de chiffrement d’origine. L’[essai de restauration](testing.md#intégration-des-optimisations-sur-la-pile-principale) a vérifié les tables, les pièces et l’export Keycloak.

Le répertoire de travail contenait déjà les nouveaux fichiers Python au moment de la sauvegarde. Pour retrouver le code alors en service, utiliser les images référencées dans `images.json` et conservées localement sous l’étiquette `avant-000026` pour le backend, le worker et le planificateur. `backend-deploye.tar` conserve également le code Python extrait du conteneur précédent. `oidc-avant.ts` correspond au frontend précédent. La bascule n’a entraîné aucune migration. En cas de régression applicative, conserver les écritures métier postérieures au point de reprise.
