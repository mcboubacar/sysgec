import Link from "next/link";
import { PortalPage } from "../../../components/portal-page";

const testAccounts = [
  { username: "test-admin", role: "FUNCTIONAL_ADMIN", label: "Administrateur fonctionnel" },
  { username: "test-mail-office", role: "MAIL_OFFICE", label: "Bureau d’ordre" },
];

export default function UsersPage() {
  return <PortalPage eyebrow="Comptes" title="Utilisateurs et rôles" intro="Les identités sont créées dans Keycloak, puis leurs habilitations métier sont utilisées par SYSGEC.">
    <section className="detail-grid">
      <article className="panel admin-detail">
        <p className="eyebrow">Gestion des identités</p>
        <h2>Créer ou modifier un utilisateur</h2>
        <p>Utilisez la console Keycloak institutionnelle pour créer un compte, réinitialiser son mot de passe et lui attribuer les rôles SYSGEC.</p>
        <a className="primary-button" href="http://localhost:8080/admin/master/console/#/sysgec/users" target="_blank" rel="noreferrer">Ouvrir la gestion des utilisateurs</a>
        <p className="form-help">En production, ce lien doit pointer vers la console Keycloak administrée par l’institution.</p>
      </article>
      <article className="panel admin-detail">
        <p className="eyebrow">Changer de compte</p>
        <h2>Se connecter avec un autre utilisateur</h2>
        <p>Déconnectez la session actuelle, puis choisissez un autre compte sur l’écran Keycloak.</p>
        <a className="secondary-button" href="/api/auth/logout">Se déconnecter et changer de compte</a>
      </article>
    </section>
    <section className="panel admin-detail">
      <p className="eyebrow">Comptes de démonstration locaux</p>
      <h2>Comptes disponibles</h2>
      <div className="registry-table table-scroll"><table><thead><tr><th>Identifiant</th><th>Fonction</th><th>Rôle</th></tr></thead><tbody>{testAccounts.map((account) => <tr key={account.username}><td><strong>{account.username}</strong></td><td>{account.label}</td><td><span className="priority-pill normal">{account.role}</span></td></tr>)}</tbody></table></div>
      <p className="form-help">Les mots de passe ne sont jamais affichés dans l’application. Ils sont fournis séparément pour l’environnement local de démonstration.</p>
      <Link className="back-link" href="/administration">← Retour à l’administration</Link>
    </section>
  </PortalPage>;
}
