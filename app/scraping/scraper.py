from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone

import requests

from app.config import RAW_HTML_DIR, RAW_JSON_DIR, REQUEST_TIMEOUT


@dataclass
class PageFetchResult:
    source_id: str
    url: str
    fetched_at: str
    status_code: int
    html_path: str | None
    metadata_path: str
    title: str | None
    links_found: int
    tables_found: int


class WebScraper:
    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/123.0.0.0 Safari/537.36"
                )
            }
        )

    @staticmethod
    def _hash_text(value: str) -> str:
        return hashlib.md5(value.encode("utf-8")).hexdigest()

    def fetch_page(self, source_id: str, url: str) -> PageFetchResult:
        fetched_at = datetime.now(timezone.utc).isoformat()
        page_hash = self._hash_text(url)

        metadata_filename = f"{source_id}_{page_hash}_metadata.json"
        metadata_path = RAW_JSON_DIR / metadata_filename

        response = self.session.get(url, timeout=REQUEST_TIMEOUT, allow_redirects=True)
        response.raise_for_status()

        html_filename = f"{source_id}_{page_hash}.html"
        html_path = RAW_HTML_DIR / html_filename
        html_path.write_text(response.text, encoding="utf-8")

        title_match = re.search(r"<title>(.*?)</title>", response.text, re.IGNORECASE | re.DOTALL)
        title = title_match.group(1).strip() if title_match else None

        links_found = len(re.findall(r"<a\s", response.text, re.IGNORECASE))
        tables_found = len(re.findall(r"<table\s", response.text, re.IGNORECASE))

        metadata = {
            "source_id": source_id,
            "url": url,
            "fetched_at": fetched_at,
            "status_code": response.status_code,
            "title": title,
            "links_found": links_found,
            "tables_found": tables_found,
            "html_file": str(html_path),
        }

        metadata_path.write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        return PageFetchResult(
            source_id=source_id,
            url=url,
            fetched_at=fetched_at,
            status_code=response.status_code,
            html_path=str(html_path),
            metadata_path=str(metadata_path),
            title=title,
            links_found=links_found,
            tables_found=tables_found,
        )