FROM node:24-slim AS web

WORKDIR /srv/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build


FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /srv/backend

# Install dependencies before the code, so a code change does not install them again.
COPY backend/pyproject.toml ./
COPY backend/app/__init__.py app/
RUN pip install --no-cache-dir -e .

COPY backend/app app
COPY backend/migrations migrations
COPY --from=web /srv/frontend/dist /srv/frontend/dist

USER nobody
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
