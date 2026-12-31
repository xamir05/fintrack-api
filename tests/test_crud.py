import csv
from io import StringIO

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
    assert client.get("/transactions", headers=headers).json()["total"] == 1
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
    assert client.get("/transactions", headers=owner_headers).json()["items"] == []
    assert (
        client.get("/reports/spending-by-category", headers=owner_headers).json() == []
    )
    empty_summary = client.get(
        "/reports/monthly-summary?year=2026&month=3", headers=owner_headers
    ).json()
    assert empty_summary["income"] == "0.00"
    assert empty_summary["expenses"] == "0.00"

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


def test_transaction_filters_pagination_and_csv_export(client):
    headers = create_user_headers(client, "reports@example.com")
    account = client.post(
        "/accounts",
        headers=headers,
        json={"name": "Main", "account_type": "bank"},
    ).json()
    food = client.post(
        "/categories",
        headers=headers,
        json={"name": "Food", "category_type": "expense"},
    ).json()
    bills = client.post(
        "/categories",
        headers=headers,
        json={"name": "Bills", "category_type": "expense"},
    ).json()
    salary = client.post(
        "/categories",
        headers=headers,
        json={"name": "Salary", "category_type": "income"},
    ).json()

    entries = [
        ("income", salary, "100.00"),
        ("expense", food, "10.00"),
        ("expense", food, "20.00"),
        ("expense", food, "30.00"),
        ("income", salary, "200.00"),
        ("expense", food, "40.00"),
        ("expense", bills, "50.00"),
        ("expense", bills, "60.00"),
        ("income", salary, "300.00"),
        ("income", salary, "400.00"),
    ]
    for day, (transaction_type, category, amount) in enumerate(entries, start=1):
        response = client.post(
            "/transactions",
            headers=headers,
            json={
                "account_id": account["id"],
                "category_id": category["id"],
                "amount": amount,
                "transaction_type": transaction_type,
                "occurred_at": f"2026-03-{day:02}T12:00:00Z",
                "description": " =1+1" if day == 2 else f"transaction-{day}",
            },
        )
        assert response.status_code == 201

    page = client.get("/transactions?limit=3&offset=3", headers=headers).json()
    assert page["total"] == 10
    assert page["limit"] == 3
    assert page["offset"] == 3
    assert page["page"] == 2
    assert page["total_pages"] == 4
    assert len(page["items"]) == 3
    assert page["items"][0]["occurred_at"].startswith("2026-03-07")

    filtered = client.get(
        "/transactions",
        headers=headers,
        params={
            "start_date": "2026-03-02",
            "end_date": "2026-03-04",
            "category_id": food["id"],
            "transaction_type": "expense",
        },
    ).json()
    assert filtered["total"] == 3
    assert len(filtered["items"]) == 3

    invalid_range = client.get(
        "/transactions?start_date=2026-03-05&end_date=2026-03-01",
        headers=headers,
    )
    assert invalid_range.status_code == 422
    assert client.get("/transactions?limit=0", headers=headers).status_code == 422

    summary = client.get(
        "/reports/monthly-summary?year=2026&month=3", headers=headers
    ).json()
    assert summary == {
        "year": 2026,
        "month": 3,
        "income": "1000.00",
        "expenses": "210.00",
        "balance": "790.00",
    }

    spending = client.get(
        "/reports/spending-by-category?start_date=2026-03-01&end_date=2026-03-07",
        headers=headers,
    ).json()
    assert [(item["category_name"], item["total"]) for item in spending] == [
        ("Food", "100.00"),
        ("Bills", "50.00"),
    ]

    exported = client.get(
        "/transactions/export",
        headers=headers,
        params={"category_id": food["id"], "transaction_type": "expense"},
    )
    assert exported.status_code == 200
    assert exported.headers["content-type"].startswith("text/csv")
    assert 'filename="transactions.csv"' in exported.headers["content-disposition"]
    rows = list(csv.reader(StringIO(exported.text)))
    assert rows[0][-1] == "description"
    assert len(rows) == 5
    assert any(row[-1] == "' =1+1" for row in rows[1:])
