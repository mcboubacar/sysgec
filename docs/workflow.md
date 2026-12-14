# Workflows

```mermaid
stateDiagram-v2
  [*] --> REGISTERED
  REGISTERED --> PENDING_ROUTING
  PENDING_ROUTING --> ASSIGNED
  ASSIGNED --> IN_PROGRESS
  IN_PROGRESS --> PENDING_REPLY
  IN_PROGRESS --> PENDING_CONTRIBUTION
  PENDING_CONTRIBUTION --> IN_PROGRESS
  IN_PROGRESS --> CLOSED_WITHOUT_REPLY
  PENDING_REPLY --> CLOSED_WITH_REPLY
```

Le workflow courrier et les transitions dédiées sont ajoutés par phases. Aucun endpoint générique de changement de statut ne sera introduit.

La phase 2 implémente l’enregistrement initial `REGISTERED`. La transition vers `PENDING_ROUTING` et les affectations sont explicitement réservées à la phase suivante.

La phase 3 ajoute les transitions dédiées de ventilation et de traitement. Chaque transition crée un `workflow_event`, incrémente `row_version` et vérifie la version attendue du client.

```mermaid
stateDiagram-v2
  [*] --> DRAFT
  DRAFT --> PENDING_APPROVAL
  PENDING_APPROVAL --> RETURNED
  RETURNED --> PENDING_APPROVAL
  PENDING_APPROVAL --> APPROVED
  APPROVED --> PENDING_SIGNATURE
  PENDING_SIGNATURE --> SIGNED
  SIGNED --> REGISTERED
  REGISTERED --> DISPATCHED
  DISPATCHED --> CLOSED
```

La phase 4 conserve chaque version de rédaction, lie approbation et signature à la version concernée, verrouille la version signée et attribue le numéro `DEP-AAAA-000001` dans une séquence transactionnelle.

La phase 5 sépare le cycle documentaire du workflow métier : un original propre est stocké, puis les PDF/images sont placés en file OCR. Un échec OCR passe le document à `FAILED` sans annuler le courrier. Un courrier clôturé peut devenir `ARCHIVED`; sa réouverture exige un motif et le rôle `FUNCTIONAL_ADMIN` ou `AUDITOR`.

La phase 6 persiste les notifications adressées aux utilisateurs à chaque événement métier important. Les échéances proches et dépassées sont créées par Celery Beat, sans doublon grâce à une clé d’idempotence ; un utilisateur ne peut consulter ou marquer comme lues que ses propres notifications.

