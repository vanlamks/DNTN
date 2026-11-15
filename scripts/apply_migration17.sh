#!/usr/bin/env bash
set -euo pipefail
# Requires PostgreSQL access through DATABASE_URL and pg_dump installed.
: "${DATABASE_URL:?Set DATABASE_URL to your PostgreSQL staging URL first}"
if [[ "$DATABASE_URL" != postgresql* ]]; then echo 'Only PostgreSQL URLs supported for deployment'; exit 2; fi
command -v pg_dump >/dev/null || { echo 'pg_dump missing: install postgresql-client'; exit 2; }
mkdir -p backups
stamp=$(date -u +%Y%m%dT%H%M%SZ)
# pg_dump needs a libpq compatible URL; convert +psycopg scheme without altering credentials.
dump_url="${DATABASE_URL/postgresql+psycopg:\/\//postgresql:\/\/}"
pg_dump --dbname="$dump_url" --format=custom --file="backups/credit_before_v17_${stamp}.dump"
python -m alembic heads
python -m alembic current
python -m alembic upgrade head
python -m alembic current
printf '%s\n' 'Migration applied. Preserve the backup and verify schema + application on staging.'
