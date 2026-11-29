FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# The repository currently stores backend modules at its root.
# Assemble the Python package expected by "uvicorn app.main:app".
COPY __init__.py main.py db.py config.py bot.py ./app/

# Serve the Mini App and admin interface from the same service.
COPY index.html admin.html app.js style.css config.js manifest.webmanifest sw.js ./frontend/

RUN mkdir -p data storage/evidence

EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
