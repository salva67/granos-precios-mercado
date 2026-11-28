-- Capa marts: tablas listas para el tablero.

-- Precios diarios unificados (todos los mercados en USD/t)
CREATE OR REPLACE TABLE mart_precios AS
SELECT commodity, 'Rosario (pizarra CAC)' AS mercado, fecha, usd_t,
       precio_ars, NULL::DOUBLE AS volumen_contratos, es_estimativo
FROM stg_pizarra WHERE usd_t IS NOT NULL
UNION ALL
SELECT commodity, mercado, fecha, usd_t, NULL, volumen_contratos, FALSE
FROM stg_futuros;

-- Indicadores por mercado: último precio y variaciones contra fechas de referencia
CREATE OR REPLACE TABLE mart_kpis AS
WITH last AS (
    SELECT commodity, mercado, max(fecha) AS fecha FROM mart_precios GROUP BY ALL
), base AS (
    SELECT l.commodity, l.mercado, l.fecha, p.usd_t, p.precio_ars, p.es_estimativo
    FROM last l JOIN mart_precios p USING (commodity, mercado, fecha)
), refs AS (
    SELECT b.*,
        (SELECT usd_t FROM mart_precios q WHERE q.commodity=b.commodity AND q.mercado=b.mercado
            AND q.fecha < b.fecha ORDER BY q.fecha DESC LIMIT 1)                         AS prev_1d,
        (SELECT usd_t FROM mart_precios q WHERE q.commodity=b.commodity AND q.mercado=b.mercado
            AND q.fecha <= b.fecha - INTERVAL 7 DAY ORDER BY q.fecha DESC LIMIT 1)       AS prev_7d,
        (SELECT usd_t FROM mart_precios q WHERE q.commodity=b.commodity AND q.mercado=b.mercado
            AND q.fecha <= b.fecha - INTERVAL 30 DAY ORDER BY q.fecha DESC LIMIT 1)      AS prev_30d,
        (SELECT usd_t FROM mart_precios q WHERE q.commodity=b.commodity AND q.mercado=b.mercado
            AND q.fecha <= b.fecha - INTERVAL 1 YEAR ORDER BY q.fecha DESC LIMIT 1)      AS prev_1y,
        (SELECT usd_t FROM mart_precios q WHERE q.commodity=b.commodity AND q.mercado=b.mercado
            AND q.fecha < date_trunc('year', b.fecha) ORDER BY q.fecha DESC LIMIT 1)    AS prev_ytd
    FROM base b
), hist AS (
    SELECT p.commodity, p.mercado,
           min(p.usd_t) FILTER (WHERE p.fecha > l.fecha - INTERVAL 52 WEEK) AS min_52s,
           max(p.usd_t) FILTER (WHERE p.fecha > l.fecha - INTERVAL 52 WEEK) AS max_52s,
           avg(p.usd_t) FILTER (WHERE p.fecha > l.fecha - INTERVAL 5 YEAR)  AS prom_5a,
           100.0 * avg(CASE WHEN p.es_estimativo THEN 1 ELSE 0 END)
               FILTER (WHERE p.fecha > l.fecha - INTERVAL 1 YEAR)          AS pct_estimativo_1a,
           -- percentil del precio actual dentro de los últimos 5 años (0 = mínimo, 100 = máximo)
           100.0 * avg(CASE WHEN p.usd_t <= b.usd_t THEN 1 ELSE 0 END)
               FILTER (WHERE p.fecha > l.fecha - INTERVAL 5 YEAR)          AS percentil_5a
    FROM mart_precios p JOIN last l USING (commodity, mercado)
    JOIN base b USING (commodity, mercado)
    GROUP BY ALL
)
SELECT r.commodity, r.mercado, r.fecha, r.usd_t, r.precio_ars, r.es_estimativo,
       100 * (r.usd_t / r.prev_1d  - 1) AS var_1d,
       100 * (r.usd_t / r.prev_7d  - 1) AS var_7d,
       100 * (r.usd_t / r.prev_30d - 1) AS var_30d,
       100 * (r.usd_t / r.prev_ytd - 1) AS var_ytd,
       100 * (r.usd_t / r.prev_1y  - 1) AS var_1a,
       h.min_52s, h.max_52s, h.prom_5a, h.percentil_5a, h.pct_estimativo_1a
FROM refs r JOIN hist h USING (commodity, mercado);

-- Captura local del precio internacional: pizarra Rosario / futuro CBOT del mismo día
CREATE OR REPLACE TABLE mart_captura AS
SELECT p.commodity, p.fecha, p.usd_t AS rosario_usd_t, f.usd_t AS cbot_usd_t,
       p.usd_t / f.usd_t AS ratio, p.usd_t - f.usd_t AS diferencia_usd_t
