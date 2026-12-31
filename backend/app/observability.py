from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

KEYCLOAK_SERVICE_GRANTS = Counter(
    "sysgec_keycloak_service_token_requests_total",
    "Demandes de jeton de service adressées à Keycloak",
)

HTTP_REQUESTS = Counter(
    "sysgec_http_requests_total",
    "Nombre de requêtes HTTP traitées",
    ("method", "path", "status"),
)
HTTP_LATENCY = Histogram(
    "sysgec_http_request_duration_seconds",
    "Durée des requêtes HTTP",
    ("method", "path"),
)


def metrics_payload() -> tuple[bytes, str]:
    return generate_latest(), CONTENT_TYPE_LATEST
