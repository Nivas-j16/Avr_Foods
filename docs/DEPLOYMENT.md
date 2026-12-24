# Deployment

The recommended setup puts the **frontend on Vercel** and the **API and PostgreSQL on Render**, in Render's
Singapore region (closest to India). If data must stay in India, use AWS Mumbai (ap-south-1) for the API and RDS
instead; the backend runs the same way there with Gunicorn.

```
Browser ──► Vercel (React app, static) 
   └──────► Render web service (Django + Gunicorn) ──► Render PostgreSQL
                     └── persistent disk (company logo)
```

The browser calls the API directly (not through Vercel), so login rate limits see each user's real IP address.

## 1. Put the code on GitHub

Vercel and Render deploy from a Git repository.

```powershell
cd c:\avr_foods
git add .
git commit -m "AVR Foods ERP"
# create an empty private repository on github.com, then:
git remote add origin https://github.com/<you>/avr-foods.git
git push -u origin main
```

`.env` files are ignored by `.gitignore`. Check `git status` before the first commit: no `.env` must appear.

## 2. API and database on Render

1. In Render, choose **New → Blueprint** and select the repository. Render reads [`render.yaml`](../render.yaml)
   and creates the `avr-foods-db` database and the `avr-foods-api` web service.
2. Render asks for the values marked `sync: false`:

   | Variable | Value |
   |---|---|
   | `DJANGO_ALLOWED_HOSTS` | Your custom API domain if you have one (e.g. `api.avrfoods.in`), otherwise leave empty. The `*.onrender.com` name is added automatically. |
   | `CORS_ALLOWED_ORIGINS` | The frontend address, e.g. `https://avr-foods.vercel.app` (add the custom domain later too, comma-separated) |
   | `CSRF_TRUSTED_ORIGINS` | Same as `CORS_ALLOWED_ORIGINS` |
   | `ADMIN_URL` | An unguessable path for the Django admin, e.g. `manage-7f3k9/` |
   | `ADMIN_EMAIL` / `ADMIN_PASSWORD` | The first Super Admin. Password at least 12 characters. |
   | `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | SMTP for sign-in codes, reset codes and invoice emails (see Email below) |

3. Deploy. Each deploy runs `migrate`, `seed_initial_data` and `create_admin` before the new version goes live.
   All three are safe to repeat.
4. Check `https://<api>.onrender.com/api/health/` returns `{"status": "ok", "database": "ok"}`.
5. **Remove `ADMIN_PASSWORD`** from the service's environment once you have signed in. The account stays.

**Plans.** `render.yaml` uses paid plans on purpose. Free web services sleep when idle (the first request then
takes about a minute), free services have no persistent disk (the uploaded logo would be lost on each deploy),
and free databases expire and have no backups. Check Render's current prices before creating the Blueprint.

## 3. Frontend on Vercel

1. In Vercel, **Add New → Project**, import the repository, and set **Root Directory** to `frontend`.
   Vercel reads [`frontend/vercel.json`](../frontend/vercel.json): Vite build, single-page-app routing, security headers.
2. Add the environment variable `VITE_API_URL` = `https://avr-foods-api.onrender.com` (no trailing slash).
3. Deploy, then put the Vercel address into Render's `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` and
   redeploy the API.

**Netlify instead of Vercel:** use [`frontend/netlify.toml`](../frontend/netlify.toml), set the base directory to
`frontend` and the same `VITE_API_URL`.

## 4. Custom domains

- Frontend: add `erp.avrfoods.in` (example) in Vercel → Domains, and the DNS record it shows.
- API: add `api.avrfoods.in` in Render → Settings → Custom Domains, then add it to `DJANGO_ALLOWED_HOSTS`.
- Update `VITE_API_URL` on Vercel and `CORS_ALLOWED_ORIGINS` / `CSRF_TRUSTED_ORIGINS` on Render to the new names.

Both platforms issue HTTPS certificates automatically. The API redirects HTTP to HTTPS and sends HSTS headers.

## Email

Sign-in codes, password resets and invoice emails need working email. Any SMTP provider works:

| Provider | Host | Notes |
|---|---|---|
| Google Workspace / Gmail | `smtp.gmail.com`, port 587 | Use an App Password, not the account password |
| Zoho Mail | `smtp.zoho.in`, port 587 | Common in India |
| Amazon SES | `email-smtp.ap-south-1.amazonaws.com`, port 587 | Needs domain verification; best deliverability |

Set `DEFAULT_FROM_EMAIL` to an address on your own domain, e.g. `AVR Foods <no-reply@avrfoods.in>`.

## After the first deploy

1. Sign in with `ADMIN_EMAIL`, then remove `ADMIN_PASSWORD` from Render.
2. **Settings:** company name, GSTIN, state, address, bank details, invoice prefix, logo
   (`frontend/public/avr-logo.png` works well).
3. Products: add the HSN code to each product. Customers: check GSTIN and state (they decide CGST+SGST vs IGST).
4. Sign in with `ADMIN_EMAIL`, then add staff under **Users → Add user**. Every user has full access (Super Admin).
5. Confirm a backup exists (see [OPERATIONS.md](OPERATIONS.md)).

## Updating

Push to `main`. Render and Vercel redeploy automatically; database migrations run before the new API version
takes traffic. To roll back, use **Rollback** on the previous deploy in Render or Vercel. Note that a rollback
does not undo database migrations: a migration that removed data needs a restore from backup.

## PDF library

The specification names WeasyPrint. WeasyPrint needs the GTK/Pango system libraries, which are not available on
Render's native Python runtime or on Windows without a separate install. The project uses ReportLab instead,
which is pure Python. All invoice PDF code is in `backend/apps/billing/pdf.py`, so a later switch to WeasyPrint
(for example on a Docker deployment with Pango installed) is contained to that file.

ReportLab is pinned to 4.0.9 because newer releases need Python 3.9+, and the original development machine runs
Python 3.8. The server uses Python 3.11 (`backend/.python-version`). Once local development moves to 3.11, the pin
can be raised.
