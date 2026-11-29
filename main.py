from datetime import datetime, timezone, timedelta
import asyncio
from pathlib import Path
from uuid import uuid4
from math import radians, sin, cos, asin, sqrt, isfinite
import base64, hashlib, hmac, json, os, re, shutil, subprocess, mimetypes

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Header, Request, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from .db import connect, init_db
from .config import (EVIDENCE_DIR, MAX_UPLOAD_MB, BOT_TOKEN, WEBAPP_URL, PUBLIC_BASE_URL,
                     WEBHOOK_SECRET, WEBHOOK_PATH, AUTH_SECRET, ADMIN_TOKEN, CORS_ORIGINS,
                     SESSION_TTL_DAYS, FRONTEND_DIR)
from .bot import create_dispatcher
from aiogram import Bot
from aiogram.types import Update

app = FastAPI(title="CLEARWAY Controlled Pilot API", version="1.1.1")
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=False,
                   allow_methods=["GET", "POST", "OPTIONS"],
                   allow_headers=["Authorization", "Content-Type", "X-Admin-Token", "X-Telegram-Bot-Api-Secret-Token"])

STANDARD_REQUIRED_EVIDENCE = {"general_video", "wheel_marks", "debris", "vehicle_front", "vehicle_rear",
                              "vehicle_left", "vehicle_right", "damage_closeup", "driver_statement"}
ROAD_BLOCK_TYPE = "Yo‘l to‘silib qolgan"
ONE_CAR_TYPE = "1 mashinali YTH"
ONE_CAR_REQUIRED_EVIDENCE = {"single_car_photo", "single_car_video"}
MULTI_CAR_TYPE = "2 yoki undan ko‘p mashina to‘qnashuvi"
ROAD_BLOCK_REQUIRED_EVIDENCE = {"road_block_photo"}
REQUIRED_EVIDENCE = STANDARD_REQUIRED_EVIDENCE | ROAD_BLOCK_REQUIRED_EVIDENCE | ONE_CAR_REQUIRED_EVIDENCE
ALLOWED_KINDS = REQUIRED_EVIDENCE


def now(): return datetime.now(timezone.utc)
def iso(dt): return dt.isoformat()
def _b64(data: bytes) -> str: return base64.urlsafe_b64encode(data).decode().rstrip("=")
def _unb64(value: str) -> bytes: return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))

def issue_session(user_id: str) -> str:
    payload = _b64(json.dumps({"sub": user_id, "exp": int((now()+timedelta(days=SESSION_TTL_DAYS)).timestamp())}, separators=(",", ":")).encode())
    sig = _b64(hmac.new(AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).digest())
    return payload + "." + sig

