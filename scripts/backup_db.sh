#!/usr/bin/env bash
# Back up the AVR Foods database to a compressed file and delete backups older than the retention period.
#
#   DATABASE_URL=postgres://user:pass@host:5432/avr_foods ./scripts/backup_db.sh
#
# Optional: BACKUP_DIR (default ./backups), RETENTION_DAYS (default 30).
# Schedule daily with cron, e.g.:  15 2 * * *  cd /srv/avr_foods && ./scripts/backup_db.sh >> backups/backup.log 2>&1
set -euo pipefail

: "${DATABASE_URL:?Set DATABASE_URL to the database to back up}"
BACKUP_DIR="${BACKUP_DIR:-./backups}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"

mkdir -p "$BACKUP_DIR"
stamp="$(date +%Y%m%d-%H%M%S)"
file="$BACKUP_DIR/avr_foods-$stamp.dump"

# Custom format (-Fc): compressed, and restorable table by table with pg_restore.
pg_dump --format=custom --no-owner --no-privileges --dbname="$DATABASE_URL" --file="$file"

# A backup that cannot be read is not a backup: list its contents to prove it is valid.
pg_restore --list "$file" > /dev/null
echo "Backup written: $file ($(du -h "$file" | cut -f1))"

find "$BACKUP_DIR" -name 'avr_foods-*.dump' -type f -mtime +"$RETENTION_DAYS" -print -delete
