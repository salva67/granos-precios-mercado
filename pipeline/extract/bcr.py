"""Precios de pizarra de la Cámara Arbitral de Cereales (Bolsa de Comercio de Rosario).

La consulta histórica pagina de a 10 filas, así que el backfill completo se hace una
sola vez y después se baja de forma incremental desde la última fecha guardada.
Se piden precios "pizarra y estimativos": cuando no hay operaciones (S/C), la Cámara
publica un precio estimativo, que se marca con es_estimativo = True.
"""
import logging
import re
import time
from datetime import date, timedelta

import pandas as pd
from bs4 import BeautifulSoup

from .. import storage
from ..config import BCR_PRODUCTS, HISTORY_START
from ..http import get

log = logging.getLogger(__name__)
URL = "https://www.cac.bcr.com.ar/es/precios-de-pizarra/consultas"
_NUM = re.compile(r"[\d.]+,\d+|[\d.]+")


def _parse_price(txt: str) -> float | None:
    m = _NUM.search(txt.replace("$", ""))
    return float(m.group().replace(".", "").replace(",", ".")) if m else None


def _parse_page(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    table = soup.find("table")
    rows = []
    if not table:
        return rows
    for tr in table.find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all("td")]
        if len(cells) < 2 or not re.match(r"\d{2}/\d{2}/\d{4}", cells[0]):
            continue
        price = _parse_price(cells[-1])
        if price is None:
            continue
        flag = " ".join(cells[1:-1]).upper()
        rows.append({
            "fecha": pd.to_datetime(cells[0], dayfirst=True).date(),
            "precio_ars": price,
            "es_estimativo": "E" in flag or "ESTIM" in flag,
        })
    return rows


def fetch(product_code: int, start: date, end: date) -> pd.DataFrame:
    rows, page = [], 0
    while True:
        params = {"product": product_code, "type": "any", "period": "day",
                  "date_start": start.isoformat(), "date_end": end.isoformat()}
        if page:
            params["page"] = page
        batch = _parse_page(get(URL, params=params).text)
        if not batch:
            break
        rows += batch
        page += 1
        time.sleep(0.3)  # ser amables con el sitio
    return pd.DataFrame(rows)


def run() -> int:
    old = storage.read("bcr_pizarra")
    today = date.today()
    frames = []
    for key, code in BCR_PRODUCTS.items():
        if old is not None and (old.commodity == key).any():
            start = pd.to_datetime(old.loc[old.commodity == key, "fecha"]).max().date() - timedelta(days=10)
        else:
            start = date.fromisoformat(HISTORY_START)
        df = fetch(code, start, today)
        df["commodity"] = key
        log.info("bcr %s: %d filas desde %s", key, len(df), start)
        frames.append(df)
    return storage.upsert("bcr_pizarra", pd.concat(frames), ["commodity", "fecha"])
