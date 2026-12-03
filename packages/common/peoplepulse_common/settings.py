from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    service_name: str = "peoplepulse"
    log_level: str = "INFO"
    database_url: str = "postgresql://peoplepulse:peoplepulse@localhost:5432/peoplepulse"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = "change-me-jwt-secret-use-a-long-random-string"
    jwt_issuer: str = "peoplepulse"
    access_ttl_seconds: int = 900
    refresh_ttl_seconds: int = 1_209_600
    file_signing_secret: str = "change-me-file-signing-secret"
    cookie_secure: bool = False
    cors_origins: str = "http://localhost:5173,http://localhost:8080"
    upload_dir: str = "./data/uploads"
    max_upload_mb: int = 10
    llm_provider: str = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "gemma3:4b"
    embedding_model: str = "nomic-embed-text"
    embedding_dimension: int = 768
    qdrant_url: str = ""
    qdrant_api_key: str = ""
    qdrant_collection: str = "peoplepulse_knowledge"
    qdrant_timeout: float = 30
    intent_classifier: str = "rules"
    clamav_host: str = ""
    clamav_port: int = 3310
    admin_email: str = "admin@peoplepulse.local"
    admin_password: str = ""
    timezone: str = "Asia/Kolkata"
    rate_limit_per_minute: int = 300
    gateway_public_url: str = "http://localhost:8080"

    identity_url: str = "http://localhost:8001"
    organization_url: str = "http://localhost:8001"
    notification_url: str = "http://localhost:8001"
    audit_url: str = "http://localhost:8001"
    employee_url: str = "http://localhost:8003"
    attendance_url: str = "http://localhost:8003"
    leave_url: str = "http://localhost:8003"
    skills_url: str = "http://localhost:8003"
    recruitment_url: str = "http://localhost:8007"
    interview_url: str = "http://localhost:8007"
    onboarding_url: str = "http://localhost:8007"
    client_project_url: str = "http://localhost:8010"
    resource_url: str = "http://localhost:8010"
    ai_url: str = "http://localhost:8012"
    knowledge_url: str = "http://localhost:8012"

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


def get_settings() -> Settings:
    return Settings()
