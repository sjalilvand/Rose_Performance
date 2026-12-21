"""FastAPI backend for Rose Performance Radar (100% compatible with original Rose.sqlite3)."""
import hmac
import json
import secrets
import sqlite3
import threading
import time
from contextlib import closing
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Cookie, FastAPI, Form, Header, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from database import DB_PATH, NAMES, digest, get_db, initialize_db, token_hash

ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = ROOT / "static"
MAX_BODY_BYTES = 32 * 1024 * 1024

app = FastAPI(title="رادار رز سفید | API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_attempts: Dict[str, List[float]] = {}
_mutex = threading.Lock()


@app.on_event("startup")
def on_startup() -> None:
    initialize_db()


def _get_role(con: sqlite3.Connection, rose_cookie: Optional[str]) -> Optional[int]:
    if not rose_cookie:
        return None
    row = con.execute(
        "SELECT role FROM sessions WHERE key = ? AND expiry > ?",
        (token_hash(rose_cookie), time.time()),
    ).fetchone()
    return int(row["role"]) if row else None


class SavePayload(BaseModel):
    version: int
    db: Dict[str, Any]


@app.get("/api/health")
def health():
    return {"status": "ok", "db": str(DB_PATH), "users_count": len(NAMES)}


@app.get("/api/me")
def me(rose: Optional[str] = Cookie(default=None)):
    with closing(get_db()) as con:
        r = _get_role(con, rose)
        if r is None:
            return JSONResponse({"authenticated": False}, status_code=401)
        return {
            "authenticated": True,
            "role": r,
            "name": NAMES[r] if 0 <= r < len(NAMES) else f"rose{r:02d}",
            "username": f"rose{r:02d}",
        }


@app.post("/api/login")
@app.post("/login")
def login(
    request: Request,
    response: Response,
    user: str = Form(...),
    password: str = Form(...),
    rose: Optional[str] = Cookie(default=None),
):
    ip = request.client.host if request.client else "unknown"
    now = time.time()
    with _mutex:
        _attempts[ip] = [t for t in _attempts.get(ip, []) if t > now - 60]
        if len(_attempts[ip]) >= 12:
            raise HTTPException(status_code=429, detail="یک دقیقه بعد دوباره تلاش کنید.")
        _attempts[ip].append(now)

    with closing(get_db()) as con, con:
        row = con.execute(
            "SELECT role, salt, hash FROM users WHERE name = ?",
            (user.strip(),),
        ).fetchone()
        salt = row["salt"] if row else bytes(16)
        candidate = digest(password, salt)
        if not row or not hmac.compare_digest(candidate, row["hash"]):
            raise HTTPException(status_code=401, detail="نام کاربری یا رمز عبور صحیح نیست.")
        with _mutex:
            _attempts.pop(ip, None)
        key = secrets.token_urlsafe(32)
        if rose:
            con.execute("DELETE FROM sessions WHERE key = ?", (token_hash(rose),))
        con.execute("DELETE FROM sessions WHERE expiry < ?", (now,))
        con.execute(
            "INSERT INTO sessions VALUES (?, ?, ?)",
            (token_hash(key), int(row["role"]), now + 28800),
        )
        con.commit()

    is_api = request.url.path.startswith("/api/")
    if is_api:
        resp = JSONResponse({
            "ok": True,
            "role": int(row["role"]),
            "name": NAMES[int(row["role"])],
            "username": user.strip(),
        })
    else:
        resp = RedirectResponse(url="/app", status_code=303)
    resp.set_cookie(
        key="rose",
        value=key,
        httponly=True,
        samesite="lax",
        path="/",
        max_age=28800,
    )
    return resp


@app.post("/api/logout")
@app.post("/logout")
def logout(rose: Optional[str] = Cookie(default=None)):
    with closing(get_db()) as con, con:
        if rose:
            con.execute("DELETE FROM sessions WHERE key = ?", (token_hash(rose),))
            con.commit()
    resp = JSONResponse({"ok": True})
    resp.delete_cookie("rose", path="/")
    return resp


@app.get("/api/state")
@app.get("/state")
def get_state(rose: Optional[str] = Cookie(default=None)):
    with closing(get_db()) as con:
        r = _get_role(con, rose)
        if r is None:
            raise HTTPException(status_code=401, detail="نیاز به ورود مجدد دارید.")
        row = con.execute(
            "SELECT version, body FROM state ORDER BY version DESC LIMIT 1"
        ).fetchone()
        return {
            "role": r,
            "name": NAMES[r],
            "version": int(row["version"]) if row else 0,
            "db": json.loads(row["body"]) if row else None,
        }


@app.post("/api/save")
@app.post("/save")
def save_state(
    payload: SavePayload,
    rose: Optional[str] = Cookie(default=None),
    x_radar: Optional[str] = Header(default=None),
):
    with closing(get_db()) as con, con:
        r = _get_role(con, rose)
        if r is None:
            raise HTTPException(status_code=401, detail="نیاز به ورود مجدد دارید.")
        con.execute("BEGIN IMMEDIATE")
        row = con.execute(
            "SELECT version, body FROM state ORDER BY version DESC LIMIT 1"
        ).fetchone()
        ver = int(row["version"]) if row else 0
        if ver != payload.version:
            raise HTTPException(status_code=409, detail="تعارض نسخه: لطفاً آخرین نسخه سرور را دریافت کنید.")
        new_ver = ver + 1
        now_ts = int(time.time())
        body_str = json.dumps(payload.db, ensure_ascii=False, allow_nan=False)
        if len(body_str.encode("utf-8")) > MAX_BODY_BYTES:
            raise HTTPException(status_code=413, detail="حجم داده بیش از حد مجاز است.")
        con.execute("INSERT INTO state VALUES (?, ?, ?, ?)", (new_ver, r, now_ts, body_str))
        con.execute("INSERT INTO activity VALUES (?, ?, ?)", (new_ver, r, now_ts))
        con.execute("DELETE FROM state WHERE version <= ?", (ver - 19,))
        con.commit()
        return {"version": new_ver}


@app.get("/api/activity")
def get_activity(rose: Optional[str] = Cookie(default=None)):
    with closing(get_db()) as con:
        r = _get_role(con, rose)
        if r is None:
            raise HTTPException(status_code=401)
        rows = con.execute(
            "SELECT version, role, at FROM activity ORDER BY version DESC LIMIT 30"
        ).fetchall()
        return [
            {
                "version": int(row["version"]),
                "role": int(row["role"]),
                "name": NAMES[int(row["role"])],
                "at": int(row["at"]),
            }
            for row in rows
        ]


# Serve exact Rose_Performance.html app shell inside FastAPI (100% identical graphics & features)
@app.get("/app", response_class=HTMLResponse)
def serve_rose_app(rose: Optional[str] = Cookie(default=None)):
    with closing(get_db()) as con:
        r = _get_role(con, rose)
        if r is None:
            return RedirectResponse(url="/", status_code=303)
    html_file = STATIC_DIR / "Rose_Performance.html"
    if not html_file.exists():
        raise HTTPException(status_code=404, detail="Rose_Performance.html not found")
    return FileResponse(str(html_file), media_type="text/html; charset=utf-8")


@app.get("/", response_class=HTMLResponse)
def serve_root(rose: Optional[str] = Cookie(default=None)):
    with closing(get_db()) as con:
        r = _get_role(con, rose)
        if r is not None:
            return RedirectResponse(url="/app", status_code=303)
    # Serve React frontend build if available, otherwise built-in styled Persian login
    dist_index = ROOT / "frontend" / "dist" / "index.html"
    if dist_index.exists():
        return FileResponse(str(dist_index), media_type="text/html; charset=utf-8")
    return HTMLResponse(LOGIN_HTML)


# Serve static files
if (STATIC_DIR).exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

LOGIN_HTML = """<!doctype html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>رادار رز سفید | ورود به سامانه</title>
<style>
  *{box-sizing:border-box}
  body{margin:0;font-family:Vazirmatn,Tahoma,sans-serif;background:linear-gradient(135deg,#0f172a 0%,#1e1b4b 50%,#312e81 100%);min-height:100vh;display:grid;place-items:center;padding:20px;color:#0f172a}
  .card{width:100%;max-width:410px;background:rgba(255,255,255,0.96);backdrop-filter:blur(12px);border-radius:20px;padding:32px;box-shadow:0 24px 60px rgba(0,0,0,0.35)}
  .badge{display:inline-block;background:#ede9fe;color:#5b21b6;padding:4px 12px;border-radius:999px;font-size:12px;font-weight:700;margin-bottom:10px}
  h1{margin:0 0 8px;font-size:22px;color:#0f172a}
  p{margin:0 0 22px;font-size:13px;color:#475569;line-height:1.7}
  label{display:block;font-size:13px;font-weight:700;margin-bottom:6px;color:#1e293b}
  input{width:100%;padding:11px 14px;border:1.5px solid #cbd5e1;border-radius:10px;font-size:14px;margin-bottom:16px;outline:none;transition:.2s}
  input:focus{border-color:#4f46e5;box-shadow:0 0 0 3px rgba(79,70,229,.15)}
  button{width:100%;padding:12px;border:0;border-radius:12px;background:linear-gradient(90deg,#4f46e5,#7c3aed);color:#fff;font-size:15px;font-weight:700;cursor:pointer;transition:.2s}
  button:hover{opacity:.94;transform:translateY(-1px)}
  .err{color:#b91c1c;background:#fef2f2;border:1px solid #fecaca;padding:10px;border-radius:10px;font-size:13px;margin-bottom:14px;display:none}
</style>
</head>
<body>
<div class="card">
  <span class="badge">FastAPI + React + SQLite</span>
  <h1>رادار رز سفید</h1>
  <p>سامانه جامع پایش عملکرد، کارنامه، شاخص‌ها و دفاع ماهانه شرکت راه زندگی. با حساب کاربری خود وارد شوید.</p>
  <div id="err" class="err"></div>
  <form id="loginForm" method="post" action="/login">
    <label for="user">نام کاربری</label>
    <input id="user" name="user" placeholder="مثلاً rose00" autocomplete="username" required>
    <label for="password">رمز عبور</label>
    <input id="password" name="password" type="password" autocomplete="current-password" required>
    <button type="submit">ورود به میز کار</button>
  </form>
</div>
</body>
</html>"""
