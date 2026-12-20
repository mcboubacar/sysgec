import { authorizationCodeGrant } from "openid-client";
import { NextResponse } from "next/server";
import { getOidcConfiguration, oidcRedirectUri } from "../../../../lib/oidc";
import { getTransaction, seal, sessionCookieName, transactionCookieName } from "../../../../lib/session";

export const runtime = "nodejs";

export async function GET(request: Request) {
  const transaction = await getTransaction();
  const url = new URL(request.url);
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
    const session = { accessToken: tokens.access_token } as Record<string, string>;
    if (typeof tokens.id_token === "string") session.idToken = tokens.id_token;
    response.cookies.set(sessionCookieName, await seal(session, 3600), {
      httpOnly: true,
      secure: process.env.NODE_ENV === "production",
      sameSite: "lax",
      maxAge: 3600,
      path: "/",
    });
    response.cookies.delete(transactionCookieName);
    return response;
  } catch {
    return NextResponse.json({ detail: "Échec de la validation OIDC." }, { status: 401 });
  }
}
