# Workflows

```mermaid
stateDiagram-v2
  [*] --> REGISTERED
  REGISTERED --> PENDING_ROUTING
  PENDING_ROUTING --> ASSIGNED
  ASSIGNED --> ASSIGNED: réaffectation
  ASSIGNED --> IN_PROGRESS
  IN_PROGRESS --> ASSIGNED: réaffectation
  IN_PROGRESS --> PENDING_REPLY
  IN_PROGRESS --> PENDING_CONTRIBUTION
  PENDING_CONTRIBUTION --> IN_PROGRESS
  IN_PROGRESS --> CLOSED_WITHOUT_REPLY
  PENDING_REPLY --> CLOSED_WITH_REPLY
```

Le workflow courrier et les transitions dédiées sont ajoutés par phases. Aucun endpoint générique de changement de statut ne sera introduit. Le bureau du courrier enregistre l'arrivée, archive son scan validé et transmet le dossier à la ventilation. L'autorité de ventilation affecte ensuite l'unité responsable ou transmet une copie pour information.

La réaffectation est une commande dédiée à la ventilation. Elle est possible depuis `ASSIGNED` ou `IN_PROGRESS`, tant que le courrier n’est pas archivé. L’affectation précédente est terminée et conservée ; une seule affectation responsable pour action reste active. Le nouveau destinataire prend ensuite le courrier en charge. Les contributions ou réponses déjà engagées excluent cette transition. Le niveau de confidentialité, le périmètre hiérarchique et l’habilitation du destinataire sont revérifiés. Le journal d’audit référence les deux affectations sans texte libre. La notification de fin envoyée à l’ancien destinataire ne contient ni référence ni lien vers le courrier devenu inaccessible.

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

La création d’une arrivée attribue sa référence officielle, par défaut `ARR-AAAA-000001`. Chaque exercice UTC et chaque préfixe ont leur compteur. Une révision du brouillon ajoute l’événement `OUTGOING_VERSION_CREATED` sans changer l’état `DRAFT` ou `RETURNED`. Le numéro de version du courrier augmente aussi lors des transitions de workflow.

La phase 4 conserve chaque version de rédaction, lie approbation et signature à la version concernée, verrouille la version signée et attribue le numéro `DEP-AAAA-000001` dans une séquence transactionnelle.

La phase 5 sépare le cycle documentaire du workflow métier : un original propre est stocké, puis les PDF/images sont placés en file OCR. Un échec OCR passe le document à `FAILED` sans annuler le courrier. Un courrier clôturé peut devenir `ARCHIVED`; sa réouverture exige un motif et le rôle `FUNCTIONAL_ADMIN` ou `AUDITOR`.

La phase 6 persiste les notifications adressées aux utilisateurs à chaque événement métier important. Les échéances proches et dépassées sont créées par Celery Beat, sans doublon grâce à une clé d’idempotence ; un utilisateur ne peut consulter ou marquer comme lues que ses propres notifications.

## Clôture avec réponse

L’agent soumet son projet et conserve la lecture des courriers. Seul un retour pour correction lui rend la rédaction. Le bureau du courrier sélectionne sur l’arrivée une réponse expédiée par le circuit officiel, rédigée par un autre compte. Il clôture l’arrivée puis l’archive. L’archivage du départ reste indépendant. Voir le [parcours de la démo actuelle](frontend.md).

## Ancienne démonstration locale · ARR-WF-0001 et DEP-2026-000001

Ce compte rendu historique précède la séparation des habilitations. Les interventions de clôture décrites ci-dessous ne correspondent plus aux permissions actuelles de l’agent.

Le courrier entrant **ARR-WF-0001**, intitulé « Demande de réunion de coordination », et le projet de réponse **DEP-WF-0001** existaient déjà dans le jeu de démonstration. Le projet a reçu le numéro officiel **DEP-2026-000001** lors de son enregistrement. Les comptes ci-dessous désignent les intervenants de la démonstration locale.

| Compte | Rôle | Intervention dans le scénario |
|---|---|---|
| `test-routing` | Autorité de ventilation (`ROUTING_AUTHORITY`) | Affecte ARR-WF-0001 à la Direction administrative et financière (DAF), pour suite à donner. |
| `test-officer` | Agent chargé du traitement à la DAF (`CASE_OFFICER`) | Prend en charge l’entrant, enregistre la préparation d’une réponse, rattache la réponse officielle et clôture l’entrant après l’expédition. |
| `test-mail-office` | Agent du bureau du courrier (`MAIL_OFFICE`) | Modifie le brouillon, le soumet pour approbation, valide le sortant après signature et consigne l’expédition simulée. Clôture le sortant, archive les deux dossiers et ajoute le scan de démonstration de l’entrant. |
| `test-approver` | Approbateur (`APPROVER`) | Approuve le projet et le transmet au signataire. |
| `test-signatory` | Signataire (`SIGNATORY`) | Dépose le PDF portant la mention « Signature simulée ». |

