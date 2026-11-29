from datetime import datetime, timezone, timedelta
import base64
import hashlib
import hmac
import json
import time

from aiogram import Dispatcher, F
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


def _main_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(
                text="🚨 CLEARWAYni ochish",
                web_app=WebAppInfo(url=WEBAPP_URL),
            )],
            [
                KeyboardButton(text="ℹ️ Yordam"),
                KeyboardButton(text="📋 Foydalanish qoidalari"),
            ],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="Kerakli bo‘limni tanlang",
    )


def create_dispatcher() -> Dispatcher:
    dp = Dispatcher()

    @dp.message(CommandStart())
    async def start(message: Message):
        first_name = message.from_user.first_name if message.from_user else ""
        greeting = f"Assalomu alaykum, {first_name}!\n\n" if first_name else "Assalomu alaykum!\n\n"
        await message.answer(
            greeting
            + "🟢 <b>CLEARWAY</b> — yo‘l hodisalari haqida xabar berish va "
              "ularni xaritada kuzatish platformasi.\n\n"
            "Quyidagi menyudan kerakli bo‘limni tanlang.\n\n"
            "⚠️ CLEARWAY favqulodda xizmatlar o‘rnini bosmaydi. Jarohat yoki "
            "xavfli vaziyatda darhol 112 yoki tegishli xizmatlarga murojaat qiling.\n\n"
            "🔐 Administrator: maxsus kirish uchun /admin buyrug‘ini yuboring.",
            reply_markup=_main_keyboard(),
            parse_mode="HTML",
        )

    @dp.message(Command("help"))
    @dp.message(F.text == "ℹ️ Yordam")
    async def help_message(message: Message):
        await message.answer(
            "ℹ️ <b>CLEARWAY yordam</b>\n\n"
            "1. «🚨 CLEARWAYni ochish» tugmasini bosing.\n"
            "2. Ilovada ro‘yxatdan o‘ting yoki hisobingizga kiring.\n"
            "3. Yo‘l hodisasi haqida xabar yuborish uchun ilovadagi ko‘rsatmalarga amal qiling.\n\n"
            "Muammo yuz bersa, botni qayta ishga tushirish uchun /start yuboring.\n"
            "Administratorlar /admin orqali kiradi.",
            reply_markup=_main_keyboard(),
            parse_mode="HTML",
        )

    @dp.message(Command("rules"))
    @dp.message(F.text == "📋 Foydalanish qoidalari")
    async def rules_message(message: Message):
        await message.answer(
            "📋 <b>Foydalanish qoidalari</b>\n\n"
            "• Faqat haqiqiy va tekshirilgan hodisalar haqida xabar bering.\n"
            "• Soxta xabar, noto‘g‘ri manzil yoki chalg‘ituvchi media joylamang.\n"
            "• Boshqa insonlarning shaxsiy ma’lumotlarini ruxsatsiz tarqatmang.\n"
            "• Hodisa joyida xavfsizlikni birinchi o‘ringa qo‘ying.\n"
            "• Jarohat yoki hayot uchun xavf bo‘lsa, 112 ga qo‘ng‘iroq qiling.\n\n"
            "CLEARWAY rasmiy YPX yoki favqulodda xizmatlar tizimi emas.",
            reply_markup=_main_keyboard(),
            parse_mode="HTML",
        )

    @dp.message(Command("menu"))
    async def menu_message(message: Message):
        await message.answer("Asosiy menyu 👇", reply_markup=_main_keyboard())

    @dp.message(Command("admin"))
    async def admin_start(message: Message):
        uid = message.from_user.id if message.from_user else 0
        now = time.time()
        _, until = _attempts.get(uid, (0, 0))
        if until > now:
            await message.answer("Juda ko‘p urinish. Birozdan keyin qayta urinib ko‘ring.")
            return
        _pending_admin[uid] = now + 120
        await message.answer(
            "🔐 <b>Administrator kirishi</b>\n\n"
            "Render sozlamalaridagi ADMIN_TOKEN qiymatini yuboring. "
            "Token tekshirilgach, yuborgan xabaringiz o‘chiriladi.\n\n"
            "Tokenni hech kimga bermang. Bekor qilish: /cancel",
            parse_mode="HTML",
        )

    @dp.message(Command("cancel"))
    async def admin_cancel(message: Message):
        uid = message.from_user.id if message.from_user else 0
        _pending_admin.pop(uid, None)
        await message.answer("Admin kirish bekor qilindi.", reply_markup=_main_keyboard())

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
            "✅ <b>Admin token tasdiqlandi.</b>\n\n"
            "Quyidagi tugma orqali admin panelni oching. Havola 10 daqiqa amal qiladi.",
            reply_markup=keyboard,
            parse_mode="HTML",
        )

    return dp
