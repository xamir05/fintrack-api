# fintrack-api

API de finanzas personales construida con FastAPI, PostgreSQL y SQLAlchemy.

[![CI](https://github.com/xamir05/fintrack-api/actions/workflows/ci.yml/badge.svg)](https://github.com/xamir05/fintrack-api/actions/workflows/ci.yml)

## Objetivos

- Gestionar ingresos, gastos y categorías.
- Modelar usuarios, cuentas, categorías y transacciones con migraciones Alembic.
- Registrar usuarios e iniciar sesión con JWT.
- Mantener calidad de código desde el primer commit (Ruff, pre-commit y tests).

## Requisitos

- Python 3.12 o superior
- uv (https://docs.astral.sh/uv/)
- PostgreSQL 16 (local o con Docker Compose)

## Base de datos

### PostgreSQL con Docker

    cp .env.example .env
    # Cambia POSTGRES_PASSWORD y DATABASE_URL por una contraseña local
    docker compose up -d db
    uv sync
    uv run alembic upgrade head

### API y PostgreSQL con Docker Compose

Configura `POSTGRES_PASSWORD` (se recomienda un valor hex generado con
`openssl rand -hex 24`) y genera `SECRET_KEY` con `openssl rand -hex 32` en `.env`;
luego ejecuta:

    docker compose up --build

La API queda en http://127.0.0.1:8000/docs. Compose espera a que PostgreSQL esté
disponible, ejecuta las migraciones y arranca la API como usuario no-root. Si el puerto
5432 ya está ocupado en tu Mac, configura `POSTGRES_PORT=5433` en `.env`; el contenedor
de la API seguirá usando la red interna de Compose.

`docker compose down` detiene los servicios y conserva los datos. `docker compose down
-v` también elimina el volumen de PostgreSQL.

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

La lista de transacciones acepta `start_date`, `end_date`, `category_id`,
`transaction_type`, `limit` (1-100, predeterminado 20) y `offset` (predeterminado 0).
Las fechas son inclusivas y se interpretan en UTC. La respuesta incluye `items`,
`total`, `limit`, `offset`, `page` y `total_pages`. `GET /transactions/export` genera
un CSV con los mismos filtros (sin paginación).

Los reportes protegidos son:

- `GET /reports/monthly-summary?year=2026&month=3`: ingresos, gastos y balance del
  mes UTC.
- `GET /reports/spending-by-category?start_date=2026-03-01&end_date=2026-03-31`:
  gastos agrupados por categoría, con fechas inclusivas opcionales.

## Cómo ejecutarlo

    uv sync
    uv run fastapi dev

La documentación interactiva queda en http://127.0.0.1:8000/docs

## Tests

    uv run pytest --cov

Cada prueba usa una base SQLite temporal aislada con claves foráneas habilitadas; no
necesita PostgreSQL activo. La suite genera un informe de cobertura y falla si baja del
80%. La configuración aplica cobertura automáticamente también al ejecutar `uv run pytest`.

## CI/CD

GitHub Actions ejecuta Ruff y `pytest --cov` en cada push y pull request. Al integrar
cambios en `main`, construye la imagen y la publica en GitHub Container Registry como
`ghcr.io/xamir05/fintrack-api`.

## Producción con Render

El Blueprint [render.yaml](./render.yaml) configura un servicio Docker y PostgreSQL
administrado. Conecta el repositorio en Render y aplica el Blueprint; revisa los planes
y costos que Render muestre antes de crear recursos. Render genera `SECRET_KEY`, enlaza
`DATABASE_URL` con la base de datos y ejecuta `alembic upgrade head` antes de cada
despliegue. La app escucha el puerto `PORT` que asigna el proveedor.

Define `CORS_ORIGINS` en Render como una lista separada por comas de orígenes completos,
por ejemplo `https://app.example.com,https://admin.example.com`. El valor vacío no
habilita solicitudes cross-origin y los comodines se rechazan. Las URLs `postgres://`
y `postgresql://` de bases administradas se normalizan al driver psycopg instalado.

```mermaid
flowchart LR
    Client[Cliente] --> API[Render Web Service]
    API --> DB[(Render PostgreSQL)]
    Repo[GitHub] --> Actions[GitHub Actions]
    Actions --> GHCR[GHCR]
    Repo --> API
```

La URL pública se asigna al crear el servicio; añádela aquí después del despliegue.
