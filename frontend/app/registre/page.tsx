import { getIncoming } from "../../lib/api";
import { getAccessToken } from "../../lib/session";
import Link from "next/link";

export default async function RegisterPage() {
  const result = await getIncoming(await getAccessToken());
  const accessMessage = result.state === "unauthenticated"
    ? { title: "Connectez-vous pour ouvrir le registre", description: "Le registre applique les rôles et le périmètre organisationnel de votre session." }
    : result.state === "error"
      ? { title: "Le registre n’est pas disponible", description: result.message }
      : null;

  return (
    <main className="registry-page">
      <div className="registry-header">
        <div>
          <Link className="back-link" href="/">← Tableau de bord</Link>
          <p className="eyebrow">Courrier arrivé</p>
          <h1>Courrier entrant</h1>
          <p className="page-intro">Consultez les courriers reçus dans le périmètre qui vous est attribué.</p>
        </div>
        <Link className="primary-button" href="/registre/nouveau">Enregistrer un courrier</Link>
      </div>

      {result.state !== "ready" ? (
        <section className="empty-state" aria-live="polite">
          <span className="empty-icon" aria-hidden="true">⌁</span>
          <h2>{accessMessage?.title}</h2>
          <p>{accessMessage?.description}</p>
          {result.state === "unauthenticated" && <a className="secondary-button" href="/api/auth/login?returnTo=/registre">Se connecter</a>}
        </section>
      ) : result.items.length === 0 ? (
        <section className="empty-state" aria-live="polite">
          <span className="empty-icon" aria-hidden="true">✓</span>
          <h2>Aucun courrier à afficher</h2>
          <p>Les nouveaux courriers apparaîtront ici après leur enregistrement.</p>
        </section>
      ) : (
        <section className="registry-table" aria-labelledby="registry-title">
          <div className="table-toolbar"><h2 id="registry-title">{result.items.length} courriers</h2><button className="filter-button" type="button">Filtrer</button></div>
          <div className="table-scroll"><table><thead><tr><th>Référence</th><th>Objet</th><th>Réception</th><th>Priorité</th><th>État</th></tr></thead><tbody>{result.items.map((item) => <tr key={item.id}><td><Link href={`/registre/${item.id}`}><strong>{item.reference}</strong></Link></td><td>{item.subject}<small>{item.summary ?? "Sans résumé"}</small></td><td>{new Date(item.received_at).toLocaleDateString("fr-FR")}</td><td><span className={`priority-pill ${item.priority.toLowerCase()}`}>{item.priority}</span></td><td>{item.status}</td></tr>)}</tbody></table></div>
        </section>
      )}
    </main>
  );
}
