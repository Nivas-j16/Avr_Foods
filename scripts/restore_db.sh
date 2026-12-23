#!/usr/bin/env bash
# Restore a backup made by backup_db.sh into a database.
#
#   TARGET_DATABASE_URL=postgres://user:pass@host:5432/avr_foods_restore ./scripts/restore_db.sh backups/avr_foods-20261223-021500.dump
#
# Restore into a NEW, empty database first and check it, then switch the app over.
# Restoring over the live database replaces its data: only do that deliberately (set CONFIRM_OVERWRITE=yes).
set -euo pipefail

file="${1:?Usage: restore_db.sh <backup.dump>}"
: "${TARGET_DATABASE_URL:?Set TARGET_DATABASE_URL to the database to restore into}"

if [[ "${CONFIRM_OVERWRITE:-no}" != "yes" ]]; then
  tables=$(psql "$TARGET_DATABASE_URL" -tAc "select count(*) from information_schema.tables where table_schema='public'")
  if [[ "$tables" != "0" ]]; then
    echo "Target database is not empty ($tables tables). Use an empty database, or set CONFIRM_OVERWRITE=yes." >&2
    exit 1
  fi
fi

pg_restore --no-owner --no-privileges --clean --if-exists --dbname="$TARGET_DATABASE_URL" "$file"
echo "Restored $file"
psql "$TARGET_DATABASE_URL" -tAc "select 'invoices: ' || count(*) from billing_invoice union all select 'customers: ' || count(*) from customers_customer"
