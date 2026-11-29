FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
# Backend files form the ccw Python package (relative imports require package context).
COPY . ./ccw/
# Publish the static Mini App files at the path expected by config.py.
RUN mkdir -p ./frontend
COPY index.html app.js config.js admin.html style.css sw.js manifest.webmanifest ./frontend/
RUN mkdir -p data storage/evidence
EXPOSE 8000
CMD ["sh", "-c", "uvicorn ccw.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
