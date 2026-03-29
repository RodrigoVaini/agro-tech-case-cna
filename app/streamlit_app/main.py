from __future__ import annotations

import os
from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import text

from app.db.connection import get_engine


st.set_page_config(
    page_title="Agro Tech Case - Dashboard de Commodities",
    page_icon="🌾",
    layout="wide",
)


VIEW_NAME = "agro.vw_fato_preco"


@st.cache_resource
def get_db_engine():
    return get_engine()


@st.cache_data(ttl=300)
def load_filters_data() -> dict:
    engine = get_db_engine()

    queries = {
        "produtos": f"SELECT DISTINCT produto FROM {VIEW_NAME} ORDER BY produto",
        "ufs": f"SELECT DISTINCT uf FROM {VIEW_NAME} ORDER BY uf",
        "pracas": f"SELECT DISTINCT praca FROM {VIEW_NAME} ORDER BY praca",
        f"datas": f"SELECT MIN(data_referencia) AS min_data, MAX(data_referencia) AS max_data FROM {VIEW_NAME}",
    }

    with engine.begin() as conn:
        produtos = pd.read_sql(text(queries["produtos"]), conn)["produto"].dropna().tolist()
        ufs = pd.read_sql(text(queries["ufs"]), conn)["uf"].dropna().tolist()
        pracas = pd.read_sql(text(queries["pracas"]), conn)["praca"].dropna().tolist()
        datas = pd.read_sql(text(queries["datas"]), conn)

    return {
        "produtos": produtos,
        "ufs": ufs,
        "pracas": pracas,
        "min_data": pd.to_datetime(datas.loc[0, "min_data"]).date() if pd.notna(datas.loc[0, "min_data"]) else date.today() - timedelta(days=30),
        "max_data": pd.to_datetime(datas.loc[0, "max_data"]).date() if pd.notna(datas.loc[0, "max_data"]) else date.today(),
    }


def build_where_clause(produtos, ufs, pracas, data_ini, data_fim):
    conditions = ["data_referencia BETWEEN :data_ini AND :data_fim"]
    params = {
        "data_ini": data_ini,
        "data_fim": data_fim,
    }

    if produtos:
        conditions.append("produto = ANY(:produtos)")
        params["produtos"] = produtos

    if ufs:
        conditions.append("uf = ANY(:ufs)")
        params["ufs"] = ufs

    if pracas:
        conditions.append("praca = ANY(:pracas)")
        params["pracas"] = pracas

    return " AND ".join(conditions), params


@st.cache_data(ttl=300)
def load_base_data(produtos, ufs, pracas, data_ini, data_fim) -> pd.DataFrame:
    engine = get_db_engine()
    where_clause, params = build_where_clause(produtos, ufs, pracas, data_ini, data_fim)

    sql = f"""
        SELECT
            id_fato_preco,
            source_id,
            produto,
            indicador,
            uf,
            praca,
            data_referencia,
            ano,
            mes,
            ano_mes,
            preco,
            variacao_dia,
            variacao_semanal,
            variacao_quinzenal,
            variacao_mes,
            variacao_anual,
            valor_usd,
            fonte,
            arquivo_origem
        FROM {VIEW_NAME}
        WHERE {where_clause}
        ORDER BY data_referencia, produto, uf, praca
    """

    with engine.begin() as conn:
        df = pd.read_sql(text(sql), conn, params=params)

    if not df.empty:
        df["data_referencia"] = pd.to_datetime(df["data_referencia"])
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
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

    return df


def build_kpis(df: pd.DataFrame) -> dict:
    if df.empty:
        return {
            "qtd_registros": 0,
            "qtd_produtos": 0,
            "qtd_ufs": 0,
            "preco_medio": 0.0,
            "ultima_data": None,
        }

    return {
        "qtd_registros": int(len(df)),
        "qtd_produtos": int(df["produto"].nunique()),
        "qtd_ufs": int(df["uf"].nunique()),
        "preco_medio": float(df["preco"].mean()) if df["preco"].notna().any() else 0.0,
        "ultima_data": df["data_referencia"].max().date() if df["data_referencia"].notna().any() else None,
    }