def current_user(authorization: str | None) -> str:
    if not AUTH_SECRET or not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Avval tizimga kiring")
    try:
        payload, signature = authorization[7:].split(".", 1)
        expected = _b64(hmac.new(AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(expected, signature): raise ValueError("signature")
        data = json.loads(_unb64(payload))
        if int(data["exp"]) < int(now().timestamp()): raise ValueError("expired")
        uid = str(data["sub"])
        with connect() as con:
            if not con.execute("SELECT 1 FROM users WHERE id=?", (uid,)).fetchone(): raise ValueError("user")
        return uid
    except Exception:
        raise HTTPException(401, "Sessiya yaroqsiz yoki muddati tugagan. Qayta ro‘yxatdan o‘ting")

def require_admin(token: str | None):
    if not token:
        raise HTTPException(401, "Admin token noto‘g‘ri")
    if ADMIN_TOKEN and hmac.compare_digest(ADMIN_TOKEN.encode("utf-8"), token.encode("utf-8")):
        return
    # Telegram bot bergan, 10 daqiqalik imzolangan admin havolasi.
    try:
        payload, signature = token.split(".", 1)
        expected = _b64(hmac.new(AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(expected, signature):
            raise ValueError("signature")
        data = json.loads(_unb64(payload))
        if data.get("typ") != "admin" or int(data.get("exp", 0)) < int(now().timestamp()):
            raise ValueError("expired")
        if not str(data.get("sub", "")).isdigit():
            raise ValueError("subject")
        return
    except Exception:
        raise HTTPException(401, "Admin token noto‘g‘ri yoki Telegram admin havolasi muddati tugagan")

def owned_incident(con, incident_id: str, user_id: str):
    row = con.execute("SELECT * FROM incidents WHERE id=?", (incident_id,)).fetchone()
    if not row: raise HTTPException(404, "Hodisa topilmadi")
    if row["reporter_user_id"] != user_id: raise HTTPException(403, "Bu hodisaga kirish huquqi yo‘q")
    return row

@app.on_event("startup")
async def startup():
    if len(AUTH_SECRET) < 32:
        raise RuntimeError("AUTH_SECRET kamida 32 belgidan iborat bo‘lishi shart")
    if len(ADMIN_TOKEN) < 32:
        raise RuntimeError("ADMIN_TOKEN kamida 32 belgidan iborat bo‘lishi shart")
    if AUTH_SECRET == ADMIN_TOKEN:
        raise RuntimeError("AUTH_SECRET va ADMIN_TOKEN alohida, turli qiymatlar bo‘lishi shart")
    init_db()
    if BOT_TOKEN:
        if not WEBAPP_URL.startswith("https://"): raise RuntimeError("WEBAPP_URL HTTPS manzil bo‘lishi shart")
        if not PUBLIC_BASE_URL.startswith("https://"):
            raise RuntimeError("RENDER_EXTERNAL_URL yoki PUBLIC_BASE_URL HTTPS manzil bo‘lishi shart")
        if len(WEBHOOK_SECRET) < 32 or not re.fullmatch(r"[A-Za-z0-9_-]+", WEBHOOK_SECRET):
            raise RuntimeError("WEBHOOK_SECRET kamida 32 ta A-Z, a-z, 0-9, _ yoki - belgidan iborat bo‘lishi kerak")
        if WEBHOOK_SECRET in {AUTH_SECRET, ADMIN_TOKEN}:
            raise RuntimeError("WEBHOOK_SECRET boshqa maxfiy kalitlardan farq qilishi shart")
        bot = Bot(BOT_TOKEN)
        dp = create_dispatcher()
        await bot.set_webhook(url=f"{PUBLIC_BASE_URL}{WEBHOOK_PATH}", secret_token=WEBHOOK_SECRET,
                              allowed_updates=dp.resolve_used_update_types(), drop_pending_updates=False)
        app.state.telegram_bot, app.state.telegram_dispatcher = bot, dp
    else:
        app.state.telegram_bot = app.state.telegram_dispatcher = None

@app.on_event("shutdown")
async def shutdown():
    bot = getattr(app.state, "telegram_bot", None)
    if bot: await bot.session.close()

@app.post(WEBHOOK_PATH)
async def telegram_webhook(request: Request, x_telegram_bot_api_secret_token: str | None = Header(default=None)):
    bot, dp = getattr(app.state, "telegram_bot", None), getattr(app.state, "telegram_dispatcher", None)
    if not bot or not dp: raise HTTPException(503, "Telegram bot sozlanmagan")
    if not x_telegram_bot_api_secret_token or not hmac.compare_digest(WEBHOOK_SECRET.encode("utf-8"), x_telegram_bot_api_secret_token.encode("utf-8")):
        raise HTTPException(403, "Webhook secret noto‘g‘ri")
    try:
        update = Update.model_validate(await request.json(), context={"bot": bot})
        await dp.feed_update(bot, update)
    except Exception: raise HTTPException(400, "Telegram update noto‘g‘ri")
    return {"ok": True}

@app.get("/health")
def health():
    try:
        with connect() as con:
            con.execute("SELECT COUNT(*) FROM users").fetchone()
    except Exception:
        raise HTTPException(503, "Ma’lumotlar bazasi tayyor emas yoki unga ulanish yo‘q")
    return {"ok": True, "service": "clearway-api", "version": "1.1.1", "time": iso(now())}

class RegistrationCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=7, max_length=24)
    email: str = Field(min_length=5, max_length=254)
    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v):
        v = " ".join(v.split())
        if len(v) < 2: raise ValueError("F.I.Sh. noto‘g‘ri")
        return v

class IncidentCreate(BaseModel):
    incident_type: str = Field(min_length=2, max_length=80)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    description: str = Field(default="", max_length=2000)

class ParticipantCreate(BaseModel):
    display_name: str = Field(min_length=1, max_length=120)
    plate_number: str = Field(default="", max_length=30)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


class WarningCreate(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    message: str = Field(min_length=3, max_length=1000)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    radius_km: float = Field(default=5, ge=0.1, le=20)
    expires_at: str | None = Field(default=None, max_length=40)

    @field_validator("title", "message")
    @classmethod
    def clean_warning_text(cls, value):
        value = " ".join(value.split())
        if not value:
            raise ValueError("Matn bo‘sh bo‘lmasligi kerak")
        return value

@app.post("/api/users/register")
def register_user(payload: RegistrationCreate):
    phone = re.sub(r"[\s()-]", "", payload.phone)
    email = payload.email.strip().lower()
    if not re.fullmatch(r"\+?[0-9]{7,15}", phone): raise HTTPException(422, "Telefon raqam formati noto‘g‘ri")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email): raise HTTPException(422, "Email manzili noto‘g‘ri")
    with connect() as con:
        existing = con.execute("SELECT * FROM users WHERE phone=? OR email=? LIMIT 1", (phone, email)).fetchone()
        if existing:
            if existing["phone"] != phone or existing["email"] != email:
                raise HTTPException(409, "Telefon yoki email boshqa hisobga biriktirilgan. Ma’lumotlarni tekshiring.")
            user_id = existing["id"]
            full_name = existing["full_name"]
            created_at = existing["created_at"]
        else:
            user_id = "CWU-" + uuid4().hex
            try:
                con.execute("INSERT INTO users(id,full_name,phone,email,created_at) VALUES(?,?,?,?,?)",
                            (user_id, payload.full_name, phone, email, iso(now())))
            except Exception as e:
                if "unique" in str(e).lower():
                    raise HTTPException(409, "Telefon yoki email boshqa hisobga biriktirilgan")
                raise
            full_name = payload.full_name
            created_at = iso(now())
    return {"id": user_id, "full_name": full_name, "phone": phone, "email": email,
            "created_at": created_at, "access_token": issue_session(user_id),
            "verification": "unverified_contact", "notice": "Telefon va email OTP orqali tasdiqlanmagan"}

@app.get("/api/users/me")
def get_me(authorization: str | None = Header(default=None)):
    uid = current_user(authorization)
    with connect() as con: row = con.execute("SELECT id,full_name,phone,email,created_at FROM users WHERE id=?", (uid,)).fetchone()
    return dict(row)

@app.get("/api/users/me/incidents")
def my_incidents(authorization: str | None = Header(default=None)):
    uid = current_user(authorization)
    with connect() as con:
        rows = con.execute("SELECT id,incident_type,status,created_at,clear_by,timer_status FROM incidents WHERE reporter_user_id=? ORDER BY created_at DESC LIMIT 200", (uid,)).fetchall()
    return [dict(r) for r in rows]


@app.get("/api/users/{user_id}/incidents")
def user_incidents(user_id: str, authorization: str | None = Header(default=None)):
    uid = current_user(authorization)
    if uid != user_id: raise HTTPException(403, "Boshqa foydalanuvchi tarixiga kirish taqiqlangan")
    with connect() as con:
        rows = con.execute("SELECT id,incident_type,status,created_at,clear_by,timer_status FROM incidents WHERE reporter_user_id=? ORDER BY created_at DESC LIMIT 200", (uid,)).fetchall()
    return [dict(r) for r in rows]

@app.post("/api/incidents")
def create_incident(payload: IncidentCreate, authorization: str | None = Header(default=None)):
    uid = current_user(authorization)
    incident_id = "CW-" + now().strftime("%y%m%d") + "-" + uuid4().hex[:8].upper()
    with connect() as con:
        con.execute("INSERT INTO incidents(id,incident_type,latitude,longitude,created_at,description,reporter_user_id) VALUES(?,?,?,?,?,?,?)",
                     (incident_id, payload.incident_type, payload.latitude, payload.longitude, iso(now()), payload.description, uid))
    return {"id": incident_id, "status": "active", "created_at": iso(now())}

@app.get("/api/incidents/recent")
def recent_incidents():
    cutoff = iso(now() - timedelta(hours=2))
    with connect() as con:
        rows = con.execute(
            "SELECT id,incident_type,latitude,longitude,created_at,status FROM incidents "
            "WHERE created_at>=? ORDER BY created_at DESC LIMIT 1000",
            (cutoff,),
        ).fetchall()
    return [{
        "id": r["id"], "incident_type": r["incident_type"],
        "latitude": round(r["latitude"], 4) if r["latitude"] is not None else None,
        "longitude": round(r["longitude"], 4) if r["longitude"] is not None else None,
        "created_at": r["created_at"], "status": r["status"],
    } for r in rows]


@app.get("/api/incidents/active")
def active_incidents():
    # Only coarse public map data; do not expose reporter identity, description or exact coordinates.
    with connect() as con:
        rows = con.execute("SELECT id,incident_type,latitude,longitude,created_at FROM incidents WHERE status='active' ORDER BY created_at DESC LIMIT 500").fetchall()
    return [{"id": r["id"], "incident_type": r["incident_type"],
             "latitude": round(r["latitude"], 3) if r["latitude"] is not None else None,
             "longitude": round(r["longitude"], 3) if r["longitude"] is not None else None,
             "created_at": r["created_at"]} for r in rows]

@app.get("/api/incidents/{incident_id}")
def get_incident(incident_id: str, authorization: str | None = Header(default=None), x_admin_token: str | None = Header(default=None)):
    uid = None
    if x_admin_token: require_admin(x_admin_token)
    else: uid = current_user(authorization)
    with connect() as con:
        inc = con.execute("SELECT * FROM incidents WHERE id=?", (incident_id,)).fetchone()
        if not inc: raise HTTPException(404, "Hodisa topilmadi")
        if uid and inc["reporter_user_id"] != uid: raise HTTPException(403, "Bu hodisaga kirish huquqi yo‘q")
        ev = con.execute("SELECT id,kind,filename,note,created_at,sha256 FROM evidence WHERE incident_id=? ORDER BY id", (incident_id,)).fetchall()
        ps = con.execute("SELECT id,display_name,plate_number,status,created_at FROM participants WHERE incident_id=? ORDER BY id", (incident_id,)).fetchall()
    return {"incident": dict(inc), "evidence": [dict(x) for x in ev], "participants": [dict(x) for x in ps]}

async def verify_video_duration(path: Path, minimum_seconds: float = 0) -> float:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise HTTPException(
            503,
            "Serverda video tekshirish moduli yo‘q; Docker image ichida ffmpeg bo‘lishi kerak",
        )

    def probe():
        return subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration:stream=codec_type",
             "-of", "json", str(path)],
            capture_output=True, text=True, timeout=25, check=False,
        )

    try:
        result = await asyncio.to_thread(probe)
        if result.returncode != 0:
            raise ValueError("ffprobe returned non-zero status")
        metadata = json.loads(result.stdout or "{}")
        streams = metadata.get("streams") or []
        if not any(item.get("codec_type") == "video" for item in streams):
            raise ValueError("No video stream")
        duration = float((metadata.get("format") or {}).get("duration"))
        if not isfinite(duration) or duration <= 0:
            raise ValueError("Invalid duration")
        if duration < minimum_seconds:
            raise HTTPException(422, f"Video kamida {minimum_seconds:g} soniya bo‘lishi shart")
        return duration
    except HTTPException:
        raise
    except subprocess.TimeoutExpired:
        raise HTTPException(422, "Video tekshirish vaqti tugadi")
    except Exception:
        raise HTTPException(422, "Video fayl yaroqsiz yoki davomiyligini aniqlab bo‘lmadi")

