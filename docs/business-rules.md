# Règles métier

- Une seule entité est responsable à un instant donné ; l’historique est conservé.
- Une clôture sans réponse exige un motif.
- Dès la soumission pour approbation, l’agent conserve la consultation de ses courriers. Un retour pour correction lui rend la rédaction du départ.
- Le bureau du courrier clôture l’arrivée avec une réponse rattachée rédigée par un autre utilisateur, dont l’expédition est datée et justifiée. Seul le bureau du courrier archive les arrivées et les départs clôturés.
- Un document signé est verrouillé ; toute rectification est une procédure tracée.
- L’administrateur technique n’obtient pas automatiquement la lecture métier.
- Les droits combinent rôle, périmètre organisationnel, affectation et confidentialité.
- Dans « Courriers de mon entité », un courrier normal affecté nominativement reste visible au seul agent nommé parmi les agents de l’unité ; le responsable et les collègues ne le lisent pas par leur seule appartenance à l’unité. Les droits transversaux du bureau du courrier et de la ventilation restent inchangés. Voir [ADR 0012](decisions/ADR-0012-visibilite-courriers-entite.md).
- Une seule affectation responsable active existe à un instant donné ; les précédentes sont terminées et conservées.
- Une transition de traitement exige la version courante du courrier et produit un événement d’audit/workflow dans la même transaction.
- Une clôture sans réponse exige un motif non vide.
- Le motif de classement sans réponse est conservé sur le courrier et reste consultable selon les habilitations.
- Le bureau du courrier conserve la clôture motivée directe, sans approbation préalable supplémentaire.
- Après clôture, chaque échange complémentaire est enregistré comme un nouveau courrier, puis lié au dossier précédent par une relation « Suivi de », « Relance de » ou « Courrier associé ». Le dossier clôturé n’est pas rouvert pour cet échange.
- Depuis un entrant clôturé, le bureau du courrier peut enregistrer un nouvel entrant de suivi dont le lien « Suivi de » est créé dans la même transaction. Son niveau de confidentialité ne peut être inférieur à celui du dossier d’origine. Voir [ADR 0013](decisions/ADR-0013-suivi-courrier-cloture.md).
- Les contributions entre unités sur les courriers sensibles restent reportées. L’habilitation et l’affectation nominative continuent de régir leur traitement local.
- Le répertoire partagé des contacts est alimenté explicitement par le bureau du courrier ou l’administrateur fonctionnel. Les correspondants attachés aux courriers restent des données propres à chaque dossier et ne sont jamais importés automatiquement dans ce répertoire.
- L’organisation comporte au plus cinq niveaux ; un niveau enfant est toujours rattaché à un niveau parent.
- Chaque utilisateur provisionné possède une structure de rattachement et une fonction déclarée.
- « Pour information » transmet une copie sans droit de traitement. « Pour suite à donner » désigne le responsable pour action.
- Une structure de ventilation ne peut orienter un courrier que vers elle-même ou une structure qui lui est rattachée.
- Un courrier reçu ne peut être ventilé qu’après dépôt, contrôle antivirus et archivage de son scan.
- Dans le workflow existant, l’approbation administrative intervient avant la signature ; l’enregistrement officiel (validation finale) exige ensuite une version signée verrouillée dont le scan et l’archivage sont tracés.

- Sur un courrier en attente de réponse, l’agent ou le responsable de l’unité responsable peut rattacher par son numéro officiel une réponse enregistrée, de confidentialité normale et accessible dans son périmètre. Le rattachement est tracé et ne déclenche ni expédition ni clôture.
- Un courrier clôturé avec réponse peut être archivé. Les Archives affichent les liens de réponse dans les deux sens si l’utilisateur peut consulter les deux dossiers. Lors de l’archivage du courrier sortant, la version signée verrouillée est retenue comme document final lorsqu’elle existe.
- Le bureau du courrier peut compléter un courrier entrant archivé qui ne possède pas de document final en déposant un scan PDF. Le dépôt est contrôlé par l’antivirus et tracé. Un document final existant reste verrouillé.

Voir [ADR 0009](decisions/ADR-0009-ventilation-archivage.md) pour les cas historiques sans scan, les anciennes affectations pour information et le réarchivage.
