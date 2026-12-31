import Link from "next/link";
import { statusLabel } from "../../../lib/registry";
import { getCorrespondence, getCurrentUser, getEligibleAssignees, getUnits } from "../../../lib/api";
import { SensitiveAssignment } from "../../../components/sensitive-assignment";
import { WorkflowForm, WorkflowNotice } from "../../../components/workflow-form";
import { CorrespondenceHistory } from "../../../components/correspondence-history";
import { ContributionResponses } from "../../../components/contribution-responses";
import { KeywordEditor } from "../../../components/keyword-editor";
import { CorrespondenceLinks } from "../../../components/correspondence-links";
import { DocumentOcrStatus } from "../../../components/document-ocr-status";
import { CorrespondenceDocuments } from "../../../components/correspondence-documents";
import { getAccessToken } from "../../../lib/session";
import { arabicStatusLabels } from "../../../lib/search-translations";
import { arabicPriorityLabels } from "../../../lib/register-translations";
import { arabicConfidentialityLabels, incomingDetailTranslations } from "../../../lib/incoming-detail-translations";

export default async function CorrespondencePage({ params, searchParams }: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ lang?: string; error?: string; ok?: string; keywords?: string; links?: string; ocr?: string; piece?: string; pieces?: string | string[]; historique?: string | string[]; contributions?: string | string[] }>;
}) {
  const { id } = await params;
  const query = await searchParams;
  const arabic = query.lang === "ar";
  const t = incomingDetailTranslations[arabic ? "ar" : "fr"];
  const detailPath = `/registre/${encodeURIComponent(id)}${arabic ? "?lang=ar" : ""}`;
  const token = await getAccessToken();
  const [result, me, units] = await Promise.all([getCorrespondence(id,token),getCurrentUser(token),getUnits(token)]);
  const user = me.data;
  const item = result.data;
  const hasScan = Boolean(item?.scan_archived_at && item.scan_document_id);
  const route = user?.roles.includes("ROUTING_AUTHORITY");
  const treat = item?.can_handle;
  const unitById = new Map((units.data ?? []).map(unit => [unit.id, unit]));
  const responsibleUnitName = item?.responsible_unit_id
    ? unitById.get(item.responsible_unit_id)?.name ?? item.responsible_unit_id
    : t.unassigned;
  const routingUnits = (units.data ?? []).filter(unit => {
    const visited = new Set<string>();
    let current: typeof unit | undefined = unit;
    while (current && !visited.has(current.id)) {
      if (current.id === user?.organizational_unit_id) return true;
      visited.add(current.id);
      current = current.parent_id ? unitById.get(current.parent_id) : undefined;
    }
    return false;
  });
  const canReassign = Boolean(route && item && item.archive_status === "ACTIVE" &&
    !item.needs_routing_repair && ["ASSIGNED", "IN_PROGRESS"].includes(item.status));
  const sensitiveAssignment = Boolean(route && item && item.confidentiality !== "NORMAL" &&
    (item.status === "PENDING_ROUTING" || item.needs_routing_repair || canReassign));
  const assigneeResults = sensitiveAssignment
    ? await Promise.all(routingUnits.map(unit => getEligibleAssignees(id, unit.id, token)))
    : [];
  const assignees = Object.fromEntries(routingUnits.map((unit, index) => [unit.id, assigneeResults[index]?.data ?? []]));
  const unavailableUnits = routingUnits.filter((unit, index) => assigneeResults[index]?.state === "error").map(unit => unit.id);
  const locale = arabic ? "ar" as const : "fr" as const;
  const props = {id,version:item?.row_version ?? 1,locale};
  return <main className="registry-page" lang={arabic ? "ar" : "fr"} dir={arabic ? "rtl" : "ltr"}>
    <Link className="back-link" href={arabic ? "/registre?lang=ar" : "/registre"}>{arabic ? "→" : "←"} {t.back}</Link>
    {result.state === "unauthenticated" ? (
      result.status === 403
        ? <section className="empty-state"><h1>{t.denied}</h1><p>{t.deniedMessage}</p></section>
        : <section className="empty-state"><h2>{t.login}</h2><p>{t.loginMessage}</p><a className="secondary-button" href={`/api/auth/login?returnTo=${encodeURIComponent(detailPath)}`}>{t.loginButton}</a></section>
    ) : result.state === "error" ? (
      <section className="empty-state"><h2>{result.status === 404 ? t.notFound : t.unavailable}</h2><p>{result.status === 404 ? t.notFoundMessage : result.message}</p></section>
    ) : <>
      <div className="registry-header"><div><p className="eyebrow">{t.eyebrow}</p><h1><bdi>{result.data!.reference}</bdi></h1><p className="page-intro">{result.data!.subject}</p></div><span className={`priority-pill ${result.data!.priority.toLowerCase()}`}>{arabic ? arabicPriorityLabels[result.data!.priority] ?? result.data!.priority : result.data!.priority}</span></div>
      {arabic && <p className="language-preview" role="status">{t.preview}</p>}
      <section className="detail-grid"><article className="panel"><p className="eyebrow">{t.information}</p><dl><dt>{t.subject}</dt><dd>{result.data!.subject}</dd><dt>{t.status}</dt><dd>{arabic ? arabicStatusLabels[result.data!.status] ?? statusLabel(result.data!.status) : statusLabel(result.data!.status)}</dd><dt>{t.reception}</dt><dd>{new Date(result.data!.received_at).toLocaleString(arabic ? "ar" : "fr-FR")}</dd><dt>{t.confidentiality}</dt><dd>{arabic ? arabicConfidentialityLabels[result.data!.confidentiality] ?? result.data!.confidentiality : result.data!.confidentiality}</dd></dl></article><article className="panel"><p className="eyebrow">{t.summary}</p><p className="detail-copy">{result.data!.summary ?? t.noSummary}</p><p className="eyebrow">{t.unit}</p><p className="detail-copy">{responsibleUnitName}</p></article></section>
      <section className="panel" id="contenu-courrier" aria-label={t.content}>
        <h2>{t.content}</h2>
        {hasScan ? <div className="document-actions">
          <a className="secondary-button" href={`/api/documents/${encodeURIComponent(item!.scan_document_id!)}`} target="_blank" rel="noopener noreferrer">{t.showScan}</a>
          <a className="secondary-button" href={`/api/documents/${encodeURIComponent(item!.scan_document_id!)}?download=1`}>{t.downloadScan}</a>
        </div> : <p>{t.noScan}</p>}
        {hasScan && <div>
          <DocumentOcrStatus documentId={item!.scan_document_id!} token={token}
            canRetry={Boolean(user?.roles.includes("MAIL_OFFICE") || treat)}
            returnPath={detailPath} notice={query.ocr} locale={locale} />
        </div>}
      </section>
      <CorrespondenceDocuments id={id} token={token} excludeId={hasScan ? item!.scan_document_id : undefined}
        pageParam={query.pieces} returnPath={detailPath} notice={query.piece} locale={locale}
        canUpload={Boolean(item?.archive_status === "ACTIVE" && (
          (user?.roles.includes("MAIL_OFFICE") && ["REGISTERED", "PENDING_ROUTING", "ASSIGNED", "IN_PROGRESS", "PENDING_CONTRIBUTION", "PENDING_REPLY"].includes(item.status)) ||
          (treat && ["ASSIGNED", "IN_PROGRESS", "PENDING_CONTRIBUTION", "PENDING_REPLY"].includes(item.status))
        ))} />
      <KeywordEditor id={id} version={result.data!.row_version ?? 1} token={token} editable={Boolean(user?.roles.includes("MAIL_OFFICE"))}
        returnPath={detailPath} notice={query.keywords} locale={locale} />
      <CorrespondenceLinks id={id} version={result.data!.row_version ?? 1} token={token} editable={Boolean(user?.roles.includes("MAIL_OFFICE"))}
        returnPath={detailPath} notice={query.links} locale={locale} />
      {user?.roles.includes("MAIL_OFFICE") && item && ["CLOSED_WITH_REPLY", "CLOSED_WITHOUT_REPLY", "CLOSED"].includes(item.status) && (
        <Link className="primary-button dark" href={`/registre/nouveau?suivi_de=${encodeURIComponent(id)}${arabic ? "&lang=ar" : ""}`}>{t.followUpNew}</Link>
      )}
      {item?.linked_reply_numbers?.length ? (
        <section className="panel" aria-label={t.linkedReplies}>
          <h2>{t.linkedReplies}</h2>
          <ul>
            {item.linked_reply_numbers.map(number => <li key={number}>{number}</li>)}
          </ul>
        </section>
      ) : null}
      {item?.can_read_contributions && (
        <ContributionResponses id={id} token={token} pageParam={query.contributions} listQuery={arabic ? "lang=ar" : undefined} locale={locale} />
      )}
      <WorkflowNotice error={query.error} ok={query.ok} locale={locale}/>
      {item?.can_create_reply && (
        <Link className="primary-button dark" href={`/sortant/nouveau?repondre_a=${encodeURIComponent(id)}${arabic ? "&lang=ar" : ""}`}>{t.reply}</Link>
      )}
      {user?.access.archives && item?.archive_status === "ARCHIVED" && <Link href="/archives">{t.archives}</Link>}
      {user?.roles.includes("MAIL_OFFICE")
        && item && ["CLOSED_WITH_REPLY", "CLOSED_WITHOUT_REPLY", "CLOSED"].includes(item.status)
        && item.archive_status !== "ARCHIVED" && (
        <WorkflowForm {...props} command="archive" label={t.archive}>
          {item.archive_status === "REOPENED" && <p>{t.reopened}</p>}
          {hasScan && item.archive_status !== "REOPENED" && <p>{t.keptScan}</p>}
          {!hasScan && <label>{t.missingReason}
            <textarea name="missing_document_reason" required={item.archive_status !== "REOPENED"} maxLength={500} />
          </label>}
          <label>{t.retention}<input name="retention_rule" required maxLength={200} /></label>
        </WorkflowForm>
      )}
      {treat && item?.status === "PENDING_REPLY" && (
        <WorkflowForm {...props} command="attach-reply" label={t.attachReply}>
          <label>
            {t.replyNumber}
            <input name="official_number" required maxLength={100} />
          </label>
        </WorkflowForm>
      )}
      {user?.roles.includes("MAIL_OFFICE") && item?.status === "REGISTERED" && !hasScan && (
        <WorkflowForm {...props} command="scan-archive" label={t.scanArchive}>
          <label>{t.scanFile}<input name="file" type="file" accept="application/pdf" required /></label>
        </WorkflowForm>
      )}
      {user?.roles.includes("MAIL_OFFICE") && item?.status === "REGISTERED" && hasScan && <WorkflowForm {...props} command="submit-routing" label={t.submitRouting}/>}
      {route && (item?.status === "PENDING_ROUTING" || item?.needs_routing_repair) && <WorkflowForm {...props} command="assign" label={item.needs_routing_repair ? t.repair : t.assign}>
        {item.needs_routing_repair && <p>{t.repairMessage}</p>}
        {sensitiveAssignment ? <SensitiveAssignment units={routingUnits} candidates={assignees} unavailableUnits={unavailableUnits} locale={locale} />
          : <label>{t.destination}<select required name="organizational_unit_id" defaultValue=""><option value="">{t.chooseUnit}</option>{routingUnits.map(u=><option key={u.id} value={u.id}>{u.name}</option>)}</select></label>}
        {!item.needs_routing_repair && <p>{t.copyMessage}</p>}
        <label>{t.purpose}<select name="purpose"><option value="ACTION">{t.actionPurpose}</option>{!item.needs_routing_repair && <option value="INFORMATION">{t.infoPurpose}</option>}</select></label>
      </WorkflowForm>}
      {canReassign && <WorkflowForm {...props} command="reassign" label={t.reassign}>
        <p>{t.reassignMessage}</p>
        {sensitiveAssignment ? <SensitiveAssignment units={routingUnits} candidates={assignees} unavailableUnits={unavailableUnits} locale={locale} />
          : <label>{t.newUnit}<select required name="organizational_unit_id" defaultValue="">
            <option value="">{t.chooseUnit}</option>
            {routingUnits.map(unit => <option key={unit.id} value={unit.id}>{unit.name}</option>)}
          </select></label>}
      </WorkflowForm>}
      {user?.roles.includes("MAIL_OFFICE") && item?.status === "PENDING_REPLY" && !!item.closing_reply_numbers?.length && (
        <WorkflowForm {...props} command="close-with-reply" label={t.closeWithReply}>
          <label>
            {t.sentReply}
            <select name="official_number" required defaultValue="">
              <option value="">{t.chooseReply}</option>
              {item.closing_reply_numbers.map(number => <option key={number}>{number}</option>)}
            </select>
          </label>
        </WorkflowForm>
      )}
      {treat && item?.status === "ASSIGNED" && <WorkflowForm {...props} command="start" label={t.start}/>}
      {treat && item?.status === "IN_PROGRESS" && <WorkflowForm {...props} command="close-without-reply" label={t.closeWithoutReply}><label>{t.reason}<textarea name="reason" required/></label></WorkflowForm>}
      {treat && item?.status === "IN_PROGRESS" && item.confidentiality === "NORMAL" && (
        <section className="panel notice-panel" aria-labelledby="request-contribution-title">
          <h2 id="request-contribution-title">{t.contribution}</h2>
          {units.data?.length ? (
            <WorkflowForm {...props} command="request-contribution" label={t.sendRequest}>
              <label>
                {t.contributingUnit}
                <select name="target_unit_id" defaultValue="" required>
                  <option value="">{t.chooseContributingUnit}</option>
                  {[...units.data].sort((a, b) => a.name.localeCompare(b.name, arabic ? "ar" : "fr")).map((unit) => (
                    <option key={unit.id} value={unit.id}>{unit.name} ({unit.code})</option>
                  ))}
                </select>
              </label>
              <label>{t.requestText}<textarea name="request_text" rows={4} maxLength={10000} required /></label>
              <label>{t.dueDate}<input name="due_date" type="date" /></label>
            </WorkflowForm>
          ) : (
            <p>{units.state === "ready" ? t.noContributingUnit : t.unitsUnavailable}</p>
          )}
        </section>
      )}
      <CorrespondenceHistory id={id} token={token} pageParam={query.historique} listQuery={arabic ? "lang=ar" : undefined} locale={locale} />
    </>}
  </main>;
}
