# Relations entre courriers — 28 décembre 2026

La table `correspondence_links` existait déjà pour `REPLY_TO`. Les fiches d'arrivée et de départ exposent désormais les liens dans les deux sens. Les agents autorisés peuvent créer un suivi, une relance ou une association par référence exacte. Le circuit métier conserve la création de `REPLY_TO`.

Chaque liste est filtrée sur les droits de lecture du courrier ouvert puis de chaque courrier voisin. Le lecteur d'archives ne voit que les archives de son unité, de confidentialité normale. La création exige une version courante, refuse l'auto-lien et les doublons, incrémente la version et inscrit un événement et un audit sans recopier les objets des courriers dans l'audit.

Contrôles de développement : six tests API SQLite ciblés réussis (liens bidirectionnels, périmètre d'archives, mots-clés, recherche d'archives et réponse), typecheck TypeScript, ESLint et Ruff réussis. L'image backend a été reconstruite, puis seul son conteneur local a été recréé ; `/ready` répond `ready` et OpenAPI expose `GET` et `POST` sur la route des liens. PostgreSQL, RustFS, Keycloak et leurs volumes n'ont pas été recréés. La recette navigateur authentifiée et la régression générale sont reportées à la fin des développements essentiels.
