import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # From Supabase: Project Settings -> Database -> Connection parameters
    # (use the "Session pooler" or "Direct connection" host/port shown there)
    DB_HOST = os.getenv("DB_HOST", "db.xxxxxxxxxxxx.supabase.co")
    DB_PORT = int(os.getenv("DB_PORT", "5432"))
    DB_USER = os.getenv("DB_USER", "postgres")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "postgres")

    JWT_SECRET = os.getenv("JWT_SECRET", "change-this-secret-key")
    JWT_EXPIRY_HOURS = int(os.getenv("JWT_EXPIRY_HOURS", "8"))

    # Shared key each lab machine's agent must send to be allowed to report data
    AGENT_API_KEY = os.getenv("AGENT_API_KEY", "change-this-agent-key")
