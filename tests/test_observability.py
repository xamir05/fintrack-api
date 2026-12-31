import json
import logging
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.observability import JsonFormatter
from app.main import create_app


def test_cors_allows_only_configured_origins():
    app = create_app(
        Settings(
            secret_key="test-secret-key-with-enough-length",
            cors_origins="https://app.example.com, https://admin.example.com/",
        )
    )
    with TestClient(app) as client:
        allowed = client.get("/health", headers={"Origin": "https://app.example.com"})
        denied = client.get(
            "/health", headers={"Origin": "https://untrusted.example.com"}
        )

    assert allowed.headers["access-control-allow-origin"] == "https://app.example.com"
    assert "x-request-id" in allowed.headers["access-control-expose-headers"].lower()
    assert "access-control-allow-origin" not in denied.headers


def test_request_id_is_returned_and_invalid_ids_are_replaced():
    app = create_app(Settings(secret_key="test-secret-key-with-enough-length"))
    with TestClient(app) as client:
        request_id = str(uuid4())
        response = client.get("/health", headers={"X-Request-ID": request_id})
        invalid = client.get("/health", headers={"X-Request-ID": "not-a-uuid"})

    assert response.headers["x-request-id"] == request_id
    generated_id = UUID(invalid.headers["x-request-id"])
    assert str(generated_id) != "not-a-uuid"


def test_json_formatter_includes_structured_request_metadata():
    record = logging.makeLogRecord(
        {
            "name": "fintrack.requests",
            "levelno": logging.INFO,
            "levelname": "INFO",
            "msg": "request completed",
            "request_id": "a4e54735-6019-4c50-8f04-6a846dffb246",
            "method": "GET",
            "path": "/health",
            "status_code": 200,
            "duration_ms": 1.25,
        }
    )

    payload = json.loads(JsonFormatter().format(record))

    assert payload["message"] == "request completed"
    assert payload["request_id"] == "a4e54735-6019-4c50-8f04-6a846dffb246"
    assert payload["method"] == "GET"
    assert payload["status_code"] == 200


def test_cors_rejects_wildcard_origins():
    with pytest.raises(ValueError, match="explicit HTTP"):
        Settings(cors_origins="*")
