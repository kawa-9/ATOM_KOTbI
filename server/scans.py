import os
import sys
import io
import json
import time
import logging
import secrets
import threading
from pathlib import Path
from contextlib import closing
from collections import Counter
from functools import lru_cache
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool
from PIL import Image, ImageOps, UnidentifiedImageError
import accounts

root = Path(__file__).resolve().parent
os.environ["YOLO_OFFLINE"] = "true"
os.environ["YOLO_CONFIG_DIR"] = str(root / ".yolo")
router = APIRouter(prefix="/scans")
logger = logging.getLogger(__name__)
pending = {}
cache_lock = threading.Lock()

def database():
    db = accounts.connect()
    db.row_factory = __import__('sqlite3').Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS scenes(
            id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id),
            created_at TEXT DEFAULT CURRENT_TIMESTAMP, source TEXT, photo BLOB,
            counts TEXT, total INTEGER, width INTEGER, height INTEGER,
            inference_ms REAL, model TEXT, detections TEXT);
        CREATE INDEX IF NOT EXISTS by_owner ON scenes(user_id,created_at);
    """)
    return db

def owner(authorization: str = Header(default="")):
    return accounts.resolve(authorization)

@lru_cache(maxsize=1)
def load_model():
    desktop = root.parent / "desktop" / "FruitHackathon"
    sys.path.insert(0, str(desktop / "src"))
    from fruit_app.detector.real import DEFAULT_THRESHOLD, RealModelDetector

    manifest = desktop / "models" / "SHA256SUMS.txt"
    weights = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        checksum, name = line.split(maxsplit=1)
        weights[name] = checksum
    detector = RealModelDetector()
    provenance = json.dumps({
        "weights": weights, "device": "cpu", "pipeline": detector.identifier,
        "confidence": DEFAULT_THRESHOLD,
    })
    return detector, DEFAULT_THRESHOLD, provenance

def analyze(raw, uid, source):
    try:
        with Image.open(io.BytesIO(raw)) as original:
            if original.format not in ("JPEG","PNG") or original.width * original.height > 32000000:
                raise HTTPException(422,"invalid_image")
            image = ImageOps.exif_transpose(original).convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError, UnidentifiedImageError):
        raise HTTPException(422,"invalid_image")
    image.thumbnail((1600,1600))
    try:
        detector, confidence, model = load_model()
        result = detector.predict(io.BytesIO(raw), confidence)
    except (ImportError, OSError, RuntimeError) as error:
        logger.exception("Fruit model unavailable")
        raise HTTPException(503, "fruit_model_unavailable") from error

    scale_x = image.width / result.image_width
    scale_y = image.height / result.image_height
    labels = {"apple": "Яблоко", "banana": "Банан", "pear": "Груша", "orange": "Апельсин"}
    found = sorted(result.detections, key=lambda detection: detection.confidence, reverse=True)
    counts = dict(Counter(labels[d.class_name] for d in found))
    details = [
        dict(name=labels[d.class_name], confidence=d.confidence,
             bbox=[round(value * scale) for value, scale in zip(
                 d.bbox_xyxy, (scale_x, scale_y, scale_x, scale_y))])
        for d in found
    ]
    elapsed = round(result.inference_time_ms, 2)
    buf = io.BytesIO()
    image.save(buf, format="JPEG",quality=92)
    key = secrets.token_hex(16)
    row = (key,uid,source,buf.getvalue(),json.dumps(counts,ensure_ascii=False),len(found),
           image.width,image.height,elapsed,model,json.dumps(details,ensure_ascii=False))
    with cache_lock:
        now = time.monotonic()
        for old in list(pending):
            if pending[old][0] < now:
                del pending[old]
        while len(pending)>=32:
            del pending[next(iter(pending))]
        pending[key]=(now+600,row)
    return dict(id=key,counts=counts,total=len(found))

@router.post("/preview")
async def preview(request: Request, source: str="photo", uid: str=Depends(owner)):
    if source not in ("photo","live"):
        raise HTTPException(422)
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>12*1024*1024:
            raise HTTPException(413)
        raw.extend(chunk)
    return await run_in_threadpool(analyze,raw,uid,source)

@router.post("/{key}/save")
def save(key: str,uid: str=Depends(owner)):
    with closing(database()) as db, db:
        if db.execute("SELECT 1 FROM scenes WHERE id=? AND user_id=?",(key,uid)).fetchone():
            return {"saved":True}
        with cache_lock:
            item = pending.get(key)
        if not item or item[0]<time.monotonic() or item[1][1]!=uid:
            raise HTTPException(404)
        db.execute("""INSERT OR IGNORE INTO scenes
            (id,user_id,source,photo,counts,total,width,height,inference_ms,model,detections)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)""",item[1])
    with cache_lock:
        pending.pop(key,None)
    return {"saved":True}

@router.get("")
def history(uid: str=Depends(owner)):
    with closing(database()) as db:
        rows=db.execute("SELECT id,created_at,counts,total FROM scenes WHERE user_id=? ORDER BY created_at DESC,rowid DESC",(uid,))
        return [dict(row,counts=json.loads(row["counts"])) for row in rows]

@router.get("/{key}/photo")
def photo(key: str,uid: str=Depends(owner)):
    with closing(database()) as db:
        row=db.execute("SELECT photo FROM scenes WHERE user_id=? AND id=?",(uid,key)).fetchone()
    if not row:
        raise HTTPException(404)
    return Response(row[0],media_type="image/jpeg",headers={"Cache-Control":"no-store"})
