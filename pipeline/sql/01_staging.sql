-- Capa staging: tipos limpios, unidades homogéneas (USD por tonelada métrica).

CREATE OR REPLACE TABLE stg_usd AS
SELECT CAST(fecha AS DATE) AS fecha, ars_por_usd
FROM read_parquet('{raw}/bcra_usd.parquet');

CREATE OR REPLACE TABLE stg_futuros AS
SELECT m.commodity, m.mercado, f.symbol,
       CAST(f.fecha AS DATE) AS fecha,
       f.close * m.factor    AS usd_t,
       f.close               AS cotizacion_original,
       f.currency,
       NULLIF(f.volume, 0)   AS volumen_contratos
FROM read_parquet('{raw}/yahoo_futures.parquet') f
JOIN map_yahoo m USING (symbol)
WHERE f.close > 0;

-- Pizarra en pesos convertida con el A3500 del mismo día o el último hábil previo
CREATE OR REPLACE TABLE stg_pizarra AS
SELECT p.commodity,
       CAST(p.fecha AS DATE) AS fecha,
       p.precio_ars,
       p.es_estimativo,
       u.ars_por_usd,
       p.precio_ars / u.ars_por_usd AS usd_t
FROM read_parquet('{raw}/bcr_pizarra.parquet') p
ASOF LEFT JOIN stg_usd u ON CAST(p.fecha AS DATE) >= u.fecha;

-- DJVE: solo la foto más reciente de la fuente
CREATE OR REPLACE TABLE stg_djve AS
WITH last AS (SELECT max(snapshot) AS s FROM read_parquet('{raw}/djve.parquet'))
SELECT campania,
       CAST(substr(campania, 1, 4) AS INT) AS anio_inicio,
       commodity, producto,
       CAST(mes_embarque AS DATE) AS mes_embarque,
       acumulado_previo, toneladas, fecha_fuente
FROM read_parquet('{raw}/djve.parquet'), last
WHERE snapshot = last.s;

CREATE OR REPLACE TABLE stg_psd AS
SELECT * FROM read_parquet('{raw}/usda_psd.parquet');
