"""Load the synthetic pilot manifests into the existing local SYSGEC stack.

Only localhost is accepted. The loader uses business API commands, never SQL,
and resumes from the external references if a previous run was interrupted.
Two passwordless Keycloak identities are reserved for authorization checks.
"""

from __future__ import annotations

import argparse
import csv
import json
import runpy
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
API = "http://localhost:8000/api/v1"
KEYCLOAK = "http://localhost:8080"
FIXTURES = ROOT / "docs/fixtures"
AUTH = runpy.run_path(str(ROOT / "scripts/recette-sensitive-keycloak.py"))


def rows() -> list[dict[str, str]]:
    result = []
    for filename, folder in (
        ("search-pilot-manifest.csv", "search"),
        ("confidentiality-pilot-manifest.csv", "confidentiality"),
    ):
        with (FIXTURES / filename).open(newline="", encoding="utf-8") as stream:
            result.extend({**row, "folder": folder} for row in csv.DictReader(stream))
    references = [row["external_reference"] for row in result]
    if len(result) != 29 or len(set(references)) != 29:
        raise RuntimeError("Manifeste pilote incomplet ou références en doublon")
    for row in result:
        pdf = FIXTURES / "generated" / row["folder"] / f"{row['external_reference']}.pdf"
        if not row["document_term"]:
            pdf = FIXTURES / "generated/PIL-GENERIC-SCAN.pdf"
        if not pdf.is_file():
            raise RuntimeError(f"PDF manquant pour {row['external_reference']}")
        row["pdf"] = str(pdf)
    return result


def call(
    client: httpx.Client,
    token: str,
    method: str,
    path: str,
    expected: int = 200,
    **kwargs,
) -> httpx.Response:
    response = client.request(
        method, API + path, headers={"Authorization": f"Bearer {token}"}, **kwargs
    )
    if response.status_code != expected:
        raise RuntimeError(f"{method} {path}: HTTP {response.status_code}, attendu {expected}")
    return response


def pilot_account(client: httpx.Client, admin: str, username: str, unit: str, clearance: str) -> None:
    lookup = client.get(
        KEYCLOAK + "/admin/realms/sysgec/users",
        params={"username": username, "exact": "true"},
        headers=AUTH["admin_headers"](admin),
    )
    lookup.raise_for_status()
    matches = [item for item in lookup.json() if item.get("username") == username]
    if len(matches) > 1:
        raise RuntimeError(f"Compte pilote ambigu : {username}")
    if not matches:
        created = client.post(
            KEYCLOAK + "/admin/realms/sysgec/users",
            headers=AUTH["admin_headers"](admin),
            json={
                "username": username,
                "email": f"{username}@sysgec.test",
                "enabled": True,
                "emailVerified": True,
                "firstName": "Pilote",
                "lastName": unit,
                "requiredActions": [],
                "attributes": {"sysgec_unit_code": [unit]},
            },
        )
        if created.status_code != 201:
            raise RuntimeError(f"Création du compte {username}: HTTP {created.status_code}")
        identifier = created.headers["location"].rstrip("/").split("/")[-1]
        roles = []
        for name in ("CASE_OFFICER", clearance):
            response = client.get(
                KEYCLOAK + f"/admin/realms/sysgec/roles/{name}",
                headers=AUTH["admin_headers"](admin),
            )
            response.raise_for_status()
            roles.append(response.json())
        granted = client.post(
            KEYCLOAK + f"/admin/realms/sysgec/users/{identifier}/role-mappings/realm",
            headers=AUTH["admin_headers"](admin),
            json=roles,
        )
        if granted.status_code != 204:
            raise RuntimeError(f"Rôles du compte {username}: HTTP {granted.status_code}")


def existing(client: httpx.Client, mail_token: str, external_reference: str) -> dict | None:
    results = call(
        client, mail_token, "GET", "/search", params={"external_reference": external_reference}
    ).json()
    matches = []
    for item in results:
        record = call(
            client, mail_token, "GET", f"/correspondences/{item['correspondence_id']}"
        ).json()
        if record["external_reference"] == external_reference:
            matches.append(record)
    if len(matches) > 1:
        raise RuntimeError(f"Référence pilote dupliquée : {external_reference}")
    return matches[0] if matches else None


