# Operations

Routine tasks for whoever runs the system: backups, restores, monitoring and security housekeeping.

## Backups

**Render PostgreSQL (paid plans)** takes automatic daily backups. Check the database's **Recovery** tab in Render
and confirm backups are listed. Higher plans add point-in-time recovery.

**Your own copy.** Keep a second backup outside Render, so a problem with the hosting account cannot take your
data with it. [`scripts/backup_db.sh`](../scripts/backup_db.sh) writes a compressed dump, checks it can be read,
and deletes copies older than `RETENTION_DAYS` (default 30):

```bash
DATABASE_URL='postgres://...external-url...' ./scripts/backup_db.sh
```

Use the database's **External Database URL** from Render, run it from a machine with the PostgreSQL client tools
(version 16), and schedule it daily with cron. Store the files somewhere other than that machine as well
(cloud storage, or an encrypted drive kept off-site).

Recommended retention: daily for 30 days, plus the backup from the last day of each month kept for 8 years.
GST law requires records to be kept for 72 months from the due date of the annual return for that year
(Section 36, CGST Act), which is a little over six years. Confirm the exact period with your accountant.

**Test the backups.** Once a month, restore the latest backup into an empty database (below) and check the
invoice count matches. A backup that has never been restored is not a backup.

## Restore

[`scripts/restore_db.sh`](../scripts/restore_db.sh) restores into an empty database and refuses to overwrite one
that has data, unless you set `CONFIRM_OVERWRITE=yes`.

1. Create a new empty database (in Render: create a database, or `createdb avr_restore`).
2. `TARGET_DATABASE_URL='postgres://.../avr_restore' ./scripts/restore_db.sh backups/avr_foods-YYYYMMDD-HHMMSS.dump`
3. It prints invoice and customer counts. Compare them with what you expect.
4. To make the restored copy live, point the API's `DATABASE_URL` at it and redeploy.

On Windows, run the scripts from Git Bash or WSL with the PostgreSQL client installed, or inside a
`postgres:16` Docker container.

## Monitoring

- **Health check:** `GET /api/health/` returns 200 when the API and database are working. Render uses it to
  decide whether a deploy is healthy, and restarts the service if it fails.
- **Alerts:** in Render, turn on email notifications for failed deploys and service failures. An external uptime
  monitor (for example UptimeRobot, free tier) on the health URL tells you within minutes if the site is down.
- **Logs:** Render → service → Logs. Every request is logged; errors include a stack trace.
- **Audit log:** every create, change, approval, finalisation, cancellation, payment and void is recorded with
  the user and time. View it in the Django admin under **Audit logs**. Sign-in attempts are under **Login history**.

## Security housekeeping

| When | Task |
|---|---|
| After first deploy | Remove `ADMIN_PASSWORD` from Render; change the default admin password if one was used |
| Monthly | Review **Users**: deactivate people who have left; check roles are still right |
| Monthly | Test-restore a backup |
| Every 6 months | Rotate the SMTP password; update dependencies (`pip list --outdated`, `npm outdated`) |
| If a secret leaks | Change `DJANGO_SECRET_KEY` on Render (signs everyone out), change the database password, rotate SMTP |

What is already in place:

- HTTPS only, with HSTS; secure cookies; `X-Frame-Options: DENY` and `nosniff` on both frontend and API.
- Passwords hashed with PBKDF2; minimum length and common-password checks.
- Short-lived access tokens (30 minutes) with rotating refresh tokens; logout and password reset revoke sessions.
- Rate limits: 10 sign-in attempts a minute and 5 code requests an hour per IP address.
- Email codes expire after 10 minutes, are single-use, lock after 5 wrong tries, and are stored only as hashes.
- Every API endpoint checks the user's role and module permission on the server.
- There is one role, Super Admin. A sign-up gets full access as soon as its email is verified, so keep the site's
  address private or put approval back before exposing it publicly. Deactivate accounts under **Users**.
- Finalised invoices cannot be edited or deleted; payments are voided, never deleted.
- The Django admin is at a private path (`ADMIN_URL`).
- The API refuses to start in production without a real secret key.

Known limits to be aware of:

- Sign-in tokens are kept in the browser's local storage. If another script ever ran on the site (cross-site
  scripting) it could read them. The app has no user-supplied HTML, which keeps this risk low.
- Sign-up says when an email is already registered. That is normal for sign-up forms but does reveal which
  emails have accounts.
