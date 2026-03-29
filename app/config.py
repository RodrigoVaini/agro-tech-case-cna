from __future__ import annotations

import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]

DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
RAW_JSON_DIR = RAW_DIR / "json"
RAW_CSV_DIR = RAW_DIR / "csv"
RAW_HTML_DIR = RAW_DIR / "html"

PROCESSED_DIR = DATA_DIR / "processed"
PROCESSED_PARQUET_DIR = PROCESSED_DIR / "parquet"

CURATED_DIR = DATA_DIR / "curated"
CURATED_CSV_DIR = CURATED_DIR / "csv"

DOCS_DIR = BASE_DIR / "docs"
DOCS_IMAGES_DIR = DOCS_DIR / "images"
DOCS_SQL_PRINTS_DIR = DOCS_DIR / "sql_prints"
DOCS_STREAMLIT_PRINTS_DIR = DOCS_DIR / "streamlit_prints"

REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "30"))
USER_AGENT = os.getenv(
    "USER_AGENT",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)

DEFAULT_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
}

for directory in [
    DATA_DIR,
    RAW_DIR,
    RAW_JSON_DIR,
    RAW_CSV_DIR,
    RAW_HTML_DIR,
    PROCESSED_DIR,
    PROCESSED_PARQUET_DIR,
    CURATED_DIR,
    CURATED_CSV_DIR,
    DOCS_DIR,
    DOCS_IMAGES_DIR,
    DOCS_SQL_PRINTS_DIR,
    DOCS_STREAMLIT_PRINTS_DIR,
]:
    directory.mkdir(parents=True, exist_ok=True)