"""Set local-only pilot passwords and save them in a private ignored file."""

from __future__ import annotations

import os
import runpy
import secrets
from datetime import UTC, datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
AUTH = runpy.run_path(str(ROOT / "scripts/recette-sensitive-keycloak.py"))
NAMES = ("pilot-a-low", "pilot-b-high")


def main() -> None:
    if AUTH["docker_env"]("KC_HOSTNAME") != AUTH["KEYCLOAK"]:
        raise RuntimeError("Réservé au Keycloak local")
    destination = ROOT / "backups" / f"pilot-local-credentials-{datetime.now(UTC):%Y%m%dT%H%M%SZ}.txt"
    destination.parent.mkdir(exist_ok=True)
    with httpx.Client(timeout=30) as client:
        admin = AUTH["admin_token"](client)
        accounts = {
            name: AUTH["account"](client, admin, name)["id"] for name in NAMES
        }
        descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            file.write("Comptes de recette SYSGEC locale — supprimer ce fichier après les séances.\n")
            for name, identifier in accounts.items():
                password = secrets.token_urlsafe(24)
                response = client.put(
                    AUTH["KEYCLOAK"] + f"/admin/realms/sysgec/users/{identifier}/reset-password",
                    headers=AUTH["admin_headers"](admin),
                    json={"type": "password", "value": password, "temporary": False},
                )
                if response.status_code != 204:
                    raise RuntimeError(f"Mot de passe non attribué à {name}: HTTP {response.status_code}")
                file.write(f"{name}: {password}\n")
                file.flush()
    print(f"Identifiants de deux comptes pilotes enregistrés dans {destination}")


if __name__ == "__main__":
    main()
