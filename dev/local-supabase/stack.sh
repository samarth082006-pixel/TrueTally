#!/usr/bin/env bash
# LOCAL DEV/TEST ONLY. Runs Postgres, Supabase Auth and PostgREST from user-space
# binaries in $HOME/truetally-stack (no Docker, no sudo). See README.md.
# Usage: stack.sh <repo-path> [--reset]
set -euo pipefail
REPO=$1; S=$HOME/truetally-stack; PG=/usr/lib/postgresql/16/bin; PGPORT=54322
export PGHOST=127.0.0.1 PGPORT PGUSER=postgres PGDATABASE=postgres
JWT=${LOCAL_JWT_SECRET:-local-dev-jwt-secret-at-least-32-characters-long}
pkill -f "$S/auth/auth" 2>/dev/null || true; pkill -f "$S/bin/postgrest" 2>/dev/null || true
if [ "${2:-}" = "--reset" ] && [ -d "$S/pgdata" ]; then
  "$PG/pg_ctl" -D "$S/pgdata" -m immediate stop >/dev/null 2>&1 || true
  rm -rf "$S/pgdata"
fi
FRESH=0
if [ ! -d "$S/pgdata" ]; then FRESH=1; "$PG/initdb" -D "$S/pgdata" -U postgres -A trust >/dev/null; fi
"$PG/pg_ctl" -D "$S/pgdata" -l "$S/pg.log" -o "-p $PGPORT -k /tmp -c listen_addresses=127.0.0.1" -w start >/dev/null || true
[ $FRESH = 1 ] && psql -qv ON_ERROR_STOP=1 -f "$REPO/dev/local-supabase/bootstrap.sql"
export GOTRUE_API_HOST=127.0.0.1 PORT=9999 API_EXTERNAL_URL=http://127.0.0.1:54321/auth/v1 \
  GOTRUE_DB_DRIVER=postgres DATABASE_URL="postgres://supabase_auth_admin:local-dev@127.0.0.1:$PGPORT/postgres" \
  GOTRUE_DB_DATABASE_URL="postgres://supabase_auth_admin:local-dev@127.0.0.1:$PGPORT/postgres" \
  GOTRUE_SITE_URL=http://localhost:3000 GOTRUE_URI_ALLOW_LIST="http://localhost:3000/**" \
  GOTRUE_JWT_SECRET=$JWT GOTRUE_JWT_EXP=3600 GOTRUE_JWT_AUD=authenticated GOTRUE_JWT_ADMIN_ROLES=service_role \
  GOTRUE_JWT_DEFAULT_GROUP_NAME=authenticated GOTRUE_JWT_ISSUER=http://127.0.0.1:54321/auth/v1 \
  GOTRUE_DISABLE_SIGNUP=false GOTRUE_EXTERNAL_EMAIL_ENABLED=true GOTRUE_MAILER_AUTOCONFIRM=true \
  GOTRUE_SMTP_HOST=127.0.0.1 GOTRUE_SMTP_PORT=2525 GOTRUE_SMTP_ADMIN_EMAIL=dev@truetally.local \
  GOTRUE_SMTP_MAX_FREQUENCY=1s GOTRUE_MAILER_URLPATHS_RECOVERY=/verify GOTRUE_RATE_LIMIT_EMAIL_SENT=1000
cd "$S/auth" && ./auth migrate >"$S/auth-migrate.log" 2>&1
if [ $FRESH = 1 ]; then
  for f in "$REPO"/database/migrations/*.sql; do echo "apply $(basename "$f")"; psql -qv ON_ERROR_STOP=1 -1 -f "$f"; done
fi
"$S/auth/auth" serve >"$S/auth.log" 2>&1 &
PGRST_DB_URI="postgres://authenticator:local-dev@127.0.0.1:$PGPORT/postgres" PGRST_DB_SCHEMAS=public \
  PGRST_DB_ANON_ROLE=anon PGRST_JWT_SECRET=$JWT PGRST_SERVER_PORT=54323 PGRST_SERVER_HOST=127.0.0.1 \
  "$S/bin/postgrest" >"$S/rest.log" 2>&1 &
sleep 2; echo "stack up: pg $PGPORT, auth 9999, rest 54323"
wait
