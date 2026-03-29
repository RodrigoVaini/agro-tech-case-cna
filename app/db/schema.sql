CREATE SCHEMA IF NOT EXISTS agro;

-- =========================================
-- DIMENSÃO PRODUTO
-- =========================================
CREATE TABLE IF NOT EXISTS agro.dim_produto (
    id_produto BIGSERIAL PRIMARY KEY,
    nome_produto VARCHAR(150) NOT NULL,
    CONSTRAINT uq_dim_produto UNIQUE (nome_produto)
);

-- =========================================
-- DIMENSÃO INDICADOR
-- Ex.: unidade / tipo de cotação
-- "R$ / SACA 50 KG"
-- =========================================
CREATE TABLE IF NOT EXISTS agro.dim_indicador (
    id_indicador BIGSERIAL PRIMARY KEY,
    nome_indicador VARCHAR(200) NOT NULL,
    CONSTRAINT uq_dim_indicador UNIQUE (nome_indicador)
);

-- =========================================
-- DIMENSÃO LOCALIDADE
-- CNA traz UF e praça
-- =========================================
CREATE TABLE IF NOT EXISTS agro.dim_localidade (
    id_localidade BIGSERIAL PRIMARY KEY,
    uf VARCHAR(2) NOT NULL,
    nome_praca VARCHAR(150) NOT NULL,
    CONSTRAINT uq_dim_localidade UNIQUE (uf, nome_praca)
);

-- =========================================
-- DIMENSÃO TEMPO
-- =========================================
CREATE TABLE IF NOT EXISTS agro.dim_tempo (
    id_tempo BIGSERIAL PRIMARY KEY,
    data_referencia DATE NOT NULL,
    ano INTEGER NOT NULL,
    mes INTEGER NOT NULL,
    data_inicio_mes DATE NOT NULL,
    ano_mes VARCHAR(7) NOT NULL,
    CONSTRAINT uq_dim_tempo UNIQUE (data_referencia)
);

-- =========================================
-- FATO PREÇO
-- =========================================
CREATE TABLE IF NOT EXISTS agro.fato_preco (
    id_fato_preco BIGSERIAL PRIMARY KEY,
    source_id VARCHAR(100) NOT NULL,
    id_produto BIGINT NOT NULL REFERENCES agro.dim_produto(id_produto),
    id_indicador BIGINT NOT NULL REFERENCES agro.dim_indicador(id_indicador),
    id_localidade BIGINT NOT NULL REFERENCES agro.dim_localidade(id_localidade),
    id_tempo BIGINT NOT NULL REFERENCES agro.dim_tempo(id_tempo),

    preco NUMERIC(18,4) NOT NULL,
    variacao_dia NUMERIC(18,4),
    variacao_semanal NUMERIC(18,4),
    variacao_quinzenal NUMERIC(18,4),
    variacao_mes NUMERIC(18,4),
    variacao_anual NUMERIC(18,4),
    valor_usd NUMERIC(18,4),

    fonte VARCHAR(100),
    arquivo_origem VARCHAR(255),

    inserted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_fato_preco_natural UNIQUE (
        source_id,
        id_produto,
        id_indicador,
        id_localidade,
        id_tempo
    )
);

-- =========================================
-- ÍNDICES
-- =========================================
CREATE INDEX IF NOT EXISTS idx_dim_produto_nome
    ON agro.dim_produto (nome_produto);

CREATE INDEX IF NOT EXISTS idx_dim_indicador_nome
    ON agro.dim_indicador (nome_indicador);

CREATE INDEX IF NOT EXISTS idx_dim_localidade_uf_praca
    ON agro.dim_localidade (uf, nome_praca);

CREATE INDEX IF NOT EXISTS idx_dim_tempo_data
    ON agro.dim_tempo (data_referencia);

CREATE INDEX IF NOT EXISTS idx_fato_preco_produto
    ON agro.fato_preco (id_produto);

CREATE INDEX IF NOT EXISTS idx_fato_preco_localidade
    ON agro.fato_preco (id_localidade);

CREATE INDEX IF NOT EXISTS idx_fato_preco_tempo
    ON agro.fato_preco (id_tempo);

CREATE INDEX IF NOT EXISTS idx_fato_preco_source_tempo
    ON agro.fato_preco (source_id, id_tempo);