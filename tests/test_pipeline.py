"""Tests sin red: parsers de las fuentes HTML y consistencia del modelo DuckDB."""
from datetime import date

import duckdb
import pandas as pd
import pytest

from pipeline.extract import bcr, djve
from pipeline import config, transform

BCR_HTML = """<table><tr><th>Fecha</th><th></th><th>Precio</th></tr>
<tr><td>01/10/2026</td><td></td><td>$287.900,00</td></tr>
<tr><td>02/10/2026</td><td>E</td><td>$287.090,50</td></tr>
<tr><td>03/10/2026</td><td></td><td>S/C</td></tr></table>"""

DJVE_HTML = """<p>Registro de DJVE para granos y subproductos al 27 de Noviembre de 2026</p>
<table>
<tr><td>PRODUCTO</td><td>PERIODO DE EMBARQUE - CAMPAÑA 2025/2026</td><td>TOTAL</td></tr>
<tr><td>dic-2025</td><td>ene-2026</td><td>feb-2026</td></tr>
<tr><td>TRIGO    PAN</td><td>4.563.892</td><td>3.985.751</td><td></td><td>8.549.643</td></tr>
<tr><td>MAIZ</td><td></td><td></td><td>6.837.585</td><td>6.837.585</td></tr>
<tr><td>CEBADA FORR</td><td>1</td><td>2</td><td>3</td><td>6</td></tr>
""" + "<tr><td>x</td></tr>" * 8 + "</table>"


def test_bcr_parse():
    rows = bcr._parse_page(BCR_HTML)
    assert [r["precio_ars"] for r in rows] == [287900.0, 287090.5]
    assert [r["es_estimativo"] for r in rows] == [False, True]
    assert rows[0]["fecha"] == date(2026, 10, 1)


def test_djve_parse():
    df, fuente = djve.parse(DJVE_HTML)
    assert fuente == "27 de Noviembre de 2026"
    assert set(df.commodity) == {"trigo", "maiz"}          # cebada se descarta
    assert df.toneladas.sum() == 4563892 + 3985751 + 6837585  # la columna TOTAL no se suma
    assert (df.campania == "2025/2026").all()
    assert df.loc[df.commodity == "maiz", "mes_embarque"].iloc[0] == date(2026, 2, 1)


@pytest.fixture
def warehouse(tmp_path, monkeypatch):
    raw = tmp_path / "raw"; raw.mkdir()
    fechas = pd.bdate_range("2025-01-01", "2026-11-26").date
    pd.DataFrame({"fecha": fechas, "ars_por_usd": 1000.0}).to_parquet(raw / "bcra_usd.parquet")
    pd.DataFrame([{"fecha": f, "precio_ars": 300000.0 + i, "es_estimativo": False, "commodity": c}
                  for c in ("soja", "maiz", "trigo", "girasol") for i, f in enumerate(fechas)]
                 ).to_parquet(raw / "bcr_pizarra.parquet")
    pd.DataFrame([{"fecha": f, "open": 1, "high": 1, "low": 1, "close": 50.0 if s == "ZL=F" else 1000.0, "volume": 10,
                   "symbol": s, "currency": "USX"} for s in config.YAHOO_SYMBOLS for f in fechas]
                 ).to_parquet(raw / "yahoo_futures.parquet")
    df, _ = djve.parse(DJVE_HTML)
    df["snapshot"] = date(2026, 11, 27); df["fecha_fuente"] = "x"
    df["mes_embarque"] = df["mes_embarque"].astype("object")
    df.to_parquet(raw / "djve.parquet")
    pd.DataFrame([{"commodity": "maiz", "psd_commodity": "Corn", "pais": "Mundo", "anio_comercial": 2026,
                   "atributo": a, "unidad": "(1000 MT)", "valor": v}
                  for a, v in [("Ending Stocks", 300), ("Domestic Consumption", 1200)]]
                 ).to_parquet(raw / "usda_psd.parquet")
    monkeypatch.setattr(transform, "RAW", raw)
    con = duckdb.connect()
    transform.build(con)
    return con


def test_pizarra_convertida_a_usd(warehouse):
    v = warehouse.execute("SELECT usd_t FROM stg_pizarra ORDER BY fecha LIMIT 1").fetchone()[0]
    assert v == pytest.approx(300.0)


def test_kpis_un_registro_por_mercado(warehouse):
    n = warehouse.execute("SELECT count(*), count(DISTINCT commodity || mercado) FROM mart_kpis").fetchone()
    assert n[0] == n[1] == 4 + len(config.YAHOO_SYMBOLS)


def test_conversion_cbot(warehouse):
    v = warehouse.execute("SELECT usd_t FROM stg_futuros WHERE symbol='ZC=F' LIMIT 1").fetchone()[0]
    assert v == pytest.approx(1000 * 39.3679 / 100)  # 1000 c/bu = 10 USD/bu


def test_stock_consumo(warehouse):
    v = warehouse.execute("SELECT stock_consumo_pct FROM mart_balance").fetchone()[0]
    assert v == pytest.approx(25.0)


def test_estado_campania_djve(warehouse):
    # trigo 2025/26 embarca dic-2025 a nov-2026; maíz 2025/26 arranca en mar-2026
    r = dict(warehouse.execute("""SELECT commodity, (inicio_embarque, fin_embarque, estado)
                                  FROM mart_djve_campania""").fetchall())
    assert r["trigo"][:2] == (date(2025, 12, 1), date(2026, 11, 1))
    assert r["maiz"][0] == date(2026, 3, 1)
    assert r["trigo"][2] in ("cerrada", "en curso")


def test_calidad_sin_errores(warehouse):
    assert not [c for c in transform.quality(warehouse) if c["nivel"] == "error"]
