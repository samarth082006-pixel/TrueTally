# Local Supabase without Docker

For development and tests only. It runs the real Supabase Auth and PostgREST binaries on a private Postgres cluster,
and puts a small gateway in front so the app sees one `SUPABASE_URL`. If you have Docker, `supabase start` is the
better choice.

| Part | What it is |
|---|---|
| Auth | Real Supabase Auth binary |
| Data API | Real PostgREST binary |
| Postgres and RLS | Real Postgres 16 with the migrations from `database/migrations` |
| Storage | **Stand-in** (`gateway.py`). It implements only the calls TrueTally makes and authorises each one against `storage.objects` under RLS |

Setup, in Linux or WSL with Postgres 16 server binaries installed:

```bash
S=~/truetally-stack; mkdir -p $S/bin $S/auth && cd $S
curl -L https://github.com/PostgREST/postgrest/releases/download/v16.6/postgrest-v16.6-linux-static-x86-64.tar.xz | tar xJ -C bin
curl -L https://github.com/supabase/auth/releases/download/v2.199.0/auth-v2.199.0-amd64.tar.xz | tar xJ -C auth
bash dev/local-supabase/stack.sh "$PWD" --reset    # from the repo root; --reset wipes local data
```

Then the gateway and the API:

```bash
cd dev/local-supabase && python -m uvicorn gateway:app --port 54321
python gateway.py          # prints ANON_KEY and SERVICE_ROLE_KEY for your .env files
cd backend && python -m uvicorn app.main:app --port 8000
```
