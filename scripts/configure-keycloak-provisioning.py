"""Configure first-login provisioning for a local SYSGEC Keycloak realm."""

from __future__ import annotations

import argparse
import json
import shlex
import subprocess
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
KCADM = "/opt/keycloak/bin/kcadm.sh"
UNIT_ATTRIBUTE = {
    "name": "sysgec_unit_code",
    "displayName": "Code unité SYSGEC",
    "validations": {"pattern": {"pattern": "[A-Z0-9_-]{2,50}"}},
    "permissions": {"view": ["admin"], "edit": ["admin"]},
    "multivalued": False,
}


def compose(*args: str, data: str | None = None) -> str:
    return subprocess.run(
        ["docker", "compose", "exec", "-T", "keycloak", *args],
        cwd=ROOT,
        input=data,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def write_lifecycle_secret(path: Path, secret: str) -> None:
    lines = path.read_text().splitlines() if path.exists() else []
    settings = [
        line for line in lines if not line.startswith("OIDC_LIFECYCLE_CLIENT_SECRET=")
    ]
    settings.append(f"OIDC_LIFECYCLE_CLIENT_SECRET={shlex.quote(secret)}")
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as temporary:
        temporary.write("\n".join(settings) + "\n")
    Path(temporary.name).replace(path)


def configure(realm: str, lifecycle_env: Path | None = None) -> None:
    hostname = urlsplit(compose("printenv", "KC_HOSTNAME").strip()).hostname
    if hostname not in {"localhost", "127.0.0.1", "::1"} or realm == "master":
        raise RuntimeError(
            "Ce script est réservé aux domaines SYSGEC du Keycloak local."
        )
    fixture = json.loads(
        (ROOT / "infrastructure/keycloak/sysgec-realm.json").read_text()
    )
    client = next(
        client
        for client in fixture["clients"]
        if client["clientId"] == "sysgec-frontend"
    )
    mapper = next(
        mapper
        for mapper in client["protocolMappers"]
        if mapper["name"] == "SYSGEC unit code"
    )
    config = compose("mktemp").strip()

    def admin(*args: str, data: dict | None = None) -> str:
        return compose(
            KCADM,
            *args,
            "-r",
            realm,
            "--config",
            config,
            data=json.dumps(data) if data is not None else None,
        )

    try:
        compose(
            "sh",
            "-ec",
            'exec /opt/keycloak/bin/kcadm.sh config credentials --config "$1" '
            '--server http://localhost:8080 --realm master --user "$KC_BOOTSTRAP_ADMIN_USERNAME" '
            '--password "$KC_BOOTSTRAP_ADMIN_PASSWORD"',
            "login",
            config,
        )
        [target] = json.loads(admin("get", "clients", "-q", "clientId=sysgec-frontend"))
        mapper_path = f"clients/{target['id']}/protocol-mappers/models"
        existing = json.loads(admin("get", mapper_path))
        matches = [
            item
            for item in existing
            if item["config"].get("claim.name") == UNIT_ATTRIBUTE["name"]
            or item["name"] == mapper["name"]
        ]
        if len(matches) > 1:
            raise RuntimeError("Plusieurs mappings alimentent le code d’unité SYSGEC.")

        profile = json.loads(admin("get", "users/profile"))
        attributes = profile["attributes"]
        profile["attributes"] = [
            UNIT_ATTRIBUTE if attribute["name"] == UNIT_ATTRIBUTE["name"] else attribute
            for attribute in attributes
        ]
        if not any(
            attribute["name"] == UNIT_ATTRIBUTE["name"] for attribute in attributes
        ):
            profile["attributes"].append(UNIT_ATTRIBUTE)
        admin("update", "users/profile", "-n", "-f", "-", data=profile)
        if matches:
            mapper_id = matches[0]["id"]
            admin(
                "update",
                f"{mapper_path}/{mapper_id}",
                "-n",
                "-f",
                "-",
                data={"id": mapper_id, **mapper},
            )
        else:
            admin("create", mapper_path, "-f", "-", data=mapper)
        if lifecycle_env is not None:
            [api] = json.loads(admin("get", "clients", "-q", "clientId=sysgec-api"))
            api_path = f"clients/{api['id']}"
            if api["bearerOnly"] or not api["serviceAccountsEnabled"]:
                admin(
                    "update",
                    api_path,
                    "-s",
                    "publicClient=false",
                    "-s",
                    "bearerOnly=false",
                    "-s",
                    "serviceAccountsEnabled=true",
                )
            service_account = json.loads(
                admin("get", f"{api_path}/service-account-user")
            )
            admin(
                "add-roles",
                "--uid",
                service_account["id"],
                "--cclientid",
                "realm-management",
                "--rolename",
                "view-users",
            )
            secret = json.loads(admin("get", f"{api_path}/client-secret")).get("value")
            if not secret:
                secret = json.loads(admin("create", f"{api_path}/client-secret", "-o"))[
                    "value"
                ]
            write_lifecycle_secret(lifecycle_env, secret)
        print(f"Provisionnement SYSGEC configuré dans le domaine local {realm}.")
    finally:
        compose("rm", "-f", config)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--realm", default="sysgec", help="Domaine Keycloak local à configurer"
    )
    parser.add_argument(
        "--lifecycle-env",
        type=Path,
        help="Fichier d’environnement local où enregistrer le secret du client de contrôle",
    )
    try:
        args = parser.parse_args()
        configure(args.realm, args.lifecycle_env)
    except (RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as error:
        message = (
            str(error)
            if isinstance(error, RuntimeError)
            else "Configuration Keycloak locale impossible."
        )
        parser.exit(1, f"{message}\n")
