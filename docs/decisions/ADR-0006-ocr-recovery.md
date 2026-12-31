# ADR-0006 — Reprise du traitement OCR

## Contexte

Une publication Redis peut échouer après le dépôt du fichier. Un message Celery peut aussi arriver plusieurs fois ou le worker peut s’arrêter pendant l’extraction. La transaction du courrier doit rester indépendante de la disponibilité du moteur OCR.

## Décision

PostgreSQL conserve la demande de traitement sur la ligne du document. Le fichier original reste dans le stockage objet. La migration `0013_ocr_recovery` ajoute le compteur `ocr_attempts` et l’échéance UTC `ocr_lease_until`. Une table de messages séparée serait redondante pour cette opération unique par document.

1. L’API valide le dépôt et l’état `QUEUED` avant de publier en arrière-plan. Le message initial contient uniquement l’identifiant technique.
2. Chaque minute, Celery Beat déclenche la reprise. Le worker sélectionne au plus 100 documents éligibles avec `FOR UPDATE SKIP LOCKED`. Il réserve leur publication pour deux minutes et valide la transaction avant de contacter Redis. Le message porte aussi l’échéance de réservation. Une publication perdue redevient éligible à expiration.
3. Une mise à jour conditionnelle prend en charge un document propre, incrémente le compteur et fixe une échéance de dix minutes en état `PROCESSING`. L’extraction se déroule hors transaction. Les limites Celery sont de 540 et 570 secondes pour les workers compatibles.
4. La finalisation vérifie à nouveau le statut antivirus, le numéro de tentative et l’échéance. Un résultat tardif ne remplace pas un résultat plus récent. Le texte extrait et le texte normalisé sont enregistrés ensemble.
5. Une erreur temporaire diffère la reprise d’une minute puis de deux minutes. Trois prises en charge au maximum sont autorisées par cycle, interruptions comprises. Un échec permanent ou un budget épuisé produit `FAILED`. Une relance manuelle autorisée ouvre un nouveau cycle.

## Conséquences

Les livraisons multiples sont tolérées. Après expiration, une extraction peut être répétée mais seul le détenteur de la réservation courante peut enregistrer son résultat. Le débit de reprise dépend des workers et de la fréquence de Beat. Surveiller les documents en attente et les échecs. Les horloges des services doivent être synchronisées.

Appliquer la migration avant de démarrer le nouveau code et retirer les anciens workers avant la reprise. Les anciens documents `QUEUED` et `PROCESSING` sans échéance redeviennent éligibles. Les documents en échec restent soumis à une relance explicite.
