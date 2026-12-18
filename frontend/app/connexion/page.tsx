import Image from "next/image";
import { redirect } from "next/navigation";
import { getCurrentUser } from "../../lib/api";
import { getAccessToken } from "../../lib/session";

export const dynamic = "force-dynamic";

export default async function LoginPage() {
  const user = await getCurrentUser(await getAccessToken());
  if (user.state === "ready") redirect("/");

  return (
    <main className="login-page">
      <section className="login-card" aria-labelledby="login-title">
        <Image src="/MCB_logo.png" alt="MCB — Building The Digital Future" width={290} height={97} priority />
        <p className="eyebrow">Espace institutionnel</p>
        <h1 id="login-title">Connexion à SYSGEC</h1>
        <p>Utilisez votre compte institutionnel pour accéder à votre tableau de bord et aux courriers autorisés.</p>
        <a className="primary-button dark login-button" href="/api/auth/login?returnTo=/">Se connecter</a>
        <small>Vous serez redirigé vers la page sécurisée de connexion de l’institution.</small>
      </section>
    </main>
  );
}
