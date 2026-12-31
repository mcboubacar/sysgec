import { cookies } from "next/headers";
import { EncryptJWT, jwtDecrypt } from "jose";

const SESSION_COOKIE = "sysgec_session";
const ID_TOKEN_COOKIE = "sysgec_oidc_logout";
const TRANSACTION_COOKIE = "sysgec_oidc_transaction";

async function secretKey() {
  const secret = process.env.SYSGEC_SESSION_SECRET;
  if (!secret || secret.length < 32) throw new Error("SYSGEC_SESSION_SECRET doit contenir au moins 32 caractères");
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(secret));
  return new Uint8Array(digest);
}

export async function seal(payload: Record<string, string>, lifetimeSeconds: number) {
  const expiresAt = Math.floor(Date.now() / 1000) + lifetimeSeconds;
  return new EncryptJWT(payload)
    .setProtectedHeader({ alg: "dir", enc: "A256GCM" })
    .setIssuedAt()
    .setExpirationTime(expiresAt)
    .encrypt(await secretKey());
}

export async function unseal<T extends Record<string, unknown>>(value: string) {
  const { payload } = await jwtDecrypt<T>(value, await secretKey(), {
    keyManagementAlgorithms: ["dir"],
    contentEncryptionAlgorithms: ["A256GCM"],
  });
  return payload;
}

async function getSessionValue(name: "accessToken" | "idToken", cookieName = SESSION_COOKIE) {
  const value = (await cookies()).get(cookieName)?.value;
  if (!value) return undefined;
  try {
    const payload = await unseal<{ accessToken?: string; idToken?: string }>(value);
    return typeof payload[name] === "string" ? payload[name] : undefined;
  } catch {
    return undefined;
  }
}

export const getAccessToken = () => getSessionValue("accessToken");
export async function getIdToken() {
  return (await getSessionValue("idToken", ID_TOKEN_COOKIE)) ?? getSessionValue("idToken");
}

export async function getTransaction() {
  const value = (await cookies()).get(TRANSACTION_COOKIE)?.value;
  if (!value) return undefined;
  try {
    return await unseal<{ state: string; nonce: string; codeVerifier: string; returnTo: string }>(value);
  } catch {
    return undefined;
  }
}

export const sessionCookieName = SESSION_COOKIE;
export const idTokenCookieName = ID_TOKEN_COOKIE;
export const transactionCookieName = TRANSACTION_COOKIE;
