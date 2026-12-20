
# CloudTech 360 — admin service
# Build context: ./services

FROM python:3.12-slim-bookworm

# Update Debian packages to their latest available security versions
RUN apt-get update \
    && apt-get -y full-upgrade \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/opt/common \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=180 \
    PIP_RETRIES=10

WORKDIR /app

# Shared library dependencies
COPY common/requirements.txt /opt/common/requirements.txt
RUN pip install --no-cache-dir -r /opt/common/requirements.txt

# Shared library source
COPY common/cloudtech_common /opt/common/cloudtech_common

# Service dependencies
COPY admin/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Application and migrations
COPY admin/app ./app
COPY admin/migrations ./migrations

# Non-root user
RUN useradd --uid 10001 --no-create-home \
    --shell /usr/sbin/nologin appuser \
    && chown -R appuser /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=40s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status == 200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
