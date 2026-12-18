import { getNotifications } from "../../lib/api";
import { getAccessToken } from "../../lib/session";
import { AccessState, PortalPage } from "../../components/portal-page";

export default async function NotificationsPage() {
  const result = await getNotifications(await getAccessToken());
  return <PortalPage eyebrow="À ne pas manquer" title="Notifications" intro="Les événements qui concernent vos courriers et vos échéances.">
    {result.state === "unauthenticated" ? <AccessState title="Connectez-vous pour voir vos notifications" message="Les notifications sont personnelles et ne sont jamais partagées entre utilisateurs." /> : result.state === "error" ? <section className="empty-state"><h2>Les notifications sont indisponibles</h2><p>{result.message}</p></section> : (result.data ?? []).length === 0 ? <section className="empty-state"><span className="empty-icon" aria-hidden="true">✓</span><h2>Aucune notification</h2><p>Les nouveaux événements apparaîtront ici.</p></section> : <section className="notice-panel panel"><div className="notice-list">{(result.data ?? []).map((item) => <article className="notice-card" key={item.id}><span className="notice-icon">↗</span><div><strong>{item.title}</strong><p>{item.message}</p><small>{new Date(item.created_at).toLocaleString("fr-FR")}</small></div></article>)}</div></section>}
  </PortalPage>;
}
