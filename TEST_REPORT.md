# CLEARWAY v1.1.1 — tuzatish va tekshiruv hisoboti

## Ushbu arxivda bajarilgan tuzatishlar
- Video tekshiruvi `ffprobe` JSON natijasini tekshiradi, video stream mavjudligini tasdiqlaydi, timeoutni ushlaydi va davomiylikni qaytaradi.
- `ffprobe` chaqiruvi async endpoint ichida alohida thread’da bajariladi.
- `/health` ma’lumotlar bazasidagi `users` jadvaliga so‘rov yuborib, DB tayyorligini ham tekshiradi.
- Admin ogohlantirishlarini yaratish, ro‘yxatlash va o‘chirish endpointlari qo‘shildi.
- Yaqin atrofdagi ogohlantirishlar hodisalar va admin yaratgan ogohlantirishlarni birga qaytaradi; tugash muddati va radius hisobga olinadi.
- Admin sahifasiga ogohlantirish yaratish/o‘chirish interfeysi qo‘shildi.
- Yopilgan hodisaga dalil yoki ishtirokchi qo‘shish taqiqlanadi.
- Taymer ishga tushgan bo‘lsa, qayta boshlash orqali deadline reset qilinmaydi.
- `MAX_UPLOAD_MB` va `SESSION_TTL_DAYS` noto‘g‘ri butun son bo‘lsa, konfiguratsiya aniq xato beradi.
- Ilova versiyasi 1.1.1 ga yangilandi.

## Bajarilgan tekshiruvlar
| Tekshiruv | Natija |
|---|---|
| Python `py_compile` barcha backend fayllari | Muvaffaqiyatli |
| `node --check frontend/app.js` | Muvaffaqiyatli |
| `node --check frontend/sw.js` | Muvaffaqiyatli |
| Admin sahifa ichki JavaScript sintaksisi | Muvaffaqiyatli |
| `render.yaml` YAML parse | Muvaffaqiyatli |
| FastAPI import / startup (Telegram moduli test stub bilan) | Muvaffaqiyatli |
| `/health` DB bilan | Muvaffaqiyatli |
| Ro‘yxatdan o‘tish va Bearer sessiya | Muvaffaqiyatli |
| Hodisa yaratish va active ro‘yxati | Muvaffaqiyatli |
| Hodisa egasi ruxsati / ruxsatsiz so‘rov | Muvaffaqiyatli (200 / 401) |
| Admin ogohlantirish yaratish | Muvaffaqiyatli |
| Yaqin ogohlantirishlarni qaytarish | Muvaffaqiyatli |
| Ogohlantirishni o‘chirish | Muvaffaqiyatli |
| To‘liq dependency install | Bajarilmadi: tashqi paket indeksiga internet/DNS ulanishi yo‘q |
| Telegram jonli webhook | Bajarilmadi |
| Docker build | Bajarilmadi: Docker CLI mavjud emas |
| Render deploy / haqiqiy URL smoke test | Bajarilmadi |
| PostgreSQL | Qo‘llab-quvvatlash ushbu arxivda mavjud emas |
| Android/Termux qurilma testi | Bajarilmadi |

## Muhim cheklovlar
- SQLite yagona DB backend. PostgreSQL adapteri qo‘shilmagan.
- Render Free lokal disk doimiy emas; persistent disk yoki tashqi object storage bo‘lmasa dalillar va DB yo‘qolishi mumkin.
- Telegram kutubxonasi `aiogram` test muhitida o‘rnatilmagani sababli import smoke testda stub bilan almashtirildi; haqiqiy bot ishga tushishi va webhook Telegram bilan tekshirilmagan.
- OTP, Telegram `initData` verifikatsiyasi, rate limiting, malware scan, backup/restore va yuridik ko‘rik yo‘q.
- Ushbu natija controlled pilot uchun; production-ready yoki yuridik dalil tizimi deb baholanmasin.
