# The whole shop in one image: the website is built, then served by the API.
FROM node:22-alpine AS website
WORKDIR /site
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY --from=website /site/dist ./website

ENV FRONTEND_DIR=/app/website UPLOAD_DIR=/data/uploads PYTHONUNBUFFERED=1
# Mount a volume at /data, or photos are lost with every new version.
RUN mkdir -p /data/uploads
EXPOSE 8080

# Behind a proxy, also set FORWARDED_ALLOW_IPS to its address, so that visitors can be told apart.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers"]