def build_preco_atual(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()

    ultima_data = df["data_referencia"].max()
    return (
        df[df["data_referencia"] == ultima_data]
        .sort_values(["produto", "uf", "praca"])
        .reset_index(drop=True)
    )


def build_mensal(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()

    mensal = (
        df.assign(mes_referencia=df["data_referencia"].dt.to_period("M").dt.to_timestamp())
        .groupby(["produto", "mes_referencia"], as_index=False)
        .agg(preco_medio_mensal=("preco", "mean"))
        .sort_values(["produto", "mes_referencia"])
        .reset_index(drop=True)
    )

    mensal["preco_medio_mes_anterior"] = mensal.groupby("produto")["preco_medio_mensal"].shift(1)
    mensal["variacao_pct_mes_anterior"] = (
        (mensal["preco_medio_mensal"] - mensal["preco_medio_mes_anterior"])
        / mensal["preco_medio_mes_anterior"]
    ) * 100

    return mensal


def build_top_produtos(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()

    return (
        df.groupby("produto", as_index=False)
        .agg(qtd_registros=("id_fato_preco", "count"))
        .sort_values(["qtd_registros", "produto"], ascending=[False, True])
        .head(5)
        .reset_index(drop=True)
    )


def build_anomalias(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()

    stats = (
        df.groupby("produto", as_index=False)
        .agg(media_preco=("preco", "mean"), desvio_preco=("preco", "std"))
    )

    anom = df.merge(stats, on="produto", how="left")
    anom["zscore_preco"] = (anom["preco"] - anom["media_preco"]) / anom["desvio_preco"]
    anom["tipo_anomalia"] = None

    anom.loc[anom["preco"] <= 0, "tipo_anomalia"] = "PRECO_NEGATIVO_OU_ZERO"
    anom.loc[(anom["zscore_preco"].abs() > 3) & anom["tipo_anomalia"].isna(), "tipo_anomalia"] = "ZSCORE_ACIMA_3"

    anom = anom[anom["tipo_anomalia"].notna()].copy()

    return (
        anom[[
            "produto", "uf", "praca", "data_referencia", "preco",
            "media_preco", "desvio_preco", "zscore_preco", "tipo_anomalia"
        ]]
        .sort_values(["tipo_anomalia", "produto", "data_referencia"], ascending=[True, True, False])
        .reset_index(drop=True)
    )


def render_sidebar():
    filtros = load_filters_data()

    st.sidebar.header("Filtros")

    produtos = st.sidebar.multiselect(
        "Produto",
        options=filtros["produtos"],
        default=[],
    )

    ufs = st.sidebar.multiselect(
        "UF",
        options=filtros["ufs"],
        default=[],
    )

    pracas = st.sidebar.multiselect(
        "Praça",
        options=filtros["pracas"],
        default=[],
    )

    data_ini, data_fim = st.sidebar.date_input(
        "Período",
        value=(filtros["min_data"], filtros["max_data"]),
        min_value=filtros["min_data"],
        max_value=filtros["max_data"],
    )

    if isinstance(data_ini, tuple):
        data_ini, data_fim = data_ini

    return produtos, ufs, pracas, data_ini, data_fim


def main():
    st.title("🌾 Agro Tech Case — Dashboard de Commodities")
    st.caption("Fonte CNA Brasil | Modelagem estrela no PostgreSQL | View analítica: agro.vw_fato_preco")

    produtos, ufs, pracas, data_ini, data_fim = render_sidebar()

    df = load_base_data(produtos, ufs, pracas, data_ini, data_fim)
    kpis = build_kpis(df)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Registros", f"{kpis['qtd_registros']:,}".replace(",", "."))
    c2.metric("Produtos", kpis["qtd_produtos"])
    c3.metric("UFs", kpis["qtd_ufs"])
    c4.metric("Preço médio", f"R$ {kpis['preco_medio']:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
    c5.metric("Última data", kpis["ultima_data"].strftime("%d/%m/%Y") if kpis["ultima_data"] else "-")

    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "Visão Atual",
        "Tendência Mensal",
        "Distribuição",
        "Anomalias",
        "Base Detalhada",
    ])

    with tab1:
        st.subheader("Preço atual")
        atual = build_preco_atual(df)

        if atual.empty:
            st.warning("Nenhum dado encontrado para os filtros selecionados.")
        else:
            fig_bar = px.bar(
                atual,
                x="produto",
                y="preco",
                color="uf",
                hover_data=["praca", "indicador", "data_referencia"],
                title="Preço atual por produto e UF",
            )
            st.plotly_chart(fig_bar, use_container_width=True)

            st.dataframe(
                atual[[
                    "produto", "uf", "praca", "indicador", "data_referencia",
                    "preco", "variacao_semanal", "variacao_quinzenal",
                    "variacao_mes", "variacao_anual"
                ]],
                use_container_width=True,
                hide_index=True,
            )

    with tab2:
        st.subheader("Tendência mensal")
        mensal = build_mensal(df)

        if mensal.empty:
            st.warning("Sem dados para tendência mensal.")
        else:
            fig_line = px.line(
                mensal,
                x="mes_referencia",
                y="preco_medio_mensal",
                color="produto",
                markers=True,
                title="Preço médio mensal por produto",
            )
            st.plotly_chart(fig_line, use_container_width=True)

            fig_var = px.bar(
                mensal.dropna(subset=["variacao_pct_mes_anterior"]),
                x="mes_referencia",
                y="variacao_pct_mes_anterior",
                color="produto",
                barmode="group",
                title="Variação % vs mês anterior",
            )
            st.plotly_chart(fig_var, use_container_width=True)

            st.dataframe(mensal, use_container_width=True, hide_index=True)

    with tab3:
        st.subheader("Distribuição e ranking")

        col1, col2 = st.columns(2)

        with col1:
            if not df.empty:
                fig_box = px.box(
                    df,
                    x="produto",
                    y="preco",
                    color="produto",
                    title="Distribuição de preços por produto",
                )
                st.plotly_chart(fig_box, use_container_width=True)
            else:
                st.info("Sem dados para boxplot.")

        with col2:
            top_produtos = build_top_produtos(df)
            if not top_produtos.empty:
                fig_top = px.bar(
                    top_produtos,
                    x="produto",
                    y="qtd_registros",
                    title="Top 5 produtos por quantidade de registros",
                )
                st.plotly_chart(fig_top, use_container_width=True)
                st.dataframe(top_produtos, use_container_width=True, hide_index=True)
            else:
                st.info("Sem dados para ranking.")

    with tab4:
        st.subheader("Anomalias")
        anomalias = build_anomalias(df)

        if anomalias.empty:
            st.success("Nenhuma anomalia encontrada com as regras atuais.")
        else:
            fig_anom = px.scatter(
                anomalias,
                x="data_referencia",
                y="preco",
                color="tipo_anomalia",
                hover_data=["produto", "uf", "praca", "zscore_preco"],
                title="Registros anômalos",
            )
            st.plotly_chart(fig_anom, use_container_width=True)

            st.dataframe(anomalias, use_container_width=True, hide_index=True)

    with tab5:
        st.subheader("Base detalhada")
        st.dataframe(df, use_container_width=True, hide_index=True)

        csv = df.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "Baixar dados filtrados em CSV",
            data=csv,
            file_name="agro_tech_case_dados_filtrados.csv",
            mime="text/csv",
        )


if __name__ == "__main__":
    main()
