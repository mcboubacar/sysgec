import Link from "next/link";
import { AccessState, PortalPage } from "../../components/portal-page";
import { getCurrentUser, getMyTasks, type MyTask } from "../../lib/api";
import { registryPageSize as pageSize, type RegistryQuery } from "../../lib/registry";
import { getAccessToken } from "../../lib/session";
import { arabicTaskLabels, basketTranslations } from "../../lib/basket-translations";
import { withUiLocale, type UiLocale } from "../../lib/locale-url";
import { arabicStatusLabels } from "../../lib/search-translations";
import styles from "./bannettes.module.css";
import { TaskHistory } from "./history";

const dateFormat = new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium", timeStyle: "short" });

const statusLabels: Record<string, string> = {
  ASSIGNED: "Affecté",
  IN_PROGRESS: "En cours de traitement",
  PENDING_CONTRIBUTION: "En attente de contribution",
  PENDING_REPLY: "En attente de réponse",
  REGISTERED: "Enregistré",
  PENDING_ROUTING: "À ventiler",
  DRAFT: "Brouillon",
  RETURNED: "Retourné pour correction",
  PENDING_APPROVAL: "En attente d’approbation",
  APPROVED: "Approuvé",
  PENDING_SIGNATURE: "En attente de signature",
  SIGNED: "Signé",
  DISPATCHED: "Expédié",
  CLOSED: "Clôturé",
  CLOSED_WITH_REPLY: "Clôturé avec réponse",
  CLOSED_WITHOUT_REPLY: "Classé sans réponse",
};

const taskLabels: Record<MyTask["kind"], string> = {
  RESPONSIBLE: "Traitement",
  CONTRIBUTION: "Contribution",
  SCAN: "Déposer le scan",
  SUBMIT_ROUTING: "Transmettre à la ventilation",
  ROUTING: "Ventiler",
  DRAFTING: "Rédiger ou soumettre",
  APPROVAL: "Approuver ou demander une correction",
  REQUEST_SIGNATURE: "Transmettre au signataire",
  SIGNATURE: "Signer",
  REGISTRATION: "Attribuer le numéro officiel",
  DISPATCH: "Consigner l’expédition",
  CLOSURE: "Clôturer",
  CLOSE_WITH_REPLY: "Clôturer avec réponse",
  ARCHIVAL: "Archiver",
};

function taskHref(task: MyTask, locale: UiLocale) {
  const id = encodeURIComponent(task.correspondence_id);
  if (task.kind === "CONTRIBUTION") return withUiLocale(`/bannettes/contributions/${id}`, locale);
  if (task.correspondence_type === "OUTGOING") {
    return withUiLocale(`/sortant?${task.kind === "SIGNATURE" ? "file=signature&" : ""}courrier=${id}&ouvrir=1`, locale);
  }
  return withUiLocale(`/registre/${id}`, locale);
}

const priorityLabels = { NORMAL: "Normale", HIGH: "Haute", URGENT: "Urgente" };

export default async function BasketsPage({ searchParams }: { searchParams: Promise<RegistryQuery> }) {
  const params = await searchParams;
  const locale = params.lang === "ar" ? "ar" : "fr";
  const t = basketTranslations[locale];
  const { page: pageParam, vue } = params;
  const history = vue === "historique";
  const requestedPage = typeof pageParam === "string" && /^\d+$/.test(pageParam) ? Number(pageParam) : 1;
  const page = requestedPage >= 1 && requestedPage <= Math.floor(2_147_483_647 / pageSize)
    ? requestedPage
    : 1;

  return (
    <PortalPage
      eyebrow={t.eyebrow}
      title={history ? t.history : t.pending}
      intro={history ? t.historyIntro : t.pendingIntro}
      language={locale}
      backLabel={t.back}
    >
      <div lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
      {locale === "ar" && <p className="language-preview" role="status">{t.preview}</p>}
      <nav className="notification-filters" aria-label={t.views}>
        <Link className="filter-button" href={withUiLocale("/bannettes", locale)} aria-current={history ? undefined : "page"} prefetch={false}>
          {t.pendingTab}
        </Link>
        <Link className="filter-button" href={withUiLocale("/bannettes?vue=historique", locale)} aria-current={history ? "page" : undefined} prefetch={false}>
          {t.historyTab}
        </Link>
      </nav>
      {history ? <TaskHistory params={params} page={page} locale={locale} /> : <PendingTasks params={params} page={page} locale={locale} />}
      </div>
    </PortalPage>
  );
}

