# API guide

The full, always-current reference is generated from the code:

- **Swagger UI:** `/api/docs/` (try requests in the browser after signing in)
- **OpenAPI schema:** `/api/schema/` (import into Postman or generate a client)

This page explains the conventions that apply to every endpoint.

## Authentication

JWT bearer tokens. Sign in with email and password:

```http
POST /api/auth/login/
{"email": "accounts@avrfoods.in", "password": "..."}

→ 200 {"access": "...", "refresh": "...", "user": {"id": 4, "full_name": "...", "role": {...}}}
```

Send `Authorization: Bearer <access>` on every other request. Access tokens last 30 minutes. Get a new pair with
`POST /api/auth/refresh/ {"refresh": "..."}`; the old refresh token stops working. `POST /api/auth/logout/` revokes it.

Other sign-in endpoints: `otp/request/` and `otp/login/` (email code), `password/reset/`, `me/`.
There is no public sign-up: accounts are created with `POST /api/users/` (needs the `users` module).

## Permissions

Each endpoint belongs to a module (`products`, `billing`, `payments`, ...). The user's role grants view, create,
edit or delete on each module. Reading needs view; `POST` needs create; `PUT`/`PATCH` and actions such as
`finalize` or `cancel` need edit; `DELETE` needs delete. A missing permission returns **403**.

## Requests and responses

- JSON in and out. Amounts and quantities are **strings** (`"1180.00"`, `"9.500"`) so no precision is lost; send
  them as strings too.
- Dates are `YYYY-MM-DD`; timestamps are ISO 8601 in UTC.
- **Lists are paginated:** `?page=2&page_size=50` (max 200). Responses look like
  `{"count": 120, "next": "...", "previous": null, "results": [...]}`.
- **Search and filter:** `?search=` on most lists, plus filters such as `?status=FINALIZED&customer=12&date_from=2026-04-01`.
- **Errors:** 400 with field errors (`{"gstin": ["Enter a valid 15-character GSTIN."]}`) or a general
  `{"detail": "..."}`. 401 not signed in, 403 not permitted, 404 not found, 429 rate limited.

## Workflows are actions, not edits

State changes go through named actions so the server can enforce the rules and keep history:

| Resource | Actions |
|---|---|
| `orders/{id}/` | `confirm`, `cancel`; `orders/preview/` prices a basket without saving |
| `production/batches/{id}/` | `start`, `consumption`, `output`, `quality`, `complete`, `cancel` |
| `dispatch/{id}/` | `ready`, `dispatch`, `in-transit`, `deliver`, `fail`, `return`, `cancel`, `challan` (GET) |
| `billing/invoices/{id}/` | `finalize`, `cancel`, `email` (POST `{to?, cc?, message?}`), `pdf` (GET); `billing/invoices/from-order/` |
| `payments/customer-payments/{id}/` | `allocate`, `auto-allocate`, `void` |
| `employees/attendance/` | `month/` (GET), `mark/`, `lock/` (POST lock, DELETE unlock), `export/` |

## Files

- Invoice PDF: `GET /api/billing/invoices/{id}/pdf/`
- Reports: `GET /api/reports/{key}/?date_from=&date_to=&export=xlsx` (or `pdf`). The report list is at
  `/api/reports/catalog/`. The parameter is `export`, not `format`: DRF reserves `format`.
- Attendance: `GET /api/employees/attendance/export/?year=2026&month=12&export=xlsx`

## Health

`GET /api/health/` needs no authentication and returns `{"status": "ok", "database": "ok"}`, or 503.
