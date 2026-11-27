"""Orquestador: extract -> transform (DuckDB) -> calidad -> export JSON.

Uso:
    python -m pipeline.run            # todo
    python -m pipeline.run extract    # solo ingesta
    python -m pipeline.run transform  # modelo + export, sin bajar nada
"""
import logging
import sys
import time

from .extract import bcr, bcra, djve, psd, yahoo
from . import transform

EXTRACTORS = {"yahoo": yahoo.run, "bcra": bcra.run, "bcr": bcr.run,
              "djve": djve.run, "psd": psd.run}

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("pipeline")


def extract() -> dict:
    status = {}
    for name, fn in EXTRACTORS.items():
        t0 = time.time()
        try:
            n = fn()
            status[name] = {"ok": True, "filas": n, "seg": round(time.time() - t0, 1)}
        except Exception as e:  # una fuente caída no frena al resto
            log.exception("extractor %s falló", name)
            status[name] = {"ok": False, "error": str(e)[:300]}
    return status


def main(argv: list[str]) -> int:
    stage = argv[1] if len(argv) > 1 else "all"
    status = extract() if stage in ("all", "extract") else {}
    if stage in ("all", "transform"):
        transform.run(status)
    failed = [k for k, v in status.items() if not v["ok"]]
    if failed:
        log.error("fuentes con error: %s", failed)
    return 1 if len(failed) == len(EXTRACTORS) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
