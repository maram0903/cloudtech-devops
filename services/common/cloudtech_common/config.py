"""Configuration externalisée : tout vient des variables d'environnement."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "service"
    root_path: str = ""
    log_level: str = "INFO"

    # PostgreSQL
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "cloudtech"
    postgres_user: str = "cloudtech"
    postgres_password: str = "change-me"
    db_schema: str = "public"
    db_pool_min: int = 1
    db_pool_max: int = 5

    # Redis
    redis_url: str = "redis://localhost:6379/0"
    events_channel: str = "cloudtech.events"

    # Sécurité
    jwt_secret: str = "change-me-in-env"
    jwt_algorithm: str = "HS256"
    jwt_expires_minutes: int = 120
    refresh_expires_days: int = 14
    password_reset_minutes: int = 30
    # "log" : le lien de réinitialisation est écrit dans les journaux (simulation d'e-mail, dev uniquement)
    # "off" : aucun envoi ni journalisation
    password_reset_delivery: str = "log"
    # Serveur SMTP (utilisé si PASSWORD_RESET_DELIVERY=smtp)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "CloudTech 360 <no-reply@cloudtech360.local>"
    smtp_starttls: bool = True
    public_app_url: str = "http://localhost:3000"
    internal_api_key: str = "change-me-internal"
    prometheus_url: str = ""

    # Dapr : si activé, les appels interservices, les événements et le cache passent par le sidecar.
    # Désactivé (développement sans Docker) : HTTP direct, Redis Pub/Sub et Redis en direct.
    dapr_enabled: bool = False
    dapr_http_endpoint: str = "http://localhost:3500"
    dapr_api_token: str = ""   # application → sidecar
    app_api_token: str = ""    # sidecar → application (routes /dapr/*)
    dapr_pubsub_name: str = "cloudtech-pubsub"
    dapr_statestore_name: str = "cloudtech-state"

    # Communication interservices
    http_timeout_seconds: float = 3.0
    http_retries: int = 2
    auth_service_url: str = "http://auth-service:8000"
    admin_service_url: str = "http://admin-service:8000"
    employee_service_url: str = "http://employee-service:8000"
    project_service_url: str = "http://project-service:8000"
    monitoring_service_url: str = "http://monitoring-service:8000"
    incident_service_url: str = "http://incident-service:8000"
    notification_service_url: str = "http://notification-service:8000"
    reporting_service_url: str = "http://reporting-service:8000"
    frontend_url: str = "http://frontend:8080"

    seed_demo_data: bool = True
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    @property
    def database_dsn(self) -> str:
        return (
            f"host={self.postgres_host} port={self.postgres_port} dbname={self.postgres_db} "
            f"user={self.postgres_user} password={self.postgres_password} "
            f"options='-c search_path={self.db_schema},public'"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
