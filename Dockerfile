FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    APP_ENTRY=app.main_studio:app

WORKDIR /app

RUN pip install --no-cache-dir uv

COPY pyproject.toml ./
RUN uv sync --no-dev

COPY app ./app
COPY fixtures ./fixtures
RUN mkdir -p /app/captures

EXPOSE 8080

CMD ["sh", "-c", "uv run --no-sync uvicorn ${APP_ENTRY} --host 0.0.0.0 --port ${PORT} --ws-ping-interval 25 --ws-ping-timeout 30"]