### Courrier entrant · ARR-WF-0001

1. `test-routing` a ventilé le courrier vers la DAF avec la consigne **Pour suite à donner**. Le courrier est passé à l’état **Affecté** (`ASSIGNED`).
2. `test-officer` a pris le courrier en charge à la DAF (`IN_PROGRESS`), puis a enregistré **Préparer une réponse**. Le courrier est passé à l’état **En attente de réponse** (`PENDING_REPLY`).
3. Une fois la réponse enregistrée, `test-officer` a rattaché **DEP-2026-000001** depuis la fiche de l’entrant. Après consignation de l’expédition de démonstration, l’agent a clôturé ARR-WF-0001 avec cette réponse (`CLOSED_WITH_REPLY`).
4. `test-mail-office` a archivé la fiche et complété son dossier avec le fac-similé PDF du courrier entrant.

### Courrier sortant · DEP-2026-000001

1. `test-mail-office` a modifié **DEP-WF-0001** à l’état **Brouillon** (`DRAFT`), puis l’a soumis pour approbation (`PENDING_APPROVAL`).
2. `test-approver` a approuvé le projet (`APPROVED`) et l’a transmis au signataire (`PENDING_SIGNATURE`). Le dépôt du PDF de démonstration avec `test-signatory` a fait passer le dossier à l’état **Signé** (`SIGNED`).
3. `test-mail-office` a effectué la validation finale. L’enregistrement a attribué le numéro **DEP-2026-000001** (`REGISTERED`).
4. `test-mail-office` a consigné l’expédition simulée avec la référence `DEMO-EXP-DEP-2026-000001` (`DISPATCHED`), puis a clôturé (`CLOSED`) et archivé le courrier sortant avec son PDF signé de démonstration.

### Graphe des deux circuits

```mermaid
flowchart TD
    subgraph E["Courrier entrant · ARR-WF-0001"]
        E1["Courrier de démonstration déjà enregistré"]
        E2["Ventilé vers la DAF<br/>Pour suite à donner · test-routing"]
        E3["Pris en charge à la DAF<br/>test-officer"]
        E4["Préparer une réponse<br/>test-officer"]
        E5["Réponse DEP-2026-000001 rattachée<br/>test-officer"]
        E6["Clôturé avec réponse<br/>test-officer"]
        E7["Archivé avec le scan de démonstration<br/>test-mail-office"]
        E1 --> E2 --> E3 --> E4 --> E5 --> E6 --> E7
    end

    subgraph S["Courrier sortant · DEP-WF-0001 puis DEP-2026-000001"]
        S1["Brouillon modifié et soumis<br/>test-mail-office"]
        S2["Approuvé et transmis au signataire<br/>test-approver"]
        S3["Signé après dépôt du PDF de démonstration<br/>test-signatory"]
        S4["Validé et enregistré sous DEP-2026-000001<br/>test-mail-office"]
        S5["Expédition de démonstration consignée<br/>test-mail-office"]
        S6["Clôturé<br/>test-mail-office"]
        S7["Archivé avec le PDF signé de démonstration<br/>test-mail-office"]
        S1 --> S2 --> S3 --> S4 --> S5 --> S6 --> S7
    end

    S4 -->|Numéro officiel utilisé pour le rattachement| E5
    S5 -->|Justificatif requis pour clôturer avec réponse| E6
    E7 <-->|Lien consultable dans les deux sens| S7
```

Le statut métier final reste **Clôturé avec réponse** pour ARR-WF-0001 et **Clôturé** pour DEP-2026-000001. Les deux dossiers ont le statut d’archivage **Archivé** et la règle de conservation **Démonstration locale**. Avec `test-mail-office`, la navigation dans les deux sens et le téléchargement des deux PDF ont été vérifiés depuis les Archives. Le scan, la signature et l’expédition sont des éléments simulés du scénario local.

### File du signataire

Le compte portant le rôle `SIGNATORY` retrouve les courriers transmis à la signature (`PENDING_SIGNATURE`) sous « Mes courriers à traiter », avec l’action « Signer ». La référence ouvre directement le projet approuvé dans la file de signature. Le signataire peut consulter sa chronologie, signer hors de l’application, puis déposer le PDF signé. Le dépôt validé passe le courrier à `SIGNED`, verrouille cette version et transfère le dossier dans la liste du bureau du courrier pour l’enregistrement officiel.

L’approbateur valide ou renvoie le projet pour correction et transmet le projet approuvé à la signature. Le bureau du courrier attribue ensuite le numéro officiel, consigne l’expédition et clôture le courrier.
