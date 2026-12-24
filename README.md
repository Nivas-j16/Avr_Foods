# AVR Foods ERP

Manufacturing, inventory, orders, dispatch, GST billing, manual payments, reports and staff attendance
for AVR Foods (idli and dosa batter manufacturing and B2B distribution).

- **Frontend:** React 19 + TypeScript, Vite, Tailwind CSS, Zustand, React Hook Form + Zod
- **Backend:** Python, Django 4.2, Django REST Framework, JWT authentication
- **Database:** PostgreSQL 16
- **PDFs:** ReportLab (invoices, reports, attendance). WeasyPrint was specified but needs a system GTK/Pango install; see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md#pdf-library).
- **No payment gateway:** payments are received outside the system and recorded manually.

| Document | For |
|---|---|
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | Staff using the system day to day |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Putting it online (Render + Vercel) |
| [docs/OPERATIONS.md](docs/OPERATIONS.md) | Backups, restore, monitoring, security tasks |
| [docs/API.md](docs/API.md) | Developers integrating with the API |

## Modules

| Area | What it covers |
|---|---|
| Masters | Products (HSN, GST, units, price history), customers (addresses, customer prices), suppliers, raw materials |
| Sales | Customer orders with live pricing |
| Manufacturing | Recipes, production plans, batches (start → consumption → output → QC → complete), stock ledger, FEFO, expiry alerts, warehouses |
| Dispatch | Stock reservation, batch allocation, delivery status, returns, printable challan |
| Billing | GST invoices (CGST+SGST or IGST), financial-year numbering, A4 PDF, cancellation with history |
| Payments | Manual receipts split across invoices, advances, voids, customer and supplier ledgers |
| Reports | 22 sales, production, inventory and finance reports with Excel and PDF export |
| People | Employees and monthly attendance with lock and export |
| Admin | Users added by an administrator (no public sign-up), single Super Admin role, audit log, company and invoice settings |

## Repository layout

```
backend/            Django project
  config/           settings, URLs, WSGI
  apps/             one Django app per module (billing, inventory, production, ...)
  common/           shared permissions, pagination, health check, test helpers
  assets/fonts/     DejaVu Sans, bundled so PDFs print ₹ on any server
frontend/           React app (Vite)
  src/pages/        one folder per module
  public/           logo and favicons
docs/               user, deployment, operations and API guides
scripts/            database backup and restore
render.yaml         Render Blueprint (API + PostgreSQL)
.github/workflows/  CI: backend tests on PostgreSQL, deploy checklist, frontend tests and build
```

## Run it locally (Windows)

Needs Python 3.8+ (3.11 recommended), Node 20+, and PostgreSQL (Docker is easiest).

```powershell
# 1. Database
docker run -d --name avr_foods_db -e POSTGRES_USER=avr_foods -e POSTGRES_PASSWORD=devpassword -e POSTGRES_DB=avr_foods -p 5433:5432 postgres:16-alpine

# 2. Backend
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
copy .env.example .env        # then set DJANGO_DEBUG=1, DB_PORT=5433, DB_PASSWORD=devpassword
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py seed_initial_data
$env:ADMIN_EMAIL="you@example.com"; $env:ADMIN_PASSWORD="choose-a-long-password"
.\.venv\Scripts\python manage.py create_admin
.\.venv\Scripts\python manage.py runserver 8100

# 3. Frontend (second terminal)
cd frontend
npm install
npm run dev                   # http://localhost:5173, proxies /api to port 8100
```

Port 8100 is used because port 8000 was taken on the original development machine. In development, verification
and reset codes are printed in the backend terminal instead of being emailed.

## Tests

```powershell
cd backend;  .\.venv\Scripts\python manage.py test apps common    # 170 tests, needs PostgreSQL
cd frontend; npm test                                              # Vitest + Testing Library
```

CI runs both on every push, plus `check --deploy` with production settings, a migrations check and strict
OpenAPI validation.

## Roles

There is one role, **Super Admin**, with full access. `seed_initial_data` creates it, and every user gets it.
There is no public sign-up. The first account is created by `python manage.py create_admin` from `ADMIN_EMAIL` and
`ADMIN_PASSWORD` (it runs automatically on every Render deploy and does nothing once the account exists). After that,
a Super Admin adds staff under **Users → Add user**. Deactivate an account under **Users** to block it.

The per-module permission engine is still in place (`apps/users/roles.py`); the tests use narrower test-only roles
to prove it restricts access, so limited roles can be brought back later.
