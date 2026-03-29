from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from app.config import PROCESSED_PARQUET_DIR, RAW_CSV_DIR


def transform_cna_csv(csv_path: Path) -> pd.DataFrame:
    df = pd.read_csv(csv_path, encoding="utf-8-sig")

    if df.empty:
        return df

    # padronização de colunas esperadas
    expected_columns = [
        "source_id",
        "fonte",
        "arquivo_origem",
        "produto",
        "indicador",
        "praca",
        "uf",
        "unidade",
        "data_referencia",
        "preco",
        "variacao_dia",
        "variacao_semanal",
        "variacao_quinzenal",
        "variacao_mes",
        "variacao_anual",
        "valor_usd",
    ]

    for col in expected_columns:
        if col not in df.columns:
            df[col] = None

    # tipos
    df["data_referencia"] = pd.to_datetime(df["data_referencia"], errors="coerce")

    numeric_cols = [
        "preco",
        "variacao_dia",
        "variacao_semanal",
        "variacao_quinzenal",
        "variacao_mes",
        "variacao_anual",
        "valor_usd",
    ]

    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    text_cols = [
        "source_id",
        "fonte",
        "arquivo_origem",
        "produto",
        "indicador",
        "praca",
        "uf",
        "unidade",
    ]

    for col in text_cols:
        df[col] = df[col].astype("string").str.strip()

    # remove linhas inválidas
    df = df.dropna(subset=["produto", "data_referencia", "preco"]).copy()

    # deduplicação
    df = df.drop_duplicates(
        subset=[
            "source_id",
            "produto",
            "praca",
            "uf",
            "data_referencia",
        ]
    ).reset_index(drop=True)

    # colunas auxiliares de tempo
    df["ano"] = df["data_referencia"].dt.year
    df["mes"] = df["data_referencia"].dt.month
    df["ano_mes"] = df["data_referencia"].dt.strftime("%Y-%m")

    # ordenação
    df = df.sort_values(
        by=["data_referencia", "produto", "uf", "praca"],
        ascending=[True, True, True, True],
    ).reset_index(drop=True)

    return df


def run_transform() -> dict:
    source_csv = RAW_CSV_DIR / "cna_precos_commodities.csv"

    if not source_csv.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {source_csv}")

    df = transform_cna_csv(source_csv)

    output_path = PROCESSED_PARQUET_DIR / "cna_precos_commodities.parquet"
    df.to_parquet(output_path, index=False)

    manifest = {
        "source_csv": str(source_csv),
        "output_parquet": str(output_path),
        "rows_processed": int(len(df)),
        "processed_at": datetime.now(timezone.utc).isoformat(),
        "columns": list(df.columns),
    }

    manifest_path = PROCESSED_PARQUET_DIR / (
        f"transform_manifest_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
    )
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return manifest


if __name__ == "__main__":
    result = run_transform()
    print(json.dumps(result, ensure_ascii=False, indent=2))