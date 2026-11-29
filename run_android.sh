#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../backend"
command -v python >/dev/null || { echo "Avval Termux'da python o‘rnating: pkg install python"; exit 1; }
if ! command -v ffprobe >/dev/null; then
  echo "Video davomiyligini serverda tekshirish uchun ffmpeg kerak: pkg install ffmpeg"
  exit 1
fi
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if [ ! -f .env ]; then cp .env.example .env; echo ".env yaratildi. AUTH_SECRET va ADMIN_TOKEN qiymatlarini kiriting."; fi
echo "Backendni ishga tushirish:"
echo "cd backend && python -m app"
echo "Telegram webhook faqat ommaviy HTTPS manzil bo‘lganda ishlaydi; polling bilan birga ishlatmang."
