from __future__ import annotations

import pandas as pd
from sqlalchemy import text

from app.config import PROCESSED_PARQUET_DIR
from app.db.connection import get_engine


PARQUET_FILE = PROCESSED_PARQUET_DIR / "cna_precos_commodities.parquet"


# =========================================
# SCHEMA
# =========================================
def ensure_schema(conn):
    with open("app/db/schema.sql", encoding="utf-8") as f:
        statements = f.read().split(";")

    for statement in statements:
        statement = statement.strip()
        if statement:
            conn.execute(text(statement))


# =========================================
# DIMENSÕES
# =========================================
def upsert_dim_produto(conn, df: pd.DataFrame):
    produtos = df["produto"].dropna().unique()

    for p in produtos:
        conn.execute(
            text("""
                INSERT INTO agro.dim_produto (nome_produto)
                VALUES (:nome)
                ON CONFLICT (nome_produto) DO NOTHING
            """),
            {"nome": p},
        )


def upsert_dim_indicador(conn, df: pd.DataFrame):
    indicadores = df["indicador"].dropna().unique()

    for i in indicadores:
        conn.execute(
            text("""
                INSERT INTO agro.dim_indicador (nome_indicador)
                VALUES (:nome)
                ON CONFLICT (nome_indicador) DO NOTHING
            """),
            {"nome": i},
        )


def upsert_dim_localidade(conn, df: pd.DataFrame):
    locais = df[["uf", "praca"]].drop_duplicates()

    for _, row in locais.iterrows():
        conn.execute(
            text("""
                INSERT INTO agro.dim_localidade (uf, nome_praca)
                VALUES (:uf, :praca)
                ON CONFLICT (uf, nome_praca) DO NOTHING
            """),
            {
                "uf": row["uf"],
                "praca": row["praca"],
            },
        )


def upsert_dim_tempo(conn, df: pd.DataFrame):
    datas = df["data_referencia"].dropna().unique()

    for d in datas:
        data = pd.to_datetime(d)

        conn.execute(
            text("""
                INSERT INTO agro.dim_tempo (
                    data_referencia,
                    ano,
                    mes,
                    data_inicio_mes,
                    ano_mes
                )
                VALUES (
                    :data,
                    :ano,
                    :mes,
                    :inicio_mes,
                    :ano_mes
                )
                ON CONFLICT (data_referencia) DO NOTHING
            """),
            {
                "data": data.date(),
                "ano": data.year,
                "mes": data.month,
                "inicio_mes": data.replace(day=1).date(),
                "ano_mes": data.strftime("%Y-%m"),
            },
        )


# =========================================
# FATO
# =========================================
def load_fato_preco(conn, df: pd.DataFrame):
    for _, row in df.iterrows():
        conn.execute(
            text("""
                INSERT INTO agro.fato_preco (
                    source_id,
                    id_produto,
                    id_indicador,
                    id_localidade,
                    id_tempo,
                    preco,
                    variacao_semanal,
                    variacao_quinzenal,
                    variacao_mes,
                    variacao_anual,
                    arquivo_origem
                )
                SELECT
                    :source_id,
                    dp.id_produto,
                    di.id_indicador,
                    dl.id_localidade,
                    dt.id_tempo,
                    :preco,
                    :var_sem,
                    :var_quinz,
                    :var_mes,
                    :var_anual,
                    :arquivo
                FROM agro.dim_produto dp
                JOIN agro.dim_indicador di
                    ON di.nome_indicador = :indicador
                JOIN agro.dim_localidade dl
                    ON dl.uf = :uf
                   AND dl.nome_praca = :praca
                JOIN agro.dim_tempo dt
                    ON dt.data_referencia = :data
                WHERE dp.nome_produto = :produto
                ON CONFLICT DO NOTHING
            """),
            {
                "source_id": row["source_id"],
                "produto": row["produto"],
                "indicador": row["indicador"],
                "uf": row["uf"],
                "praca": row["praca"],
                "data": row["data_referencia"],
                "preco": row["preco"],
                "var_sem": row.get("variacao_semanal"),
                "var_quinz": row.get("variacao_quinzenal"),
                "var_mes": row.get("variacao_mensal"),
                "var_anual": row.get("variacao_anual"),
                "arquivo": row.get("arquivo_origem"),
            },
        )


# =========================================
# EXECUÇÃO
# =========================================
def run_load():
    engine = get_engine()

    print("Lendo parquet...")
    df = pd.read_parquet(PARQUET_FILE)

    with engine.begin() as conn:
        print("Criando schema...")
        ensure_schema(conn)

        print("Carregando dimensões...")
        upsert_dim_produto(conn, df)
        upsert_dim_indicador(conn, df)
        upsert_dim_localidade(conn, df)
        upsert_dim_tempo(conn, df)

        print("Carregando fato...")
        load_fato_preco(conn, df)

    print("Load finalizado com sucesso!")


if __name__ == "__main__":
    run_load()