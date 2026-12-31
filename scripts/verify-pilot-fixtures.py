"""Read-only Keycloak/API checks for the locally loaded pilot fixtures."""

from __future__ import annotations

import json
import runpy
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
LOADER = runpy.run_path(str(ROOT / "scripts/load-pilot-fixtures.py"))
AUTH = LOADER["AUTH"]


def main() -> None:
    if AUTH["docker_env"]("KC_HOSTNAME") != LOADER["KEYCLOAK"]:
        raise RuntimeError("Contrôle réservé à la pile locale")
    with httpx.Client(timeout=30) as client:
        admin = AUTH["admin_token"](client)
        names = [
            "test-mail-office", "test-routing", "test-officer",
            "pilot-a-low", "pilot-b-high", "test-auditor",
        ]
        tokens = {name: AUTH["identity_token"](client, admin, name) for name in names}

        def search(name: str, **params: str | int) -> list[dict]:
            return LOADER["call"](
                client, tokens[name], "GET", "/search", params=params
            ).json()

        def ids(name: str, **params: str | int) -> set[str]:
            return {row["correspondence_id"] for row in search(name, **params)}

        manifest = LOADER["rows"]()
        cases = {
            row["external_reference"]: LOADER["existing"](
                client, tokens["test-mail-office"], row["external_reference"]
            )
            for row in manifest
        }
        if any(record is None for record in cases.values()):
            raise RuntimeError("Jeu pilote incomplet")
        identity = {reference: record["id"] for reference, record in cases.items()}
        normal_a = {
            identity[f"PIL-RECH-A-{number:02d}"] for number in range(1, 22)
        }
        first = search(
            "test-officer", subject="Programme pilote de classement",
            unit_id=str(cases["PIL-RECH-A-01"]["responsible_unit_id"]),
            limit=20, offset=0,
        )
        second = search(
            "test-officer", subject="Programme pilote de classement",
            unit_id=str(cases["PIL-RECH-A-01"]["responsible_unit_id"]),
            limit=20, offset=20,
        )
        if (len(first), len(second)) != (20, 1) or {
            row["correspondence_id"] for row in [*first, *second]
        } != normal_a:
            raise RuntimeError("Pagination des 21 courriers A incorrecte")
        if ids("test-officer", external_reference="PIL-RECH-A-07") != {
            identity["PIL-RECH-A-07"]
        }:
            raise RuntimeError("Recherche par référence externe incorrecte")
        if ids(
            "test-officer", subject="Note urgente sur les équipements", priority="URGENT"
        ) != {identity["PIL-RECH-A-22"]}:
            raise RuntimeError("Filtre objet + priorité incorrect")
        if ids("pilot-b-high", external_reference="PIL-RECH-A-07"):
            raise RuntimeError("Fuite interunités dans la recherche")
        print("Recherche normale : référence, pagination, filtres et séparation A/B conformes.")

        document_owner = {
            "PIL-RECH-A-20": "test-officer",
            "PIL-RECH-A-21": "test-officer",
            "PIL-RECH-B-02": "pilot-b-high",
            "PIL-CONF-A-R01": "pilot-a-low",
            "PIL-CONF-A-R02": "test-officer",
            "PIL-CONF-A-C01": "test-officer",
            "PIL-CONF-A-H01": "test-officer",
            "PIL-CONF-B-R01": "pilot-b-high",
        }
        for row in manifest:
            if not (term := row["document_term"]):
                continue
            reference = row["external_reference"]
            owner = document_owner[reference]
            matches = search(owner, q=term, mode="documents")
            if not any(
                item["correspondence_id"] == identity[reference]
                and item["snippet_source"] == "document"
                for item in matches
            ):
                raise RuntimeError(f"OCR invisible pour {reference}")
            if identity[reference] in ids(owner, q=term, mode="metadata"):
                raise RuntimeError(f"Terme OCR présent dans les métadonnées : {reference}")
        print("OCR : 8/8 termes trouvés uniquement en mode Documents par leurs agents.")

        visible_keywords = {
            ("pilot-a-low", "collection-restreinte"): "PIL-CONF-A-R01",
            ("test-officer", "salle-restreinte"): "PIL-CONF-A-R02",
            ("test-officer", "contrat-confidentiel"): "PIL-CONF-A-C01",
            ("test-officer", "systeme-hautement-confidentiel"): "PIL-CONF-A-H01",
            ("pilot-b-high", "equipement-restreint"): "PIL-CONF-B-R01",
        }
        for (name, keyword), reference in visible_keywords.items():
            if ids(name, keyword=keyword) != {identity[reference]}:
                raise RuntimeError(f"Mot-clé inaccessible : {name} / {reference}")
        forbidden = (
            ("pilot-a-low", "PIL-CONF-A-R02", "salle-restreinte"),
            ("pilot-a-low", "PIL-CONF-A-C01", "contrat-confidentiel"),
            ("test-officer", "PIL-CONF-A-R01", "collection-restreinte"),
            ("test-officer", "PIL-CONF-B-R01", "equipement-restreint"),
            ("pilot-b-high", "PIL-CONF-A-H01", "systeme-hautement-confidentiel"),
        )
        for name, reference, keyword in forbidden:
            if identity[reference] in ids(name, keyword=keyword):
                raise RuntimeError(f"Mot-clé divulgué : {name} / {reference}")
            response = client.get(
                LOADER["API"] + f"/correspondences/{identity[reference]}",
                headers={"Authorization": f"Bearer {tokens[name]}"},
            )
            if response.status_code not in (403, 404):
                raise RuntimeError(f"Lecture directe possible : {name} / {reference}")
        high = identity["PIL-CONF-A-H01"]
        unit_a = cases["PIL-CONF-A-H01"]["responsible_unit_id"]
        candidates = LOADER["call"](
            client, tokens["test-routing"], "GET",
            f"/correspondences/{high}/eligible-assignees",
            params={"unit_id": unit_a},
        ).json()
        candidate_ids = {item["id"] for item in candidates}
        low_profile = LOADER["call"](
            client, tokens["pilot-a-low"], "GET", "/me"
        ).json()
        high_profile = LOADER["call"](
            client, tokens["test-officer"], "GET", "/me"
        ).json()
        if low_profile["user_id"] in candidate_ids or high_profile["user_id"] not in candidate_ids:
            raise RuntimeError("Sélection nominative du niveau supérieur incorrecte")
        auditor = client.get(
            LOADER["API"] + "/search", params={"q": "pilote"},
            headers={"Authorization": f"Bearer {tokens['test-auditor']}"},
        )
        if auditor.status_code != 403:
            raise RuntimeError("L’auditeur sans rôle métier peut rechercher")
        for reference in (
            "PIL-CONF-A-R01", "PIL-CONF-A-C01", "PIL-CONF-A-H01"
        ):
            level = cases[reference]["confidentiality"]
            if ids("test-mail-office", external_reference=reference, confidentiality=level) != {
                identity[reference]
            }:
                raise RuntimeError(f"Filtre confidentialité bureau du courrier : {level}")
        archive_report = json.loads(
            (ROOT / "backups/recette-sensitive-20261229003406.json").read_text()
        )
        archived = archive_report["cases"]["HIGHLY_CONFIDENTIAL"]
        rows = LOADER["call"](
            client, tokens["test-mail-office"], "GET", "/archive",
            params={"reference": archived["reference"]},
        ).json()
        matches = [
            row for row in rows if row["correspondence_id"] == archived["incoming_id"]
        ]
        if len(matches) != 1 or not matches[0]["final_document_id"]:
            raise RuntimeError("Archive sensible du bureau du courrier introuvable")
        document = LOADER["call"](
            client, tokens["test-mail-office"], "GET",
            f"/archive/{archived['incoming_id']}/document",
        )
        if not document.content.startswith(b"%PDF"):
            raise RuntimeError("PDF archivé illisible")
        print("Sensibles : 5 mots-clés, 5 refus directs, candidats de ventilation et auditeur conformes.")
        print("Bureau du courrier : trois filtres de niveau et PDF sensible archivé accessibles.")


if __name__ == "__main__":
    main()
