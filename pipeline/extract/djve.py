"""Declaraciones Juradas de Venta al Exterior (DJVE) registradas, MAGyP.

La página publica una tabla por campaña con toneladas por mes de embarque. Cada
corrida guarda una foto completa (snapshot) fechada: así se puede reconstruir el
ritmo de registro a lo largo del tiempo, cosa que la fuente no ofrece.
"""
import logging
import re
from datetime import date

import pandas as pd
from bs4 import BeautifulSoup

from .. import storage
from ..config import DJVE_PRODUCTS
from ..http import get

log = logging.getLogger(__name__)
URL = ("https://www.magyp.gob.ar/sitio/areas/ss_mercados_agropecuarios/djve/_archivos/"
       "000012_Estad%C3%ADsticas%20de%20las%20DJVE%20de%20Granos%20y%20Subproductos.php")
_MESES = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6,
          "jul": 7, "ago": 8, "sep": 9, "oct": 10, "nov": 11, "dic": 12}


def _num(s: str) -> float | None:
    s = s.strip().replace(".", "").replace(",", ".")
    return float(s) if re.fullmatch(r"-?\d+(\.\d+)?", s) else None


def parse(html: str) -> tuple[pd.DataFrame, str | None]:
    soup = BeautifulSoup(html, "lxml")
    text = soup.get_text(" ", strip=True)
    m = re.search(r"Registro de DJVE para granos y subproductos al (\d{1,2} de \w+ de \d{4})", text)
    fecha_fuente = m.group(1) if m else None

    rows = []
    for table in soup.find_all("table"):
        trs = [[c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])] for tr in table.find_all("tr")]
        if len(trs) < 10 or not trs[0] or trs[0][0].upper() != "PRODUCTO":
            continue
        camp = re.search(r"CAMPA\S*\s+(\d{4}/\d{4})", trs[0][1].upper())
        header = trs[1]
        months = []
        for h in header:
            mm = re.fullmatch(r"([a-z]{3})-(\d{4})", h.strip().lower())
            months.append(date(int(mm.group(2)), _MESES[mm.group(1)], 1) if mm else None)
        for tr in trs[2:]:
            name = re.sub(r"\s+", " ", tr[0]).replace("(**)", "").strip().upper()
            if name not in DJVE_PRODUCTS:
                continue
            commodity, sub = DJVE_PRODUCTS[name]
            for mes, val in zip(months, tr[1:1 + len(months)]):
                v = _num(val) if val else None
                if v is None:
                    continue
                rows.append({"campania": camp.group(1) if camp else None,
                             "commodity": commodity, "producto": sub,
                             "mes_embarque": mes, "toneladas": v,
                             "acumulado_previo": mes is None})
    return pd.DataFrame(rows), fecha_fuente


def run() -> int:
    df, fecha_fuente = parse(get(URL).text)
    if df.empty:
        raise RuntimeError("DJVE: no se encontraron tablas; ¿cambió el formato de la página?")
    df["snapshot"] = date.today()
    df["fecha_fuente"] = fecha_fuente
    log.info("djve: %d filas, fuente al %s, campañas %s", len(df), fecha_fuente,
             sorted(df.campania.dropna().unique())[-3:])
    df["mes_embarque"] = df["mes_embarque"].astype("object")
    return storage.upsert("djve", df, ["snapshot", "campania", "commodity", "producto",
                                       "mes_embarque", "acumulado_previo"])
