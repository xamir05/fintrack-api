from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.main import app
from app.models import Base


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-with-enough-length")
    get_settings.cache_clear()

    engine = create_engine(f"sqlite:///{tmp_path / 'auth.db'}")
    Base.metadata.create_all(engine)

    def override_get_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
        get_settings.cache_clear()


def test_register_login_and_protect_current_user(client):
    registration = client.post(
        "/auth/register",
        json={"email": "Person@example.com", "password": "correct-horse"},
    )

    assert registration.status_code == 201
    user = registration.json()
    assert user["email"] == "person@example.com"
    assert "hashed_password" not in user
    assert (
        client.post(
            "/auth/register",
            json={"email": "person@example.com", "password": "another-password"},
        ).status_code
        == 409
    )

    assert client.get("/auth/me").status_code == 401
    assert (
        client.get("/auth/me", headers={"Authorization": "Bearer invalid"}).status_code
        == 401
    )
    missing_expiration = jwt.encode(
        {"sub": user["id"]},
        "test-secret-key-with-enough-length",
        algorithm="HS256",
    )
    assert (
        client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {missing_expiration}"},
        ).status_code
        == 401
    )

    login = client.post(
        "/auth/login",
        data={"username": "PERSON@example.com", "password": "correct-horse"},
    )

    assert login.status_code == 200
    token = login.json()
    assert token["token_type"] == "bearer"
    claims = jwt.decode(
        token["access_token"],
        "test-secret-key-with-enough-length",
        algorithms=["HS256"],
    )
    time_left = datetime.fromtimestamp(claims["exp"], UTC) - datetime.now(UTC)
    assert timedelta(0) < time_left <= timedelta(minutes=30)
    profile = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token['access_token']}"},
    )
    assert profile.status_code == 200
    assert profile.json()["id"] == user["id"]


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "not-an-email", "password": "long-enough"},
        {"email": "person@example.com", "password": "short"},
    ],
)
def test_register_validates_email_and_password(client, payload):
    response = client.post("/auth/register", json=payload)

    assert response.status_code == 422


def test_login_rejects_invalid_credentials(client):
    client.post(
        "/auth/register",
        json={"email": "person@example.com", "password": "correct-horse"},
    )

    response = client.post(
        "/auth/login",
        data={"username": "person@example.com", "password": "incorrect"},
    )

    assert response.status_code == 401
