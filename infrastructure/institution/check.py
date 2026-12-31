"""Vérifier le modèle institutionnel sans démarrer de service ni afficher les secrets."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent


def require(valid: object, message: str) -> None:
    if not valid:
        raise SystemExit(message)


def check(parameters: Path) -> None:
    # Do not let a development shell or its .env override institutional settings.
    result = subprocess.run(
        [
            "docker",
            "compose",
            "--env-file",
            str(parameters.resolve()),
            "-f",
            str(HERE / "compose.yaml"),
            "config",
            "--format",
            "json",
        ],
        cwd=HERE,
        env={
            key: os.environ[key]
            for key in ("PATH", "HOME", "DOCKER_CONFIG")
            if key in os.environ
        },
        capture_output=True,
        check=False,
    )
    require(result.returncode == 0, "Configuration Compose incomplète ou invalide.")
    model = json.loads(result.stdout)
    services = model["services"]
    require(model["name"] == "sysgec-institution", "Projet Compose inattendu.")
    require(
        set(services) == {"frontend", "backend", "worker", "scheduler", "caddy"},
        "Services inattendus.",
    )
    ports = []
    for name, service in services.items():
        require(
            re.fullmatch(r"[^\s]+@sha256:[a-f0-9]{64}", service["image"]),
            f"Image à épingler par empreinte pour {name}.",
        )
        ports.extend(
            (name, p["published"], p["target"]) for p in service.get("ports", [])
        )
    require(ports == [("caddy", "443", 443)], "Exposition réseau inattendue.")
    api = services["backend"]["environment"]
    ui = services["frontend"]["environment"]
    host = services["caddy"]["environment"]["APP_HOST"]
    require(
        re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z]{2,}", host), "Nom DNS public invalide."
    )
    issuer = api["OIDC_ISSUER_URL"]
    require(
        re.fullmatch(
            r"https://[a-zA-Z0-9.-]+(?::[0-9]+)?(?:/[\w.-]+)*/realms/[\w.-]+", issuer
        ),
        "Émetteur OIDC HTTPS invalide.",
    )
    require(
        ui["SYSGEC_OIDC_ISSUER"] == issuer
        and ui["SYSGEC_OIDC_REDIRECT_URI"] == f"https://{host}/api/auth/callback",
        "Origines OIDC incohérentes.",
    )
    require(
        len(ui.get("SYSGEC_SESSION_SECRET", "").strip()) >= 32,
        "Secret de session absent ou court.",
    )
    require(
        api.get("OIDC_LIFECYCLE_CLIENT_SECRET", "").strip(),
        "Secret du client de service absent.",
    )
    require(
        api.get("OIDC_AUDIENCE") == api.get("OIDC_LIFECYCLE_CLIENT_ID") == "sysgec-api",
        "Audience ou client de service inattendu.",
    )
    db = urlsplit(api["DATABASE_URL"])
    require(
        db.scheme == "postgresql+psycopg"
        and db.hostname
        and db.path.strip("/")
        and parse_qs(db.query).get("sslmode") == ["verify-full"],
        "Vérifier PostgreSQL et TLS.",
    )
    redis = urlsplit(api["REDIS_URL"])
    require(
        redis.scheme == "rediss"
        and redis.hostname
        and redis.password
        and parse_qs(redis.query).get("ssl_cert_reqs") == ["required"],
        "Vérifier Redis et TLS.",
    )
    storage = urlsplit(api["STORAGE_ENDPOINT_URL"])
    require(
        storage.scheme == "https" and storage.hostname and not storage.username,
        "Point d’accès objet HTTPS requis.",
    )
    for key in (
        "STORAGE_ACCESS_KEY",
        "STORAGE_SECRET_KEY",
        "STORAGE_BUCKET",
        "STORAGE_REGION",
        "CLAMAV_HOST",
    ):
        require(api.get(key, "").strip(), f"Paramètre requis {key}.")
    require(int(api["RATE_LIMIT_PER_MINUTE"]) > 0, "Budget API invalide.")
    require(
        re.fullmatch(r"--concurrency=[1-9][0-9]*", services["worker"]["command"][-1]),
        "Concurrence OCR invalide.",
    )
    for name in ("worker", "scheduler"):
        env = services[name]["environment"]
        require(
            "OIDC_LIFECYCLE_CLIENT_SECRET" not in env
            and "SYSGEC_SESSION_SECRET" not in env,
            "Secret d’identité présent dans les tâches de fond.",
        )
    for secret in model["secrets"].values():
        file = Path(secret["file"])
        require(
            file.is_file() and file.stat().st_size, "Certificat ou clé TLS manquant."
        )
    print(
        "Configuration statique conforme aux contrôles locaux. Aucun service démarré."
    )


if __name__ == "__main__":
    require(len(sys.argv) == 2, "Indiquer le chemin de parameters.env.")
    try:
        check(Path(sys.argv[1]))
    except (ValueError, KeyError, TypeError, OSError, AttributeError):
        raise SystemExit("Paramètres absents, invalides ou inaccessibles.") from None
