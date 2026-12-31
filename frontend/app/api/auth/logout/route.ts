import { NextResponse } from "next/server";
import { oidcClientId, oidcIssuer, oidcRedirectUri } from "../../../../lib/oidc";
import { getIdToken, idTokenCookieName, sessionCookieName, transactionCookieName } from "../../../../lib/session";

export async function GET() {
  const logoutUrl = new URL(`${oidcIssuer}/protocol/openid-connect/logout`);
  logoutUrl.searchParams.set("client_id", oidcClientId);
  logoutUrl.searchParams.set("post_logout_redirect_uri", new URL("/connexion", oidcRedirectUri).href);
  const idToken = await getIdToken();
  if (idToken) logoutUrl.searchParams.set("id_token_hint", idToken);
  const response = NextResponse.redirect(logoutUrl);
  response.headers.set("Cache-Control", "no-store, max-age=0");
  response.cookies.delete(sessionCookieName);
  response.cookies.delete(idTokenCookieName);
  response.cookies.delete(transactionCookieName);
  return response;
}
