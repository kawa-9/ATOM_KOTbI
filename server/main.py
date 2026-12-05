"""Local FoodPhoto server."""
import sqlite3
from pathlib import Path
from uuid import UUID
from contextlib import closing
from fastapi import FastAPI
from pydantic import BaseModel, Field

DB = Path(__file__).with_name("profiles.sqlite3")
app = FastAPI(title="FoodPhoto · локальные профили")

class Profile(BaseModel):
    device_id: UUID
    name: str = Field(min_length=1, max_length=60)
    sex: str = ""
    height: str = ""
    weight: str = ""
    waist: str = ""
    chest: str = ""
    hips: str = ""

@app.get("/health")
def health():
    return {"ok": True}

@app.post("/register")
def register(profile: Profile):
    # The installation identifier stays the same across edits.
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS profiles(
            device_id TEXT PRIMARY KEY, name TEXT, sex TEXT, height TEXT,
            weight TEXT, waist TEXT, chest TEXT, hips TEXT, updated_at TEXT)""")
        db.execute("""INSERT INTO profiles VALUES(?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)
            ON CONFLICT(device_id) DO UPDATE SET name=excluded.name, sex=excluded.sex,
            height=excluded.height, weight=excluded.weight, waist=excluded.waist,
            chest=excluded.chest, hips=excluded.hips, updated_at=CURRENT_TIMESTAMP""",
            (str(profile.device_id), profile.name, profile.sex, profile.height,
             profile.weight, profile.waist, profile.chest, profile.hips))
    return {"saved": True, "device_id": str(profile.device_id)}

from assistant_api import router as assistant_router
app.include_router(assistant_router)

from accounts import router as accounts_router
app.include_router(accounts_router)

from scans import router as scan_router
app.include_router(scan_router)
