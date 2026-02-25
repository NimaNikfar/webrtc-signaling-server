from pydantic_settings import BaseSettings
from pydantic import field_validator
from typing import List, Optional
import json


class Settings(BaseSettings):
    APP_NAME: str = "WebRTC Signaling Server"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    ALLOWED_ORIGINS: List[str] = ["*"]
    DEFAULT_STUN_SERVERS: List[str] = [
        "stun:stun.l.google.com:19302",
        "stun:stun1.l.google.com:19302",
        "stun:10.236.165.80:3478"
    ]

    SESSION_TTL_SECONDS: int = 3600
    MAX_PEERS_PER_SESSION: int = 2

    TURN_SERVER_URL: Optional[str] = None
    TURN_USERNAME: Optional[str] = None
    TURN_CREDENTIAL: Optional[str] = None

    E2E_ENCRYPTION_ENABLED: bool = True
    REDIS_URL: Optional[str] = None
    SECRET_KEY: str = "change-this-in-production-secret-key"

    @field_validator("ALLOWED_ORIGINS", "DEFAULT_STUN_SERVERS", mode="before")
    @classmethod
    def parse_list(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                return [i.strip() for i in v.split(",")]
        return v

    class Config:
        env_file = ".env"


settings = Settings()