def main() -> None:
    manifest = rows()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--refresh-document", choices=[row["external_reference"] for row in manifest],
        help="Déposer une nouvelle version PDF pour une seule fiche déjà chargée",
    )
    args = parser.parse_args()
    if AUTH["docker_env"]("KC_HOSTNAME") != KEYCLOAK:
        raise RuntimeError("Chargement réservé à la pile Keycloak locale")
    report = {"instance": "localhost", "started_at": datetime.now(UTC).isoformat(), "cases": {}}
    with httpx.Client(timeout=60) as client:
        ready = client.get("http://localhost:8000/ready")
        if ready.status_code != 200:
            raise RuntimeError(f"Backend local non prêt : HTTP {ready.status_code}")
        admin = AUTH["admin_token"](client)
        pilot_account(client, admin, "pilot-a-low", "DAF", "CLEARANCE_RESTRICTED")
        pilot_account(client, admin, "pilot-b-high", "DG", "CLEARANCE_HIGHLY_CONFIDENTIAL")
        names = ["test-mail-office", "test-routing", "test-officer", "pilot-a-low", "pilot-b-high"]
        tokens = {name: AUTH["identity_token"](client, admin, name) for name in names}
        profiles = {name: call(client, tokens[name], "GET", "/me").json() for name in names}
        expected_roles = {
            "test-mail-office": {"MAIL_OFFICE", "CLEARANCE_HIGHLY_CONFIDENTIAL"},
            "test-routing": {"ROUTING_AUTHORITY", "CLEARANCE_HIGHLY_CONFIDENTIAL"},
            "test-officer": {"CASE_OFFICER", "CLEARANCE_HIGHLY_CONFIDENTIAL"},
            "pilot-a-low": {"CASE_OFFICER", "CLEARANCE_RESTRICTED"},
            "pilot-b-high": {"CASE_OFFICER", "CLEARANCE_HIGHLY_CONFIDENTIAL"},
        }
        for name, roles in expected_roles.items():
            if not roles.issubset(profiles[name]["roles"]):
                raise RuntimeError(f"Rôles effectifs incorrects : {name}")
        unit = {
            "A": profiles["test-officer"]["organizational_unit_id"],
            "B": profiles["pilot-b-high"]["organizational_unit_id"],
        }
        if unit["A"] == unit["B"]:
            raise RuntimeError("Les deux unités pilotes ne sont pas distinctes")
        assignee = {
            "A_LOW": profiles["pilot-a-low"]["user_id"],
            "A_HIGH": profiles["test-officer"]["user_id"],
            "B_HIGH": profiles["pilot-b-high"]["user_id"],
        }
        print("Cinq identités OIDC vérifiées ; unités A et B distinctes.", flush=True)
        for index, row in enumerate(manifest, 1):
            reference = row["external_reference"]
            record = existing(client, tokens["test-mail-office"], reference)
            if record is None:
                record = call(
                    client, tokens["test-mail-office"], "POST", "/incoming", 201,
                    json={
                        "subject": row["subject"],
                        "summary": row.get("summary") or None,
                        "received_at": datetime.now(UTC).isoformat(),
                        "external_reference": reference,
                        "priority": row.get("priority") or "NORMAL",
                        "confidentiality": row["confidentiality"],
                        "sender": {"name": "Expéditeur fictif du pilote"},
                    },
                ).json()
            identifier = record["id"]
            path = f"/correspondences/{identifier}"
            if keyword := row.get("keyword"):
                labels = call(client, tokens["test-mail-office"], "GET", path + "/keywords").json()
                if keyword not in labels:
                    call(
                        client, tokens["test-mail-office"], "PUT", path + "/keywords",
                        json={"expected_row_version": record["row_version"], "keywords": [keyword]},
                    )
            if not record["scan_archived_at"] or reference == args.refresh_document:
                pdf = Path(row["pdf"])
                with pdf.open("rb") as stream:
                    uploaded = call(
                        client, tokens["test-mail-office"], "POST", path + "/documents", 201,
                        files={"file": (pdf.name, stream, "application/pdf")},
                    ).json()
                if uploaded["security_status"] != "CLEAN":
                    raise RuntimeError(f"Antivirus : scan non validé pour {reference}")
                record = call(
                    client, tokens["test-mail-office"], "POST", f"/incoming/{identifier}/scan-archive",
                    json={"document_id": uploaded["id"]},
                ).json()
            if record["status"] == "REGISTERED":
                record = call(
                    client, tokens["test-mail-office"], "POST", path + "/submit-routing",
                    json={"expected_row_version": record["row_version"]},
                ).json()
            if record["status"] == "PENDING_ROUTING":
                alias = row.get("assignee_alias") or ("A_HIGH" if row["unit_alias"] == "A" else "B_HIGH")
                target = assignee[alias]
                candidates = call(
                    client, tokens["test-routing"], "GET", path + "/eligible-assignees",
                    params={"unit_id": unit[row["unit_alias"]]},
                ).json()
                if target not in {item["id"] for item in candidates}:
                    raise RuntimeError(f"Agent affectataire non habilité pour {reference}")
                record = call(
                    client, tokens["test-routing"], "POST", path + "/assign",
                    json={
                        "expected_row_version": record["row_version"],
                        "organizational_unit_id": unit[row["unit_alias"]],
                        "assigned_user_id": target,
                    },
                ).json()
            if record["status"] != "ASSIGNED" or record["responsible_unit_id"] != unit[row["unit_alias"]]:
                raise RuntimeError(f"État ou unité inattendus pour {reference}")
            report["cases"][reference] = {
                "id": identifier, "official_reference": record["reference"],
                "unit": row["unit_alias"], "level": row["confidentiality"],
            }
            print(f"{index}/29 {reference}: {record['status']}", flush=True)
        terms = [(row["external_reference"], row["document_term"]) for row in manifest if row["document_term"]]
        pending = {reference: term for reference, term in terms}
        deadline = time.monotonic() + 180
        while pending and time.monotonic() < deadline:
            for reference, term in list(pending.items()):
                result = call(
                    client, tokens["test-mail-office"], "GET", "/search",
                    params={"q": term, "mode": "documents"},
                ).json()
                if any(item["correspondence_id"] == report["cases"][reference]["id"] for item in result):
                    del pending[reference]
            if pending:
                time.sleep(5)
        report["ocr_indexed"] = len(terms) - len(pending)
        report["ocr_pending"] = sorted(pending)
        destination = ROOT / "backups" / f"pilot-local-{datetime.now(UTC):%Y%m%dT%H%M%SZ}.json"
        destination.parent.mkdir(exist_ok=True)
        destination.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
        destination.chmod(0o600)
        print(f"OCR indexé : {report['ocr_indexed']}/{len(terms)} ; rapport : {destination}")
        if pending:
            raise RuntimeError("Indexation OCR incomplète : " + ", ".join(sorted(pending)))


if __name__ == "__main__":
    main()
