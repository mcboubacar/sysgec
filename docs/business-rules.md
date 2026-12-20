# Règles métier

- Une seule entité est responsable à un instant donné ; l’historique est conservé.
- Une clôture sans réponse exige un motif.
- Une clôture avec réponse exige une réponse rattachée dont l’expédition est datée et justifiée. L’agent ou le responsable de l’unité sélectionne cette réponse depuis la fiche du courrier entrant.
- Un document signé est verrouillé ; toute rectification est une procédure tracée.
- L’administrateur technique n’obtient pas automatiquement la lecture métier.
- Les droits combinent rôle, périmètre organisationnel, affectation et confidentialité.
- Une seule affectation responsable active existe à un instant donné ; les précédentes sont terminées et conservées.
- Une transition de traitement exige la version courante du courrier et produit un événement d’audit/workflow dans la même transaction.
- Une clôture sans réponse exige un motif non vide.
- Le motif de classement sans réponse est conservé sur le courrier et reste consultable selon les habilitations.
- L’organisation comporte au plus cinq niveaux ; un niveau enfant est toujours rattaché à un niveau parent.
- Chaque utilisateur provisionné possède une structure de rattachement et une fonction déclarée.
- Une affectation de courrier reçu distingue explicitement « pour information » et « pour suite à donner ».
- Une structure de ventilation ne peut orienter un courrier que vers elle-même ou une structure qui lui est rattachée.
- Un courrier reçu ne peut être ventilé qu’après dépôt, contrôle antivirus et archivage de son scan.
- Dans le workflow existant, l’approbation administrative intervient avant la signature ; l’enregistrement officiel (validation finale) exige ensuite une version signée verrouillée dont le scan et l’archivage sont tracés.

- Sur un courrier en attente de réponse, l’agent ou le responsable de l’unité responsable peut rattacher par son numéro officiel une réponse enregistrée, de confidentialité normale et accessible dans son périmètre. Le rattachement est tracé et ne déclenche ni expédition ni clôture.
- Un courrier clôturé avec réponse peut être archivé. Les Archives affichent les liens de réponse dans les deux sens si l’utilisateur peut consulter les deux dossiers. Lors de l’archivage du courrier sortant, la version signée verrouillée est retenue comme document final lorsqu’elle existe.
- Le bureau du courrier peut compléter un courrier entrant archivé qui ne possède pas de document final en déposant un scan PDF. Le dépôt est contrôlé par l’antivirus et tracé. Un document final existant reste verrouillé.