FROM stg_pizarra p
JOIN stg_futuros f ON f.commodity = p.commodity AND f.fecha = p.fecha
WHERE f.symbol IN ('ZC=F', 'ZS=F', 'ZW=F') AND p.usd_t IS NOT NULL;

-- Relaciones de precio en Rosario (decisión de siembra / mezcla de cultivos)
CREATE OR REPLACE TABLE mart_relaciones AS
SELECT fecha,
       max(usd_t) FILTER (WHERE commodity='soja')    AS soja,
       max(usd_t) FILTER (WHERE commodity='maiz')    AS maiz,
       max(usd_t) FILTER (WHERE commodity='trigo')   AS trigo,
       max(usd_t) FILTER (WHERE commodity='girasol') AS girasol,
       soja / maiz    AS soja_maiz,
       girasol / soja AS girasol_soja,
       trigo / maiz   AS trigo_maiz
FROM stg_pizarra GROUP BY fecha;

-- Estacionalidad: precio mensual relativo al promedio de su año calendario (años completos)
CREATE OR REPLACE TABLE mart_estacionalidad AS
WITH m AS (
    SELECT commodity, year(fecha) AS anio, month(fecha) AS mes, avg(usd_t) AS usd_t
    FROM stg_pizarra WHERE usd_t IS NOT NULL GROUP BY ALL
), y AS (
    SELECT commodity, anio, avg(usd_t) AS prom_anio, count(*) AS meses FROM m GROUP BY ALL
)
SELECT m.commodity, m.mes,
       100 * avg(m.usd_t / y.prom_anio) - 100 AS desvio_pct,
       min(100 * m.usd_t / y.prom_anio - 100) AS desvio_min,
       max(100 * m.usd_t / y.prom_anio - 100) AS desvio_max,
       count(*) AS anios
FROM m JOIN y USING (commodity, anio)
WHERE y.meses = 12
GROUP BY ALL;

-- DJVE: toneladas registradas por campaña y mes de embarque (offset desde el inicio de campaña)
CREATE OR REPLACE TABLE mart_djve_mensual AS
SELECT commodity, producto, campania, anio_inicio, mes_embarque,
       datediff('month', make_date(anio_inicio, 12, 1), mes_embarque) AS mes_idx,
       sum(toneladas) AS toneladas
FROM stg_djve WHERE NOT acumulado_previo
GROUP BY ALL;

-- Estado de cada campaña comercial: solo una campaña "cerrada" tiene un total comparable;
-- "en curso" y "anticipada" (ventas registradas antes del primer mes de embarque) siguen sumando.
CREATE OR REPLACE TABLE mart_djve_campania AS
WITH t AS (
    SELECT d.commodity, d.producto, d.campania, d.anio_inicio, sum(d.toneladas) AS toneladas,
           any_value(d.fecha_fuente) AS fecha_fuente,
           make_date(d.anio_inicio + any_value(m.offset_anio), any_value(m.mes_inicio), 1) AS inicio_embarque
    FROM stg_djve d JOIN map_campania m USING (commodity)
    GROUP BY d.commodity, d.producto, d.campania, d.anio_inicio
)
SELECT *,
       CAST(inicio_embarque + INTERVAL 11 MONTH AS DATE) AS fin_embarque,
       CASE WHEN current_date >= inicio_embarque + INTERVAL 12 MONTH THEN 'cerrada'
            WHEN current_date >= inicio_embarque THEN 'en curso'
            ELSE 'anticipada' END AS estado
FROM t;

-- Oferta y demanda (USDA): balance por país y relación stock/consumo mundial
CREATE OR REPLACE TABLE mart_balance AS
SELECT commodity, pais, anio_comercial,
       max(valor) FILTER (WHERE atributo='Production')           AS produccion,
       max(valor) FILTER (WHERE atributo='Exports')              AS exportaciones,
       max(valor) FILTER (WHERE atributo='Imports')              AS importaciones,
       max(valor) FILTER (WHERE atributo='Ending Stocks')        AS stock_final,
       max(valor) FILTER (WHERE atributo='Domestic Consumption') AS consumo,
       max(valor) FILTER (WHERE atributo='Area Harvested')       AS area_kha,
       max(valor) FILTER (WHERE atributo='Yield')                AS rinde_t_ha,
       100 * stock_final / NULLIF(consumo, 0)                    AS stock_consumo_pct
FROM stg_psd GROUP BY ALL;
