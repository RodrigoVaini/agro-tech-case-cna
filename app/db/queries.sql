-- =========================================
-- QUERIES.SQL (MODELAGEM ESTRELA)
-- Projeto agro_tech_case
-- Schema: agro
-- =========================================

-- =========================================================
-- 1) PREÇO MÉDIO MENSAL POR COMMODITY + VARIAÇÃO VS MÊS ANTERIOR
-- =========================================================
WITH mensal AS (
    SELECT
        dp.nome_produto AS produto,
        DATE_TRUNC('month', dt.data_referencia)::date AS mes_referencia,
        ROUND(AVG(fp.preco)::numeric, 4) AS preco_medio_mensal
    FROM agro.fato_preco fp
    JOIN agro.dim_produto dp
      ON dp.id_produto = fp.id_produto
    JOIN agro.dim_tempo dt
      ON dt.id_tempo = fp.id_tempo
    GROUP BY
        dp.nome_produto,
        DATE_TRUNC('month', dt.data_referencia)::date
)
SELECT
    produto,
    mes_referencia,
    preco_medio_mensal,
    LAG(preco_medio_mensal) OVER (
        PARTITION BY produto
        ORDER BY mes_referencia
    ) AS preco_medio_mes_anterior,
    ROUND(
        (
            (
                preco_medio_mensal
                - LAG(preco_medio_mensal) OVER (
                    PARTITION BY produto
                    ORDER BY mes_referencia
                )
            )
            / NULLIF(
                LAG(preco_medio_mensal) OVER (
                    PARTITION BY produto
                    ORDER BY mes_referencia
                ),
                0
            )
        ) * 100,
        2
    ) AS variacao_pct_mes_anterior
FROM mensal
ORDER BY produto, mes_referencia;


-- =========================================================
-- 2) 5 PRODUTOS MAIS NEGOCIADOS NO ÚLTIMO ANO
-- Observação:
-- Como a fonte CNA não traz volume negociado, a aproximação usada
-- é quantidade de registros/coletas por produto no período.
-- =========================================================
SELECT
    dp.nome_produto AS produto,
    COUNT(*) AS qtd_registros,
    MIN(dt.data_referencia) AS primeira_data,
    MAX(dt.data_referencia) AS ultima_data
FROM agro.fato_preco fp
JOIN agro.dim_produto dp
  ON dp.id_produto = fp.id_produto
JOIN agro.dim_tempo dt
  ON dt.id_tempo = fp.id_tempo
WHERE dt.data_referencia >= CURRENT_DATE - INTERVAL '1 year'
GROUP BY dp.nome_produto
ORDER BY qtd_registros DESC, produto
LIMIT 5;


-- =========================================================
-- 3) TOP 5 PRODUTOS / UF / PRAÇA COM MAIS REGISTROS
-- =========================================================
SELECT
    dp.nome_produto AS produto,
    dl.uf,
    dl.nome_praca AS praca,
    COUNT(*) AS qtd_registros
FROM agro.fato_preco fp
JOIN agro.dim_produto dp
  ON dp.id_produto = fp.id_produto
JOIN agro.dim_localidade dl
  ON dl.id_localidade = fp.id_localidade
JOIN agro.dim_tempo dt
  ON dt.id_tempo = fp.id_tempo
WHERE dt.data_referencia >= CURRENT_DATE - INTERVAL '1 year'
GROUP BY
    dp.nome_produto,
    dl.uf,
    dl.nome_praca
ORDER BY qtd_registros DESC, produto, dl.uf, dl.nome_praca
LIMIT 5;


-- =========================================================
-- 4) ANOMALIAS SIMPLES: PREÇOS NEGATIVOS OU ZERO
-- =========================================================
SELECT
    fp.id_fato_preco,
    dp.nome_produto AS produto,
    dl.uf,
    dl.nome_praca AS praca,
    dt.data_referencia,
    fp.preco
FROM agro.fato_preco fp
JOIN agro.dim_produto dp
  ON dp.id_produto = fp.id_produto
JOIN agro.dim_localidade dl
  ON dl.id_localidade = fp.id_localidade
JOIN agro.dim_tempo dt
  ON dt.id_tempo = fp.id_tempo
WHERE fp.preco <= 0
ORDER BY dt.data_referencia, produto, dl.uf, dl.nome_praca;


