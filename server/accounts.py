import hashlib
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, SecretStr

router = APIRouter(prefix="/auth")
DB = Path(__file__).with_name("accounts.sqlite3")

class Credentials(BaseModel):
    login: str = Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_]{2,31}$")
    password: SecretStr = Field(min_length=8, max_length=128)

def connect():
    db = sqlite3.connect(DB, timeout=10)
    db.execute("""CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY, login TEXT UNIQUE NOT NULL,
        salt BLOB NOT NULL, digest BLOB NOT NULL, rounds INTEGER NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
    return db

def derive(data, salt, rounds):
    return hashlib.pbkdf2_hmac("sha256", data.password.get_secret_value().encode(), salt, rounds)

@router.post("/register", status_code=201)
def register(data: Credentials):
    login = data.login.lower()
    uid = str(uuid4())
    salt = secrets.token_bytes(16)
    rounds = 600000
    digest = derive(data, salt, rounds)
    try:
        with closing(connect()) as db, db:
            db.execute("INSERT INTO users(id,login,salt,digest,rounds) VALUES(?,?,?,?,?)",
                       (uid, login, salt, digest, rounds))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "login_taken")
    return issue(uid, login)

@router.post("/login")
def login(data: Credentials):
    with closing(connect()) as db:
        row = db.execute("SELECT id,login,salt,digest,rounds FROM users WHERE login=?",
                         (data.login.lower(),)).fetchone()
    candidate = derive(data, row[2] if row else bytes(16), row[4] if row else 600000)
    if not row or not secrets.compare_digest(candidate, row[3]):
        raise HTTPException(401, "invalid_credentials")
    return issue(row[0], row[1])

def issue(uid, login):
    import time
    token = secrets.token_urlsafe(32)
    with closing(connect()) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS sessions (hash TEXT PRIMARY KEY, uid TEXT, expiry INTEGER)")
        db.execute("DELETE FROM sessions WHERE expiry <= ?",(time.time(),))
        db.execute("INSERT INTO sessions VALUES(?,?,?)",(hashlib.sha256(token.encode()).hexdigest(),uid,int(time.time())+604800))
    return {"id":uid,"login":login,"token":token}

def resolve(value):
    import time
    if not value.startswith("Bearer "):
        raise HTTPException(401)
    digest = hashlib.sha256(value[7:].encode()).hexdigest()
    with closing(connect()) as db:
        db.execute("CREATE TABLE IF NOT EXISTS sessions (hash TEXT PRIMARY KEY, uid TEXT, expiry INTEGER)")
        row=db.execute("SELECT uid FROM sessions JOIN users ON uid=users.id WHERE hash=? AND expiry>?",(digest,time.time())).fetchone()
    if not row:
        raise HTTPException(401)
    return row[0]
