# fintrack-api

API de finanzas personales construida con FastAPI, PostgreSQL y SQLAlchemy.

## Objetivos

- Gestionar ingresos, gastos y categorías.
- Modelar usuarios, cuentas, categorías y transacciones con migraciones Alembic.
- Registrar usuarios e iniciar sesión con JWT.
- Mantener calidad de código desde el primer commit (Ruff, pre-commit y tests).

## Requisitos

- Python 3.12 o superior
- uv (https://docs.astral.sh/uv/)
- Docker Compose

## Base de datos

### PostgreSQL con Docker

    cp .env.example .env
    # Cambia POSTGRES_PASSWORD y DATABASE_URL por una contraseña local
    docker compose up -d db
    uv sync
    uv run alembic upgrade head

### PostgreSQL local en macOS (sin Docker)

1. Instala PostgreSQL 16 con [Postgres.app](https://postgresapp.com/downloads.html) y
   abre la aplicación.
2. Crea la base de datos:
   `/Applications/Postgres.app/Contents/Versions/16/bin/createdb -h localhost -p 5432 fintrack`
3. Configura `DATABASE_URL` en `.env` con tu usuario local de macOS:
   `postgresql+psycopg://<usuario>@localhost:5432/fintrack`
4. Ejecuta `uv sync` y `uv run alembic upgrade head`.

La configuración lee `DATABASE_URL` y `SECRET_KEY` desde `.env`. Genera una clave con
`openssl rand -hex 32` y guárdala como `SECRET_KEY` en `.env`; no guardes credenciales
reales en Git.

## Autenticación

- `POST /auth/register`: registro con email y contraseña de al menos 8 caracteres.
- `POST /auth/login`: recibe `username` (email) y `password` como formulario OAuth2 y
  devuelve un JWT con expiración de 30 minutos.
- `GET /auth/me`: ejemplo de ruta protegida; requiere `Authorization: Bearer <token>`.

## Cuentas, categorías y transacciones

Los endpoints `/accounts`, `/categories` y `/transactions` ofrecen `POST`, `GET` de
colección, `GET /{id}`, `PATCH /{id}` y `DELETE /{id}`. Todas estas rutas requieren JWT;
las consultas y modificaciones se limitan al usuario autenticado. Las transacciones
validan montos positivos y que la cuenta y la categoría pertenezcan al usuario.
Los errores HTTP, de validación y de integridad usan una respuesta JSON consistente.

## Cómo ejecutarlo

    uv sync
    uv run fastapi dev

La documentación interactiva queda en http://127.0.0.1:8000/docs

## Tests

    uv run pytest

La prueba de migración usa una base SQLite temporal aislada; no necesita PostgreSQL activo.