@app.post("/api/incidents/{incident_id}/evidence")
async def upload_evidence(incident_id: str, file: UploadFile = File(...), kind: str = Form(...), note: str = Form(""), authorization: str | None = Header(default=None)):
    uid = current_user(authorization)
    if kind not in ALLOWED_KINDS: raise HTTPException(422, "Dalil turi noto‘g‘ri")
    if len(note) > 1000: raise HTTPException(422, "Izoh juda uzun")
    with connect() as con:
        incident_row = owned_incident(con, incident_id, uid)
        if incident_row["status"] != "active":
            raise HTTPException(409, "Yopilgan hodisaga yangi dalil qo‘shib bo‘lmaydi")
        if incident_row["incident_type"] == ROAD_BLOCK_TYPE:
            if kind != "road_block_photo":
                raise HTTPException(422, "Yo‘l to‘silib qolgan holatda faqat bitta fotosurat dalili qabul qilinadi")
            existing = con.execute("SELECT 1 FROM evidence WHERE incident_id=? LIMIT 1", (incident_id,)).fetchone()
            if existing:
                raise HTTPException(409, "Yo‘l to‘silib qolgan holat uchun bitta rasm allaqachon saqlangan")
        if incident_row["incident_type"] == MULTI_CAR_TYPE and kind not in STANDARD_REQUIRED_EVIDENCE:
            raise HTTPException(422, "Ko‘p avtomobilli YTH uchun belgilangan foto/video dalillarini yuklang")
        if incident_row["incident_type"] == ONE_CAR_TYPE:
            if kind not in ONE_CAR_REQUIRED_EVIDENCE:
                raise HTTPException(422, "Bir avtomobilli YTH uchun bitta surat va bitta video yuklang")
            existing = con.execute("SELECT 1 FROM evidence WHERE incident_id=? AND kind=? LIMIT 1", (incident_id, kind)).fetchone()
            if existing:
                raise HTTPException(409, "Bu turdagi dalil allaqachon yuklangan")
        if incident_row["incident_type"] not in {ROAD_BLOCK_TYPE, MULTI_CAR_TYPE, ONE_CAR_TYPE}:
            raise HTTPException(422, "Bu hodisa turida dalil yuklash talab qilinmaydi")
    suffix = Path(file.filename or "evidence.bin").suffix.lower()
    allowed = {".jpg", ".jpeg", ".png", ".webp", ".mp4", ".mov", ".m4v", ".webm", ".3gp"}
    if suffix not in allowed: raise HTTPException(415, "Faqat JPG, PNG, WEBP, MP4, MOV, WEBM yoki 3GP fayl qabul qilinadi")
    if kind in {"road_block_photo", "single_car_photo"} and suffix not in {".jpg", ".jpeg", ".png", ".webp"}:
        raise HTTPException(422, "Bu dalil turi uchun faqat surat yuklang")
    if kind in {"general_video", "driver_statement", "single_car_video"} and suffix not in {".mp4", ".mov", ".m4v", ".webm", ".3gp"}:
        raise HTTPException(422, "Bu dalil turi uchun video yuklang")
    if kind not in {"general_video", "driver_statement", "single_car_video"} and suffix in {".mp4", ".mov", ".m4v", ".webm", ".3gp"}:
        raise HTTPException(422, "Bu dalil turi uchun surat yuklang")
    safe = Path(file.filename or "evidence.bin").name.replace(" ", "_")[:180]
    target_dir = EVIDENCE_DIR / incident_id
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / (uuid4().hex + suffix)
    size = 0
    digest = hashlib.sha256()
    duration_seconds = None
    try:
        with target.open("wb") as out:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_MB * 1024 * 1024: raise HTTPException(413, f"Fayl {MAX_UPLOAD_MB} MB limitdan katta")
                digest.update(chunk)
                out.write(chunk)
        if size == 0: raise HTTPException(400, "Bo‘sh fayl yuklab bo‘lmaydi")
        if suffix in {".mp4", ".mov", ".m4v", ".webm", ".3gp"}:
            duration_seconds = await verify_video_duration(target, 45 if kind == "general_video" else 0)
        else:
            with target.open("rb") as stream: head = stream.read(16)
            valid = ((suffix in {".jpg", ".jpeg"} and head.startswith(b"\xff\xd8\xff")) or
                     (suffix == ".png" and head.startswith(b"\x89PNG\r\n\x1a\n")) or
                     (suffix == ".webp" and head.startswith(b"RIFF") and head[8:12] == b"WEBP"))
            if not valid: raise HTTPException(415, "Fayl kengaytmasi va haqiqiy formati mos emas")
        with connect() as con:
            cur = con.execute("INSERT INTO evidence(incident_id,kind,filename,stored_path,note,created_at,sha256) VALUES(?,?,?,?,?,?,?)",
                              (incident_id, kind, safe, str(target), note, iso(now()), digest.hexdigest()))
            evidence_id = cur.lastrowid
    except Exception:
        target.unlink(missing_ok=True)
        raise
    finally:
        await file.close()
    return {"id": evidence_id, "filename": safe, "kind": kind, "bytes": size,
            "duration_seconds": duration_seconds, "sha256": digest.hexdigest(), "saved": True}

