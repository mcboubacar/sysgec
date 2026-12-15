import { buildAuthorizationUrl, calculatePKCECodeChallenge, randomNonce, randomPKCECodeVerifier } from "openid-client";
import { NextResponse } from "next/server";
import { getOidcConfiguration, oidcRedirectUri } from "../../../../lib/oidc";
import { seal, transactionCookieName } from "../../../../lib/session";

export const runtime = "nodejs";

export async function GET() {
  try {
    const configuration = await getOidcConfiguration();
    const codeVerifier = randomPKCECodeVerifier();
    const codeChallenge = await calculatePKCECodeChallenge(codeVerifier);
    const state = randomNonce();
    const nonce = randomNonce();
    const authorizationUrl = buildAuthorizationUrl(configuration, {
      redirect_uri: oidcRedirectUri,
      response_type: "code",
      scope: "openid profile email",
      code_challenge: codeChallenge,
      code_challenge_method: "S256",
      state,
      nonce,
    });
    const response = NextResponse.redirect(authorizationUrl);
    response.cookies.set(transactionCookieName, await seal({ state, nonce, codeVerifier, returnTo: "/" }, 600), {
      httpOnly: true,
      secure: process.env.NODE_ENV === "production",
      sameSite: "lax",
      maxAge: 600,
      path: "/",
    });
    return response;
  } catch {
    return NextResponse.json({ detail: "OIDC n’est pas configuré." }, { status: 503 });
  }
}