-- =========================================================
-- 5) ANOMALIAS ESTATÍSTICAS COM Z-SCORE POR PRODUTO
-- =========================================================
WITH stats AS (
    SELECT
        fp.id_produto,
        AVG(fp.preco) AS media_preco,
        STDDEV_SAMP(fp.preco) AS desvio_preco
    FROM agro.fato_preco fp
    WHERE fp.preco IS NOT NULL
    GROUP BY fp.id_produto
),
base AS (
    SELECT
        fp.id_fato_preco,
        dp.nome_produto AS produto,
        dl.uf,
        dl.nome_praca AS praca,
        dt.data_referencia,
        fp.preco,
        s.media_preco,
        s.desvio_preco,
        CASE
            WHEN s.desvio_preco IS NULL OR s.desvio_preco = 0 THEN NULL
            ELSE (fp.preco - s.media_preco) / s.desvio_preco
        END AS zscore_preco
    FROM agro.fato_preco fp
    JOIN agro.dim_produto dp
      ON dp.id_produto = fp.id_produto
    JOIN agro.dim_localidade dl
      ON dl.id_localidade = fp.id_localidade
    JOIN agro.dim_tempo dt
      ON dt.id_tempo = fp.id_tempo
    JOIN stats s
      ON s.id_produto = fp.id_produto
)
SELECT
    id_fato_preco,
    produto,
    uf,
    praca,
    data_referencia,
    preco,
    ROUND(media_preco::numeric, 4) AS media_preco,
    ROUND(desvio_preco::numeric, 4) AS desvio_preco,
    ROUND(zscore_preco::numeric, 4) AS zscore_preco
FROM base
WHERE ABS(zscore_preco) > 3
ORDER BY ABS(zscore_preco) DESC, produto, data_referencia;


-- =========================================================
-- 6) ANOMALIAS POR VARIAÇÃO ABRUPTA ENTRE OBSERVAÇÕES CONSECUTIVAS
-- Regra: variação acima de 30% para cima ou para baixo
-- =========================================================
WITH ordenado AS (
    SELECT
        fp.id_fato_preco,
        dp.nome_produto AS produto,
        dl.uf,
        dl.nome_praca AS praca,
        dt.data_referencia,
        fp.preco,
        LAG(fp.preco) OVER (
            PARTITION BY dp.nome_produto, dl.uf, dl.nome_praca
            ORDER BY dt.data_referencia
        ) AS preco_anterior
    FROM agro.fato_preco fp
    JOIN agro.dim_produto dp
      ON dp.id_produto = fp.id_produto
    JOIN agro.dim_localidade dl
      ON dl.id_localidade = fp.id_localidade
    JOIN agro.dim_tempo dt
      ON dt.id_tempo = fp.id_tempo
)
SELECT
    id_fato_preco,
    produto,
    uf,
    praca,
    data_referencia,
    preco,
    preco_anterior,
    ROUND(
        ((preco - preco_anterior) / NULLIF(preco_anterior, 0)) * 100,
        2
    ) AS variacao_pct
FROM ordenado
WHERE preco_anterior IS NOT NULL
  AND ABS((preco - preco_anterior) / NULLIF(preco_anterior, 0)) > 0.30
ORDER BY ABS((preco - preco_anterior) / NULLIF(preco_anterior, 0)) DESC;


-- =========================================================
-- 7) ESTATÍSTICAS DESCRITIVAS POR PRODUTO
-- =========================================================
SELECT
    dp.nome_produto AS produto,
    COUNT(*) AS qtd_registros,
    ROUND(AVG(fp.preco)::numeric, 4) AS media_preco,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY fp.preco)::numeric, 4) AS mediana_preco,
    ROUND(STDDEV_SAMP(fp.preco)::numeric, 4) AS desvio_padrao_preco,
    ROUND(MIN(fp.preco)::numeric, 4) AS preco_min,
    ROUND(MAX(fp.preco)::numeric, 4) AS preco_max
FROM agro.fato_preco fp
JOIN agro.dim_produto dp
  ON dp.id_produto = fp.id_produto
GROUP BY dp.nome_produto
ORDER BY produto;


-- =========================================================
-- 8) ÚLTIMO PREÇO DISPONÍVEL POR PRODUTO
-- =========================================================
WITH ultimas AS (
    SELECT
        fp.id_produto,
        MAX(dt.data_referencia) AS ultima_data
    FROM agro.fato_preco fp
    JOIN agro.dim_tempo dt
      ON dt.id_tempo = fp.id_tempo
    GROUP BY fp.id_produto
)
SELECT
    dp.nome_produto AS produto,
    dl.uf,
    dl.nome_praca AS praca,
    dt.data_referencia,
    fp.preco
