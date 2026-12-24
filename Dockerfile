FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /srv

# Install dependencies before the code, so a code change does not install them again.
COPY backend/pyproject.toml ./
COPY backend/app/__init__.py app/
RUN pip install --no-cache-dir -e .

COPY backend/app app

USER nobody
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
