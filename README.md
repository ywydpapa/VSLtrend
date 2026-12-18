# Ship Supply Order Management API

FastAPI starter project for managing vessels, suppliers, ship-supply catalog items, and purchase orders. The initial version is an API-only MVP backed by MariaDB.

## Requirements

- Python 3.11+
- Docker Desktop (for the local MariaDB service)

## Run locally

1. Create and activate a virtual environment, then install dependencies:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. Start MariaDB:

   ```powershell
   docker compose up -d db
   ```

3. Copy `.env.example` to `.env`. Set `MARIADB_PASSWORD` and `MARIADB_ROOT_PASSWORD` to non-default values, and update the password in `DATABASE_URL` to match.

4. Set the connection string and start the API:

   ```powershell
   uvicorn app.main:app --reload
   ```

The API docs are available at <http://127.0.0.1:8000/docs>; health check at <http://127.0.0.1:8000/health>.

## API endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `POST`, `GET` | `/api/v1/vessels` | Create and list/search vessels |
| `GET`, `PATCH` | `/api/v1/vessels/{vessel_id}` | Get or update a vessel |
| `POST`, `GET` | `/api/v1/suppliers` | Create and list/search suppliers |
| `GET`, `PATCH` | `/api/v1/suppliers/{supplier_id}` | Get or update a supplier |
| `POST`, `GET` | `/api/v1/items` | Create and list/search catalog items |
| `GET`, `PATCH` | `/api/v1/items/{item_id}` | Get or update a catalog item |
| `POST`, `GET` | `/api/v1/orders` | Create and list/filter purchase orders |
| `GET` | `/api/v1/orders/{order_id}` | Get an order |
| `PATCH` | `/api/v1/orders/{order_id}/status` | Advance or cancel an order |

Order statuses follow `draft -> submitted -> approved -> ordered -> received`. An order may be cancelled before it is received. Invalid transitions return `409 Conflict`.

Run the tests with:

```powershell
pytest
```
