from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import pandas as pd
from bs4 import BeautifulSoup

from app.config import RAW_CSV_DIR, RAW_JSON_DIR


class ConabParser:
    def __init__(self, allowed_extensions: list[str], commodity_keywords: list[str]) -> None:
        self.allowed_extensions = [ext.lower() for ext in allowed_extensions]
        self.commodity_keywords = [keyword.lower() for keyword in commodity_keywords]

    @staticmethod
    def _normalize_text(value: str) -> str:
        value = value.strip().lower()
        value = re.sub(r"\s+", " ", value)
        return value

    def filter_relevant_links(self, links: list[dict[str, Any]]) -> list[dict[str, Any]]:
        relevant_links: list[dict[str, Any]] = []

        for link in links:
            href = link.get("href", "")
            text = self._normalize_text(link.get("text", ""))
            path = urlparse(href).path.lower()

            has_valid_extension = any(path.endswith(ext) for ext in self.allowed_extensions)
            has_keyword = any(keyword in text or keyword in path for keyword in self.commodity_keywords)

            if has_valid_extension or has_keyword:
                relevant_links.append(link)

        # remove duplicados por href
        unique: dict[str, dict[str, Any]] = {}
        for item in relevant_links:
            unique[item["href"]] = item

        return list(unique.values())

    def parse_html_tables(self, html: str, source_id: str) -> list[pd.DataFrame]:
        soup = BeautifulSoup(html, "html.parser")
        tables = soup.find_all("table")
        dataframes: list[pd.DataFrame] = []

        if not tables:
            return dataframes

        try:
            parsed_tables = pd.read_html(html)
        except ValueError:
            return dataframes

        for idx, df in enumerate(parsed_tables, start=1):
            df.columns = [str(col).strip() for col in df.columns]
            df["source_id"] = source_id
            df["table_index"] = idx
            dataframes.append(df)

        return dataframes

    def save_tables_as_csv(self, tables: list[pd.DataFrame], prefix: str) -> list[str]:
        saved_paths: list[str] = []

        for idx, df in enumerate(tables, start=1):
            file_path = RAW_CSV_DIR / f"{prefix}_table_{idx}.csv"
            df.to_csv(file_path, index=False, encoding="utf-8-sig")
            saved_paths.append(str(file_path))

        return saved_paths

    def save_links_manifest(self, source_id: str, links: list[dict[str, Any]]) -> str:
        manifest_path = RAW_JSON_DIR / f"{source_id}_links_manifest.json"
        manifest_path.write_text(
            json.dumps(links, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return str(manifest_path)