# Granos · precios y mercado

Proyecto de ingeniería de datos que junta precios, volúmenes y fundamentos de **soja, maíz, trigo y girasol**
y los publica en un tablero web estático: **https://salva67.github.io/granos-precios-mercado/**

## Arquitectura

```
 Fuentes                      Extract (Python)          Raw (Parquet)          Modelo (DuckDB)            Web
 ─────────────────────────    ──────────────────        ────────────────       ─────────────────────      ──────────────
 BCR · pizarra Rosario   ──►  extract/bcr.py      ──►   bcr_pizarra       ┐    staging  stg_pizarra       dashboard.json
 Yahoo · CBOT / KC       ──►  extract/yahoo.py    ──►   yahoo_futures     │             stg_futuros   ──►  index.html
 BCRA · A3500            ──►  extract/bcra.py     ──►   bcra_usd          ├──►          stg_djve           (ECharts)
 MAGyP · DJVE            ──►  extract/djve.py     ──►   djve (snapshots)  │    marts    mart_kpis
 USDA · PSD              ──►  extract/psd.py      ──►   usda_psd          ┘             mart_captura …
                                                                                 + controles de calidad
```

- **Incremental e idempotente**: cada extractor baja solo desde la última fecha guardada (con 10 días de
  solapamiento) y hace *upsert* por clave natural. Correrlo dos veces da el mismo resultado.
- **Snapshots de DJVE**: la fuente solo muestra la foto actual; el pipeline guarda una foto por día para poder
  medir el ritmo de registro de ventas a lo largo del tiempo.
- **Tolerante a fallas**: si una fuente se cae, las otras siguen y el tablero muestra el error en "Calidad de datos".
- **Calidad**: frescura por mercado, rangos de precio, saltos diarios > 12%, duplicados y tipo de cambio asignado.

## Fuentes

| Fuente | Qué aporta | Frecuencia |
|---|---|---|
| Cámara Arbitral de Cereales (BCR) | Pizarra Rosario en $/t, desde 2020 | diaria |
| Yahoo Finance (CBOT/KC) | Futuros maíz, soja, trigo SRW/HRW, harina y aceite de soja + volumen | diaria |
| BCRA API | Dólar mayorista A3500 para pasar la pizarra a USD | diaria |
| MAGyP · DJVE | Ventas al exterior registradas por mes de embarque | diaria |
| USDA FAS PSD | Producción, exportación, stocks por país y total mundial | mensual (WASDE) |

## Indicadores para decidir

- Precio actual, variaciones (día, 7 y 30 días, año, 12 meses) y **percentil dentro de 5 años**.
- **Captura** del precio internacional: pizarra Rosario ÷ Chicago (brecha local).
- **Estacionalidad** mensual de la pizarra.
- **Relaciones** soja/maíz, girasol/soja, trigo/maíz.
- **DJVE** por campaña y **balance USDA**: stock/consumo mundial y participación en exportaciones.

## Uso local

```powershell
pip install -r requirements.txt
python -m pipeline.run              # extract + transform + export
python -m pipeline.run transform    # rearmar modelo y JSON sin bajar datos
python -m pytest -q
python -m http.server 8765 --directory web   # abrir http://localhost:8765
```

El primer `run` hace el backfill de la pizarra desde 2020 (~700 páginas, unos minutos); después es incremental.

## Despliegue

`.github/workflows/pipeline.yml` corre el pipeline los días hábiles a las 18:30 (Argentina), guarda la capa raw
en el repo y publica `web/` en GitHub Pages. El sitio también se puede subir a cualquier hosting estático
(Netlify, Cloudflare Pages): solo hay que servir la carpeta `web/`.
