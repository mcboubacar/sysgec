"""Add the three clearance roles to an existing local SYSGEC Keycloak realm.

No role is assigned to a user. The imported realm JSON already covers fresh realms.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
KCADM = "/opt/keycloak/bin/kcadm.sh"
ROLES = {
    "CLEARANCE_RESTRICTED": "Habilitation restreinte",
    "CLEARANCE_CONFIDENTIAL": "Habilitation confidentielle",
    "CLEARANCE_HIGHLY_CONFIDENTIAL": "Habilitation hautement confidentielle",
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, help="Fichier local des noms de rôles préexistants")
    args = parser.parse_args()
    hostname = urlsplit(compose("printenv", "KC_HOSTNAME").strip()).hostname
    if hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise RuntimeError("Ce script est réservé au Keycloak local.")
    fixture = json.loads((ROOT / "infrastructure/keycloak/sysgec-realm.json").read_text())
    realm = fixture["realm"]
    if realm != "sysgec":
        raise RuntimeError("Domaine Keycloak inattendu")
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
            "sh", "-ec",
            'exec /opt/keycloak/bin/kcadm.sh config credentials --config "$1" '
            '--server http://localhost:8080 --realm master --user "$KC_BOOTSTRAP_ADMIN_USERNAME" '
            '--password "$KC_BOOTSTRAP_ADMIN_PASSWORD"',
            "login", config,
        )
        existing = {role["name"] for role in json.loads(admin("get", "roles"))}
        if args.baseline:
            args.baseline.write_text(json.dumps(sorted(existing), indent=2) + "\n")
        for name, description in ROLES.items():
            if name not in existing:
                admin("create", "roles", "-f", "-", data={"name": name, "description": description})
                print(f"Rôle créé : {name}")
            else:
                print(f"Rôle existant : {name}")
    finally:
        compose("rm", "-f", config)


if __name__ == "__main__":
    main()
