import Link from "next/link";
import { getCorrespondenceHistory } from "../lib/api";
import styles from "./correspondence-history.module.css";
import { arabicWorkflowActions, documentTranslations } from "../lib/document-translations";
import type { UiLocale } from "../lib/locale-url";

const pageSize = 20;

export const workflowActions: Record<string, string> = {
  REGISTERED: "Courrier enregistré",
  INCOMING_SCAN_ARCHIVED: "Dépôt du scan du courrier arrivé",
  SUBMITTED_FOR_ROUTING: "Transmission à la ventilation",
  ASSIGNED: "Affectation du courrier",
  REASSIGNED: "Réaffectation du courrier",
  COPY_ASSIGNED: "Transmission en copie",
  INSTRUCTION_ADDED: "Ajout d’une instruction",
  STARTED: "Prise en charge",
  CONTRIBUTION_REQUESTED: "Demande de contribution",
  CONTRIBUTION_COMPLETED: "Contribution terminée",
  REPLY_PREPARED: "Préparation de la réponse",
  REPLY_LINKED: "Réponse rattachée",
  CLOSED_WITH_REPLY: "Clôture avec réponse",
  CLOSED_WITHOUT_REPLY: "Clôture sans réponse",
  OUTGOING_CREATED: "Création du projet",
  OUTGOING_VERSION_CREATED: "Nouvelle version du projet",
  SUBMITTED_FOR_APPROVAL: "Soumission pour approbation",
  APPROVED: "Approbation du projet",
  RETURNED_FOR_CORRECTION: "Retour pour correction",
  SIGNATURE_REQUESTED: "Transmission au signataire",
  SIGNED_MANUSCRIPT_DEPOSITED: "Dépôt du document signé",
  REGISTERED_OFFICIALLY: "Enregistrement officiel",
  DISPATCHED: "Expédition du courrier",
  CLOSED: "Clôture du courrier",
  CORRESPONDENCE_ARCHIVED: "Archivage du courrier",
  ARCHIVE_REOPENED: "Réouverture de l’archive",
  ARCHIVE_SCAN_ADDED: "Ajout d’un scan à l’archive",
};

export async function CorrespondenceHistory({ id, token, pageParam, correspondenceParam, listQuery, locale = "fr" }: {
  id: string;
  token?: string;
  pageParam?: string | string[];
  correspondenceParam?: string;
  listQuery?: string;
  locale?: UiLocale;
}) {
  const t = documentTranslations[locale];
  const dateFormat = new Intl.DateTimeFormat(locale === "ar" ? "ar" : "fr-FR", {
    dateStyle: "medium", timeStyle: "short",
  });
  const requestedPage = typeof pageParam === "string" && /^\d+$/.test(pageParam)
    ? Number(pageParam)
    : 1;
  const page = requestedPage >= 1 && requestedPage <= Math.floor(2_147_483_647 / pageSize)
    ? requestedPage
    : 1;
  const href = (pageNumber: number) => {
    const query = new URLSearchParams(listQuery);
    query.set("historique", String(pageNumber));
    if (correspondenceParam) query.set(correspondenceParam, id);
    return `?${query}#chronologie`;
  };
  const result = await getCorrespondenceHistory(id, token, (page - 1) * pageSize, pageSize + 1);

  return (
    <section className={`panel ${styles.panel}`} id="chronologie" aria-labelledby="chronologie-titre" lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
      <h2 id="chronologie-titre">{t.history}</h2>
      {result.state === "ready" ? (
        <>
          {result.data.length === 0 ? (
            <p>{page === 1 ? t.noHistory : t.noHistoryPage}</p>
          ) : (
            <ol className={styles.timeline} start={(page - 1) * pageSize + 1}>
              {result.data.slice(0, pageSize).map((event) => (
                <li key={event.id}>
                  <time dateTime={event.created_at}>{dateFormat.format(new Date(event.created_at))}</time>
                  <strong>{locale === "ar" ? arabicWorkflowActions[event.action] ?? "حدث في سير المعالجة" : workflowActions[event.action] ?? event.action}</strong>
                  {event.destination && <p className={styles.destination}>{t.destination} : {event.destination}</p>}
                </li>
              ))}
            </ol>
          )}
          {(page > 1 || result.data.length > pageSize) && (
            <nav className={styles.navigation} aria-label={t.historyPages}>
              {page > 1 && <Link href={href(page - 1)} prefetch={false}>{t.previousEvents}</Link>}
              <span>{t.page} {page}</span>
              {result.data.length > pageSize && <Link href={href(page + 1)} prefetch={false}>{t.nextEvents}</Link>}
            </nav>
          )}
        </>
      ) : result.status === 403 ? (
        <p>{t.historyDenied}</p>
      ) : result.state === "unauthenticated" ? (
        <p>{t.historyLogin}</p>
      ) : (
        <p>{t.historyUnavailable}</p>
      )}
    </section>
  );
}
