import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
CHAT_MODEL = os.getenv("OPENAI_CHAT_MODEL", "gpt-4.1-mini")
EMBEDDING_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
CHROMA_PATH = os.getenv("CHROMA_PATH", str(ROOT / "chroma_db"))
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "automind_knowledge")
DATABASE_PATH = os.getenv("DATABASE_PATH", str(ROOT / "data" / "automind.db"))
