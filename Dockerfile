# ---------- Stage 1: build dependencies ----------
FROM python:3.12-slim AS builder
WORKDIR /build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY requirements.txt .
RUN pip install --prefix=/install -r requirements.txt

# ---------- Stage 2: minimal runtime image ----------
FROM python:3.12-slim AS runtime
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DB_PATH=/data/careerbot.db
WORKDIR /app

# non-root user + writable data dir
RUN useradd --create-home --uid 1000 botuser && mkdir /data && chown botuser:botuser /data

COPY --from=builder /install /usr/local
COPY --chown=botuser:botuser bot.py llm.py store.py ./

USER botuser
VOLUME ["/data"]
CMD ["python", "bot.py"]
