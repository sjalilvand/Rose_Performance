"""SQLite database layer for Rose Performance Radar (FastAPI backend)."""
import hashlib
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "Rose.sqlite3"
ACCOUNTS_FILE = ROOT / "accounts.txt"

NAMES = [
    "ثبت برنامه‌ریزی",
    "مسئول دفتر",
    "مدیرعامل",
    "مدیر برنامه‌ریزی و فناوری",
    "مدیر مالی و اداری",
    "مدیر آموزش",
    "مدیر نظارت حرفه‌ای",
    "رها",
    "آرمان",
    "بهار",
    "نوید",
    "سارا",
    "کیان",
    "نسترن",
    "سامان",
]


def get_db() -> sqlite3.Connection:
    con = sqlite3.connect(str(DB_PATH), timeout=10)
    con.row_factory = sqlite3.Row
    return con


def digest(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 600_000)


def token_hash(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def initialize_db() -> None:
    with closing(get_db()) as con, con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            name TEXT PRIMARY KEY,
            role INTEGER UNIQUE,
            salt BLOB,
            hash BLOB
        );
        CREATE TABLE IF NOT EXISTS sessions (
            key TEXT PRIMARY KEY,
            role INTEGER,
            expiry REAL
        );
        CREATE TABLE IF NOT EXISTS state (
            version INTEGER PRIMARY KEY,
            role INTEGER,
            at INTEGER,
            body TEXT
        );
        CREATE TABLE IF NOT EXISTS activity (
            version INTEGER PRIMARY KEY,
            role INTEGER,
            at INTEGER
        );
        """)
        count = con.execute("SELECT count(*) FROM users").fetchone()[0]
        if count == 0:
            lines = ["# Rose Radar (FastAPI + React + SQLite) • username   password   role"]
            for r, role_name in enumerate(NAMES):
                u = f"rose{r:02d}"
                pw = secrets.token_urlsafe(15)
                salt = secrets.token_bytes(16)
                con.execute(
                    "INSERT INTO users VALUES (?, ?, ?, ?)",
                    (u, r, salt, digest(pw, salt)),
                )
                lines.append(f"{u}   {pw}   {role_name}")
            ACCOUNTS_FILE.write_text("\n".join(lines), encoding="utf-8-sig")
            print(f"15 accounts created in {ACCOUNTS_FILE}", flush=True)
        con.execute("DELETE FROM sessions")
