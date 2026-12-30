#!/bin/sh
# Loads a dump from stdin into $DATABASE_URL:  gunzip -c db.sql.gz | scripts/restore.sh
set -eu
case ${DATABASE_URL:?} in
  sqlite:///*) file=${DATABASE_URL#sqlite:///}
    [ ! -e "$file" ] || { echo "refusing to overwrite $file" >&2; exit 1; }
    python3 -c 'import sqlite3,sys; sqlite3.connect(sys.argv[1]).executescript(sys.stdin.read())' "$file" ;;
  postgresql*) env=$(python3 "$(dirname "$0")/dbenv.py"); eval "$env"; psql -q -v ON_ERROR_STOP=1 --single-transaction >/dev/null ;;
  mysql*) env=$(python3 "$(dirname "$0")/dbenv.py"); eval "$env"; mysql "$@" ;;
  *) echo "unsupported database" >&2; exit 2 ;;
esac
