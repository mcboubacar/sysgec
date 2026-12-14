# ADR-0004 — Runtime S3 local compatible

## Contexte

La phase 5 a défini un contrat S3 privé et l’API utilise boto3, sans dépendance au format de disque d’un fournisseur. Le compose de développement référencé par le dépôt utilisait des images `minio/minio` et `minio/mc` qui ne sont plus disponibles dans le registre courant au moment de la phase 7. Conserver ces références rendrait le démarrage et les tests de restauration impossibles.

## Décision

Conserver le contrat S3 et remplacer uniquement le runtime local par RustFS `1.0.6-glibc`, avec AWS CLI pour créer le bucket et synchroniser les sauvegardes. Le bucket reste privé, les identifiants passent par l’environnement et l’API ne connaît que l’endpoint S3.

## Alternatives écartées

- conserver une ancienne image MinIO : non reproductible et risque de sécurité opérationnelle ;
- remplacer S3 par un volume local : incompatibilité avec les URL présignées et perte du contrat de stockage objet ;
- introduire un nouveau service métier : contraire au monolithe modulaire validé.

## Conséquences

Le changement est limité à l’infrastructure locale et ne demande ni migration de données ni modification de l’API. Un environnement de production peut continuer à utiliser AWS S3 ou tout autre fournisseur compatible. Les images et versions doivent être réévaluées lors des mises à jour de sécurité.
