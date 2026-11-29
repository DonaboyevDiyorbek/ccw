# CLEARWAY — Controlled Pilot v1.1.1

CLEARWAY — yo‘l-transport hodisasini qayd etish, dalillarni yuklash va yaqin hududdagi ogohlantirishlarni ko‘rsatish uchun MVP. Ushbu versiya **nazoratli sinov** uchun tayyorlangan; rasmiy YPX/ichki ishlar tizimi, sug‘urta qarori yoki yuridik dalil platformasi emas.

## 1. Tuzilma

- `Dockerfile` — Render uchun asosiy Docker build.
- `backend/app/` — FastAPI API, Telegram webhook, SQLite va sessiya tekshiruvi.
- `frontend/` — PWA/Mini App va admin panel.
- `render.yaml` — Render Blueprint sozlamasi.
- `scripts/run_android.sh` — Termux ishga tushirish yordamchisi.

Frontend ham backend bilan bitta Render HTTPS manzilida ishlaydi: `/` — ilova, `/admin` — admin panel, `/health` — xizmat holati. Alohida GitHub Pages shart emas.

## 2. Render'ga joylashtirish

1. ZIP arxivini ochib, ichidagi barcha fayl va papkalarni GitHub repozitoriyasining asosiy darajasiga yuklang. `backend/`, `frontend/` papkalari saqlanishi shart. ZIP faylining o‘zini repoga yuklamang va papkalarni bir tekislikka yoymang.
2. Repozitoriya `Private` bo‘lib qolishi mumkin.
3. Render'da `New +` → `Blueprint` orqali repozitoriyani tanlang yoki `New Web Service` ochib `Docker` runtime, Root Directory bo‘sh, Dockerfile `./Dockerfile` qilib belgilang.
4. Birinchi deploy uchun `AUTH_SECRET` va `ADMIN_TOKEN` ni kiriting. Ularni alohida tasodifiy yarating (kompyuterda `python -c "import secrets; print(secrets.token_urlsafe(48))"` buyrug‘ini ikki marta alohida bajaring). `BOT_TOKEN`, `WEBHOOK_SECRET` va `WEBAPP_URL` ni hozircha bo‘sh qoldiring.
5. Birinchi deploy muvaffaqiyatli tugab, Render HTTPS manzili berilgach, `WEBAPP_URL` ga shu manzilni (`https://...onrender.com/`) yozing. Telegram botni yoqmoqchi bo‘lsangiz, keyin `BOT_TOKEN` va alohida 32+ belgili `WEBHOOK_SECRET` ni ham kiriting va redeploy qiling. Bot webhook'ni backend o‘zi ro‘yxatdan o‘tkazadi.
6. `MAX_UPLOAD_MB` — standart 100.
7. Tekshiruv: `https://SIZNING-SERVIS.onrender.com/health` — `ok: true` qaytarishi; `/` ilovani, `/admin` admin panelni ochishi kerak.

**Maxfiy kalitlarni GitHub'ga joylamang va chatga yubormang.** Render Environment Variables'da saqlang. `AUTH_SECRET`, `ADMIN_TOKEN` va `WEBHOOK_SECRET` bir-biridan farqli bo‘lsin.

## 3. Asosiy funksiyalar

- F.I.Sh., telefon va email formatini tekshirib ro‘yxatdan o‘tkazish.
- HMAC imzoli, muddati cheklangan Bearer sessiya tokeni.
- Hodisani ID, vaqt va GPS bilan qayd etish.
- 9 turdagi dalil: umumiy video, g‘ildirak joylari, qoldiq jismlar, avtomobilning 4 tomoni, shikast yaqin plani, haydovchi izohi.
- Umumiy video serverda `ffprobe` orqali kamida 45 soniya ekanini tekshirish.
- Dalil faylining SHA-256 xeshini hisoblash va bazaga yozish.
- Taymerni faqat 9 turdagi dalil serverga saqlangandan keyin boshlash.
- 15 daqiqalik eslatma; bu huquqiy ruxsat emas.
- 5 km gacha yaqin hodisalar bo‘yicha ogohlantirish.
- Foydalanuvchining faqat o‘z hodisalari tarixini ko‘rishi.
- Admin token bilan hodisalar, dalillar xeshi va fayllarni ko‘rish/yuklab olish.
- Telegram bot webhook rejimi; polling bilan birga ishlatilmaydi.
- Offline dalil navbati (qurilma internetga qaytganda qayta yuborishga urinadi).

## 4. Xavfsizlik yaxshilanishlari

