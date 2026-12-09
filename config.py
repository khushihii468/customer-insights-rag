import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env')
except ImportError:
    pass

RAW_CSV = ROOT / 'visit_ai_data.csv'
CLEAN_CSV = ROOT / 'customer_data_cleaned.csv'
SQL_DB = ROOT / 'customer_visits.db'
CHROMA_DIR = ROOT / 'chroma_db'
COLLECTION = 'customer_insights'
EMBEDDING_MODEL = 'all-MiniLM-L6-v2'
TOP_K = max(1, int(os.getenv('TOP_K', '5')))



