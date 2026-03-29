from __future__ import annotations

import json
from datetime import datetime, timezone

import pandas as pd

from app.config import CURATED_CSV_DIR, PROCESSED_PARQUET_DIR


def load_processed_data() -> pd.DataFrame:
    parquet_path = PROCESSED_PARQUET_DIR / "cna_precos_commodities.parquet"

    if not parquet_path.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {parquet_path}")

    df = pd.read_parquet(parquet_path)

    if df.empty:
        return df

    df["data_referencia"] = pd.to_datetime(df["data_referencia"], errors="coerce")
    return df


def build_curated_preco_atual(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()

    latest_date = df["data_referencia"].max()

    current_df = (
        df[df["data_referencia"] == latest_date]
        .copy()
        .sort_values(["produto", "uf", "praca"])
        .reset_index(drop=True)
    )

    return current_df


def build_curated_preco_medio_mensal(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()

    monthly_df = df.copy()
    monthly_df["ano"] = monthly_df["data_referencia"].dt.year
    monthly_df["mes"] = monthly_df["data_referencia"].dt.month
    monthly_df["ano_mes"] = monthly_df["data_referencia"].dt.strftime("%Y-%m")

    grouped = (
        monthly_df.groupby(["produto", "ano", "mes", "ano_mes"], as_index=False)
        .agg(
            preco_medio=("preco", "mean"),
            preco_mediano=("preco", "median"),
            preco_min=("preco", "min"),
            preco_max=("preco", "max"),
            qtd_registros=("preco", "count"),
        )
        .sort_values(["produto", "ano", "mes"])
        .reset_index(drop=True)
    )

    grouped["variacao_pct_mes_anterior"] = (
        grouped.groupby("produto")["preco_medio"]
        .pct_change()
        .mul(100)
    )

    return grouped


def build_curated_anomalias(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()

    anomaly_df = df.copy()

    # 1. preços <= 0
    # 2. z-score por produto acima de 3 ou abaixo de -3
    stats = (
        anomaly_df.groupby("produto", as_index=False)
        .agg(
            media_preco=("preco", "mean"),
            desvio_preco=("preco", "std"),
        )
    )

    anomaly_df = anomaly_df.merge(stats, on="produto", how="left")

    anomaly_df["zscore_preco"] = (
        (anomaly_df["preco"] - anomaly_df["media_preco"]) /
        anomaly_df["desvio_preco"]
    )

    anomaly_df["anomalia_preco_negativo"] = anomaly_df["preco"] <= 0
    anomaly_df["anomalia_zscore"] = anomaly_df["zscore_preco"].abs() > 3

    anomaly_df = anomaly_df[
        anomaly_df["anomalia_preco_negativo"] | anomaly_df["anomalia_zscore"]
    ].copy()

    anomaly_df = anomaly_df.sort_values(
        ["produto", "data_referencia", "uf", "praca"]
    ).reset_index(drop=True)

    return anomaly_df


def save_curated_outputs(
    preco_atual: pd.DataFrame,
    preco_medio_mensal: pd.DataFrame,
    anomalias: pd.DataFrame,
) -> dict:
    outputs = {}

    preco_atual_path = CURATED_CSV_DIR / "curated_preco_atual.csv"
    preco_medio_mensal_path = CURATED_CSV_DIR / "curated_preco_medio_mensal.csv"
    anomalias_path = CURATED_CSV_DIR / "curated_anomalias.csv"

    preco_atual.to_csv(preco_atual_path, index=False, encoding="utf-8-sig")
    preco_medio_mensal.to_csv(preco_medio_mensal_path, index=False, encoding="utf-8-sig")
    anomalias.to_csv(anomalias_path, index=False, encoding="utf-8-sig")

    outputs["preco_atual"] = str(preco_atual_path)
    outputs["preco_medio_mensal"] = str(preco_medio_mensal_path)
    outputs["anomalias"] = str(anomalias_path)

    return outputs


def run_curated() -> dict:
    df = load_processed_data()

    preco_atual = build_curated_preco_atual(df)
    preco_medio_mensal = build_curated_preco_medio_mensal(df)
    anomalias = build_curated_anomalias(df)

    outputs = save_curated_outputs(
        preco_atual=preco_atual,
        preco_medio_mensal=preco_medio_mensal,
        anomalias=anomalias,
    )

    manifest = {
        "source_processed": str(PROCESSED_PARQUET_DIR / "cna_precos_commodities.parquet"),
        "outputs": outputs,
        "rows_preco_atual": int(len(preco_atual)),
        "rows_preco_medio_mensal": int(len(preco_medio_mensal)),
        "rows_anomalias": int(len(anomalias)),
        "curated_at": datetime.now(timezone.utc).isoformat(),
    }

    manifest_path = CURATED_CSV_DIR / (
        f"curated_manifest_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
    )
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return manifest


if __name__ == "__main__":
    result = run_curated()
    print(json.dumps(result, ensure_ascii=False, indent=2))