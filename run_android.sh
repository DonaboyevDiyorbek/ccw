#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
RUNTIME="$ROOT/.clearway_runtime"

command -v python >/dev/null || { echo "Avval Termux'da Python o‘rnating: pkg install python"; exit 1; }
command -v ffprobe >/dev/null || { echo "Video tekshiruvi uchun ffmpeg o‘rnating: pkg install ffmpeg"; exit 1; }

cd "$ROOT"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# Build the package layout expected by app.main without moving project files.
mkdir -p "$RUNTIME/app" "$RUNTIME/frontend" "$RUNTIME/data" "$RUNTIME/storage/evidence"
cp __init__.py main.py db.py config.py bot.py "$RUNTIME/app/"
cp index.html admin.html app.js style.css config.js manifest.webmanifest sw.js "$RUNTIME/frontend/"

if [ -f "$ROOT/.env" ]; then
  cp "$ROOT/.env" "$RUNTIME/.env"
elif [ -f "$ROOT/env.example" ]; then
  cp "$ROOT/env.example" "$RUNTIME/.env"
  echo "Runtime .env yaratildi. AUTH_SECRET va ADMIN_TOKEN qiymatlarini kiriting."
fi

echo "CLEARWAY backend ishga tushmoqda..."
cd "$RUNTIME"
PYTHONPATH="$RUNTIME" python -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
