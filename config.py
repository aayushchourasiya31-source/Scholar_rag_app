"""
Central configuration for the standalone (single-process) RAG app.
No backend/frontend split, no JWT — auth just checks credentials
against SQLite and stores the logged-in user in Streamlit's session.
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ---- Cohere ----
COHERE_API_KEY = os.getenv("COHERE_API_KEY", "")
COHERE_EMBED_MODEL = "embed-english-v3.0"
COHERE_CHAT_MODEL = "command-r-08-2024"

# ---- Paths ----
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DATABASE_PATH = os.path.join(DATA_DIR, "app.db")
CHROMA_PERSIST_DIR = os.path.join(DATA_DIR, "chroma_db")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
EXPORT_DIR = os.path.join(DATA_DIR, "exports")

for _dir in (DATA_DIR, CHROMA_PERSIST_DIR, UPLOAD_DIR, EXPORT_DIR):
    os.makedirs(_dir, exist_ok=True)

# ---- Document processing ----
MAX_FILE_SIZE_MB = 50
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
TOP_K_RESULTS = 5

# ---- Response limits ----
MAX_RESPONSE_WORDS = 5000
