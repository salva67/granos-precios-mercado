"""Capa raw: un Parquet por fuente, con upsert por clave natural (idempotente)."""
from datetime import datetime, timezone

import pandas as pd

from .config import RAW


def path(source: str):
    return RAW / f"{source}.parquet"


def read(source: str) -> pd.DataFrame | None:
    p = path(source)
    return pd.read_parquet(p) if p.exists() else None


def upsert(source: str, df: pd.DataFrame, keys: list[str]) -> int:
    """Combina filas nuevas con las existentes; la fila nueva gana ante igual clave."""
    if df.empty:
        return 0
    df = df.copy()
    df["_ingested_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    old = read(source)
    out = pd.concat([old, df], ignore_index=True) if old is not None else df
    out = out.drop_duplicates(subset=keys, keep="last").sort_values(keys).reset_index(drop=True)
    RAW.mkdir(parents=True, exist_ok=True)
    out.to_parquet(path(source), index=False)
    return len(df)


def replace(source: str, df: pd.DataFrame) -> int:
    df = df.copy()
    df["_ingested_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    RAW.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path(source), index=False)
    return len(df)
