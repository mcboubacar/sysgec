# Architecture

## Vue d’ensemble

```mermaid
flowchart LR
  U[Utilisateur] --> FE[Next.js / React]
  FE --> API[FastAPI /api/v1]
  API --> DB[(PostgreSQL)]
  API --> KC[Keycloak OIDC]
  API --> OBJ[(Stockage objet privé)]
  API --> OUTBOX[(Redis / tâches Celery)]
  OUTBOX --> W[Celery workers]
  W --> OCR[Tesseract / OCRmyPDF]
  W --> N[Notifications échéances]
```

Le système est un monolithe modulaire : séparation des responsabilités dans un dépôt unique, sans microservices en première version. PostgreSQL porte les données transactionnelles et l’audit ; les binaires sont dans un stockage S3 privé ; les traitements longs passent par Celery/Redis. La phase 5 ajoute la quarantaine ClamAV, les tâches OCR asynchrones et la recherche PostgreSQL. Le compose local utilise RustFS comme implémentation S3-compatible ; ce choix est documenté dans ADR-0004. Les workers ne modifient que les colonnes OCR et ne bloquent pas l’enregistrement d’un courrier si OCR échoue.

La phase 6 conserve les notifications internes en base dans la même transaction que l’action métier. Celery Beat déclenche périodiquement la détection des échéances, avec une clé idempotente ; les tableaux de bord et exports réutilisent le filtrage RBAC/périmètre du backend.

## Limites de confiance

Le navigateur ne porte pas de token sensible en `localStorage`. L’API vérifie signature, issuer, audience et expiration des jetons OIDC, puis applique les habilitations locales. Keycloak, PostgreSQL et les services internes ne sont pas exposés publiquement en production.