@app.get("/api/incidents/{incident_id}/public")
def public_incident(incident_id: str):
    # Public one-car incident evidence is intentionally visible to all app users.
    with connect() as con:
        inc = con.execute(
            "SELECT id,incident_type,created_at,status,latitude,longitude FROM incidents WHERE id=?",
            (incident_id,),
        ).fetchone()
        if not inc or inc["incident_type"] != ONE_CAR_TYPE:
            raise HTTPException(404, "Ommaviy ko‘rish uchun hodisa topilmadi")
        rows = con.execute(
            "SELECT id,kind,created_at,stored_path FROM evidence WHERE incident_id=? ORDER BY id",
            (incident_id,),
        ).fetchall()
    media = []
    for row in rows:
        path = Path(row["stored_path"]).resolve()
        if not path.is_relative_to(EVIDENCE_DIR.resolve()) or not path.is_file():
            continue
        media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        media.append({
            "id": row["id"], "kind": row["kind"], "created_at": row["created_at"],
            "media_type": media_type, "url": f"/api/evidence/public/{row['id']}",
        })
    return {
        "incident": {
            "id": inc["id"], "incident_type": inc["incident_type"],
            "created_at": inc["created_at"], "status": inc["status"],
            "latitude": round(inc["latitude"], 3) if inc["latitude"] is not None else None,
            "longitude": round(inc["longitude"], 3) if inc["longitude"] is not None else None,
        },
        "evidence": media,
    }


