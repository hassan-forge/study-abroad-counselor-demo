FROM python:3.12-slim

WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY backend/pyproject.toml backend/
COPY backend/app backend/app
RUN pip install --no-cache-dir ./backend

COPY data data

WORKDIR /srv/backend
RUN useradd --create-home app && mkdir -p /srv/backend/var && chown app /srv/backend/var
USER app

ENV KNOWLEDGE_DIR=/srv/data/knowledge LEADS_DB_PATH=/srv/backend/var/leads.db
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
