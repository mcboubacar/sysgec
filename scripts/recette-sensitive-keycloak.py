"""Recette locale des trois niveaux sensibles avec de vrais jetons Keycloak.

Crée des courriers de démonstration identifiables dans la pile locale. Un compte
interunité de recette, sans mot de passe, est désactivé à la fin du parcours.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import re
import secrets
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

ROOT = Path(__file__).resolve().parents[1]
KEYCLOAK = "http://localhost:8080"
API = "http://localhost:8000/api/v1"
ROLES = {
    "test-mail-office": "MAIL_OFFICE",
    "test-routing": "ROUTING_AUTHORITY",
    "test-officer": "CASE_OFFICER",
    "test-approver": "APPROVER",
    "test-signatory": "SIGNATORY",
}


def docker_env(name: str) -> str:
    return subprocess.run(
        ["docker", "compose", "exec", "-T", "keycloak", "printenv", name],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def admin_token(client: httpx.Client) -> str:
    response = client.post(
        KEYCLOAK + "/realms/master/protocol/openid-connect/token",
        data={
            "grant_type": "password",
            "client_id": "admin-cli",
            "username": docker_env("KC_BOOTSTRAP_ADMIN_USERNAME"),
            "password": docker_env("KC_BOOTSTRAP_ADMIN_PASSWORD"),
        },
    )
    response.raise_for_status()
    return response.json()["access_token"]


def admin_headers(token: str) -> dict[str, str]:
    return {"Authorization": "Bearer " + token}


def account(client: httpx.Client, admin: str, username: str) -> dict:
    response = client.get(
        KEYCLOAK + "/admin/realms/sysgec/users",
        params={"username": username, "exact": "true"},
        headers=admin_headers(admin),
    )
    response.raise_for_status()
    matches = response.json()
    if len(matches) != 1 or matches[0].get("username") != username:
        raise RuntimeError(f"Compte Keycloak absent ou ambigu : {username}")
    return matches[0]


def identity_token(client: httpx.Client, admin: str, username: str) -> str:
    user = account(client, admin, username)
    with httpx.Client(timeout=20, follow_redirects=False) as session:
        response = session.post(
            KEYCLOAK + f"/admin/realms/sysgec/users/{user['id']}/impersonation",
            headers=admin_headers(admin),
            json={},
        )
        response.raise_for_status()
        # Keycloak marque ses cookies Secure. Le domaine de recette est strictement
        # localhost en HTTP ; cette adaptation ne concerne que ce client jetable.
        for cookie in session.cookies.jar:
            cookie.secure = False
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode()).digest()
        ).decode().rstrip("=")
        authorization = session.get(
            KEYCLOAK + "/realms/sysgec/protocol/openid-connect/auth",
            params={
                "client_id": "sysgec-frontend",
                "redirect_uri": "http://localhost:3000/api/auth/callback",
                "response_type": "code",
                "scope": "openid profile email",
                "state": "recette",
                "nonce": secrets.token_urlsafe(16),
                "code_challenge": challenge,
                "code_challenge_method": "S256",
            },
        )
        code = parse_qs(urlsplit(authorization.headers.get("location", "")).query).get(
            "code", [None]
        )[0]
        if authorization.status_code != 302 or not code:
            title = re.search(r"<title>(.*?)</title>", authorization.text, re.DOTALL)
            raise RuntimeError(
                f"Connexion OIDC impossible : {username}, HTTP {authorization.status_code}, "
                f"page {title.group(1).strip() if title else 'sans titre'}"
            )
        tokens = session.post(
            KEYCLOAK + "/realms/sysgec/protocol/openid-connect/token",
            data={
                "grant_type": "authorization_code",
                "client_id": "sysgec-frontend",
                "redirect_uri": "http://localhost:3000/api/auth/callback",
                "code": code,
                "code_verifier": verifier,
            },
        )
        tokens.raise_for_status()
        return tokens.json()["access_token"]


def pdf_with_text(term: str) -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=500, height=700)
    font = writer._add_object(
        DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    content = DecodedStreamObject()
    content.set_data(f"BT /F1 14 Tf 72 600 Td ({term}) Tj ET".encode())
    page[NameObject("/Contents")] = writer._add_object(content)
    buffer = io.BytesIO()
    writer.write(buffer)
    if term not in PdfReader(io.BytesIO(buffer.getvalue())).pages[0].extract_text():
        raise RuntimeError("PDF de recette invalide")
    return buffer.getvalue()


def main() -> None:
    if docker_env("KC_HOSTNAME") != KEYCLOAK:
        raise RuntimeError("Recette réservée à la pile Keycloak locale")
    run = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
    report = ROOT / "backups" / f"recette-sensitive-{run}.json"
    with httpx.Client(timeout=30) as client:
        if client.get("http://localhost:8000/ready").status_code != 200:
            raise RuntimeError("Backend local indisponible")
        admin = admin_token(client)
        cross_username = f"recette-crossunit-{run}"
        cross_id: str | None = None
        result: dict = {"run": run, "cases": {}, "checks": []}

        def call(
            username: str,
            method: str,
            path: str,
            expected: int = 200,
            **kwargs,
        ) -> httpx.Response:
            response = client.request(
                method, API + path,
                headers={"Authorization": "Bearer " + tokens[username]},
                **kwargs,
            )
            if response.status_code != expected:
                raise RuntimeError(
                    f"{username} {method} {path.split('?')[0]} : "
                    f"{response.status_code} au lieu de {expected}"
                )
            return response

        try:
            payload = {
                "username": cross_username,
                "email": f"{cross_username}@sysgec.test",
                "enabled": True,
                "emailVerified": True,
                "firstName": "Recette",
                "lastName": "Interunité",
                "requiredActions": [],
                "attributes": {"sysgec_unit_code": ["DG"]},
            }
            created = client.post(
                KEYCLOAK + "/admin/realms/sysgec/users",
                headers=admin_headers(admin),
                json=payload,
            )
            if created.status_code != 201:
                raise RuntimeError(f"Compte interunité : {created.status_code}")
            cross_id = created.headers["location"].rstrip("/").split("/")[-1]
            roles = []
            for name in ("CASE_OFFICER", "CLEARANCE_RESTRICTED"):
                role = client.get(
                    KEYCLOAK + f"/admin/realms/sysgec/roles/{name}",
                    headers=admin_headers(admin),
                )
                role.raise_for_status()
                roles.append(role.json())
            granted = client.post(
                KEYCLOAK + f"/admin/realms/sysgec/users/{cross_id}/role-mappings/realm",
                headers=admin_headers(admin),
                json=roles,
            )
            if granted.status_code != 204:
                raise RuntimeError(f"Habilitation interunité : {granted.status_code}")

            usernames = [*ROLES, cross_username, "test-auditor"]
            tokens = {name: identity_token(client, admin, name) for name in usernames}
            profiles = {name: call(name, "GET", "/me").json() for name in usernames}
            for name, business_role in ROLES.items():
                if business_role not in profiles[name]["roles"] or (
                    "CLEARANCE_HIGHLY_CONFIDENTIAL" not in profiles[name]["roles"]
                ):
                    raise RuntimeError(f"Habilitation effective absente : {name}")
            if profiles[cross_username]["organizational_unit_id"] == profiles["test-officer"]["organizational_unit_id"]:
                raise RuntimeError("Les deux agents ne sont pas dans des unités distinctes")
            if "CLEARANCE_RESTRICTED" not in profiles[cross_username]["roles"]:
                raise RuntimeError("Habilitation interunité absente")
            unit = profiles["test-officer"]["organizational_unit_id"]
            cross_unit = profiles[cross_username]["organizational_unit_id"]
            result["checks"].append("Sept identités et rôles Keycloak vérifiés")

            for level in ("RESTRICTED", "CONFIDENTIAL", "HIGHLY_CONFIDENTIAL"):
                marker = f"RECETTESENSIBLE{run}{level.replace('_', '')}"
                term = f"OCR{run}{level.replace('_', '')}"
                keyword = f"recette-{run}-{level.lower()}"
                incoming = call(
                    "test-mail-office", "POST", "/incoming", 201,
                    json={
                        "subject": marker,
                        "received_at": datetime.now(UTC).isoformat(),
                        "confidentiality": level,
                        "sender": {"name": "Expéditeur de recette"},
                    },
                ).json()
                identifier = incoming["id"]
                result["cases"][level] = {"incoming_id": identifier, "reference": incoming["reference"]}
                path = "/correspondences/" + identifier
                call(cross_username, "GET", path, 403)
                call("test-auditor", "GET", path, 403)
                call(
                    "test-mail-office", "PUT", path + "/keywords",
                    json={"expected_row_version": incoming["row_version"], "keywords": [keyword]},
                )
                uploaded = call(
                    "test-mail-office", "POST", path + "/documents", 201,
                    files={"file": ("scan-recette.pdf", pdf_with_text(term), "application/pdf")},
                ).json()
                if uploaded["security_status"] != "CLEAN":
                    raise RuntimeError("Scan de recette non validé par l’antivirus")
                call(
                    "test-mail-office", "POST", "/incoming/" + identifier + "/scan-archive",
                    json={"document_id": uploaded["id"]},
                )
                current = call("test-mail-office", "GET", path).json()
                call(
                    "test-mail-office", "POST", path + "/submit-routing",
                    json={"expected_row_version": current["row_version"]},
                )
                current = call("test-routing", "GET", path).json()
                candidates = call(
                    "test-routing", "GET", path + "/eligible-assignees",
                    params={"unit_id": unit},
                ).json()
                if profiles["test-officer"]["user_id"] not in {row["id"] for row in candidates}:
                    raise RuntimeError("Agent responsable absent des candidats")
                cross_candidates = call(
                    "test-routing", "GET", path + "/eligible-assignees",
                    params={"unit_id": cross_unit},
                ).json()
                cross_present = profiles[cross_username]["user_id"] in {
                    row["id"] for row in cross_candidates
                }
                if cross_present != (level == "RESTRICTED"):
                    raise RuntimeError("La liste des candidats ne respecte pas le niveau")
                call(
                    "test-routing", "POST", path + "/assign", 422,
                    json={"expected_row_version": current["row_version"], "organizational_unit_id": unit},
                )
                current = call("test-routing", "GET", path).json()
                call(
                    "test-routing", "POST", path + "/assign",
                    json={
                        "expected_row_version": current["row_version"],
                        "organizational_unit_id": unit,
                        "assigned_user_id": profiles["test-officer"]["user_id"],
                    },
                )
                call("test-officer", "GET", path)
                call(cross_username, "GET", path, 403)
                keyword_rows = call(
                    "test-officer", "GET", "/search", params={"keyword": keyword}
                ).json()
                if identifier not in {row["correspondence_id"] for row in keyword_rows}:
                    raise RuntimeError("Recherche par mot-clé de l’agent incomplète")
                hidden = call(
                    cross_username, "GET", "/search", params={"keyword": keyword}
                ).json()
                if any(row["correspondence_id"] == identifier for row in hidden):
                    raise RuntimeError("Fuite interunités dans la recherche")
                current = call("test-officer", "GET", path).json()
                call(
                    "test-officer", "POST", path + "/start",
                    json={"expected_row_version": current["row_version"]},
                )
                result["cases"][level].update({"document_id": uploaded["id"], "ocr_term": term})
                print(f"{level} : affectation nominative, refus interunités et mot-clé vérifiés")

            restricted = result["cases"]["RESTRICTED"]
            incoming_id = restricted["incoming_id"]
            incoming_path = "/correspondences/" + incoming_id
            reply = call(
                "test-officer", "POST", "/outgoing", 201,
                json={
                    "subject": "Réponse de recette sensible",
                    "origin": "REPLY",
                    "draft_text": "Réponse de recette",
                    "recipients": [{"name": "Expéditeur de recette"}],
                    "reply_to_ids": [incoming_id],
                },
            ).json()
            if reply["confidentiality"] != "RESTRICTED":
                raise RuntimeError("La réponse n’a pas hérité du niveau")
            outgoing_id = reply["id"]
            restricted["outgoing_id"] = outgoing_id
            outgoing_path = "/outgoing/" + outgoing_id
            call(
                "test-officer", "POST", outgoing_path + "/submit",
                json={"expected_row_version": reply["row_version"]},
            )
            state = call("test-approver", "GET", "/outgoing", params={"correspondence_id": outgoing_id}).json()[0]
            approved = call(
                "test-approver", "POST", outgoing_path + "/approve",
                json={"expected_row_version": state["row_version"]},
            ).json()
            requested = call(
                "test-approver", "POST", outgoing_path + "/request-signature",
                json={"expected_row_version": approved["row_version"]},
            ).json()
            if not any(
                row["id"] == outgoing_id
                for row in call("test-signatory", "GET", "/outgoing", params={"signature_only": "true"}).json()
            ):
                raise RuntimeError("Réponse absente de la file du signataire")
            signed_pdf = pdf_with_text(f"SIGNE{run}")
            signed_document = call(
                "test-signatory", "POST", "/correspondences/" + outgoing_id + "/documents", 201,
                files={"file": ("reponse-signee.pdf", signed_pdf, "application/pdf")},
            ).json()
            signed = call(
                "test-signatory", "POST", outgoing_path + "/sign",
                json={"expected_row_version": requested["row_version"], "document_id": signed_document["id"]},
            ).json()
            registered = call(
                "test-mail-office", "POST", outgoing_path + "/register",
                json={"expected_row_version": signed["row_version"]},
            ).json()
            restricted["outgoing_number"] = registered["official_number"]
            dispatched = call(
                "test-mail-office", "POST", outgoing_path + "/dispatch",
                json={
                    "expected_row_version": registered["row_version"],
                    "proof_reference": f"RECETTE-{run}",
                    "dispatched_at": datetime.now(UTC).isoformat(),
                },
            ).json()
            call(
                "test-mail-office", "POST", outgoing_path + "/close",
                json={"expected_row_version": dispatched["row_version"]},
            )
            current = call("test-mail-office", "GET", incoming_path).json()
            call(
                "test-mail-office", "POST", incoming_path + "/close-with-reply", 204,
                json={
                    "expected_row_version": current["row_version"],
                    "official_number": registered["official_number"],
                },
            )
            result["checks"].append("Réponse restreinte approuvée, signée, expédiée et clôturée")
            print("RESTRICTED : circuit de réponse complet vérifié")

            for level in ("CONFIDENTIAL", "HIGHLY_CONFIDENTIAL"):
                identifier = result["cases"][level]["incoming_id"]
                path = "/correspondences/" + identifier
                current = call("test-officer", "GET", path).json()
                call(
                    "test-officer", "POST", path + "/close-without-reply",
                    json={
                        "expected_row_version": current["row_version"],
                        "reason": "Classement de recette après traitement nominatif",
                    },
                )
            result["checks"].append("Deux classements motivés de niveaux supérieurs")

            deadline = time.monotonic() + 90
            remaining = set(result["cases"])
            while remaining and time.monotonic() < deadline:
                for level in list(remaining):
                    case = result["cases"][level]
                    rows = call(
                        "test-officer", "GET", "/search",
                        params={"q": case["ocr_term"], "mode": "documents"},
                    ).json()
                    if case["incoming_id"] in {row["correspondence_id"] for row in rows}:
                        remaining.remove(level)
                if remaining:
                    time.sleep(3)
            result["ocr_levels_confirmed"] = sorted(set(result["cases"]) - remaining)
            if remaining:
                raise RuntimeError("OCR non indexé dans le délai pour : " + ", ".join(sorted(remaining)))
            result["checks"].append("Trois recherches sur le texte des pièces indexées")
            print("OCR : trois niveaux retrouvés, compte interunité exclu")

        finally:
            if cross_id:
                fresh_admin = admin_token(client)
                response = client.put(
                    KEYCLOAK + f"/admin/realms/sysgec/users/{cross_id}",
                    headers=admin_headers(fresh_admin),
                    json={"enabled": False},
                )
                result["crossunit_account_disabled"] = response.status_code == 204
            report.parent.mkdir(parents=True, exist_ok=True)
            report.write_text(json.dumps(result, indent=2) + "\n")
            report.chmod(0o600)
            print(f"Rapport local : {report.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
