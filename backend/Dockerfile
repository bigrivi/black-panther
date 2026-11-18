# syntax=docker/dockerfile:1
# 3.12 to match `requires-python` in pyproject.toml and the dev environment.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Dependencies first: the layer is cached until requirements.txt changes.
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
# `app/common/value_types.py` and the frontend both read this file. It lives
# outside backend/, so the image ships it at the path the code expects.
COPY shared/ /shared/

RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/logs /app/previews /app/attachment_files \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
