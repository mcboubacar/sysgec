from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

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
