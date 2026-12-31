# ADR-0002 — OIDC pour l’identité, autorisation locale

Keycloak fournit l’identité et les claims vérifiables. SYSGEC conserve les habilitations métier, leurs scopes organisationnels et leur état actif afin de ne pas confondre authentification technique et autorisation métier.

## Provisionnement au premier accès

Keycloak expose `sysgec_unit_code` dans le jeton d’accès du client SYSGEC à partir d’un attribut de profil réservé aux administrateurs. L’API n’ouvre un compte inconnu qu’après validation du jeton, vérification du client autorisé (`azp`), reconnaissance d’un rôle métier et résolution du code vers une unité active. Le compte, ses périmètres initiaux et l’audit sont enregistrés dans une transaction. La migration `0009_provisioning_roles` complète le catalogue de rôles utilisé par cette transaction.

L’identifiant OIDC est la clé d’identité. Une adresse déjà associée à un autre sujet ne permet pas de reprendre ce compte. Un compte désactivé reste soumis au contrôle d’activation de SYSGEC.

## Transfert d’un compte existant

Après une modification du code dans Keycloak, l’API applique le transfert à réception d’un nouveau jeton signé du client autorisé. Elle change l’unité du compte, retire ses périmètres dans l’ancienne unité et aligne ceux de l’unité d’arrivée sur les rôles métier du jeton, dans la même transaction. Les périmètres globaux et ceux des autres unités sont conservés pour les rôles toujours attribués. L’événement `OIDC_UNIT_SYNCHRONIZED` enregistre les identifiants des deux unités.

La migration `0010_oidc_unit_sync` enregistre la date d’émission la plus récente d’un jeton de rattachement accepté (`iat`). Un jeton d’une autre unité doit avoir été émis strictement après cette date. Ce contrôle et le verrou sur le compte empêchent un ancien jeton de rétablir le périmètre précédent. Les comptes historiques sans code d’unité gardent leur rattachement actuel jusqu’au premier jeton portant un code valide. Pour un compte déjà synchronisé, un code absent, inconnu ou inactif bloque l’accès.

## Synchronisation des rôles à unité constante

L’API complète les périmètres de l’unité actuelle avec les rôles métier accordés dans Keycloak. Elle supprime tous les périmètres associés à un rôle retiré, y compris hors de l’unité actuelle. En cas de retrait du dernier rôle, la suppression est enregistrée avant que l’API refuse l’accès. Les modifications de périmètres sont journalisées sous `OIDC_ROLE_SCOPES_SYNCHRONIZED`.

La migration `0011_oidc_role_sync` ajoute un suivi de la date du plus récent jeton de rôles. Le suivi s’applique aussi à un compte historique sans code d’unité, sur son rattachement existant.

## Retrait d’un rôle en session ouverte

L’introspection seule peut restituer les rôles présents à l’émission du jeton. Chaque requête authentifiée vérifie donc la session et utilise un jeton de service pour lire les rôles effectifs du compte via `users/{sub}/role-mappings/realm/composite`. Le client `sysgec-api` dispose de `view-users`. L’API ne conserve que les rôles métier communs au jeton signé et à cette lecture, sans mise en cache des habilitations. Un rôle retiré cesse de donner accès dès la requête suivante. Une indisponibilité ou une réponse inexploitable produit une erreur 503 et une trace `KEYCLOAK_SESSION_CHECK_FAILED`, sans effacer les périmètres.

Sous verrou, un jeton ancien ou émis dans la même seconde peut appliquer un retrait confirmé par Keycloak. Il ne peut ni ajouter un rôle, ni transférer le compte, ni retirer un rôle encore valide au seul motif qu’il manque dans ce jeton. Le retrait observé relève la borne `oidc_roles_iat` à l’heure du contrôle. Toute réattribution exige un jeton strictement plus récent. Synchroniser les horloges de Keycloak et de l’API.

### Réutilisation du jeton de service

Le 25 décembre 2026, la [comparaison sur pile isolée](../testing.md#optimisation-du-contrôle-keycloak-et-de-lapi) a motivé la réutilisation du seul jeton technique. Chaque processus de l’API possède une entrée en mémoire liée au point de terminaison et au client. Sa durée est limitée à 60 secondes et s’arrête au moins dix secondes avant l’expiration annoncée. Une durée absente, invalide ou trop courte empêche sa réutilisation. Un verrou asynchrone sérialise les renouvellements, avec un délai maximal de trois secondes incluant l’attente.

Une réponse 401 sur la lecture administrative invalide le jeton concerné et autorise un seul nouvel essai. Un rejet tardif ne supprime pas le jeton déjà renouvelé. Un échec persistant ou un refus 403 de Keycloak entraîne une erreur 503 auditée par l’API. Chaque requête maintient l’introspection et la vérification des rôles ou de l’état du compte. Aucun jeton utilisateur, rôle ou résultat d’autorisation n’est mémorisé par ce mécanisme.

