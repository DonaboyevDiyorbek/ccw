from datetime import datetime, timezone, timedelta
import base64
import hashlib
import hmac
import json
import time

from aiogram import Dispatcher
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    Message, KeyboardButton, ReplyKeyboardMarkup, WebAppInfo,
    InlineKeyboardButton, InlineKeyboardMarkup,
)
from .config import WEBAPP_URL, PUBLIC_BASE_URL, ADMIN_TOKEN, AUTH_SECRET

# Admin token kutilayotgan Telegram foydalanuvchilari (faqat vaqtinchalik RAMda).
_pending_admin = {}
_attempts = {}


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _issue_admin_ticket(telegram_user_id: int) -> str:
    payload = _b64(json.dumps({
        "typ": "admin",
        "sub": str(telegram_user_id),
        "exp": int((datetime.now(timezone.utc) + timedelta(minutes=10)).timestamp()),
    }, separators=(",", ":")).encode())
    signature = _b64(hmac.new(AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).digest())
    return payload + "." + signature


def create_dispatcher() -> Dispatcher:
    dp = Dispatcher()

    @dp.message(CommandStart())
    async def start(message: Message):
        kb = ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(
                text="🚨 CLEARWAYni ochish",
                web_app=WebAppInfo(url=WEBAPP_URL)
            )]],
            resize_keyboard=True
        )
        await message.answer(
            "CLEARWAY platformasiga xush kelibsiz.\n\n"
            "Bu ilova YPX inspektori o‘rnini bosmaydi. Jarohat yoki og‘ir holatda "
            "darhol YPX va tez yordam chaqiring.\n\n"
            "Administrator bo‘lsangiz, admin panelga kirish uchun /admin buyrug‘ini yuboring.",
            reply_markup=kb
        )

    @dp.message(Command("admin"))
    async def admin_start(message: Message):
        uid = message.from_user.id if message.from_user else 0
        now = time.time()
        attempts, until = _attempts.get(uid, (0, 0))
        if until > now:
            await message.answer("Juda ko‘p urinish. Birozdan keyin qayta urinib ko‘ring.")
            return
        _pending_admin[uid] = now + 120
        await message.answer(
            "Admin panelga kirish uchun Render sozlamalaridagi ADMIN_TOKEN qiymatini yuboring.\n"
            "Token xabaringiz tekshirilgach, xavfsizlik uchun xabar o‘chirib tashlanadi. "
            "Tokenni boshqa hech kimga yubormang. Bekor qilish: /cancel"
        )

    @dp.message(Command("cancel"))
    async def admin_cancel(message: Message):
        uid = message.from_user.id if message.from_user else 0
        _pending_admin.pop(uid, None)
        await message.answer("Admin kirish bekor qilindi.")

    @dp.message()
    async def admin_token_message(message: Message):
        uid = message.from_user.id if message.from_user else 0
        expiry = _pending_admin.get(uid)
        if not expiry:
            return
        if time.time() > expiry:
            _pending_admin.pop(uid, None)
            await message.answer("Vaqt tugadi. Qayta kirish uchun /admin yuboring.")
            return

        supplied = (message.text or "").strip()
        try:
            await message.delete()
        except Exception:
            pass

        if not supplied or not ADMIN_TOKEN or not hmac.compare_digest(
            supplied.encode("utf-8"), ADMIN_TOKEN.encode("utf-8")
        ):
            count, _ = _attempts.get(uid, (0, 0))
            count += 1
            _attempts[uid] = (count, time.time() + 600 if count >= 5 else 0)
            if count >= 5:
                _pending_admin.pop(uid, None)
                await message.answer("Token noto‘g‘ri. 5 ta urinishdan so‘ng kirish 10 daqiqaga bloklandi.")
            else:
                await message.answer("Admin token noto‘g‘ri. Qayta urinib ko‘ring yoki /cancel yuboring.")
            return

        _pending_admin.pop(uid, None)
        _attempts.pop(uid, None)
        ticket = _issue_admin_ticket(uid)
        url = f"{PUBLIC_BASE_URL}/admin?ticket={ticket}"
        keyboard = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="🔐 Admin panelni ochish", url=url)
        ]])
        await message.answer(
            "✅ Admin token tasdiqlandi. Quyidagi tugma orqali admin panelni oching. "
            "Kirish havolasi 10 daqiqa amal qiladi.",
            reply_markup=keyboard
        )

    return dp
