# Export statique de la vitrine SYSGEC

La vitrine réutilise les composants, les traductions et les deux vidéos de la page de présentation de SYSGEC. Le dossier d’export est autonome. Il contient le site français et arabe avec leurs médias. Pour ouvrir l’application métier, le lien de connexion utilise son adresse HTTPS.

## Construire l’export

Depuis la racine du projet, installer les dépendances du frontend avec `npm --prefix frontend ci` si nécessaire. Définir ensuite l’adresse de connexion de votre instance avant de lancer la construction.

```sh
SYSGEC_PAGES_BASE_PATH=/sysgec \
SYSGEC_PAGES_LOGIN_URL=https://application.example/connexion \
node frontend/landing-export/build.mjs
```

- `SYSGEC_PAGES_BASE_PATH` vaut `/sysgec` par défaut. Il doit correspondre au nom du dépôt GitHub Pages, précédé de `/`. Pour un domaine dédié, utiliser `SYSGEC_PAGES_BASE_PATH=""`.
- `SYSGEC_PAGES_LOGIN_URL` accepte une URL HTTPS sans identifiants, paramètres ni fragment. Le lien arabe ajoute `?lang=ar`. En l’absence d’adresse, le bouton de connexion est masqué. Reconstruire l’export après tout changement.

Le résultat se trouve dans `frontend/landing-export/out/`. La racine ouvre la version française. Chaque langue a une adresse directe, `/fr/` et `/ar/` sous le préfixe configuré.

Pour une prévisualisation locale à la racine, construire avec `SYSGEC_PAGES_BASE_PATH=""`, puis servir le dossier de sortie.

```sh
python3 -m http.server 8080 --bind 127.0.0.1 --directory frontend/landing-export/out
```

## Publication GitHub Pages

GitHub Pages publie la vitrine via le [workflow de publication](../../.github/workflows/pages.yml) à chaque push sur la branche `sysgec` du dépôt `mcboubacar/sysgec`. Le workflow récupère le préfixe dans la configuration Pages, construit la vitrine et publie uniquement le contenu de `frontend/landing-export/out/`.

Lorsque l’application sera accessible, créer la variable de dépôt `SYSGEC_PAGES_LOGIN_URL` dans [Settings → Secrets and variables → Actions → Variables](https://github.com/mcboubacar/sysgec/settings/variables/actions). Indiquer l’URL HTTPS publique de sa page de connexion, sans identifiants, paramètres ni fragment. La version arabe ajoute `?lang=ar`. Le bouton reste masqué si la variable est absente ou vide.

Après avoir ajouté, modifié ou supprimé la variable, relancer le workflow **Publish SYSGEC landing page** depuis GitHub Actions avec **Run workflow**, sur la branche `sysgec`. La valeur est lue à chaque nouvelle construction de la vitrine.

Les [adresses de la page française](https://mcboubacar.github.io/sysgec/fr/) et de la [page arabe](https://mcboubacar.github.io/sysgec/ar/) sont reprises dans [les deux courriels](prospection-b2b.md). Après chaque publication, vérifier les deux pages, les vidéos et, si le bouton est affiché, la destination du lien de connexion.
