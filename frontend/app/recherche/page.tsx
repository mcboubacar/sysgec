import Link from "next/link";
import { searchCorrespondences } from "../../lib/api";
import { getAccessToken } from "../../lib/session";

export default async function SearchPage({ searchParams }: { searchParams: Promise<{ q?: string }> }) {
  const { q = "" } = await searchParams;
  const result = q.length >= 2 ? await searchCorrespondences(q, await getAccessToken()) : null;
  return <main className="registry-page"><Link className="back-link" href="/">← Tableau de bord</Link><div className="registry-header"><div><p className="eyebrow">Recherche</p><h1>Rechercher un courrier</h1><p className="page-intro">Recherchez par référence, objet ou contenu indexé.</p></div></div>
    <form className="search-form" method="get"><label htmlFor="q">Mot ou référence</label><div><input id="q" name="q" defaultValue={q} minLength={2} required /><button className="primary-button" type="submit">Rechercher</button></div></form>
    {!q ? <section className="empty-state"><h2>Saisissez une recherche</h2><p>Utilisez au moins deux caractères.</p></section> : result?.state === "unauthenticated" ? <section className="empty-state"><h2>Connectez-vous pour rechercher</h2><p>La recherche respecte les droits de votre session.</p><a className="secondary-button" href="/api/auth/login">Se connecter</a></section> : result?.state === "error" ? <section className="empty-state"><h2>La recherche est indisponible</h2><p>{result.message}</p></section> : (result?.data ?? []).length === 0 ? <section className="empty-state"><h2>Aucun résultat</h2><p>Aucun courrier ne correspond à « {q} ».</p></section> : <section className="registry-table"><div className="table-toolbar"><h2>{result?.data?.length} résultats</h2></div><div className="table-scroll"><table><thead><tr><th>Référence</th><th>Objet</th><th>Type</th><th>État</th></tr></thead><tbody>{result?.data?.map((item) => <tr key={item.correspondence_id}><td><Link href={`/registre/${item.correspondence_id}`}><strong>{item.reference}</strong></Link></td><td>{item.subject}<small>{item.snippet ?? ""}</small></td><td>{item.correspondence_type}</td><td>{item.status}</td></tr>)}</tbody></table></div></section>}
  </main>;
}
