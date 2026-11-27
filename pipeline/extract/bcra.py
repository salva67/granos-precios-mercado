"""Tipo de cambio mayorista (Comunicación A 3500) desde la API pública del BCRA."""
import logging
from datetime import date, timedelta

import pandas as pd

from .. import storage
from ..config import HISTORY_START
from ..http import get

log = logging.getLogger(__name__)
URL = "https://api.bcra.gob.ar/estadisticascambiarias/v1.0/Cotizaciones/USD"


def fetch(start: date, end: date) -> pd.DataFrame:
    rows, cur = [], start
    while cur <= end:  # la API limita a 1000 registros por consulta: se pide por año
        hasta = min(cur + timedelta(days=364), end)
        js = get(URL, params={"fechadesde": cur.isoformat(), "fechahasta": hasta.isoformat(),
                              "limit": 1000}).json()
        for r in js.get("results", []):
            for d in r["detalle"]:
                rows.append({"fecha": date.fromisoformat(r["fecha"]),
                             "ars_por_usd": float(d["tipoCotizacion"])})
        cur = hasta + timedelta(days=1)
    return pd.DataFrame(rows)


def run() -> int:
    old = storage.read("bcra_usd")
    start = (pd.to_datetime(old.fecha).max().date() - timedelta(days=10)
             if old is not None else date.fromisoformat(HISTORY_START))
    df = fetch(start, date.today())
    log.info("bcra: %d filas desde %s", len(df), start)
    return storage.upsert("bcra_usd", df, ["fecha"])
