FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    APP_ENTRY=app.main_studio:app \
    DEMO_MODE=REPLAY \
    STATE_STORE_BACKEND=sqlite \
    OFFLINE_SQLITE_PATH=/tmp/demo_replay_state.db \
    GCP_PROJECT_ID=idva-veterans-homes-demo-2027 \
    GCP_REGION=us-central1

WORKDIR /app

RUN pip install --no-cache-dir uv

COPY pyproject.toml ./
RUN uv sync --no-dev

COPY app ./app
COPY fixtures ./fixtures
RUN mkdir -p /app/captures && uv run --no-sync python fixtures/generate_fixtures.py

EXPOSE 8080

CMD ["sh", "-c", "uv run --no-sync uvicorn ${APP_ENTRY} --host 0.0.0.0 --port ${PORT} --ws-ping-interval 25 --ws-ping-timeout 30"]
