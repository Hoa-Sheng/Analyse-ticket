# Image de mise en ligne (Render) : l'API FastAPI sert aussi le site (frontend/dist).
# Aucun secret ici : les clés et mots de passe viennent des variables d'environnement de l'hébergeur.

FROM node:22-alpine AS front
WORKDIR /front
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
# Tesseract lit les factures scannées déposées dans « Importer », avec le modèle anglais comme en local.
RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr \
 && rm -rf /var/lib/apt/lists/* \
 && tesseract --list-langs 2>&1 | grep -qx eng
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app backend/app
COPY db/ db/
# L'import des factures charge la lecture OCR de l'ingestion par son chemin (services/imports.py).
COPY ingestion/import_sources.py ingestion/
COPY --from=front /front/dist frontend/dist
RUN useradd --system --no-create-home app && chown app /app/db
USER app

ENV DATA_MODE=demo EMAIL_MODE=simulation DEMO_TODAY=2026-12-17 PYTHONUNBUFFERED=1
# Un seul processus : les conversations de l'assistant sont gardées en mémoire.
# seed_demo refuse sans dommage si la base a déjà des tickets ; --proxy-headers : le cookie est Secure derrière https.
CMD ["sh", "-c", "python db/seed_demo.py; exec uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
