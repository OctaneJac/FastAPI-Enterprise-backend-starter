from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache
from pydantic import Field


class Settings(BaseSettings):
    
    # App settings
    APP_NAME: str = "FastAPI Template"
    # LOG_LEVEL: str = field(..., env= 'LOG_LEVEL')
    API_VER: str = Field(..., env= 'API_VER')

    # Auth settings
    WORKOS_CLIENT_ID: str = Field(..., env= 'WORKOS_CLIENT_ID')
    WORKOS_API_KEY: str = Field(..., env= 'WORKOS_API_KEY')

    # Required settings
    POSTGRES_SERVER: str = Field(..., env= 'POSTGRES_SERVER')
    POSTGRES_PASSWORD: str = Field(..., env= 'POSTGRES_PASSWORD')
    POSTGRES_DB: str = Field(..., env= 'POSTGRES_DB')
    POSTGRES_USER: str = Field(..., env= 'POSTGRES_USER')
    POSTGRES_PORT: int = Field(..., env= 'POSTGRES_PORT')

    # CORS
    CORS_ALLOW_ORIGINS: list[str] = Field(..., env= 'CORS_ALLOW_ORIGINS')

    model_config = SettingsConfigDict(
        env_file= '.env',
        env_file_encoding= 'utf-8',
        case_sensitive=True,
        extra= 'ignore', # ignore extra variables in the environment
    )

# saves the return values of a function in memory so that if you call the function again with the same arguments
@lru_cache 
def get_settings() -> Settings:
    return Settings()