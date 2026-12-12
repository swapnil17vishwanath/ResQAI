import os
import secrets

DEMO_MODE = os.getenv("RESQAI_DEMO") == "1"
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./resqai.sqlite3")
REDIS_URL = os.getenv("REDIS_URL")
JWT_SECRET = os.getenv("JWT_SECRET") or (secrets.token_urlsafe(48) if DEMO_MODE else "")
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "0" if DEMO_MODE else "1") == "1"
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-5-mini")
ENABLE_OPENAI = os.getenv("ENABLE_OPENAI") == "1"