async function PendingTasks({ params, page, locale }: { params: RegistryQuery; page: number; locale: UiLocale }) {
  const t = basketTranslations[locale];
  const { contribution, depart_archive: archivedId } = params;
  const token = await getAccessToken();
  const [result, user] = await Promise.all([
    getMyTasks(token, (page - 1) * pageSize, pageSize + 1),
    getCurrentUser(token),
  ]);
  const archived = typeof archivedId === "string" && /^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/i.test(archivedId);
  const tasks = result.data?.slice(0, pageSize) ?? [];
  const hasNext = result.state === "ready" && result.data.length > pageSize;

  return (
    <>
      {contribution === "transmise" && result.state === "ready" && <p role="status">{t.contributionSent}</p>}
      {result.state === "ready" && user.data?.access.archives && (
        archived ? (
          <p role="status">
            {t.archived}{" "}
            <Link className={styles.reference} href={withUiLocale(`/archives#archive-${archivedId}`, locale)} prefetch={false}>
              {t.seeArchive}
            </Link>
          </p>
        ) : (
          <p>{t.findArchive} <Link className={styles.reference} href={withUiLocale("/archives", locale)} prefetch={false}>{t.consultArchive}</Link>.</p>
        )
      )}
      {result.state === "unauthenticated" ? (
        result.status === 403 ? (
          <section className="empty-state">
            <h2>{t.denied}</h2>
            <p>{t.deniedMessage}</p>
          </section>
        ) : (
          <AccessState
            title={t.login}
            message={t.loginMessage}
            loginLabel={t.loginButton}
            returnTo={withUiLocale("/bannettes", locale)}
          />
        )
      ) : result.state === "error" ? (
        <section className="empty-state">
          <h2>{t.unavailable}</h2>
          <p>{result.status === 404 ? t.missingService : result.message}</p>
        </section>
      ) : (
        <>
          {tasks.length > 0 ? (
            <section className="registry-table">
              <div className="table-toolbar"><h2 id="tasks-heading">{t.list}</h2></div>
              <div className="table-scroll">
                <table aria-labelledby="tasks-heading">
                  <thead>
                    <tr>
                      <th scope="col">{t.reference}</th>
                      <th scope="col">{t.subject}</th>
                      <th scope="col">{t.task}</th>
                      <th scope="col">{t.due}</th>
                      <th scope="col">{t.status}</th>
                      <th scope="col">{t.priority}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tasks.map((task) => (
                      <tr key={task.assignment_id ?? task.correspondence_id}>
                        <td>
                          <Link
                            className={styles.reference}
                            href={taskHref(task, locale)}
                            prefetch={false}
                          >
                            {task.reference}
                          </Link>
                        </td>
                        <td className={styles.subject}>{task.subject}</td>
                        <td>{locale === "ar" ? arabicTaskLabels[task.kind] : taskLabels[task.kind]}</td>
                        <td>
                          {task.due_at
                            ? <time dateTime={task.due_at}>{locale === "ar" ? new Intl.DateTimeFormat("ar", { dateStyle: "medium", timeStyle: "short" }).format(new Date(task.due_at)) : dateFormat.format(new Date(task.due_at))}</time>
                            : t.noDue}
                        </td>
                        <td>{(locale === "ar" ? arabicStatusLabels : statusLabels)[task.status] ?? task.status}</td>
                        <td><span className={`priority-pill ${task.priority.toLowerCase()}`}>{locale === "ar" ? ({ NORMAL: t.normal, HIGH: t.high, URGENT: t.urgent })[task.priority] : priorityLabels[task.priority]}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          ) : (
            <section className="empty-state">
              <h2>{page === 1 ? t.noTask : t.noTaskPage}</h2>
              <p>{page === 1 ? t.noTaskMessage : t.noTaskPageMessage}</p>
            </section>
          )}
          {(page > 1 || hasNext) && (
            <nav className={styles.navigation} aria-label={t.pages}>
              {page > 1 && <Link href={withUiLocale(`/bannettes?page=${page - 1}`, locale)} prefetch={false}>{t.previous}</Link>}
              <span>{t.page} {page}</span>
              {hasNext && <Link href={withUiLocale(`/bannettes?page=${page + 1}`, locale)} prefetch={false}>{t.next}</Link>}
            </nav>
          )}
        </>
      )}
    </>
  );
}
