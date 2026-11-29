"""LOCAL DEV/TEST ONLY. Presents one SUPABASE_URL (http://127.0.0.1:54321).

/auth/v1 and /rest/v1 proxy to the real Supabase Auth and PostgREST. /storage/v1 is
a small stand-in for Supabase Storage: it implements only the calls TrueTally makes,
and authorises each one by running it against storage.objects under RLS as the caller.
It also runs an SMTP sink so password-reset emails can be read at GET /_mail.
"""
import asyncio
import json
import os
import time
from pathlib import Path

import httpx
import jwt
import psycopg
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware

SECRET = os.environ.get("LOCAL_JWT_SECRET", "local-dev-jwt-secret-at-least-32-characters-long")
DSN = "host=127.0.0.1 port=54322 user=storage_gateway password=local-dev dbname=postgres"
FILES = Path(os.environ.get("LOCAL_STORAGE_DIR", Path(__file__).parent / ".storage"))
UPSTREAM = {"auth": "http://127.0.0.1:9999", "rest": "http://127.0.0.1:54323"}
MAIL: list[str] = []

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"], expose_headers=["*"])
client = httpx.AsyncClient(timeout=60)


async def smtp(reader, writer):
    async def say(line):
        writer.write(line.encode() + b"\r\n")
        await writer.drain()
    await say("220 sink")
    data = None
    while line := await reader.readline():
        if data is not None:
            if line == b".\r\n":
                MAIL.append("".join(data))
                data = None
                await say("250 ok")
            else:
                data.append(line.decode(errors="replace"))
            continue
        verb = line[:4].upper()
        if verb == b"DATA":
            data = []
            await say("354 go")
        elif verb == b"QUIT":
            await say("221 bye")
            break
        else:
            await say("250 ok")
    writer.close()


@app.on_event("startup")
async def start():
    # Auth runs inside WSL; it reaches this sink only when WSL networking is mirrored.
    app.state.smtp = await asyncio.start_server(smtp, "127.0.0.1", 2525)


@app.get("/_mail")
def mail():
    return MAIL


def claims(request: Request) -> dict:
    token = request.headers.get("authorization", "").removeprefix("Bearer ")
    try:
        return jwt.decode(token, SECRET, algorithms=["HS256"], options={"verify_aud": False}, leeway=10)
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid JWT")


def run(c: dict, sql: str, *args):
    role = c.get("role")
    if role not in ("anon", "authenticated", "service_role"):
        raise HTTPException(403, "bad role")
    with psycopg.connect(DSN) as conn:
        conn.execute(f"set local role {role}")
        conn.execute("select set_config('request.jwt.claims', %s, true), set_config('request.jwt.claim.sub', %s, true)",
                     (json.dumps(c), c.get("sub", "")))
        try:
            return conn.execute(sql, args).fetchall()
        except psycopg.errors.InsufficientPrivilege:
            raise HTTPException(403, "new row violates row-level security policy")
        except psycopg.errors.UniqueViolation:
            raise HTTPException(409, "The resource already exists")


@app.post("/storage/v1/object/sign/{bucket}/{path:path}")
async def sign(bucket: str, path: str, request: Request):
    if not run(claims(request), "select 1 from storage.objects where bucket_id=%s and name=%s", bucket, path):
        raise HTTPException(404, "Object not found")
    ttl = (await request.json()).get("expiresIn", 60)
    token = jwt.encode({"url": f"{bucket}/{path}", "exp": int(time.time()) + ttl}, SECRET, "HS256")
    return {"signedURL": f"/object/sign/{bucket}/{path}?token={token}"}


@app.get("/storage/v1/object/sign/{bucket}/{path:path}")
def signed(bucket: str, path: str, token: str, download: str | None = None):
    try:
        ok = jwt.decode(token, SECRET, algorithms=["HS256"])["url"] == f"{bucket}/{path}"
    except (jwt.PyJWTError, KeyError):
        ok = False
    if not ok:
        raise HTTPException(400, "Invalid signature")
    return serve(bucket, path, download)


@app.post("/storage/v1/object/{bucket}/{path:path}")
async def put(bucket: str, path: str, request: Request):
    body, kind = await request.body(), request.headers.get("content-type", "")
    c = claims(request)
    row = run(c, "select file_size_limit, allowed_mime_types from storage.buckets where id=%s", bucket)
    if not row or len(body) > row[0][0] or kind not in row[0][1]:
        raise HTTPException(400, "Bucket rejected the file")
    run(c, "insert into storage.objects(bucket_id,name,owner_id,metadata) values(%s,%s,%s,%s) returning id",
        bucket, path, c.get("sub"), json.dumps({"mimetype": kind}))
    target = FILES / bucket / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(body)
    return {"Key": f"{bucket}/{path}"}


@app.get("/storage/v1/object/authenticated/{bucket}/{path:path}")
def get(bucket: str, path: str, request: Request):
    if not run(claims(request), "select 1 from storage.objects where bucket_id=%s and name=%s", bucket, path):
        raise HTTPException(404, "Object not found")
    return serve(bucket, path)


@app.delete("/storage/v1/object/{bucket}")
async def remove(bucket: str, request: Request):
    names = (await request.json())["prefixes"]
    gone = run(claims(request), "delete from storage.objects where bucket_id=%s and name=any(%s) returning name", bucket, names)
    for (name,) in gone:
        (FILES / bucket / name).unlink(missing_ok=True)
    return [{"name": n} for (n,) in gone]


def serve(bucket, path, download=None):
    kind = {"pdf": "application/pdf", "png": "image/png"}.get(path.rsplit(".", 1)[-1], "image/jpeg")
    headers = {"content-disposition": f'attachment; filename="{download}"'} if download is not None else {}
    return Response((FILES / bucket / path).read_bytes(), media_type=kind, headers=headers)


@app.api_route("/{service}/v1/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"])
async def proxy(service: str, path: str, request: Request):
    if service not in UPSTREAM:
        raise HTTPException(404)
    headers = {k: v for k, v in request.headers.items() if k not in ("host", "content-length", "apikey", "connection")}
    if "authorization" not in headers and "apikey" in request.headers:
        headers["authorization"] = f"Bearer {request.headers['apikey']}"
    r = await client.request(request.method, f"{UPSTREAM[service]}/{path}", params=request.query_params.multi_items(),
                             headers=headers, content=await request.body())
    skip = {"content-encoding", "content-length", "transfer-encoding", "connection"}
    skip |= {k for k in r.headers if k.lower().startswith("access-control")}
    return Response(r.content, r.status_code, {k: v for k, v in r.headers.items() if k not in skip})


def key(role: str) -> str:
    return jwt.encode({"role": role, "iss": "supabase-local", "exp": 4102444800}, SECRET, "HS256")


if __name__ == "__main__":
    print("ANON_KEY=" + key("anon"))
    print("SERVICE_ROLE_KEY=" + key("service_role"))
