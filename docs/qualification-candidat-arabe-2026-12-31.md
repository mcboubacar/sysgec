# Qualification locale du candidat français et arabe — 31 décembre 2026

## Périmètre réellement vérifié

Le candidat source est conservé sous `backups/candidate-preprod-local-20261231/` avec une archive, un manifeste SHA-256 de chaque fichier et l'empreinte de l'archive. Il exclut les fichiers ignorés par Git, les PDF à la racine, les données et les volumes. Aucune image n'a été déployée sur l'instance institutionnelle et la pile locale active n'a pas été remplacée.

Le frontend a été réinstallé avec `npm ci` et construit dans son image de production. Son démarrage isolé, sans réseau externe, a servi `GET /connexion?lang=ar`. Le backend a été construit avec `uv.lock` sous Python 3.12 et l'option `--locked`. Dans l'image finale, l'API et le worker s'importent sous l'UID 10001, `alembic heads` retourne `0017_directory_contacts` et Tesseract fournit `ara`, `fra`, `eng` et `osd`. Ces tests ne contactent aucune base ni aucun stockage.

La tentative de reconstruire le backend directement sur macOS depuis un cache Python neuf a échoué pendant la compilation native de `pikepdf` faute d'en-têtes qpdf. La construction Linux dans l'image cible a réussi ; cet échec macOS ne démontre pas un défaut de l'image. Le premier essai hors ligne de `npm ci` a échoué faute de paquet dans le cache, puis l'installation verrouillée avec accès au registre a réussi dans une copie isolée.

## Réserves

Le modèle institutionnel exige des images publiées par empreinte, un domaine Keycloak, des services externes, des secrets, un DNS et un certificat réels. Aucun de ces éléments n'a été fourni pour cette qualification locale. Les scénarios métier A à I, HTTPS, la restauration coordonnée et les contrôles de charge ne peuvent pas être déclarés réussis en préproduction sur la seule base de ces constructions. La validation humaine des parcours reste distincte de l'approbation de la terminologie arabe.
