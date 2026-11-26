"""Central settings. Every value can be overridden from the .env file."""
import os

from dotenv import load_dotenv

load_dotenv()

DB_PATH = os.getenv("DB_PATH", "data/dastak.db")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
MAX_STEPS = int(os.getenv("MAX_STEPS", "6"))
MEMORY_WINDOW = int(os.getenv("MEMORY_WINDOW", "10"))


def gemini_key():
    return os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
