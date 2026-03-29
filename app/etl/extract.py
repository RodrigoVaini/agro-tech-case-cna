from __future__ import annotations

import json
from datetime import datetime, timezone

import pandas as pd
import requests

from app.config import RAW_CSV_DIR, RAW_DIR, RAW_JSON_DIR, REQUEST_TIMEOUT
from app.scraping.scraper import WebScraper
from app.scraping.source_config import SOURCES


def normalize_cna_json_to_df(data, source_id: str, url: str) -> pd.DataFrame:
    if isinstance(data, str):
        data = json.loads(data)

    if isinstance(data, list) and data and isinstance(data[0], str):
        fixed = []
        for item in data:
            if isinstance(item, str):
                try:
                    fixed.append(json.loads(item))
                except json.JSONDecodeError:
                    continue
            else:
                fixed.append(item)
        data = fixed

    if not isinstance(data, list):
        return pd.DataFrame()

    rows = []

    for item in data:
        if not isinstance(item, dict):
            continue

        data_ref = pd.to_datetime(
            item.get("DATA"),
            format="%d/%m/%Y",
            errors="coerce",
        )

        rows.append(
            {
                "source_id": source_id,
                "fonte": "CNA Brasil",
                "arquivo_origem": url,
                "produto": item.get("NOME_PRODUTO"),
                "indicador": item.get("NOME_PRODUTO"),
                "praca": item.get("PRACA"),
                "uf": item.get("UF"),
                "unidade": item.get("TITULO"),
                "data_referencia": data_ref,
                "preco": pd.to_numeric(item.get("VALOR"), errors="coerce"),
                "variacao_dia": None,
                "variacao_semanal": pd.to_numeric(item.get("VARIACAO_SEMANAL"), errors="coerce"),
                "variacao_quinzenal": pd.to_numeric(item.get("VARIACAO_QUINZENAL"), errors="coerce"),
                "variacao_mes": pd.to_numeric(item.get("VARIACAO_MENSAL"), errors="coerce"),
                "variacao_anual": pd.to_numeric(item.get("VARIACAO_ANUAL"), errors="coerce"),
                "valor_usd": None,
            }
        )

    df = pd.DataFrame(rows)

    if df.empty:
        return df

    df = df.dropna(subset=["produto", "data_referencia", "preco"]).reset_index(drop=True)
    return df


def fetch_json_source(source: dict) -> tuple[str, str, int]:
    source_id = source["source_id"]
    api_url = source["api_url"]
    page_hash = WebScraper._hash_text(api_url)
    fetched_at = datetime.now(timezone.utc).isoformat()

    response = requests.get(api_url, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()

    data = response.json()

    if isinstance(data, str):
        data = json.loads(data)
    elif isinstance(data, list) and data and isinstance(data[0], str):
        data = [json.loads(x) if isinstance(x, str) else x for x in data]

    json_filename = f"{source_id}_{page_hash}_data.json"
    metadata_filename = f"{source_id}_{page_hash}_metadata.json"

    json_path = RAW_JSON_DIR / json_filename
    metadata_path = RAW_JSON_DIR / metadata_filename

    json_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    metadata = {
        "source_id": source_id,
        "url": source["start_urls"][0],
        "api_url": api_url,
        "fetched_at": fetched_at,
        "status_code": response.status_code,
        "records_found": len(data) if isinstance(data, list) else 0,
        "json_file": str(json_path),
    }

    metadata_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return str(json_path), str(metadata_path), len(data) if isinstance(data, list) else 0


def run_extract() -> list[dict]:
    scraper = WebScraper()
    execution_manifest: list[dict] = []

    for source in SOURCES:
        source_id = source["source_id"]
        produto = source["produto"]
        source_type = source.get("type", "html")

        for start_url in source["start_urls"]:
            df = pd.DataFrame()
            html_path = None
            json_path = None
            metadata_path = None
            fetched_at = None

            if source_type == "json":
                json_path, metadata_path, _ = fetch_json_source(source)
                fetched_at = datetime.now(timezone.utc).isoformat()

                with open(json_path, "r", encoding="utf-8") as f:
                    data = json.load(f)

                if source_id == "cna_precos_commodities":
                    df = normalize_cna_json_to_df(
                        data=data,
                        source_id=source_id,
                        url=start_url,
                    )

            else:
                fetch_result = scraper.fetch_page(source_id=source_id, url=start_url)
                html_path = fetch_result.html_path
                metadata_path = fetch_result.metadata_path
                fetched_at = fetch_result.fetched_at

            saved_csv = None
            total_rows = 0

            if not df.empty:
                csv_path = RAW_CSV_DIR / f"{source_id}.csv"
                df.to_csv(csv_path, index=False, encoding="utf-8-sig")
                saved_csv = str(csv_path)
                total_rows = len(df)

            execution_manifest.append(
                {
                    "source_id": source_id,
                    "produto": produto,
                    "url": start_url,
                    "fetched_at": fetched_at,
                    "html_path": html_path,
                    "json_path": json_path,
                    "metadata_path": metadata_path,
                    "saved_csv": saved_csv,
                    "rows_extracted": total_rows,
                }
            )

    manifest_path = RAW_DIR / (
        f"extract_manifest_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
    )
    manifest_path.write_text(
        json.dumps(execution_manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return execution_manifest


if __name__ == "__main__":
    result = run_extract()
    print(json.dumps(result, ensure_ascii=False, indent=2))