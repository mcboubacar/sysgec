import { RegistryFilters, RegistryPagination } from "../../components/registry-controls";
import { filterValue, originLabels, outgoingStatuses, registryPage, registryPageSize, registryUrl, statusLabel } from "../../lib/registry";
import { DraftForm } from "./draft-form";
import styles from "./outgoing.module.css";
import { getCurrentUser, getOutgoing } from "../../lib/api";
import { getAccessToken } from "../../lib/session";
import { AccessState, PortalPage } from "../../components/portal-page";
import Link from "next/link";
import { WorkflowForm, WorkflowNotice } from "../../components/workflow-form";
import { CorrespondenceHistory } from "../../components/correspondence-history";
import { KeywordEditor } from "../../components/keyword-editor";
import { CorrespondenceLinks } from "../../components/correspondence-links";
import { CorrespondenceDocuments } from "../../components/correspondence-documents";
import { arabicStatusLabels } from "../../lib/search-translations";
import { arabicOriginLabels, outgoingTranslations } from "../../lib/outgoing-translations";
import { arabicConfidentialityLabels } from "../../lib/incoming-detail-translations";

export default async function OutgoingPage({ searchParams }: {
  searchParams: Promise<{ lang?: string; ok?: string; error?: string; keywords?: string; links?: string; piece?: string; courrier?: string | string[]; ouvrir?: string; historique?: string | string[]; pieces?: string | string[]; file?: string; page?: string | string[]; etat?: string | string[]; origin?: string | string[] }>;
}) {
  const query = await searchParams;
  const arabic = query.lang === "ar";
  const locale = arabic ? "ar" as const : "fr" as const;
  const t = outgoingTranslations[arabic ? "ar" : "fr"];
  const languageFilter: Record<string, string> = arabic ? { lang: "ar" } : {};
  const listHref = arabic ? "/sortant?lang=ar" : "/sortant";
  const signatureHref = arabic ? "/sortant?file=signature&lang=ar" : "/sortant?file=signature";
  const statusText = (status: string, archiveStatus?: string) => arabic
    ? arabicStatusLabels[archiveStatus === "ARCHIVED" ? archiveStatus : status] ?? statusLabel(status, archiveStatus)
    : statusLabel(status, archiveStatus);
  const signatureOnly = query.file === "signature";
  const focusedId = query.ouvrir === "1" && typeof query.courrier === "string" ? query.courrier : undefined;
  const page = focusedId ? 1 : registryPage(query.page);
  const filters = signatureOnly ? { file: "signature" } : focusedId ? {} : {
    etat: filterValue(query.etat, outgoingStatuses),
    origin: filterValue(query.origin, Object.keys(originLabels)),
  };
  const activeFilters = Object.fromEntries(Object.entries(filters).filter(([, value]) => value));
  const listPath = registryUrl("/sortant", { ...activeFilters, ...languageFilter }, page);
  const listQuery = new URLSearchParams(listPath.split("?")[1]);
  if (focusedId) listQuery.set("ouvrir", "1");
  const historyQuery = listQuery.toString();
  const returnPath = focusedId
    ? `/sortant?${historyQuery}&courrier=${encodeURIComponent(focusedId)}`
    : listPath;
  const focusedPath = (itemId: string) => `/sortant?ouvrir=1&courrier=${encodeURIComponent(itemId)}${arabic ? "&lang=ar" : ""}`;
  const token = await getAccessToken();
  const [result, userResult] = await Promise.all([
    getOutgoing(token, (page - 1) * registryPageSize, focusedId ? 1 : registryPageSize + 1, signatureOnly, focusedId, activeFilters),
    getCurrentUser(token),
  ]);
  const items = (result.data ?? []).slice(0, registryPageSize);
  const hasNext = (result.data?.length ?? 0) > registryPageSize;
  const canSign = userResult.data?.roles.includes("SIGNATORY");
  const canInitiate = !signatureOnly && userResult.data?.can_create_outgoing;
  return <PortalPage eyebrow={t.eyebrow} title={signatureOnly ? t.signatureTitle : t.title}
    intro={signatureOnly ? t.signatureIntro : focusedId ? t.focusedIntro : t.intro}
    backLabel={arabic ? "لوحة القيادة" : "Tableau de bord"} language={arabic ? "ar" : "fr"}>
    {arabic && <p className="language-preview" role="status">{t.preview}</p>}
    <div className={styles.actions}>
      {focusedId && result.state === "ready" && <><Link className="back-link" href={listHref}>{arabic ? "→" : "←"} {t.list}</Link><Link className="back-link" href="/bannettes">{t.tasks}</Link></>}
      {canSign && !signatureOnly && <Link className="secondary-button" href={signatureHref} prefetch={false}>{t.signatureTitle}</Link>}
      {canInitiate && <Link className="primary-button dark" href={arabic ? "/sortant/nouveau?lang=ar" : "/sortant/nouveau"}>{t.create}</Link>}
    </div>
    {!focusedId && !signatureOnly && result.state === "ready" &&
      <RegistryFilters path="/sortant" statuses={outgoingStatuses} statusTitle={t.step} filters={activeFilters} fixed={languageFilter}
        secondary={{ name: "origin", label: t.origin, options: arabic ? arabicOriginLabels : originLabels }}
        formatStatus={(status) => statusText(status)}
        labels={{ form: t.form, allStatuses: t.allStatuses, allSecondary: t.allOrigins, submit: t.filter, clear: t.clear }} />}
    <WorkflowNotice error={query.error} ok={query.ok} locale={locale}/>
    {result.state === "unauthenticated" ? (
      result.status === 403
        ? <section className="empty-state"><h2>{signatureOnly ? t.signatureDenied : t.denied}</h2><p>{t.deniedMessage}</p></section>
        : <AccessState title={t.login} message={t.loginMessage} returnTo={returnPath} loginLabel={t.loginButton} />
    ) : result.state === "error" ? <section className="empty-state"><h2>{t.unavailable}</h2><p>{result.message}</p></section> : items.length === 0 ? <section className="empty-state"><span className="empty-icon" aria-hidden="true">✓</span><h2>{page > 1 ? t.emptyPage : signatureOnly ? t.emptySignature : t.empty}</h2><p>{signatureOnly ? t.emptySignatureMessage : t.emptyMessage}</p></section> : <section className="registry-table"><div className="table-toolbar"><h2>{signatureOnly ? t.toSign : `${items.length} ${t.count}`}</h2></div><div className="table-scroll"><table><thead><tr><th>{t.reference}</th><th>{t.subject}</th><th>{t.content}</th><th>{t.status}</th><th>{t.information}</th><th>{t.officialNumber}</th></tr></thead><tbody>{items.map((item) => <tr key={item.id}><td><strong><bdi>{item.reference}</bdi></strong>
    {/* Le navigateur peut ouvrir le dossier avant l’hydratation de la page. */}
    {focusedId === item.id && <details className={styles.dossier} open suppressHydrationWarning lang={locale} dir={arabic ? "rtl" : "ltr"}><summary>{t.detail}</summary>
      <p>{t.confidentiality} : {arabic ? arabicConfidentialityLabels[item.confidentiality] ?? item.confidentiality : item.confidentiality}</p>
      <div className={styles.documentActions}>
        {item.current_document_id ? <>
          <a href={`/api/documents/${encodeURIComponent(item.current_document_id)}`} target="_blank" rel="noopener noreferrer">{t.showSignedPdf}</a>
          <a href={`/api/documents/${encodeURIComponent(item.current_document_id)}?download=1`}>{t.downloadSignedPdf}</a>
        </> : item.content_text ? <>
          <a href={`/api/courriers-sortants/${encodeURIComponent(item.id)}/texte`} target="_blank" rel="noopener noreferrer">{t.showText}</a>
          <a href={`/api/courriers-sortants/${encodeURIComponent(item.id)}/texte?download=1`}>{t.downloadText}</a>
        </> : <p>{t.noVersionContent}</p>}
      </div>
      <CorrespondenceDocuments id={item.id} token={token} excludeId={item.current_document_id}
        pageParam={query.pieces} returnPath={focusedPath(item.id)}
        notice={query.piece} canUpload={Boolean(item.created_by === userResult.data?.user_id &&
          item.archive_status === "ACTIVE" && ["DRAFT", "RETURNED"].includes(item.status))} locale={locale} />
      {canInitiate && userResult.data && ["DRAFT", "RETURNED"].includes(item.status)
        ? <DraftForm item={item} authorId={userResult.data.user_id} locale={locale} />
        : item.content_text && <p className={styles.content} dir="auto">{item.content_text}</p>}
      {userResult.data?.roles.includes("APPROVER") && item.status==="PENDING_APPROVAL" && <><WorkflowForm outgoing id={item.id} version={item.row_version} command="approve" label={t.approve} locale={locale}/><WorkflowForm outgoing id={item.id} version={item.row_version} command="reject" label={t.reject} locale={locale}><label>{t.reason}<textarea name="comment" required/></label></WorkflowForm></>}
      {userResult.data?.roles.includes("APPROVER") && item.status==="APPROVED" && <WorkflowForm outgoing id={item.id} version={item.row_version} command="request-signature" label={t.requestSign} locale={locale}/>}
      {canSign && item.status==="PENDING_SIGNATURE" && <WorkflowForm outgoing id={item.id} version={item.row_version} command="sign" signaturePage={signatureOnly ? page : undefined} label={t.depositSigned} locale={locale}><label>{t.signedDocument}<input type="file" name="file" accept="application/pdf" required/></label></WorkflowForm>}
      {userResult.data?.roles.includes("MAIL_OFFICE") && item.status==="SIGNED" && <WorkflowForm outgoing id={item.id} version={item.row_version} command="register" label={t.register} locale={locale}/>}
      {userResult.data?.roles.includes("MAIL_OFFICE") && item.status === "REGISTERED" && (
        <WorkflowForm outgoing id={item.id} version={item.row_version} command="dispatch" label={t.dispatch} locale={locale}>
          <label>
            {t.proof}
            <input name="proof_reference" required maxLength={500} />
          </label>
        </WorkflowForm>
      )}
      {userResult.data?.roles.includes("MAIL_OFFICE") && item.status === "DISPATCHED" && (
        <WorkflowForm outgoing id={item.id} version={item.row_version} command="close" label={t.close} locale={locale} />
      )}
      {userResult.data?.roles.includes("MAIL_OFFICE")
        && item.status === "CLOSED" && item.archive_status !== "ARCHIVED" && (
        <WorkflowForm outgoing id={item.id} version={item.row_version} command="archive" label={t.archive} locale={locale}>
          <label>{t.retention}<input name="retention_rule" required maxLength={200} /></label>
        </WorkflowForm>
      )}
      {query.courrier === item.id && <KeywordEditor id={item.id} version={item.row_version} token={token}
        editable={Boolean(userResult.data?.roles.includes("MAIL_OFFICE") ||
          (canInitiate && ["DRAFT", "RETURNED"].includes(item.status)))}
        returnPath={focusedPath(item.id)} notice={query.keywords} locale={locale} />}
      {query.courrier === item.id && <CorrespondenceLinks id={item.id} version={item.row_version} token={token}
        editable={Boolean(userResult.data?.roles.includes("MAIL_OFFICE") ||
          (canInitiate && ["DRAFT", "RETURNED"].includes(item.status)))}
        returnPath={focusedPath(item.id)} notice={query.links} locale={locale} />}
      {(!focusedId || query.historique) && query.courrier === item.id ? (
        <CorrespondenceHistory id={item.id} token={token} pageParam={query.historique} correspondenceParam="courrier" listQuery={historyQuery} locale={locale} />
      ) : (
        <Link className="secondary-button" href={`?${historyQuery ? historyQuery + "&" : ""}courrier=${encodeURIComponent(item.id)}&historique=1#chronologie`} prefetch={false}>
          {t.history}
        </Link>
      )}
    </details>}</td><td>{item.subject}<small>{item.summary ?? t.noSummary}</small></td><td>{item.current_document_id ? <div className={styles.documentActions}><a href={`/api/documents/${encodeURIComponent(item.current_document_id)}`} target="_blank" rel="noopener noreferrer">{t.showPdf}</a><a href={`/api/documents/${encodeURIComponent(item.current_document_id)}?download=1`}>{t.download}</a></div> : item.content_text ? <div className={styles.documentActions}><a href={`/api/courriers-sortants/${encodeURIComponent(item.id)}/texte`} target="_blank" rel="noopener noreferrer">{t.showText}</a><a href={`/api/courriers-sortants/${encodeURIComponent(item.id)}/texte?download=1`}>{t.download}</a></div> : t.noContent}</td><td>{statusText(item.status, item.archive_status)}</td><td><Link className="secondary-button" href={focusedPath(item.id)} prefetch={false}>{t.moreInfo}</Link></td><td><bdi>{item.official_number ?? t.noNumber}</bdi></td></tr>)}</tbody></table></div></section>}
    {!focusedId && result.state === "ready" && <RegistryPagination path="/sortant"
      filters={{ ...activeFilters, ...languageFilter }} page={page} hasNext={hasNext} empty={!items.length} label={t.pages}
      labels={{ previous: t.previousPage, page: t.page, next: t.nextPage, first: t.firstPage }} />}
  </PortalPage>;
}
