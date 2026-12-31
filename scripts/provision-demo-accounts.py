"""Provisionner les profils de recette dans la pile Docker locale SYSGEC."""

from __future__ import annotations

import argparse
import getpass
import json
import subprocess
import uuid

REALM = "sysgec"
KCADM = "/opt/keycloak/bin/kcadm.sh"
SYSTEM_USER_ROLES = ("query-users", "manage-users", "query-groups")
ACCOUNTS = (
    ("test-routing", "Ventilation", "ROUTING_AUTHORITY", "DG"),
    ("test-manager", "Responsable d’unité", "UNIT_MANAGER", "DAF"),
    ("test-officer", "Traitement", "CASE_OFFICER", "DAF"),
    ("test-approver", "Approbation", "APPROVER", "DG"),
    ("test-signatory", "Signature", "SIGNATORY", "DG"),
    ("test-archive", "Lecteur des archives", "ARCHIVE_READER", "INST"),
    ("test-system", "Administrateur technique", "SYSTEM_ADMIN", "INST"),
    ("test-auditor", "Audit", "AUDITOR", "DG"),
)


def compose(*args: str, data: str | None = None) -> str:
    result = subprocess.run(
        ["docker", "compose", "exec", "-T", *args],
        input=data,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        raise RuntimeError("Une opération Docker, Keycloak ou PostgreSQL a échoué.")
    return result.stdout


def sql(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def provision(password: str, *, reset_passwords: bool = False) -> None:
    if (
        compose("keycloak", "printenv", "KC_HOSTNAME").strip()
        != "http://localhost:8080"
    ):
        raise RuntimeError("Ce script est réservé au Keycloak de développement local.")
    config = compose("keycloak", "mktemp").strip()

    def keycloak(*args: str, data: str | None = None) -> str:
        return compose("keycloak", KCADM, *args, "--config", config, data=data)

    statements = [
        "BEGIN;",
        """
        INSERT INTO organizational_units (id, name, code, parent_id, level, is_active)
        VALUES (gen_random_uuid(), 'Institution', 'INST', NULL, 1, true)
        ON CONFLICT (code) DO NOTHING;
        INSERT INTO organizational_units (id, name, code, parent_id, level, is_active)
        SELECT gen_random_uuid(), 'Direction générale', 'DG', id, level + 1, true
        FROM organizational_units WHERE code = 'INST'
        ON CONFLICT (code) DO NOTHING;
        INSERT INTO organizational_units (id, name, code, parent_id, level, is_active)
        SELECT gen_random_uuid(), 'Direction administrative et financière', 'DAF', id, level + 1, true
        FROM organizational_units WHERE code = 'DG'
        ON CONFLICT (code) DO NOTHING;
        """,
    ]
    try:
        compose(
            "keycloak",
            "sh",
            "-ec",
            'exec /opt/keycloak/bin/kcadm.sh config credentials --config "$1" '
            '--server http://localhost:8080 --realm master --user "$KC_BOOTSTRAP_ADMIN_USERNAME" '
            '--password "$KC_BOOTSTRAP_ADMIN_PASSWORD"',
            "login",
            config,
        )
        for username, name, role, unit in ACCOUNTS:
            email = f"{username}@sysgec.test"
            lookup = (
                "get",
                "users",
                "-r",
                REALM,
                "-q",
                f"username={username}",
                "-q",
                "exact=true",
            )
            users = json.loads(keycloak(*lookup))
            existing = bool(users)
            if not users:
                keycloak(
                    "create",
                    "users",
                    "-r",
                    REALM,
                    "-f",
                    "-",
                    data=json.dumps(
                        {
                            "username": username,
                            "email": email,
                            "firstName": name,
                            "lastName": "Démo",
                            "enabled": True,
                            "attributes": {"sysgec_unit_code": [unit]},
                            "emailVerified": True,
                            "credentials": [
                                {
                                    "type": "password",
                                    "value": password,
                                    "temporary": False,
                                }
                            ],
                        }
                    ),
                )
                users = json.loads(keycloak(*lookup))
            if len(users) != 1 or users[0].get("email") != email:
                raise RuntimeError(f"Identité de recette inattendue pour {username}.")
            subject = str(uuid.UUID(users[0]["id"]))
            if existing:
                profile = json.loads(keycloak("get", f"users/{subject}", "-r", REALM))
                attributes = profile.get("attributes", {})
                if attributes.get("sysgec_unit_code") != [unit]:
                    attributes["sysgec_unit_code"] = [unit]
                    keycloak(
                        "update",
                        f"users/{subject}",
                        "-r",
                        REALM,
                        "-n",
                        "-f",
                        "-",
                        data=json.dumps({"attributes": attributes}),
                    )
            if existing and reset_passwords:
                keycloak(
                    "update",
                    f"users/{subject}/reset-password",
                    "-r",
                    REALM,
                    "-n",
                    "-f",
                    "-",
                    data=json.dumps(
                        {"type": "password", "value": password, "temporary": False}
                    ),
                )
            keycloak(
                "add-roles", "-r", REALM, "--uusername", username, "--rolename", role
            )
            if username == "test-system":
                for client_role in SYSTEM_USER_ROLES:
                    keycloak(
                        "add-roles",
                        "-r",
                        REALM,
                        "--uid",
                        subject,
                        "--cclientid",
                        "realm-management",
                        "--rolename",
                        client_role,
                    )
            statements.append(f"""
                INSERT INTO users (id, oidc_subject, email, display_name, organizational_unit_id, job_function, is_active)
                SELECT gen_random_uuid(), {sql(subject)}, {sql(email)}, {sql(name)}, id, {sql(name)}, true
                FROM organizational_units WHERE code = {sql(unit)}
                ON CONFLICT (email) DO UPDATE
                SET oidc_subject = EXCLUDED.oidc_subject,
                    organizational_unit_id = EXCLUDED.organizational_unit_id;
                INSERT INTO roles (id, code, name)
                VALUES (gen_random_uuid(), {sql(role)}, {sql(name)}) ON CONFLICT (code) DO NOTHING;
                INSERT INTO user_role_scopes (id, user_id, role_id, organizational_unit_id)
                SELECT gen_random_uuid(), u.id, r.id, ou.id
                FROM users u
                JOIN organizational_units ou ON ou.id = u.organizational_unit_id
                JOIN roles r ON r.code = {sql(role)}
                WHERE u.oidc_subject = {sql(subject)} AND ou.code = {sql(unit)}
                ON CONFLICT (user_id, role_id, organizational_unit_id) DO NOTHING;
            """)
        statements.append("COMMIT;")
        compose(
            "postgres",
            "psql",
            "-U",
            "sysgec",
            "-d",
            "sysgec",
            "-v",
            "ON_ERROR_STOP=1",
            data="\n".join(statements),
        )
    finally:
        compose("keycloak", "rm", "-f", config)
    print("Profils provisionnés : " + ", ".join(account[0] for account in ACCOUNTS))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reset-passwords",
        action="store_true",
        help="Applique aussi le mot de passe aux profils complémentaires déjà existants.",
    )
    args = parser.parse_args()
    password = getpass.getpass("Mot de passe local des comptes de recette : ")
    if len(password) < 12:
        raise SystemExit("Saisissez au moins 12 caractères.")
    if password != getpass.getpass("Confirmer le mot de passe : "):
        raise SystemExit("Les mots de passe diffèrent.")
    try:
        provision(password, reset_passwords=args.reset_passwords)
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from None
