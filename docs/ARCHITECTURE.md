# Architecture

```mermaid
flowchart LR
  Browser --> Web["Next.js web app"]
  Browser --> API["FastAPI"]
  API --> DB[("PostgreSQL")]
  API -->|search jobs| Workers["Background workers"]
  Workers -->|daily list, price checks| DB
  Workers --> Sources["Amazon, AliExpress, eBay or demo data"]
  Workers --> Email["Resend"]
  API <--> Stripe
```

## Where things are

| Path | What it holds |
| --- | --- |
| `engine/app/api/` | HTTP endpoints, request validation, response shapes |
| `engine/app/services/` | Workflows: daily list, product search, monitoring, cleanup |
| `engine/app/engine/` | The calculations: profit, break points, duty, matching, verdict. No database or web code. |
| `engine/app/extract/` | Reading a price from a page, with voting |
| `engine/app/sources/` | One module per marketplace, plus demo data and brand risk |
| `engine/app/data/` | Duty, fee, return, commission and currency tables, edited without code changes |
| `web/src/app/` | One folder per page |
| `web/src/components/` | Shared interface parts |

## How a product becomes a verdict

1. A source returns listings with a title, price and sales rank.
2. The brand check removes trademarked products from dropshipping and reselling.
3. Supplier candidates are scored against the listing. Below 50% the product shows "Add supplier" instead of a guess.
4. Supplier cost is scaled to the same pack count, and every assumption is recorded for the user.
5. Profit, break points and the verdict are calculated and stored.
6. When a user opens the product, step 5 runs again with their market, channel and cost settings.

Shared facts are stored once. Personal numbers are always calculated, so changing a setting takes effect immediately.

## Decisions and trade-offs

**Job queue in memory.** Workers are threads inside the API process, so there is no extra service to run. The cost: a search in progress is lost on restart. Cleanup marks it failed and the user can retry. Move to a queue such as RQ or Celery when searches need to survive restarts.

**Advisory locks.** Each daily job takes a Postgres lock first, so running two app instances never sends an alert twice.

**Alerts compare with the last alert, not yesterday.** A price that slides 4% a day would otherwise never trigger one.

**Users' own numbers win.** If someone enters a supplier price, monitoring never overwrites it with a scraped one.

**Rate limits are per process.** They stop simple scripts. Behind several instances, add a limit at the proxy.

**SQLite for local use only.** It allows one writer at a time. Production uses PostgreSQL.

## Changing the database

Migrations run when the API starts. After editing `engine/app/models.py`:

```bash
cd engine && alembic revision --autogenerate -m "describe the change"
```

Read the generated file before committing it. Renamed columns look like a drop and an add.
