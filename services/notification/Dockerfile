# CloudTech 360 — notification service
# Contexte de build : ./services (pour inclure la bibliothèque partagée « common »)
FROM python:3.12.8-slim-bookworm
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/opt/common \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=180 \
    PIP_RETRIES=10

WORKDIR /app

# 1) Dépendances de la bibliothèque partagée — couche identique pour les 8 services,
#    construite une seule fois puis réutilisée (cache BuildKit).
COPY common/requirements.txt /opt/common/requirements.txt
RUN pip install -r /opt/common/requirements.txt

# 2) Code de la bibliothèque partagée (importée via PYTHONPATH, sans étape de packaging)
COPY common/cloudtech_common /opt/common/cloudtech_common

# 3) Dépendances propres au service
COPY notification/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt

# 4) Code et migrations
COPY notification/app ./app
COPY notification/migrations ./migrations

# Utilisateur non privilégié
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin appuser && chown -R appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=40s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status == 200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