FROM agro.fato_preco fp
JOIN agro.dim_produto dp
  ON dp.id_produto = fp.id_produto
JOIN agro.dim_localidade dl
  ON dl.id_localidade = fp.id_localidade
JOIN agro.dim_tempo dt
  ON dt.id_tempo = fp.id_tempo
JOIN ultimas u
  ON u.id_produto = fp.id_produto
 AND u.ultima_data = dt.data_referencia
ORDER BY produto, dl.uf, dl.nome_praca;


-- =========================================================
-- 9) CONSULTA ÚTIL PARA DASHBOARD
-- Evolução do preço médio por produto e UF
-- =========================================================
SELECT
    dp.nome_produto AS produto,
    dl.uf,
    dt.data_referencia,
    ROUND(AVG(fp.preco)::numeric, 2) AS preco_medio
FROM agro.fato_preco fp
JOIN agro.dim_produto dp
  ON dp.id_produto = fp.id_produto
JOIN agro.dim_localidade dl
  ON dl.id_localidade = fp.id_localidade
JOIN agro.dim_tempo dt
  ON dt.id_tempo = fp.id_tempo
GROUP BY
    dp.nome_produto,
    dl.uf,
    dt.data_referencia
ORDER BY
    produto,
    dl.uf,
    dt.data_referencia;


-- =========================================================
-- 10) EXPLAIN ANALYZE - CONSULTA DE TENDÊNCIA MENSAL
-- =========================================================
EXPLAIN ANALYZE
WITH mensal AS (
    SELECT
        dp.nome_produto AS produto,
        DATE_TRUNC('month', dt.data_referencia)::date AS mes_referencia,
        AVG(fp.preco) AS preco_medio_mensal
    FROM agro.fato_preco fp
    JOIN agro.dim_produto dp
      ON dp.id_produto = fp.id_produto
    JOIN agro.dim_tempo dt
      ON dt.id_tempo = fp.id_tempo
    GROUP BY
        dp.nome_produto,
        DATE_TRUNC('month', dt.data_referencia)::date
)
SELECT
    produto,
    mes_referencia,
    preco_medio_mensal,
    LAG(preco_medio_mensal) OVER (
        PARTITION BY produto
        ORDER BY mes_referencia
    ) AS preco_medio_mes_anterior
FROM mensal;


-- =========================================================
-- 11) EXPLAIN ANALYZE - TOP PRODUTOS NO ÚLTIMO ANO
-- =========================================================
EXPLAIN ANALYZE
SELECT
    dp.nome_produto AS produto,
    COUNT(*) AS qtd_registros
FROM agro.fato_preco fp
JOIN agro.dim_produto dp
  ON dp.id_produto = fp.id_produto
JOIN agro.dim_tempo dt
  ON dt.id_tempo = fp.id_tempo
WHERE dt.data_referencia >= CURRENT_DATE - INTERVAL '1 year'
GROUP BY dp.nome_produto
ORDER BY qtd_registros DESC, produto
LIMIT 5;


-- =========================================================
-- 12) VIEW ANALÍTICA PARA SIMPLIFICAR STREAMLIT / SQL
-- =========================================================
CREATE OR REPLACE VIEW agro.vw_fato_preco AS
SELECT
    fp.id_fato_preco,
    fp.source_id,
    dp.nome_produto AS produto,
    di.nome_indicador AS indicador,
    dl.uf,
    dl.nome_praca AS praca,
    dt.data_referencia,
    dt.ano,
    dt.mes,
    dt.ano_mes,
    fp.preco,
    fp.variacao_dia,
    fp.variacao_semanal,
    fp.variacao_quinzenal,
    fp.variacao_mes,
    fp.variacao_anual,
    fp.valor_usd,
    fp.fonte,
    fp.arquivo_origem
FROM agro.fato_preco fp
JOIN agro.dim_produto dp
  ON dp.id_produto = fp.id_produto
JOIN agro.dim_indicador di
  ON di.id_indicador = fp.id_indicador
JOIN agro.dim_localidade dl
  ON dl.id_localidade = fp.id_localidade
JOIN agro.dim_tempo dt
  ON dt.id_tempo = fp.id_tempo;
