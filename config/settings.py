import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Base directory of the project
BASE_DIR = Path(__file__).resolve().parent.parent

# Bot settings
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN must be set in Environment Variables or .env file")

OWNER_ID = os.getenv("OWNER_ID")

# Database settings
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite+aiosqlite:///{BASE_DIR}/data/eme_p4p.db")

# Logging settings
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# Internationalization
DEFAULT_LANGUAGE = os.getenv("DEFAULT_LANGUAGE", "uk")
TIMEZONE = os.getenv("TIMEZONE", "Europe/Kyiv")

# Path settings
DATA_DIR = BASE_DIR / "data"
PHOTO_DIR = DATA_DIR / "photos"
EXPORT_DIR = DATA_DIR / "exports"

# Create necessary directories
DATA_DIR.mkdir(exist_ok=True)
PHOTO_DIR.mkdir(exist_ok=True)
EXPORT_DIR.mkdir(exist_ok=True)