@app.get("/api/evidence/public/{evidence_id}")
def public_evidence(evidence_id: int):
    with connect() as con:
        row = con.execute(
            "SELECT e.stored_path,e.filename,i.incident_type FROM evidence e "
            "JOIN incidents i ON i.id=e.incident_id WHERE e.id=?",
            (evidence_id,),
        ).fetchone()
    if not row or row["incident_type"] != ONE_CAR_TYPE:
        raise HTTPException(404, "Ommaviy dalil topilmadi")
    path = Path(row["stored_path"]).resolve()
    if not path.is_relative_to(EVIDENCE_DIR.resolve()) or not path.is_file():
        raise HTTPException(404, "Fayl topilmadi")
    return FileResponse(path, media_type=mimetypes.guess_type(path.name)[0] or "application/octet-stream")


@app.post("/api/incidents/{incident_id}/participants")
def add_participant(incident_id: str, payload: ParticipantCreate, authorization: str | None = Header(default=None)):
    uid = current_user(authorization)
    with connect() as con:
        incident_row = owned_incident(con, incident_id, uid)
        if incident_row["status"] != "active":
            raise HTTPException(409, "Yopilgan hodisaga ishtirokchi qo‘shib bo‘lmaydi")
        cur = con.execute("INSERT INTO participants(incident_id,display_name,plate_number,created_at,latitude,longitude) VALUES(?,?,?,?,?,?)",
                          (incident_id, payload.display_name, payload.plate_number, iso(now()), payload.latitude, payload.longitude))
    return {"participant_id": cur.lastrowid}

