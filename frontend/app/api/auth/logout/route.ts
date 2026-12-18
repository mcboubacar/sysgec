import { NextResponse } from "next/server";
import { getIdToken, sessionCookieName, transactionCookieName } from "../../../../lib/session";

export async function GET() {
  const issuer = process.env.SYSGEC_OIDC_ISSUER ?? "http://localhost:8080/realms/sysgec";
  const logoutUrl = new URL(`${issuer}/protocol/openid-connect/logout`);
  logoutUrl.searchParams.set("client_id", process.env.SYSGEC_OIDC_CLIENT_ID ?? "sysgec-frontend");
  logoutUrl.searchParams.set("post_logout_redirect_uri", "http://localhost:3000/connexion");
  const idToken = await getIdToken();
  if (idToken) logoutUrl.searchParams.set("id_token_hint", idToken);
  const response = NextResponse.redirect(logoutUrl);
  response.headers.set("Cache-Control", "no-store, max-age=0");
  response.cookies.delete(sessionCookieName);
  response.cookies.delete(transactionCookieName);
  return response;
}
