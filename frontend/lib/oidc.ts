import {
  ClientSecretBasic,
  None,
  discovery,
  type Configuration,
} from "openid-client";

export const oidcIssuer = process.env.SYSGEC_OIDC_ISSUER ?? "http://keycloak:8080/realms/sysgec";
export const oidcClientId = process.env.SYSGEC_OIDC_CLIENT_ID ?? "sysgec-frontend";
export const oidcRedirectUri = process.env.SYSGEC_OIDC_REDIRECT_URI ?? "http://localhost:3000/api/auth/callback";

let configuration: Promise<Configuration> | undefined;

export function getOidcConfiguration() {
  const pending = discovery(
    new URL(oidcIssuer),
    oidcClientId,
    undefined,
    process.env.SYSGEC_OIDC_CLIENT_SECRET
      ? ClientSecretBasic(process.env.SYSGEC_OIDC_CLIENT_SECRET)
      : None(),
  );
  configuration ??= pending.catch((error: unknown) => {
    configuration = undefined;
    throw error;
  });
  return configuration;
}
