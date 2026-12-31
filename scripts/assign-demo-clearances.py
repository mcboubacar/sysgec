"""Grant clearance only to the five existing local workflow demo accounts."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KCADM = "/opt/keycloak/bin/kcadm.sh"
USERS = (
    "test-mail-office",
    "test-routing",
    "test-officer",
    "test-approver",
    "test-signatory",
)
ROLE = "CLEARANCE_HIGHLY_CONFIDENTIAL"


def compose(*args: str) -> str:
    return subprocess.run(
        ["docker", "compose", "exec", "-T", "keycloak", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path)
    args = parser.parse_args()
    if compose("printenv", "KC_HOSTNAME").strip() != "http://localhost:8080":
        raise RuntimeError("Réservé au Keycloak de développement local")
    config = compose("mktemp").strip()

    def admin(*parts: str) -> str:
        return compose(KCADM, *parts, "-r", "sysgec", "--config", config)

    try:
        compose(
            "sh", "-ec",
            'exec /opt/keycloak/bin/kcadm.sh config credentials --config "$1" '
            '--server http://localhost:8080 --realm master --user "$KC_BOOTSTRAP_ADMIN_USERNAME" '
            '--password "$KC_BOOTSTRAP_ADMIN_PASSWORD"',
            "login", config,
        )
        baseline: dict[str, list[str]] = {}
        ids: dict[str, str] = {}
        for username in USERS:
            matches = json.loads(admin("get", "users", "-q", f"username={username}", "-q", "exact=true"))
            if len(matches) != 1 or matches[0].get("email") != f"{username}@sysgec.test" or not matches[0].get("enabled"):
                raise RuntimeError(f"Compte de démonstration indisponible : {username}")
            identifier = matches[0]["id"]
            ids[username] = identifier
            roles = json.loads(admin("get", f"users/{identifier}/role-mappings/realm"))
            baseline[username] = sorted(role["name"] for role in roles)
            business_role = {
                "test-mail-office": "MAIL_OFFICE",
                "test-routing": "ROUTING_AUTHORITY",
                "test-officer": "CASE_OFFICER",
                "test-approver": "APPROVER",
                "test-signatory": "SIGNATORY",
            }[username]
            if business_role not in baseline[username]:
                raise RuntimeError(f"Rôle métier inattendu : {username}")
        args.baseline.write_text(json.dumps(baseline, indent=2) + "\n")
        args.baseline.chmod(0o600)
        for username in USERS:
            if ROLE not in baseline[username]:
                admin("add-roles", "--uid", ids[username], "--rolename", ROLE)
            roles = json.loads(admin("get", f"users/{ids[username]}/role-mappings/realm"))
            if ROLE not in {role["name"] for role in roles}:
                raise RuntimeError(f"Attribution non confirmée : {username}")
            print(f"Habilitation confirmée : {username} ({ROLE})")
    finally:
        compose("rm", "-f", config)


if __name__ == "__main__":
    main()
