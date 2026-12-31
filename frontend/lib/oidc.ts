import {
  ClientSecretBasic,
  None,
  allowInsecureRequests,
  customFetch,
  discovery,
  type CustomFetch,
  type Configuration,
} from "openid-client";

// The Docker frontend overrides this with the service name. The localhost
// fallback keeps `npm run dev` usable directly from the host machine.
export const oidcIssuer = process.env.SYSGEC_OIDC_ISSUER ?? "http://localhost:8080/realms/sysgec";
export const oidcClientId = process.env.SYSGEC_OIDC_CLIENT_ID ?? "sysgec-frontend";
export const oidcRedirectUri = process.env.SYSGEC_OIDC_REDIRECT_URI ?? "http://localhost:3000/api/auth/callback";
export const oidcBrowserOrigin = process.env.SYSGEC_OIDC_BROWSER_ORIGIN;
const oidcDiscoveryUrl = process.env.SYSGEC_OIDC_DISCOVERY_URL ?? `${oidcIssuer}/.well-known/openid-configuration`;
const oidcInternalHost = process.env.SYSGEC_OIDC_INTERNAL_HOST;

const internalFetch: CustomFetch = async (url, options) => {
  if (!oidcInternalHost) return fetch(url, options as RequestInit);
  const target = new URL(url);
  if (target.hostname === "localhost") target.hostname = oidcInternalHost;
  return fetch(target, options as RequestInit);
};

let configuration: Promise<Configuration> | undefined;

export function getOidcConfiguration() {
  if (configuration) return configuration;
  const issuer = new URL(oidcDiscoveryUrl);
  const pending = discovery(
    issuer,
    oidcClientId,
    undefined,
    process.env.SYSGEC_OIDC_CLIENT_SECRET
      ? ClientSecretBasic(process.env.SYSGEC_OIDC_CLIENT_SECRET)
      : None(),
    issuer.protocol === "http:" && process.env.NODE_ENV !== "production"
      ? { execute: [allowInsecureRequests], [customFetch]: internalFetch }
      : { [customFetch]: internalFetch },
  );
  configuration = pending.catch((error: unknown) => {
    configuration = undefined;
    throw error;
  });
  return configuration;
}

export function keycloakConsole(section: "users" | "roles") {
  const issuer = new URL(oidcIssuer);
  const realmPath = issuer.pathname.split("/realms/");
  const realm = realmPath[1]?.replace(/\/$/, "") || "sysgec";
  const adminRealm = process.env.SYSGEC_KEYCLOAK_ADMIN_REALM || realm;
  const consoleUrl = new URL(
    `${realmPath[0]}/admin/${encodeURIComponent(adminRealm)}/console/`,
    oidcBrowserOrigin ?? issuer.origin,
  );
  consoleUrl.hash = `/${realm}/${section}`;
  return consoleUrl.href;
}
