import os
from typing import List
from dotenv import load_dotenv

load_dotenv()

print("CWD =", os.getcwd())
print("DEBUG env =", os.getenv("DEBUG"))


class Settings:
    APP_NAME: str = os.getenv("APP_NAME", "School Management System")
    APP_VERSION: str = os.getenv("APP_VERSION", "1.0.0")
    DEBUG: bool = os.getenv("DEBUG", "False").lower() == "true"
    SECRET_KEY: str = os.getenv("SECRET_KEY", "change-this-in-production")

    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./school.db")
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
        os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "1440")
    )
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = int(
        os.getenv("JWT_REFRESH_TOKEN_EXPIRE_DAYS", "7")
    )

    CHAPA_SECRET_KEY: str = os.getenv("CHAPA_SECRET_KEY", "")
    CHAPA_WEBHOOK_SECRET: str = os.getenv("CHAPA_WEBHOOK_SECRET", "")
    CHAPA_API_URL: str = "https://api.chapa.co/v1"
    APP_BASE_URL: str = os.getenv("APP_BASE_URL", "http://localhost:8000")

    # AletCloud Object Storage (S3-compatible)
    ALETCLOUD_STORAGE_ENDPOINT: str = os.getenv(
        "ALETCLOUD_STORAGE_ENDPOINT", "https://s3.aletcloud.com"
    )
    ALETCLOUD_STORAGE_REGION: str = os.getenv("ALETCLOUD_STORAGE_REGION", "et-addis-1")
    ALETCLOUD_STORAGE_ACCESS_KEY: str = os.getenv("ALETCLOUD_STORAGE_ACCESS_KEY", "")
    ALETCLOUD_STORAGE_SECRET_KEY: str = os.getenv("ALETCLOUD_STORAGE_SECRET_KEY", "")
    ALETCLOUD_STORAGE_BUCKET: str = os.getenv("ALETCLOUD_STORAGE_BUCKET", "school-management")
    ALETCLOUD_STORAGE_PUBLIC_URL: str = os.getenv(
        "ALETCLOUD_STORAGE_PUBLIC_URL", "https://s3.aletcloud.com/school-management"
    )

    ALLOWED_ORIGINS: List[str] = os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5173,http://localhost:19006",
    ).split(",")


settings = Settings()
print("settings.DEBUG =", settings.DEBUG)