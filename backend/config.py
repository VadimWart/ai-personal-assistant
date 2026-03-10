from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    gemini_api_key: str
    database_url: str = "postgresql+psycopg2://assistant:secret@localhost:5432/ai_assistant"
    chroma_host: str = "localhost"
    chroma_port: int = 8000
    environment: str = "development"


settings = Settings()

# Legacy support — kept for backwards compat during transition
config_obj = settings