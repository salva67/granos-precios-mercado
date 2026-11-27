"""Futuros CBOT / KC (contrato continuo) desde la API de gráficos de Yahoo Finance."""
import logging

import pandas as pd

from .. import storage
from ..config import YAHOO_SYMBOLS
from ..http import get

log = logging.getLogger(__name__)
URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"


def fetch(symbol: str, rng: str) -> pd.DataFrame:
    js = get(URL.format(symbol=symbol), params={"range": rng, "interval": "1d"}).json()
    res = js["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    tz = res["meta"].get("exchangeTimezoneName", "America/Chicago")
    df = pd.DataFrame({
        "fecha": pd.to_datetime(res["timestamp"], unit="s", utc=True).tz_convert(tz).date,
        "open": q["open"], "high": q["high"], "low": q["low"],
        "close": q["close"], "volume": q["volume"],
    })
    df["symbol"] = symbol
    df["currency"] = res["meta"].get("currency")
    return df.dropna(subset=["close"])


def run() -> int:
    full = storage.read("yahoo_futures") is None
    frames = []
    for sym in YAHOO_SYMBOLS:
        df = fetch(sym, "10y" if full else "1mo")
        log.info("yahoo %s: %d filas (%s → %s)", sym, len(df), df.fecha.min(), df.fecha.max())
        frames.append(df)
    return storage.upsert("yahoo_futures", pd.concat(frames), ["symbol", "fecha"])
