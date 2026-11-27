FROM node:24-alpine AS web-build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY backend/fitai/static/app.js backend/fitai/static/app.js
RUN npm run build:web

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY backend/pyproject.toml backend/
COPY backend/alembic.ini backend/
COPY backend/alembic backend/alembic
COPY backend/fitai backend/fitai
COPY --from=web-build /src/backend/fitai/static/app.bundle.js /app/backend/fitai/static/app.bundle.js
RUN pip install --no-cache-dir "./backend"

WORKDIR /app/backend
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn fitai.main:app --host 0.0.0.0 --port 8000"]
