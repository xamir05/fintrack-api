import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.main import app
from app.models import Base


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-with-enough-length")
    get_settings.cache_clear()

    engine = create_engine(f"sqlite:///{tmp_path / 'crud.db'}")

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(connection, record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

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


def create_user_headers(client, email):
    client.post(
        "/auth/register",
        json={"email": email, "password": "correct-horse"},
    )
    login = client.post(
        "/auth/login",
        data={"username": email, "password": "correct-horse"},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_accounts_categories_and_transactions_crud(client):
    headers = create_user_headers(client, "crud@example.com")
    account_response = client.post(
        "/accounts",
        headers=headers,
        json={"name": "Checking", "account_type": "bank", "currency": "usd"},
    )
    category_response = client.post(
        "/categories",
        headers=headers,
        json={"name": "Salary", "category_type": "income"},
    )

    assert account_response.status_code == 201
    assert account_response.json()["currency"] == "USD"
    assert category_response.status_code == 201
    account_id = account_response.json()["id"]
    category_id = category_response.json()["id"]

    assert len(client.get("/accounts", headers=headers).json()) == 1
    assert (
        client.patch(
            f"/accounts/{account_id}",
            headers=headers,
            json={"name": "Primary checking"},
        ).json()["name"]
        == "Primary checking"
    )
    assert client.get(f"/accounts/{account_id}", headers=headers).status_code == 200
    assert client.get(f"/categories/{category_id}", headers=headers).status_code == 200
    assert (
        client.patch(
            f"/categories/{category_id}",
            headers=headers,
            json={"name": "Monthly salary"},
        ).json()["name"]
        == "Monthly salary"
    )

    transaction_response = client.post(
        "/transactions",
        headers=headers,
        json={
            "account_id": account_id,
            "category_id": category_id,
            "amount": "1250.50",
            "transaction_type": "income",
            "description": "Monthly salary",
        },
    )
    assert transaction_response.status_code == 201
    transaction_id = transaction_response.json()["id"]
    assert transaction_response.json()["amount"] == "1250.50"
    assert len(client.get("/transactions", headers=headers).json()) == 1
    assert (
        client.get(f"/transactions/{transaction_id}", headers=headers).status_code
        == 200
    )
    assert (
        client.patch(
            f"/transactions/{transaction_id}",
            headers=headers,
            json={"amount": "1300.00", "description": None},
        ).json()["description"]
        is None
    )
    disposable_transaction = client.post(
        "/transactions",
        headers=headers,
        json={
            "account_id": account_id,
            "category_id": category_id,
            "amount": "5.00",
            "transaction_type": "income",
        },
    ).json()
    assert (
        client.delete(
            f"/transactions/{disposable_transaction['id']}", headers=headers
        ).status_code
        == 204
    )

    conflict = client.delete(f"/categories/{category_id}", headers=headers)
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "conflict"

    assert client.delete(f"/accounts/{account_id}", headers=headers).status_code == 204
    assert (
        client.get(f"/transactions/{transaction_id}", headers=headers).status_code
        == 404
    )
    assert (
        client.delete(f"/categories/{category_id}", headers=headers).status_code == 204
    )
    assert (
        client.delete(f"/transactions/{transaction_id}", headers=headers).status_code
        == 404
    )


def test_users_cannot_access_or_reassign_each_others_records(client):
    owner_headers = create_user_headers(client, "owner@example.com")
    other_headers = create_user_headers(client, "other@example.com")

    owner_account = client.post(
        "/accounts",
        headers=owner_headers,
        json={"name": "Owner account", "account_type": "bank"},
    ).json()
    owner_category = client.post(
        "/categories",
        headers=owner_headers,
        json={"name": "Owner category", "category_type": "expense"},
    ).json()
    other_account = client.post(
        "/accounts",
        headers=other_headers,
        json={"name": "Other account", "account_type": "cash"},
    ).json()
    other_category = client.post(
        "/categories",
        headers=other_headers,
        json={"name": "Other category", "category_type": "expense"},
    ).json()
    other_transaction = client.post(
        "/transactions",
        headers=other_headers,
        json={
            "account_id": other_account["id"],
            "category_id": other_category["id"],
            "amount": "25.00",
            "transaction_type": "expense",
        },
    ).json()

    assert client.get("/accounts", headers=owner_headers).json() == [owner_account]
    assert client.get("/categories", headers=owner_headers).json() == [owner_category]
    assert client.get("/transactions", headers=owner_headers).json() == []

    foreign_records = [
        ("/accounts", other_account["id"], "account"),
        ("/categories", other_category["id"], "category"),
        ("/transactions", other_transaction["id"], "transaction"),
    ]
    for collection, record_id, resource in foreign_records:
        response = client.get(f"{collection}/{record_id}", headers=owner_headers)
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "http_404"
        assert (
            client.patch(
                f"{collection}/{record_id}",
                headers=owner_headers,
                json={"name": "attempted change"}
                if resource != "transaction"
                else {"amount": "99.00"},
            ).status_code
            == 404
        )
        assert (
            client.delete(
                f"{collection}/{record_id}", headers=owner_headers
            ).status_code
            == 404
        )

    invalid_create = client.post(
        "/transactions",
        headers=owner_headers,
        json={
            "account_id": other_account["id"],
            "category_id": owner_category["id"],
            "amount": "25.00",
            "transaction_type": "expense",
        },
    )
    assert invalid_create.status_code == 404
    assert invalid_create.json()["error"]["code"] == "http_404"

    invalid_reassignment = client.patch(
        f"/transactions/{other_transaction['id']}",
        headers=other_headers,
        json={"account_id": owner_account["id"]},
    )
    assert invalid_reassignment.status_code == 404


def test_crud_validation_errors_have_consistent_shape(client):
    headers = create_user_headers(client, "validation@example.com")
    response = client.post(
        "/transactions",
        headers=headers,
        json={
            "account_id": "00000000-0000-0000-0000-000000000001",
            "category_id": "00000000-0000-0000-0000-000000000002",
            "amount": "-1.00",
            "transaction_type": "transfer",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert response.json()["error"]["message"] == "Request validation failed"
