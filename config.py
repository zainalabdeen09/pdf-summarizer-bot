import os, sys
from pathlib import Path
from dotenv import load_dotenv

_dotenv_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=_dotenv_path)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
API_ID = int(os.getenv("API_ID"))
API_HASH = os.getenv("API_HASH")
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "za_c10")

MAX_FILE_SIZE_MB = 45
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024

TEMP_DIR = Path(__file__).resolve().parent / "temp_files"
TEMP_DIR.mkdir(exist_ok=True)
TEMP_DIR = str(TEMP_DIR)