@app.post("/api/incidents/{incident_id}/timer/start")
def start_timer(incident_id: str, authorization: str | None = Header(default=None)):
    uid = current_user(authorization)
    started = now(); deadline = started + timedelta(minutes=15)
    with connect() as con:
        incident = owned_incident(con, incident_id, uid)
        if incident["status"] != "active": raise HTTPException(404, "Faol hodisa topilmadi")
        if incident["incident_type"] != MULTI_CAR_TYPE:
            return {"ok": True, "required": False, "status": "not_required"}
        if incident["timer_status"] == "running":
            raise HTTPException(409, "15 daqiqalik taymer allaqachon ishga tushirilgan")
        saved = {r["kind"] for r in con.execute("SELECT DISTINCT kind FROM evidence WHERE incident_id=?", (incident_id,)).fetchall()}
        required = STANDARD_REQUIRED_EVIDENCE
        missing = sorted(required - saved)
        if missing: raise HTTPException(409, {"message": "Taymerdan oldin barcha majburiy dalillar serverga saqlanishi kerak", "missing_evidence": missing})
        con.execute("UPDATE incidents SET timer_started_at=?,clear_by=?,timer_status='running' WHERE id=?", (iso(started), iso(deadline), incident_id))
    return {"started_at": iso(started), "clear_by": iso(deadline), "seconds": 900}

