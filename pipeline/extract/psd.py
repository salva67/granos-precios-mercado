"""Oferta y demanda mundial (USDA FAS PSD Online): producción, exportación y stocks."""
import io
import logging
import zipfile

import pandas as pd

from .. import storage
from ..config import PSD_ATTRIBUTES, PSD_COMMODITIES, PSD_COUNTRIES
from ..http import get

log = logging.getLogger(__name__)
FILES = {
    "grains": "https://apps.fas.usda.gov/psdonline/downloads/psd_grains_pulses_csv.zip",
    "oilseeds": "https://apps.fas.usda.gov/psdonline/downloads/psd_oilseeds_csv.zip",
}
MIN_YEAR = 2015


def fetch(url: str) -> pd.DataFrame:
    zf = zipfile.ZipFile(io.BytesIO(get(url).content))
    with zf.open(zf.namelist()[0]) as f:
        df = pd.read_csv(f)
    df = df[df.Commodity_Description.isin(PSD_COMMODITIES)
            & df.Attribute_Description.isin(PSD_ATTRIBUTES)
            & (df.Market_Year >= MIN_YEAR)]
    return df


def run() -> int:
    df = pd.concat([fetch(u) for u in FILES.values()], ignore_index=True)
    # Total mundial = suma de todos los países (PSD no trae una fila "World")
    world = (df[df.Attribute_Description != "Yield"]
             .groupby(["Commodity_Description", "Market_Year", "Attribute_Description",
                       "Unit_Description"], as_index=False)["Value"].sum())
    world["Country_Name"] = "Mundo"
    sel = df[df.Country_Name.isin(PSD_COUNTRIES)]
    out = pd.concat([sel, world], ignore_index=True)
    out = out.rename(columns={"Commodity_Description": "psd_commodity", "Country_Name": "pais",
                              "Market_Year": "anio_comercial", "Attribute_Description": "atributo",
                              "Unit_Description": "unidad", "Value": "valor"})
    out["commodity"] = out.psd_commodity.map(PSD_COMMODITIES)
    out = out[["commodity", "psd_commodity", "pais", "anio_comercial", "atributo", "unidad", "valor"]]
    log.info("psd: %d filas, años %s-%s", len(out), out.anio_comercial.min(), out.anio_comercial.max())
    return storage.replace("usda_psd", out)
