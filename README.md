# 📊 Agro Tech Case — Pipeline de Dados de Commodities (CNA)

## 📌 Visão Geral

Este projeto implementa um pipeline completo de dados para ingestão, transformação, modelagem e visualização de preços de commodities agrícolas, utilizando dados públicos da CNA (Confederação da Agricultura e Pecuária do Brasil).

A solução segue boas práticas de engenharia de dados, incluindo:

- Extração automatizada (API/JSON)
- Armazenamento em camadas (RAW → PROCESSED → CURATED)
- Modelagem estrela (Data Warehouse)
- Consultas analíticas em SQL
- Dashboard interativo em Streamlit

---

## 🏗️ Arquitetura do Projeto

```text
agro_tech_case/
│
├── app/
│   ├── config.py
│   ├── db/
│   │   ├── connection.py
│   │   ├── queries.py
│   │   └── schema.sql
│   ├── etl/
│   │   ├── extract.py
│   │   ├── transform.py
│   │   ├── load.py
│   │   └── curated.py
│   ├── scraping/
│   │   └── cna_parser.py
│   │   └── parser.py
│   │   └── scraper.py
│   │   └── source_config.py
│   └── streamlit_app/
│       └── main.py
│
├── utils/
│   └── config.py
│
├── data/
│   ├── raw/
│   │   ├── json/
│   │   ├── html/
│   │   └── csv/
│   ├── processed/
│   │   └── parquet/
│   └── curated/
│       └── csv/
│
├── docs/
│   ├── sql_prints/
│
├── .dockerignore
├── .env
├── .gitignore
├── docker-compose.yml
├── Dockerfile
├── README.md
└── requeriments.txt
```

---

## 🔄 Pipeline de Dados

### 1. Extração (Extract)

- Fonte: API pública CNA
- Endpoint:
```
https://www.cnabrasil.org.br/apicna/precos
```

- Dados coletados em formato JSON
- Armazenados em:

```text
data/raw/json/
```

Execução:

```bash
docker compose exec app python -m app.etl.extract
```

---

### 2. Transformação (Transform)

- Normalização dos dados JSON
- Conversão de tipos
- Padronização de datas
- Tratamento de valores nulos

Saída:

```text
data/processed/parquet/
```

Execução:

```bash
docker compose exec app python -m app.etl.transform
```

---

### 3. Camada Curated

- Ajustes finais para consumo analítico
- Padronização de nomes
- Preparação para carga no DW

Execução:

```bash
docker compose exec app python -m app.etl.curated
```

---

### 4. Carga (Load)

- Criação do schema no PostgreSQL
- Inserção nas dimensões
- Inserção na tabela fato

Execução:

```bash
docker compose exec app python -m app.etl.load
```

---

## 🧠 Modelagem de Dados (Star Schema)

### 📌 Dimensões

- `dim_produto`
- `dim_localidade`
- `dim_tempo`

### 📌 Fato

- `fato_preco`

### 📌 View Analítica

```sql
agro.vw_fato_preco
```

Essa view centraliza os dados para consumo por:
- SQL
- Dashboard
- Análises

---

## 🧮 Queries Analíticas (Modelagem Estrela)

As queries estão disponíveis em:

```text
queries.sql
```

### 🔎 Consultas implementadas:

1. Preço médio mensal
2. Variação percentual mês anterior
3. Último preço por produto/localidade
4. Top produtos por volume
5. Detecção de anomalias (Z-Score)

---

## 📸 Evidências (IMPORTANTE PARA AVALIAÇÃO)

### 📌 Prints das Queries SQL

Inserir imagens em:

```text
docs/sql_prints/
```

E referenciar abaixo:

---

### 🔹 Query 1 — Preço Médio Mensal x Variação Mês Anterior

![Query 1](docs/sql_prints/preco_medio_mensal.jpg)

---

### 🔹 Query 2 — Último Preço

![Query 2](docs/sql_prints/ultimo_preco_por_produto.jpg)

---

### 🔹 Query 3 — Evolução Preço Médio

![Query 3](docs/sql_prints/evolucao_preco_medio_por_produto.jpg)

---

### 🔹 Query 4 — Top Produtos Negociados

![Query 4](docs/sql_prints/cinco_produtos_mais_negociados.jpg)

---

### 🔹 Query 5 — Estatísticas Descritivas

![Query 5](docs/sql_prints/estatisticas_descritivas_por_produto.jpg)

---

## 📊 Dashboard (Streamlit)

### 🚀 Funcionalidades

- Filtros:
  - Produto
  - UF
  - Praça
  - Período

- KPIs:
  - Total de registros
  - Preço médio
  - Última data

- Visualizações:
  - Preço atual (bar chart)
  - Tendência mensal (line chart)
  - Distribuição (boxplot)
  - Anomalias (scatter)
  - Ranking de produtos

---

### ▶️ Execução

```bash
docker compose exec streamlit streamlit run app/streamlit_app/main.py
```

Acesse:

```
http://localhost:8501
```

---

### 📸 Prints do Dashboard

Inserir em:

```text
docs/streamlit_prints/
```

Exemplo:

```md
![Dashboard](docs/streamlit_prints/dashboard_01.png)
```

---

## 🐳 Ambiente com Docker

### Subir containers:

```bash
docker compose up -d
```

### Serviços:

- `app` → ETL
- `db` → PostgreSQL
- `streamlit` → Dashboard

---

## ⚙️ Variáveis de Ambiente

```env
POSTGRES_HOST=db
POSTGRES_PORT=5432
POSTGRES_DB=agro_tech
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres

TARGET_SCHEMA=agro
```

---

## ✅ Boas Práticas Aplicadas

- Separação por camadas (RAW / PROCESSED / CURATED)
- Uso de Parquet para eficiência
- Modelagem estrela
- Queries analíticas otimizadas
- Indexação no banco
- Cache no Streamlit
- Uso de Docker

---

## 🚀 Próximas Evoluções

- Incremental load (CDC)
- Airflow ou Dagster para orquestração
- API para servir dados
- Deploy em cloud (AWS/GCP)
- Data Quality (Great Expectations)

---

## 👨‍💻 Autor

Rodrigo Vaini de Freitas
