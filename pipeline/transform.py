"""Transformación en DuckDB, controles de calidad y export a JSON para el tablero."""
import json
import logging
import math
from datetime import date, datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd

from .config import COMMODITIES, DJVE_CAMPAIGN_START, RAW, WAREHOUSE, WEB_DATA, YAHOO_SYMBOLS

log = logging.getLogger(__name__)
SQL_DIR = Path(__file__).parent / "sql"
SERIES_FROM = "2020-01-01"


def build(con: duckdb.DuckDBPyConnection) -> None:
    con.register("map_yahoo_df", pd.DataFrame(
        [{"symbol": s, **v} for s, v in YAHOO_SYMBOLS.items()]))
    con.execute("CREATE OR REPLACE TABLE map_yahoo AS SELECT * FROM map_yahoo_df")
    con.register("map_campania_df", pd.DataFrame(
        [{"commodity": c, "offset_anio": o, "mes_inicio": m} for c, (o, m) in DJVE_CAMPAIGN_START.items()]))
    con.execute("CREATE OR REPLACE TABLE map_campania AS SELECT * FROM map_campania_df")
    for f in sorted(SQL_DIR.glob("*.sql")):
        con.execute(f.read_text(encoding="utf-8").replace("{raw}", RAW.as_posix()))
        log.info("modelo %s ok", f.name)


# ---------------------------------------------------------------- calidad
def quality(con) -> list[dict]:
    """Controles que se publican en el tablero: frescura, rangos y saltos bruscos."""
    checks = []

    def add(nombre, ok, detalle, nivel="error"):
        checks.append({"control": nombre, "ok": bool(ok), "detalle": detalle,
                       "nivel": "ok" if ok else nivel})

    today = date.today()
    for mercado, fecha in con.execute(
            "SELECT mercado, max(fecha) FROM mart_precios GROUP BY 1 ORDER BY 1").fetchall():
        lag = (today - fecha).days
        add(f"Frescura · {mercado}", lag <= 5, f"último dato {fecha:%d/%m/%Y} ({lag} días)", "warning")

    bad = con.execute("""SELECT count(*) FROM mart_precios
                         WHERE usd_t NOT BETWEEN 50 AND 2500""").fetchone()[0]
    add("Precios dentro de rango (50–2.500 USD/t)", bad == 0, f"{bad} valores fuera de rango")

    jumps = con.execute("""
        SELECT mercado, fecha, round(100*(usd_t/lag(usd_t) OVER w - 1), 1) AS salto
        FROM mart_precios WINDOW w AS (PARTITION BY commodity, mercado ORDER BY fecha)
        QUALIFY abs(usd_t/lag(usd_t) OVER w - 1) > 0.12 AND fecha > current_date - 90
    """).fetchall()
    add("Sin saltos diarios > 12% (últimos 90 días)", not jumps,
        "; ".join(f"{m} {f:%d/%m} {s:+}%" for m, f, s in jumps[:5]) or "sin saltos", "warning")

    nofx = con.execute("SELECT count(*) FROM stg_pizarra WHERE ars_por_usd IS NULL").fetchone()[0]
    add("Pizarra con tipo de cambio asignado", nofx == 0, f"{nofx} filas sin A3500")

    dup = con.execute("""SELECT count(*) FROM (SELECT commodity, mercado, fecha FROM mart_precios
                         GROUP BY ALL HAVING count(*) > 1)""").fetchone()[0]
    add("Sin duplicados por mercado y fecha", dup == 0, f"{dup} duplicados")
    return checks


# ---------------------------------------------------------------- export
def _clean(v):
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return None
    if isinstance(v, float):
        return round(v, 4)
    if isinstance(v, (date, datetime, pd.Timestamp)):
        return v.strftime("%Y-%m-%d")
    return v


def rows(con, sql: str) -> list[dict]:
    df = con.execute(sql).df()
    return [{k: _clean(v) for k, v in r.items()} for r in df.to_dict("records")]


def series(con, sql: str) -> list[list]:
    return [[_clean(v) for v in r] for r in con.execute(sql).fetchall()]


def export(con, status: dict) -> dict:
    precios = {}
    for c, m in con.execute("SELECT DISTINCT commodity, mercado FROM mart_precios").fetchall():
        precios.setdefault(c, {})[m] = series(con, f"""
            SELECT fecha, usd_t FROM mart_precios
            WHERE commodity='{c}' AND mercado='{m}' AND fecha >= '{SERIES_FROM}' ORDER BY fecha""")
    volumen = {m: series(con, f"""
            SELECT fecha, volumen_contratos FROM mart_precios
            WHERE mercado='{m}' AND volumen_contratos IS NOT NULL AND fecha >= '{SERIES_FROM}'
            ORDER BY fecha""") for m in [v["mercado"] for v in YAHOO_SYMBOLS.values()]}
    captura = {c: series(con, f"""SELECT fecha, ratio FROM mart_captura
                                  WHERE commodity='{c}' ORDER BY fecha""")
               for c in ("soja", "maiz", "trigo")}

    data = {
        "generado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "commodities": COMMODITIES,
        "fuentes": status,
        "calidad": quality(con),
        "kpis": rows(con, "SELECT * FROM mart_kpis ORDER BY commodity, mercado"),
        "precios": precios,
        "volumen": volumen,
        "captura": captura,
        "relaciones": series(con, f"""SELECT fecha, soja_maiz, girasol_soja, trigo_maiz
                                      FROM mart_relaciones WHERE fecha >= '{SERIES_FROM}'
                                      ORDER BY fecha"""),
        "estacionalidad": rows(con, "SELECT * FROM mart_estacionalidad ORDER BY commodity, mes"),
        "djve_mensual": rows(con, """SELECT * FROM mart_djve_mensual
                                     WHERE anio_inicio >= (SELECT max(anio_inicio) - 3 FROM mart_djve_mensual)
                                     ORDER BY commodity, producto, campania, mes_idx"""),
        "djve_campania": rows(con, "SELECT * FROM mart_djve_campania ORDER BY commodity, producto, campania"),
        "balance": rows(con, """SELECT * FROM mart_balance WHERE anio_comercial >= 2018
                                ORDER BY commodity, pais, anio_comercial"""),
    }
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    out = WEB_DATA / "dashboard.json"
    out.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    log.info("export %s (%.0f KB)", out, out.stat().st_size / 1024)
    return data


def run(status: dict | None = None) -> dict:
    status = status or {}
    WAREHOUSE.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(WAREHOUSE)) as con:
        build(con)
        data = export(con, status)
    fails = [c for c in data["calidad"] if c["nivel"] == "error"]
    for c in data["calidad"]:
        log.info("calidad [%s] %s — %s", c["nivel"], c["control"], c["detalle"])
    if fails:
        log.error("%d controles de calidad en error", len(fails))
    return data
