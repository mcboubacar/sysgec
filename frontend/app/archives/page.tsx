import { redirect } from "next/navigation";
import { getArchive } from "../../lib/api";
import { getAccessToken } from "../../lib/session";
import { AccessState, PortalPage } from "../../components/portal-page";

async function addFinalScan(id: string, data: FormData) {
  "use server";

  const anchor = "#archive-" + id;
  const token = await getAccessToken();
  if (!token) redirect("/api/auth/login?returnTo=%2Farchives");

  const file = data.get("scan");
  if (!(file instanceof File) || !file.size) redirect("/archives?scan=invalid" + anchor);
  const upload = new FormData();
  upload.set("file", file);
  const api = process.env.SYSGEC_INTERNAL_API_URL ?? "http://backend:8000";
  const response = await fetch(api + "/api/v1/archive/" + encodeURIComponent(id) + "/document", {
    method: "POST",
    headers: { Authorization: "Bearer " + token },
    body: upload,
  });

  if (response.status === 401) redirect("/api/auth/login?returnTo=%2Farchives");
  const result = response.ok ? "added" : response.status === 423 ? "quarantine" : "failed";
  redirect("/archives?scan=" + result + anchor);
}

export default async function ArchivesPage({ searchParams }: {
  searchParams: Promise<{ scan?: string }>;
}) {
  const result = await getArchive(await getAccessToken());
  const records = result.data ?? [];
  const { scan } = await searchParams;

  return (
    <PortalPage eyebrow="Conservation" title="Archives" intro="Retrouvez les courriers clôturés et leurs règles de conservation.">
      {scan === "added" && <p role="status">Scan ajouté aux archives.</p>}
      {scan === "invalid" && <p role="alert">Sélectionnez le scan au format PDF.</p>}
      {scan === "quarantine" && <p role="alert">Le scan est en quarantaine.</p>}
      {scan === "failed" && <p role="alert">Le scan n’a pas pu être ajouté. Actualisez la fiche et vérifiez le PDF.</p>}
      {result.state === "unauthenticated" ? (
        <AccessState title="Connectez-vous pour ouvrir les archives" message="L’accès est limité aux habilitations d’archives." />
      ) : result.state === "error" ? (
        <section className="empty-state"><h2>Les archives sont indisponibles</h2><p>{result.message}</p></section>
      ) : records.length === 0 ? (
        <section className="empty-state"><h2>Aucune archive</h2><p>Les dossiers archivés apparaîtront ici.</p></section>
      ) : (
        <section className="registry-table">
          <div className="table-toolbar"><h2>{records.length} dossiers archivés</h2></div>
          <div className="table-scroll">
            <table>
              <thead><tr><th>Courrier</th><th>Courriers liés</th><th>Archivé le</th><th>Conservation</th><th>Emplacement</th></tr></thead>
              <tbody>
                {records.map(item => (
                  <tr key={item.correspondence_id} id={`archive-${item.correspondence_id}`}>
                    <td>
                      <strong>{item.reference}</strong>
                      <small>{item.subject}</small>
                      <details>
                        <summary>Consulter le dossier</summary>
                        <p>État {item.status === "CLOSED_WITH_REPLY" ? "Clôturé avec réponse" : item.status === "CLOSED_WITHOUT_REPLY" ? "Classé sans réponse" : "Clôturé"}</p>
                        {item.summary && <p>{item.summary}</p>}
                        {item.final_document_id
                          ? <a href={`/api/archives/${item.correspondence_id}/document`}>Télécharger le document final</a>
                          : <p>Document final indisponible</p>}
                        {item.can_add_final_scan && (
                          <form className="entry-form" action={addFinalScan.bind(null, item.correspondence_id)}>
                            <label>Scan final (PDF)<input type="file" name="scan" accept="application/pdf" required /></label>
                            <button className="primary-button dark">Ajouter le scan</button>
                          </form>
                        )}
                      </details>
                    </td>
                    <td>{item.links.length ? (
                      <ul>
                        {item.links.map(link => (
                          <li key={link.correspondence_id}>
                            <a href={`#archive-${link.correspondence_id}`}>{link.label} {link.reference}</a>
                          </li>
                        ))}
                      </ul>
                    ) : "—"}</td>
                    <td>{new Date(item.archived_at).toLocaleDateString("fr-FR")}</td>
                    <td>{item.retention_rule}</td>
                    <td>{item.physical_location ?? "Numérique"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </PortalPage>
  );
}
