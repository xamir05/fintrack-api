from datetime import UTC, datetime
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models import Account, Base, Category, Transaction, User


def test_settings_reads_dotenv_and_environment_override(tmp_path, monkeypatch):
    dotenv_url = "sqlite:///./dotenv.db"
    (tmp_path / ".env").write_text(f"DATABASE_URL={dotenv_url}\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    assert Settings().database_url == dotenv_url

    environment_url = "sqlite:///./environment.db"
    monkeypatch.setenv("DATABASE_URL", environment_url)
    assert Settings().database_url == environment_url


def test_settings_normalizes_managed_postgres_urls():
    assert (
        Settings(
            database_url="postgresql://user:pass@db.example.com/fintrack"
        ).database_url
        == "postgresql+psycopg://user:pass@db.example.com/fintrack"
    )
    assert (
        Settings(
            database_url="postgres://user:pass@db.example.com/fintrack"
        ).database_url
        == "postgresql+psycopg://user:pass@db.example.com/fintrack"
    )


def test_initial_migration_creates_all_tables(tmp_path, monkeypatch):
    database_url = f"sqlite:///{tmp_path / 'migration.db'}"
    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()

    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    engine = None
    try:
        command.upgrade(config, "head")
        engine = create_engine(database_url)
        inspector = inspect(engine)
        assert set(inspector.get_table_names()) == {
            "accounts",
            "alembic_version",
            "categories",
            "transactions",
            "users",
        }
        transaction_foreign_keys = inspector.get_foreign_keys("transactions")
        assert {fk["referred_table"] for fk in transaction_foreign_keys} == {
            "accounts",
            "categories",
            "users",
        }
        transaction_indexes = {
            index["name"] for index in inspector.get_indexes("transactions")
        }
        assert {
            "ix_transactions_user_category",
            "ix_transactions_user_occurred_at",
            "ix_transactions_user_type",
        } <= transaction_indexes
    finally:
        if engine is not None:
            engine.dispose()
        get_settings.cache_clear()


def test_financial_models_are_connected_by_relationships():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        user = User(email="person@example.com", hashed_password="hashed")
        account = Account(name="Checking", account_type="bank", user=user)
        category = Category(name="Salary", category_type="income", user=user)
        transaction = Transaction(
            user=user,
            account=account,
            category=category,
            amount=1000,
            transaction_type="income",
            occurred_at=datetime(2026, 1, 1, tzinfo=UTC),
        )
        session.add(transaction)
        session.flush()

        assert transaction.user is user
        assert transaction.account is account
        assert transaction.category is category
        assert transaction in account.transactions
        assert transaction in category.transactions
        assert transaction in user.transactions

    engine.dispose()
