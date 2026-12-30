#!/bin/sh
# Dumps $DATABASE_URL to stdout:  scripts/backup.sh | gzip > db.sql.gz
set -eu
case ${DATABASE_URL:?} in
  sqlite:///*) file=${DATABASE_URL#sqlite:///}
    [ -f "$file" ] || { echo "no database at $file" >&2; exit 1; }
    python3 -c 'import sqlite3,sys; print(*sqlite3.connect(sys.argv[1]).iterdump(), sep="\n")' "$file" ;;
  postgresql*) env=$(python3 "$(dirname "$0")/dbenv.py"); eval "$env"; pg_dump --clean --if-exists --no-owner ;;
  mysql*) env=$(python3 "$(dirname "$0")/dbenv.py"); eval "$env"; mysqldump --single-transaction --no-tablespaces "$@" ;;
  *) echo "unsupported database" >&2; exit 2 ;;
esac