@app.post("/api/incidents/{incident_id}/timer/acknowledge")
def acknowledge_timer(incident_id: str, authorization: str | None = Header(default=None)):
    uid = current_user(authorization)
    with connect() as con:
        owned_incident(con, incident_id, uid)
        cur = con.execute("UPDATE incidents SET timer_status='acknowledged' WHERE id=? AND timer_status='running'", (incident_id,))
        if not cur.rowcount: raise HTTPException(400, "Taymer faol emas")
    return {"ok": True, "status": "acknowledged"}

@app.post("/api/incidents/{incident_id}/close")
def close_incident(incident_id: str, authorization: str | None = Header(default=None)):
    uid = current_user(authorization)
    with connect() as con:
        owned_incident(con, incident_id, uid)
        cur = con.execute("UPDATE incidents SET status='closed',timer_status='completed' WHERE id=? AND status='active'", (incident_id,))
        if not cur.rowcount: raise HTTPException(404, "Faol hodisa topilmadi")
    return {"ok": True}

@app.get("/api/warnings/nearby")
def nearby_warnings(
    lat: float = Query(ge=-90, le=90),
    lon: float = Query(ge=-180, le=180),
    radius_km: float = Query(default=5, ge=0.1, le=20),
):
    results = []
    with connect() as con:
        incidents = con.execute(
            "SELECT id,incident_type,latitude,longitude,created_at FROM incidents "
            "WHERE status='active' AND latitude IS NOT NULL AND longitude IS NOT NULL"
        ).fetchall()
        warnings = con.execute(
            "SELECT id,title,message,latitude,longitude,radius_km,created_at,expires_at "
            "FROM warnings WHERE active=1"
        ).fetchall()

    for row in incidents:
        dlat, dlon = radians(row["latitude"]-lat), radians(row["longitude"]-lon)
        a = sin(dlat/2)**2 + cos(radians(lat))*cos(radians(row["latitude"]))*sin(dlon/2)**2
        distance = 6371 * 2 * asin(sqrt(min(1.0, max(0.0, a))))
        if distance <= radius_km:
            results.append({
                "source": "incident", "incident_type": row["incident_type"],
                "distance_km": round(distance, 1), "created_at": row["created_at"],
                "warning": "Bu hududda YTH qayd etilgan. Tezlikni kamaytiring va ehtiyot bo‘ling.",
            })

    current = now()
    for row in warnings:
        if row["expires_at"]:
            try:
                expiry = datetime.fromisoformat(row["expires_at"].replace("Z", "+00:00"))
                if expiry.tzinfo is None:
                    expiry = expiry.replace(tzinfo=timezone.utc)
                if expiry <= current:
                    continue
            except ValueError:
                continue
        dlat, dlon = radians(row["latitude"]-lat), radians(row["longitude"]-lon)
        a = sin(dlat/2)**2 + cos(radians(lat))*cos(radians(row["latitude"]))*sin(dlon/2)**2
        distance = 6371 * 2 * asin(sqrt(min(1.0, max(0.0, a))))
        if distance <= min(radius_km, row["radius_km"]):
            results.append({
                "source": "admin_warning", "incident_type": row["title"],
                "distance_km": round(distance, 1), "created_at": row["created_at"],
                "warning": row["message"],
            })
    return sorted(results, key=lambda item: item["distance_km"])

