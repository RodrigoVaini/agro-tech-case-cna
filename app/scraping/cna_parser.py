from __future__ import annotations

import re
import unicodedata
from io import StringIO
from typing import Any

import pandas as pd
from bs4 import BeautifulSoup


class CnaParser:
    @staticmethod
    def normalize_text(value: str) -> str:
        value = value.strip()
        value = unicodedata.normalize("NFKD", value)
        value = "".join(ch for ch in value if not unicodedata.combining(ch))
        value = re.sub(r"\s+", " ", value)
        return value.strip()

    @staticmethod
    def normalize_column_name(value: object) -> str:
        text = unicodedata.normalize("NFKD", str(value))
        text = text.encode("ascii", "ignore").decode("ascii")
        text = text.lower().strip()
        text = re.sub(r"\s+", " ", text)
        return text

    @staticmethod
    def parse_brazilian_number(value: object) -> float | None:
        if value is None or pd.isna(value):
            return None

        text = str(value).strip()
        if not text:
            return None

        text = (
            text.replace("R$", "")
            .replace("%", "")
            .replace(".", "")
            .replace(",", ".")
            .strip()
        )

        try:
            return float(text)
        except ValueError:
            return None

    @staticmethod
    def extract_reference_date(html: str) -> pd.Timestamp | None:
        match = re.search(
            r"Preço do dia\s*\((\d{2}/\d{2}/\d{4})\)",
            html,
            re.IGNORECASE,
        )
        if not match:
            return None

        return pd.to_datetime(match.group(1), format="%d/%m/%Y", errors="coerce")

    @staticmethod
    def split_produto_unidade(text: str) -> tuple[str | None, str | None]:
        text = re.sub(r"\s+", " ", text).strip()
        parts = [p.strip() for p in text.split("\n") if p.strip()]

        if len(parts) >= 2:
            return parts[0], parts[1]

        return text or None, None

    def _parse_with_read_html(
        self,
        html: str,
        source_id: str,
        produto_base: str,
        url: str,
    ) -> pd.DataFrame:
        try:
            tables = pd.read_html(StringIO(html))
        except ValueError:
            return pd.DataFrame()

        if not tables:
            return pd.DataFrame()

        target = None
        for df in tables:
            cols = [self.normalize_column_name(col) for col in df.columns]

            if {"produto", "uf", "praca"}.issubset(set(cols)):
                target = df.copy()
                break

        if target is None:
            return pd.DataFrame()

        cols_map: dict[str, str] = {}
        for col in target.columns:
            col_norm = self.normalize_column_name(col)

            if col_norm == "produto":
                cols_map[col] = "produto"
            elif col_norm == "uf":
                cols_map[col] = "uf"
            elif col_norm == "praca":
                cols_map[col] = "praca"
            elif "preco do dia" in col_norm:
                cols_map[col] = "preco"
            elif "variacao mensal" in col_norm:
                cols_map[col] = "variacao_mes"

        target = target.rename(columns=cols_map)

        required = {"produto", "uf", "praca", "preco", "variacao_mes"}
        if not required.issubset(set(target.columns)):
            return pd.DataFrame()

        data_referencia = self.extract_reference_date(html)
        rows: list[dict[str, Any]] = []

        for _, row in target.iterrows():
            produto_raw = row.get("produto")
            produto = None if pd.isna(produto_raw) else str(produto_raw).strip()

            if not produto or produto.lower() == "nan":
                continue

            rows.append(
                {
                    "source_id": source_id,
                    "fonte": "CNA Brasil",
                    "arquivo_origem": url,
                    "produto": produto,
                    "indicador": produto,
                    "praca": None if pd.isna(row.get("praca")) else self.normalize_text(str(row.get("praca"))),
                    "uf": None if pd.isna(row.get("uf")) else self.normalize_text(str(row.get("uf"))),
                    "unidade": None,
                    "data_referencia": data_referencia,
                    "preco": self.parse_brazilian_number(row.get("preco")),
                    "variacao_dia": None,
                    "variacao_mes": self.parse_brazilian_number(row.get("variacao_mes")),
                    "valor_usd": None,
                }
            )

        df = pd.DataFrame(rows)

        if df.empty:
            return df

        df = df.dropna(subset=["produto", "preco"]).reset_index(drop=True)
        return df

    def _parse_with_bs4(
        self,
        html: str,
        source_id: str,
        produto_base: str,
        url: str,
    ) -> pd.DataFrame:
        soup = BeautifulSoup(html, "html.parser")

        table = soup.find("table")
        if not table:
            return pd.DataFrame()

        data_referencia = self.extract_reference_date(html)
        rows: list[dict[str, Any]] = []

        for tr in table.select("tbody tr"):
            tds = tr.find_all("td")
            if len(tds) < 5:
                continue

            produto_cell = tds[0].get_text("\n", strip=True)
            produto, unidade = self.split_produto_unidade(produto_cell)

            if not produto:
                continue

            uf = self.normalize_text(tds[1].get_text(" ", strip=True))
            praca = self.normalize_text(tds[2].get_text(" ", strip=True))
            preco = self.parse_brazilian_number(tds[3].get_text(" ", strip=True))
            variacao_mes = self.parse_brazilian_number(tds[4].get_text(" ", strip=True))

            rows.append(
                {
                    "source_id": source_id,
                    "fonte": "CNA Brasil",
                    "arquivo_origem": url,
                    "produto": produto,
                    "indicador": produto,
                    "praca": praca,
                    "uf": uf,
                    "unidade": unidade,
                    "data_referencia": data_referencia,
                    "preco": preco,
                    "variacao_dia": None,
                    "variacao_mes": variacao_mes,
                    "valor_usd": None,
                }
            )

        df = pd.DataFrame(rows)

        if df.empty:
            return df

        df = df.dropna(subset=["produto", "preco"]).reset_index(drop=True)
        return df

    def parse_indicator_page(
        self,
        html: str,
        source_id: str,
        produto_base: str,
        url: str,
    ) -> pd.DataFrame:
        df = self._parse_with_read_html(
            html=html,
            source_id=source_id,
            produto_base=produto_base,
            url=url,
        )

        if not df.empty:
            return df

        return self._parse_with_bs4(
            html=html,
            source_id=source_id,
            produto_base=produto_base,
            url=url,
        )