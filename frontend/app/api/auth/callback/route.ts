import { authorizationCodeGrant } from "openid-client";
import { NextResponse } from "next/server";
import { getOidcConfiguration, oidcRedirectUri } from "../../../../lib/oidc";
import { getTransaction, idTokenCookieName, seal, sessionCookieName, transactionCookieName } from "../../../../lib/session";

export const runtime = "nodejs";

export async function GET(request: Request) {
  const transaction = await getTransaction();
  const url = new URL(oidcRedirectUri);
  url.search = new URL(request.url).search;
  if (!transaction || url.searchParams.get("state") !== transaction.state || !url.searchParams.get("code")) {
    return NextResponse.json({ detail: "Transaction OIDC invalide ou expirée." }, { status: 400 });
  }
  try {
    const tokens = await authorizationCodeGrant(await getOidcConfiguration(), url, {
      pkceCodeVerifier: transaction.codeVerifier,
      expectedState: transaction.state,
      expectedNonce: transaction.nonce,
      idTokenExpected: true,
    });
    if (!tokens.access_token) return NextResponse.json({ detail: "Jeton d’accès absent." }, { status: 502 });
    const response = NextResponse.redirect(new URL(transaction.returnTo, oidcRedirectUri));
    const options = {
      httpOnly: true,
      secure: process.env.NODE_ENV === "production",
      sameSite: "lax" as const,
      maxAge: 3600,
      path: "/",
    };
    response.cookies.set(sessionCookieName, await seal({ accessToken: tokens.access_token }, 3600), options);
    if (typeof tokens.id_token === "string") {
      response.cookies.set(idTokenCookieName, await seal({ idToken: tokens.id_token }, 3600), options);
    } else {
      response.cookies.delete(idTokenCookieName);
    }
    response.cookies.delete(transactionCookieName);
    return response;
  } catch {
    return NextResponse.json({ detail: "Échec de la validation OIDC." }, { status: 401 });
  }
}