@app.get("/api/admin/warnings")
def admin_list_warnings(x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    with connect() as con:
        rows = con.execute("SELECT * FROM warnings ORDER BY created_at DESC LIMIT 500").fetchall()
    return [dict(row) for row in rows]


@app.post("/api/admin/warnings")
def admin_create_warning(payload: WarningCreate, x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    if payload.expires_at:
        try:
            expiry = datetime.fromisoformat(payload.expires_at.replace("Z", "+00:00"))
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)
            if expiry <= now():
                raise HTTPException(422, "Ogohlantirish tugash vaqti kelajakda bo‘lishi kerak")
        except ValueError:
            raise HTTPException(422, "expires_at ISO 8601 formatida bo‘lishi kerak")
    warning_id = "CWW-" + uuid4().hex[:12].upper()
    with connect() as con:
        con.execute(
            "INSERT INTO warnings(id,title,message,latitude,longitude,radius_km,active,created_at,expires_at) "
            "VALUES(?,?,?,?,?,?,1,?,?)",
            (warning_id, payload.title.strip(), payload.message.strip(), payload.latitude,
             payload.longitude, payload.radius_km, iso(now()), payload.expires_at),
        )
    return {"id": warning_id, "active": True}


@app.post("/api/admin/warnings/{warning_id}/deactivate")
def admin_deactivate_warning(warning_id: str, x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    with connect() as con:
        cur = con.execute("UPDATE warnings SET active=0 WHERE id=? AND active=1", (warning_id,))
        if not cur.rowcount:
            raise HTTPException(404, "Faol ogohlantirish topilmadi")
    return {"ok": True, "active": False}


@app.get("/api/admin/incidents")
def admin_incidents(x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    with connect() as con:
        rows = con.execute(
            "SELECT i.*,u.full_name AS reporter_full_name,u.phone AS reporter_phone,u.email AS reporter_email "
            "FROM incidents i LEFT JOIN users u ON u.id=i.reporter_user_id "
            "ORDER BY i.created_at DESC LIMIT 500"
        ).fetchall()
    return [dict(r) for r in rows]

@app.get("/api/admin/incidents/{incident_id}")
def admin_incident(incident_id: str, x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    with connect() as con:
        inc = con.execute(
            "SELECT i.*,u.full_name AS reporter_full_name,u.phone AS reporter_phone,u.email AS reporter_email "
            "FROM incidents i LEFT JOIN users u ON u.id=i.reporter_user_id WHERE i.id=?",
            (incident_id,),
        ).fetchone()
        if not inc: raise HTTPException(404, "Hodisa topilmadi")
        ev = con.execute("SELECT id,kind,filename,note,created_at,sha256 FROM evidence WHERE incident_id=? ORDER BY id", (incident_id,)).fetchall()
        ps = con.execute("SELECT id,display_name,plate_number,status,created_at FROM participants WHERE incident_id=? ORDER BY id", (incident_id,)).fetchall()
    return {"incident": dict(inc), "evidence": [dict(x) for x in ev], "participants": [dict(x) for x in ps]}

@app.get("/api/admin/evidence/{evidence_id}")
def admin_evidence(evidence_id: int, x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    with connect() as con: row = con.execute("SELECT * FROM evidence WHERE id=?", (evidence_id,)).fetchone()
    if not row: raise HTTPException(404, "Dalil topilmadi")
    path = Path(row["stored_path"]).resolve()
    if not path.is_relative_to(EVIDENCE_DIR.resolve()) or not path.is_file(): raise HTTPException(404, "Fayl topilmadi")
    return FileResponse(path, filename=row["filename"])


# Serve the Mini App and admin page from the same HTTPS Render service.
@app.get("/", include_in_schema=False)
def frontend_home():
    index = FRONTEND_DIR / "index.html"
    if not index.is_file(): raise HTTPException(404, "Frontend fayllari topilmadi")
    return FileResponse(index)

@app.get("/admin", include_in_schema=False)
def frontend_admin():
    page = FRONTEND_DIR / "admin.html"
    if not page.is_file(): raise HTTPException(404, "Admin sahifasi topilmadi")
    return FileResponse(page)

if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