- Foydalanuvchi API'lari imzolangan Bearer token bilan himoyalangan.
- Boshqa foydalanuvchining hodisa tarixi, dalillari, ishtirokchilari va taymeriga kirish taqiqlangan.
- Admin API'lari alohida `ADMIN_TOKEN` bilan himoyalangan.
- CORS wildcard o‘rniga aniq originlar bilan cheklangan (tashqi frontend ishlatilsa `CORS_ORIGINS` ga aniq domen qo‘shiladi).
- Fayl kengaytmasi, rasm imzosi, fayl hajmi va video davomiyligi tekshiriladi.
- Yuklangan dalillar uchun SHA-256 xesh saqlanadi.
- Public xaritada faqat taxminiy (3 kasr xonali) koordinata ko‘rsatiladi; foydalanuvchi tavsifi va aloqa ma’lumoti oshkor qilinmaydi.
- Service worker API javoblari va admin sahifasini cache qilmaydi.

## 5. Muhim cheklovlar — hozircha production emas

1. **Ma’lumotlar bazasi:** ushbu versiya SQLite ishlatadi; PostgreSQL adapteri/migratsiyasi kiritilmagan. PostgreSQL qo‘llab-quvvatlanadi deb hisoblamang. Render’da SQLite ishlatish uchun persistent disk kerak; Free rejada lokal disk doimiy emas.
2. Telefon va email OTP bilan tasdiqlanmaydi. Ro‘yxatdan o‘tish kontakt egasini isbotlamaydi. Hozircha bu nazoratli pilot uchun; ommaviy ishga tushirishdan oldin SMS/email OTP yoki Telegram Mini App `initData` tekshiruvi va akkauntni tiklash jarayoni qo‘shilishi shart.
3. Render Free lokal disk doimiy emas. SQLite bazasi va dalil fayllari restart, redeploy yoki instance almashtirilganda yo‘qolishi mumkin. To‘lovli persistent diskda `CLEARWAY_DATA_DIR=/var/data` va `CLEARWAY_EVIDENCE_DIR=/var/data/evidence` qilib sozlash mumkin; bu PostgreSQL o‘rnini bosmaydi. Real hodisalar yoki maxfiy ma’lumotlarni saqlamang. Doimiy foydalanishdan oldin boshqariladigan PostgreSQL va doimiy/object storage, zaxira nusxa va tiklash sinovi kerak.
4. Render Free uxlab qolishi mumkin; Telegram webhook kelganda birinchi javob kechikishi mumkin. Bu doimiy ishlaydigan favqulodda xizmat emas.
5. Telegram orqali avtomatik yaqin hudud push-ogohlantirishlari, YPX/112/103 bilan integratsiya, rasmiy e-protokol yuborish va sug‘urta integratsiyasi yo‘q.
6. SHA-256 fayl o‘zgarganini keyin solishtirishga yordam beradi, ammo o‘zi mustaqil vaqt tamg‘asi, raqamli imzo, zanjirli saqlash yoki yuridik sertifikat bermaydi.
7. 15 daqiqalik taymer faqat eslatma. Avtomobilni ko‘chirish bo‘yicha qarorni YPX ko‘rsatmasi, qonun va xavfsizlikka muvofiq qabul qiling. Dalil yig‘ish uchun tez yordam yoki YPX chaqirishni kechiktirmang.
8. Oddiy xotira ichidagi cheklovlar, audit monitoringi, malware scanning, retention siyosati va huquqiy/privacy review hali to‘liq joriy etilmagan.

## 6. Lokal ishga tushirish

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# Linux/Termux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# .env ichida AUTH_SECRET va ADMIN_TOKEN qiymatlarini alohida kiriting
python -m app
```

Video tekshirish uchun `ffprobe` talab qilinadi. Ubuntu/Debian: `sudo apt install ffmpeg`; Termux: `pkg install ffmpeg`.

## 7. Admin panel

`https://SIZNING-SERVIS.onrender.com/admin` sahifasini oching va Render'dagi `ADMIN_TOKEN` qiymatini kiriting. Tokenni umumiy kompyuterda saqlamang. Admin dalillarni ko‘rishi va yuklab olishi mumkin.

## 8. Favqulodda vaziyat eslatmasi

CLEARWAY faqat yordamchi qayd vositasi. Jarohat, yong‘in yoki xavf bo‘lsa, darhol tegishli favqulodda xizmatlarga murojaat qiling. Ilovadan foydalanish rasmiy organlar ko‘rsatmasini almashtirmaydi.
