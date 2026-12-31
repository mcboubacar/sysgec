"""Vérifie localement une révocation de rôle sur la liste des candidats.

Réservé à la pile de démonstration : restaure le rôle direct dans un bloc finally.
"""

from __future__ import annotations

import runpy
import subprocess
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
RECIPE = runpy.run_path(str(ROOT / "scripts/recette-sensitive-keycloak.py"))
API = "http://localhost:8000/api/v1"
KEYCLOAK = "http://localhost:8080"
ROLE = "CASE_OFFICER"
USERNAME = "test-officer"
EXTERNAL_REFERENCE = "PIL-CONF-A-H01"


def fixture_ids() -> tuple[str, str]:
    query = (
        "SELECT c.id, c.responsible_unit_id FROM correspondences c "
        "JOIN incoming_details i ON i.correspondence_id=c.id "
        f"WHERE i.external_reference='{EXTERNAL_REFERENCE}' LIMIT 1;"
    )
    result = subprocess.run(
        ["docker", "compose", "exec", "-T", "postgres", "psql", "-U", "sysgec", "-d", "sysgec", "-Atc", query],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip().splitlines()
    if len(result) != 1 or len(result[0].split("|")) != 2:
        raise RuntimeError("Courrier fictif absent ou ambigu")
    correspondence_id, unit_id = result[0].split("|")
    return correspondence_id, unit_id


def eligible_ids(client: httpx.Client, token: str, correspondence_id: str, unit_id: str) -> set[str]:
    response = client.get(
        f"{API}/correspondences/{correspondence_id}/eligible-assignees",
        params={"unit_id": unit_id},
        headers={"Authorization": f"Bearer {token}"},
    )
    response.raise_for_status()
    return {item["id"] for item in response.json()}


def main() -> None:
    correspondence_id, unit_id = fixture_ids()
    with httpx.Client(timeout=20) as client:
        admin = RECIPE["admin_token"](client)
        headers = RECIPE["admin_headers"](admin)
        account = RECIPE["account"](client, admin, USERNAME)
        user_id = account["id"]
        mapping_url = f"{KEYCLOAK}/admin/realms/sysgec/users/{user_id}/role-mappings/realm"
        mappings = client.get(mapping_url, headers=headers)
        mappings.raise_for_status()
        direct_roles = [role for role in mappings.json() if role.get("name") == ROLE]
        if len(direct_roles) != 1:
            raise RuntimeError("Le rôle direct de recette attendu est absent ou ambigu")
        routing_token = RECIPE["identity_token"](client, admin, "test-routing")
        officer_token = RECIPE["identity_token"](client, admin, USERNAME)
        profile = client.get(f"{API}/me", headers={"Authorization": f"Bearer {officer_token}"})
        profile.raise_for_status()
        candidate_id = profile.json()["user_id"]
        before = eligible_ids(client, routing_token, correspondence_id, unit_id)
        if candidate_id not in before:
            raise RuntimeError("Le candidat de recette manque avant révocation")

        revoked = False
        after_revocation = False
        try:
            response = client.request("DELETE", mapping_url, headers=headers, json=direct_roles)
            response.raise_for_status()
            revoked = True
            after_revocation = candidate_id not in eligible_ids(client, routing_token, correspondence_id, unit_id)
            if not after_revocation:
                raise RuntimeError("Le candidat révoqué reste proposé")
        finally:
            if revoked:
                response = client.post(mapping_url, headers=headers, json=direct_roles)
                response.raise_for_status()

        restored = candidate_id in eligible_ids(client, routing_token, correspondence_id, unit_id)
        if not restored:
            raise RuntimeError("Le candidat restauré n'est pas réapparu")
        print(f"candidate_before=True; removed_after_revocation={after_revocation}; restored={restored}")


if __name__ == "__main__":
    main()
