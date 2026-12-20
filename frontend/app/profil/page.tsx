import Link from "next/link";
import { getCurrentUser } from "../../lib/api";
import { getAccessToken } from "../../lib/session";

export default async function ProfilePage() {
  const result = await getCurrentUser(await getAccessToken());
  return <main className="registry-page"><Link className="back-link" href="/">← Tableau de bord</Link><div className="registry-header"><div><p className="eyebrow">Compte</p><h1>Mon profil</h1><p className="page-intro">Vos informations et vos habilitations dans SYSGEC.</p></div></div>
    {result.state === "unauthenticated" ? <section className="empty-state"><h2>Connectez-vous pour voir votre profil</h2><p>Votre profil est fourni par l’identité institutionnelle.</p><a className="secondary-button" href="/api/auth/login">Se connecter</a></section> : result.state === "error" ? <section className="empty-state"><h2>Le profil est indisponible</h2><p>{result.message}</p></section> : <><section className="detail-grid"><article className="panel"><p className="eyebrow">Identité</p><dl><dt>Nom</dt><dd>{result.data!.display_name}</dd><dt>Adresse électronique</dt><dd>{result.data!.email}</dd><dt>Identifiant</dt><dd>{result.data!.subject}</dd></dl></article><article className="panel"><p className="eyebrow">Rôles</p><ul className="role-list">{result.data!.roles.map((role) => <li key={role}>{role}</li>)}</ul></article></section><a className="secondary-button" href="/api/auth/logout">Se déconnecter et changer de compte</a></>}
  </main>;
}
