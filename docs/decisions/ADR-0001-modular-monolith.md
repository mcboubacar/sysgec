# ADR-0001 — Monolithe modulaire

## Contexte

SYSGEC doit fournir plusieurs domaines métier avec cohérence transactionnelle, mais la première version exclut microservices, Kafka et Kubernetes.

## Décision

Utiliser un monolithe modulaire FastAPI/Next.js, PostgreSQL comme source transactionnelle, et des workers Celery séparés pour les traitements asynchrones.

## Conséquences

Le déploiement et les transactions sont simples ; les frontières de modules doivent rester explicites pour permettre une évolution ultérieure sans couplage implicite.

