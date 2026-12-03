from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

REQUESTS = Counter("peoplepulse_http_requests_total", "HTTP requests", ["service", "method", "path", "status"])
LATENCY = Histogram("peoplepulse_http_request_seconds", "HTTP request latency", ["service", "method", "path"])


def metrics_response() -> tuple[bytes, str]:
    return generate_latest(), CONTENT_TYPE_LATEST
