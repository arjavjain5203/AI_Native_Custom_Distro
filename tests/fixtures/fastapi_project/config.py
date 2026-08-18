"""Application configuration."""

from pydantic import BaseModel


class Settings(BaseModel):
    """Application settings."""
    
    app_name: str = "FastAPI Test Project"
    app_version: str = "1.0.0"
    debug: bool = False
    
    # API settings
    api_prefix: str = "/api/v1"
    max_page_size: int = 100
    default_page_size: int = 10
    
    # Security settings
    cors_origins: list[str] = ["*"]
    secret_key: str = "test-secret-key-do-not-use-in-production"
    
    class Config:
        """Pydantic configuration."""
        env_prefix = "APP_"


# Global settings instance
settings = Settings()
