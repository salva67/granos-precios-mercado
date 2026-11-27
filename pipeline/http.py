"""Cliente HTTP con reintentos exponenciales, compartido por todos los extractores."""
import logging
import time

import requests

from .config import HTTP_TIMEOUT, USER_AGENT

log = logging.getLogger(__name__)
_session = requests.Session()
_session.headers["User-Agent"] = USER_AGENT


def get(url: str, params: dict | None = None, retries: int = 4, **kw) -> requests.Response:
    for attempt in range(1, retries + 1):
        try:
            r = _session.get(url, params=params, timeout=HTTP_TIMEOUT, **kw)
            if r.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r
        except (requests.RequestException, requests.HTTPError) as e:
            if attempt == retries:
                raise
            wait = 2 ** attempt
            log.warning("GET %s falló (%s); reintento %d en %ds", url, e, attempt, wait)
            time.sleep(wait)
