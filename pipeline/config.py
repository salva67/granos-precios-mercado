"""Configuración central del pipeline: rutas, fuentes y factores de conversión."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
WAREHOUSE = ROOT / "data" / "warehouse.duckdb"
WEB_DATA = ROOT / "web" / "data"

HISTORY_START = "2020-01-01"  # inicio del backfill
USER_AGENT = "Mozilla/5.0 (compatible; agro-commodities-pipeline/1.0)"
HTTP_TIMEOUT = 60

# Commodities del tablero (clave interna -> etiqueta)
COMMODITIES = {
    "soja": "Soja",
    "maiz": "Maíz",
    "trigo": "Trigo",
    "girasol": "Girasol",
}

# Futuros CBOT/KC en Yahoo Finance (contrato continuo, primera posición).
# factor convierte la cotización original a USD por tonelada métrica.
#   maíz: 39.3679 bu/t ; soja y trigo: 36.7437 bu/t ; cotizan en centavos/bu
#   harina de soja: USD/short ton -> x1.10231 ; aceite: centavos/lb -> x22.0462
YAHOO_SYMBOLS = {
    "ZC=F": {"commodity": "maiz", "mercado": "CBOT Maíz", "factor": 39.3679 / 100},
    "ZS=F": {"commodity": "soja", "mercado": "CBOT Soja", "factor": 36.7437 / 100},
    "ZW=F": {"commodity": "trigo", "mercado": "CBOT Trigo (SRW)", "factor": 36.7437 / 100},
    "KE=F": {"commodity": "trigo", "mercado": "KC Trigo (HRW)", "factor": 36.7437 / 100},
    "ZM=F": {"commodity": "soja", "mercado": "CBOT Harina de soja", "factor": 1.10231},
    "ZL=F": {"commodity": "soja", "mercado": "CBOT Aceite de soja", "factor": 2204.62 / 100},
}

# Cámara Arbitral de Cereales de la Bolsa de Comercio de Rosario: códigos de producto
BCR_PRODUCTS = {"trigo": 8, "maiz": 3, "girasol": 9, "soja": 13}

# USDA PSD: nombre de commodity -> clave interna
PSD_COMMODITIES = {
    "Corn": "maiz",
    "Wheat": "trigo",
    "Oilseed, Soybean": "soja",
    "Oilseed, Sunflowerseed": "girasol",
}
PSD_COUNTRIES = ["Argentina", "Brazil", "United States", "Ukraine", "Russia",
                 "European Union", "China"]
PSD_ATTRIBUTES = ["Production", "Exports", "Imports", "Ending Stocks",
                  "Domestic Consumption", "Area Harvested", "Yield"]

# Primer mes de embarque de cada campaña comercial "A/A+1" (offset de año, mes), según las
# tablas DJVE: trigo dic-A a nov-A+1; girasol ene-dic A+1; maíz mar-A+1 a feb-A+2; soja abr-A+1 a mar-A+2.
DJVE_CAMPAIGN_START = {"trigo": (0, 12), "girasol": (1, 1), "maiz": (1, 3), "soja": (1, 4)}

# DJVE (MAGyP): nombre de fila de la tabla -> clave interna + subproducto
DJVE_PRODUCTS = {
    "TRIGO PAN": ("trigo", "Grano"),
    "HARINA DE TRIGO": ("trigo", "Harina"),
    "MAIZ": ("maiz", "Grano"),
    "SOJA": ("soja", "Grano"),
    "ACEITE DE SOJA": ("soja", "Aceite"),
    "SUBP. DE SOJA": ("soja", "Harina/pellets"),
    "GIRASOL": ("girasol", "Grano"),
    "ACEITE DE GIRASOL": ("girasol", "Aceite"),
    "SUBP. DE GIRASOL": ("girasol", "Harina/pellets"),
}
