# CLEARWAY v1.1 — xavfsizlik ko‘rigi

## Tuzatilgan
- Foydalanuvchi sessiyasi HMAC-SHA256 bilan imzolanadi va 30 kundan keyin tugaydi.
- Hodisa egasi server tomonda aniqlanadi; client yuborgan user ID ga ishonilmaydi.
- Foydalanuvchi faqat o‘z hodisasi, dalili, ishtirokchisi va taymerini boshqaradi.
- Admin marshrutlari alohida maxfiy token talab qiladi.
- CORS default wildcard emas.
- Upload hajmi va ruxsat etilgan turlar cheklangan; rasm signature tekshiriladi; videolar ffprobe orqali tekshiriladi.
- SHA-256 digest evidence yozuviga qo‘shiladi.
- Public map ma’lumotlari taxminiy koordinata bilan cheklanadi.
- Admin ogohlantirishlari token bilan himoyalangan; radius va tugash muddati tekshiriladi.
- Video `ffprobe` orqali haqiqiy video stream va davomiylik bo‘yicha tekshiriladi.
- Admin sahifasi API matnlarini DOM `textContent` orqali chiqaradi.
- Service worker API/admin javoblarini cache qilmaydi.

## Hali bajarilishi shart
- PostgreSQL adapteri va migratsiyalari; hozirgi build SQLite bilan ishlaydi.
- Telefon/email OTP yoki Telegram `initData` asosida tasdiqlangan login.
- Server-side distributed rate limit, WAF va brute-force himoyasi.
- PostgreSQL + doimiy object storage, backup/restore sinovi.
- Antivirus/malware scanning, evidence retention va audit trail.
- Evidence timestamp/signature va mustaqil integrity verification.
- Maxfiylik siyosati, rozilik, ma’lumotni o‘chirish/eksport qilish, yuridik ko‘rik.

## Sinov chegarasi
Bu arxivda statik syntax/compile va ZIP yaxlitligi tekshiriladi. Render'da jonli deploy, Telegram webhook, Android qurilma, real video kodeklari va ko‘p foydalanuvchili yuklama sinovlari bajarilmagan. Production-ready deb hisoblamang.
