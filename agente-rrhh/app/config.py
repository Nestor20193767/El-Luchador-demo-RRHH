import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

FOUNDRY_ENDPOINT = os.getenv("FOUNDRY_ENDPOINT", "").strip()
FOUNDRY_API_KEY = os.getenv("FOUNDRY_API_KEY", "").strip()
FOUNDRY_API_VERSION = os.getenv("FOUNDRY_API_VERSION", "2024-12-01-preview").strip()
FOUNDRY_DEPLOYMENT = os.getenv("FOUNDRY_DEPLOYMENT", "gpt-4.1-mini").strip()

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'agent_local.db').as_posix()}")
SEED_EXCEL_PATH = Path(os.getenv("SEED_EXCEL_PATH", str(BASE_DIR.parent / "backend" / "data" / "sueldos.xlsx")))
if not SEED_EXCEL_PATH.is_absolute():
    SEED_EXCEL_PATH = (BASE_DIR / SEED_EXCEL_PATH).resolve()
