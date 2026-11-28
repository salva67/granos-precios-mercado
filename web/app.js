/* Tablero de granos: lee data/dashboard.json (generado por el pipeline) y dibuja con ECharts. */
const ORDER = ["soja", "maiz", "trigo", "girasol"];
const SLOT = { soja: 1, maiz: 2, trigo: 3, girasol: 4 };
const ROSARIO = "Rosario (pizarra CAC)";
const CBOT_MAIN = { soja: "CBOT Soja", maiz: "CBOT Maíz", trigo: "CBOT Trigo (SRW)" };
const MARKETS = {               // mercados comparables por grano en el gráfico principal
  soja: [ROSARIO, "CBOT Soja"],
  maiz: [ROSARIO, "CBOT Maíz"],
  trigo: [ROSARIO, "CBOT Trigo (SRW)", "KC Trigo (HRW)"],
  girasol: [ROSARIO],
};
const PAIS = { "Mundo": "Mundo", "Argentina": "Argentina", "Brazil": "Brasil", "United States": "EE.UU.",
  "Ukraine": "Ucrania", "Russia": "Rusia", "European Union": "Unión Europea", "China": "China" };
const MES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

let D = null, sel = "soja", rangeDays = 365;
const charts = {};

const css = (v) => getComputedStyle(document.querySelector(".viz-root")).getPropertyValue(v).trim();
const color = (slot) => css(`--series-${slot}`);
const nf = (d = 0) => new Intl.NumberFormat("es-AR", { minimumFractionDigits: d, maximumFractionDigits: d });
const fmt = (v, d = 0) => (v == null ? "–" : nf(d).format(v));
const pct = (v, d = 1) => (v == null ? "–" : (v > 0 ? "+" : "") + nf(d).format(v) + "%");
const cls = (v) => (v == null ? "" : v >= 0 ? "up" : "down");
const fdate = (s) => { const [y, m, d] = s.split("-"); return `${d}/${m}/${y}`; };
const campLabel = (y) => `${y}/${String(y + 1).slice(2)}`;

function cutoff() {
  if (!rangeDays) return null;
  const d = new Date(); d.setDate(d.getDate() - rangeDays);
  return d.toISOString().slice(0, 10);
}
const clip = (s) => { const c = cutoff(); return c ? s.filter((p) => p[0] >= c) : s; };
const kpi = (c, m) => D.kpis.find((k) => k.commodity === c && k.mercado === m);

/* ---------- ECharts: estilo base compartido ---------- */
function base(extra = {}) {
  const t2 = css("--text-secondary"), grid = css("--grid");
  return {
    animation: false,
    textStyle: { fontFamily: "system-ui, -apple-system, Segoe UI, Roboto, sans-serif", color: t2 },
    grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
    tooltip: {
      trigger: "axis", backgroundColor: css("--surface-1"), borderColor: css("--border"),
      textStyle: { color: css("--text-primary"), fontSize: 12 },
      axisPointer: { type: "line", lineStyle: { color: css("--text-muted"), width: 1 } },
    },
    xAxis: { axisLine: { lineStyle: { color: grid } }, axisTick: { show: false },
      axisLabel: { color: t2, hideOverlap: true }, splitLine: { show: false } },
    yAxis: { scale: true, axisLine: { show: false }, axisTick: { show: false },
      axisLabel: { color: t2 }, splitLine: { lineStyle: { color: grid } } },
    ...extra,
  };
}
function chart(id) {
  const el = document.getElementById(id);
  if (!charts[id]) charts[id] = echarts.init(el, null, { renderer: "svg" });
  return charts[id];
}
const line = (name, data, c, extra = {}) => ({
  name, type: "line", data, showSymbol: false, symbolSize: 8, lineStyle: { width: 2, color: c },
  itemStyle: { color: c }, emphasis: { focus: "series" }, ...extra });
const tipDate = (ps, fmtVal) => {
  const head = `<b>${fdate(ps[0].axisValue || ps[0].value[0])}</b>`;
  return head + ps.filter((p) => p.value[1] != null).map((p) =>
    `<br>${p.marker} ${p.seriesName}: <b>${fmtVal(p.value[1])}</b>`).join("");
};
function legend(id, items) {
  document.getElementById(id).innerHTML = items.map(([n, c, dash]) =>
    `<span><i class="${dash ? "dash" : "line"}" style="${dash ? "border-color" : "background"}:${c}"></i>${n}</span>`).join("");
}

/* ---------- Tarjetas resumen ---------- */
function renderCards() {
  document.getElementById("cards").innerHTML = ORDER.map((c) => {
    const k = kpi(c, ROSARIO); if (!k) return "";
    const cb = CBOT_MAIN[c] && kpi(c, CBOT_MAIN[c]);
    return `<button class="card ${c === sel ? "on" : ""}" data-c="${c}" aria-pressed="${c === sel}">
      <div class="name"><span class="swatch" style="background:${color(SLOT[c])}"></span>${D.commodities[c]}
        <span style="margin-left:auto;font-weight:400;color:var(--text-muted);font-size:12px">Rosario · ${fdate(k.fecha)}${k.es_estimativo ? " (E)" : ""}</span></div>
      <div class="big">${fmt(k.usd_t, 1)}<small>USD/t</small></div>
      <div class="ars">$ ${fmt(k.precio_ars)} por tonelada${k.pct_estimativo_1a > 20 ? ` · ${fmt(k.pct_estimativo_1a)}% de los días del último año con precio estimativo` : ""}</div>
      <div class="deltas"><span>Día <b class="${cls(k.var_1d)}">${pct(k.var_1d)}</b></span>
        <span>30 días <b class="${cls(k.var_30d)}">${pct(k.var_30d)}</b></span>
        <span>Año <b class="${cls(k.var_ytd)}">${pct(k.var_ytd)}</b></span></div>
      <div class="pct">Percentil ${fmt(k.percentil_5a)} de los últimos 5 años
        <div class="pct-bar"><i style="left:${k.percentil_5a}%"></i></div></div>
      ${cb ? `<div class="cbot"><span>${cb.mercado}</span><span>${fmt(cb.usd_t, 1)} USD/t · <b class="${cls(cb.var_30d)}">${pct(cb.var_30d)}</b> 30d</span></div>`
           : `<div class="cbot"><span>Sin futuro en Chicago</span><span>solo mercado local</span></div>`}
    </button>`;
  }).join("");
  document.querySelectorAll(".card").forEach((b) => b.onclick = () => select(b.dataset.c));
}

/* ---------- Detalle por grano ---------- */
function renderPrecio(c) {
  const ms = MARKETS[c], cols = [color(1), color(2), color(3)];
  legend("lg-precio", ms.map((m, i) => [m, cols[i]]));
  chart("ch-precio").setOption(base({
    tooltip: { ...base().tooltip, formatter: (ps) => tipDate(ps, (v) => fmt(v, 1) + " USD/t") },
    xAxis: { ...base().xAxis, type: "time" },
    series: ms.map((m, i) => line(m, clip(D.precios[c]?.[m] || []), cols[i])),
  }), true);
}

function renderCaptura(c) {
  const box = document.getElementById("box-captura");
  const s = D.captura[c];
  box.style.display = s ? "" : "none";
  if (!s) return;
  const data = clip(s).map(([d, v]) => [d, v * 100]);
  const avg = data.reduce((a, p) => a + p[1], 0) / (data.length || 1);
  chart("ch-captura").setOption(base({
    tooltip: { ...base().tooltip, formatter: (ps) => tipDate(ps, (v) => fmt(v, 1) + "%") },
    xAxis: { ...base().xAxis, type: "time" },
    yAxis: { ...base().yAxis, axisLabel: { color: css("--text-secondary"), formatter: (v) => v + "%" } },
    series: [line("Rosario / Chicago", data, color(1), {
      markLine: { silent: true, symbol: "none", label: { formatter: `prom. ${fmt(avg, 0)}%`, color: css("--text-secondary"), position: "insideEndTop" },
        lineStyle: { type: "dashed", color: css("--text-muted"), width: 1 }, data: [{ yAxis: avg }] } })],
  }), true);
  charts["ch-captura"].resize();
}

function renderEstac(c) {
  const rows = D.estacionalidad.filter((r) => r.commodity === c);
  const cur = new Date().getMonth() + 1;
  chart("ch-estac").setOption(base({
    tooltip: { ...base().tooltip, trigger: "item", formatter: (p) => {
      const r = rows[p.dataIndex];
      return `<b>${MES[r.mes - 1]}</b><br>Promedio: <b>${pct(r.desvio_pct)}</b><br>Rango: ${pct(r.desvio_min)} a ${pct(r.desvio_max)}<br><small>${r.anios} años completos</small>`; } },
    xAxis: { ...base().xAxis, type: "category", data: rows.map((r) => MES[r.mes - 1]) },
    yAxis: { ...base().yAxis, scale: false, axisLabel: { color: css("--text-secondary"), formatter: (v) => v + "%" } },
    series: [{ type: "bar", barMaxWidth: 22, data: rows.map((r) => ({
      value: r.desvio_pct,
      itemStyle: { color: color(SLOT[c]), opacity: r.mes === cur ? 1 : 0.55,
        borderRadius: r.desvio_pct >= 0 ? [4, 4, 0, 0] : [0, 0, 4, 4] } })) }],
  }), true);
}

/* Campañas DJVE de grano a mostrar: la última cerrada + las que siguen sumando registros */
const MESES_LARGOS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
  "septiembre", "octubre", "noviembre", "diciembre"];
function fechaFuente(s) {        // "27 de Noviembre de 2026" -> "27/11"
  const m = /(\d{1,2}) de (\w+) de \d{4}/.exec(s || "");
  const i = m ? MESES_LARGOS.indexOf(m[2].toLowerCase()) : -1;
  return i >= 0 ? `${m[1].padStart(2, "0")}/${String(i + 1).padStart(2, "0")}` : "hoy";
}
function djveCampanias(c) {
  const all = D.djve_campania.filter((r) => r.commodity === c && r.producto === "Grano")
    .sort((a, b) => a.anio_inicio - b.anio_inicio);
  const cerradas = all.filter((r) => r.estado === "cerrada");
  const abiertas = all.filter((r) => r.estado !== "cerrada" && r.toneladas > 0);
  return { cerradas, abiertas, mostrar: [...cerradas.slice(-1), ...abiertas] };
}
const mt = (t) => fmt(t / 1e6, t < 5e6 ? 2 : 1) + " Mt";
const djveRotulo = (r) => r.estado === "cerrada"
  ? `${campLabel(r.anio_inicio)} · cerrada · ${mt(r.toneladas)}`
  : `${campLabel(r.anio_inicio)} · ${r.estado} · ${mt(r.toneladas)} al ${fechaFuente(r.fecha_fuente)}`;

function renderDjve(c) {
  const rows = D.djve_mensual.filter((r) => r.commodity === c && r.producto === "Grano");
  const camps = djveCampanias(c).mostrar, years = camps.map((r) => r.anio_inicio);
  const idx = [...new Set(rows.filter((r) => years.includes(r.anio_inicio)).map((r) => r.mes_idx))].sort((a, b) => a - b);
  const colEstado = { "cerrada": color(2), "en curso": color(1), "anticipada": color(3) };
  const cols = camps.map((r) => colEstado[r.estado]);
  legend("lg-djve", camps.map((r, i) => [djveRotulo(r), cols[i]]));
  const label = (i) => MES[(11 + i) % 12];
  chart("ch-djve").setOption(base({
    tooltip: { ...base().tooltip, axisPointer: { type: "shadow" },
      formatter: (ps) => `<b>${ps[0].axisValue}</b>` + ps.map((p) => `<br>${p.marker} ${p.seriesName}: <b>${fmt(p.value, 0)} mil t</b>`).join("") },
    xAxis: { ...base().xAxis, type: "category", data: idx.map(label) },
    yAxis: { ...base().yAxis, scale: false },
    series: years.map((y, i) => ({ name: campLabel(y), type: "bar", barGap: "8%", barMaxWidth: 16,
      itemStyle: { color: cols[i], borderRadius: [4, 4, 0, 0] },
      data: idx.map((m) => { const r = rows.find((x) => x.anio_inicio === y && x.mes_idx === m); return r ? r.toneladas / 1000 : null; }) })),
  }), true);
}

function renderVol(c) {
  const m = CBOT_MAIN[c], box = document.getElementById("box-vol");
  box.style.display = m ? "" : "none";
  if (!m) return;
  const s = D.volumen[m] || [];
  const ma = s.map((p, i) => { const w = s.slice(Math.max(0, i - 19), i + 1); return [p[0], w.reduce((a, q) => a + q[1], 0) / w.length]; });
  chart("ch-vol").setOption(base({
    tooltip: { ...base().tooltip, formatter: (ps) => tipDate(ps, (v) => fmt(v) + " contratos") },
    xAxis: { ...base().xAxis, type: "time" },
    yAxis: { ...base().yAxis, scale: false, axisLabel: { color: css("--text-secondary"), formatter: (v) => fmt(v / 1000) + "k" } },
    series: [
      { name: "Diario", type: "bar", data: clip(s), itemStyle: { color: color(SLOT[c]), opacity: 0.35 }, barMaxWidth: 4 },
      line("Media 20 ruedas", clip(ma), color(SLOT[c])),
    ],
  }), true);
  charts["ch-vol"].resize();
}

function balanceRows(c) {
  const rows = D.balance.filter((r) => r.commodity === c);
  const last = Math.max(...rows.filter((r) => r.produccion != null).map((r) => r.anio_comercial));
  return { rows, last };
}

function renderBalance(c) {
  const { rows, last } = balanceRows(c);
  const get = (p, y) => rows.find((r) => r.pais === p && r.anio_comercial === y) || {};
  const paises = Object.keys(PAIS).filter((p) => get(p, last).produccion > 0)
    .sort((a, b) => a === "Mundo" ? -1 : b === "Mundo" ? 1 : (get(b, last).produccion || 0) - (get(a, last).produccion || 0));
  const M = (v) => fmt(v == null ? null : v / 1000, 1);
  const html = `<table><thead><tr><th>País</th>
    <th>Producción ${campLabel(last - 1)}</th><th>Producción ${campLabel(last)}</th><th>Var.</th>
    <th>Exportación ${campLabel(last)}</th><th>Stock final ${campLabel(last)}</th><th>Stock / consumo</th></tr></thead><tbody>
    ${paises.map((p) => { const a = get(p, last), b = get(p, last - 1);
      const v = b.produccion ? 100 * (a.produccion / b.produccion - 1) : null;
      return `<tr class="${p === "Mundo" || p === "Argentina" ? "hl" : ""}"><td class="lbl">${PAIS[p]}</td>
        <td>${M(b.produccion)}</td><td>${M(a.produccion)}</td><td class="${cls(v)}">${pct(v)}</td>
        <td>${M(a.exportaciones)}</td><td>${M(a.stock_final)}</td><td>${a.stock_consumo_pct == null ? "–" : fmt(a.stock_consumo_pct, 1) + "%"}</td></tr>`; }).join("")}
    </tbody></table>`;
  document.getElementById("tb-balance").innerHTML = html;
}

function renderStock(c) {
  const { rows } = balanceRows(c);
  const w = rows.filter((r) => r.pais === "Mundo" && r.stock_consumo_pct != null);
  chart("ch-stock").setOption(base({
    tooltip: { ...base().tooltip, formatter: (ps) => `<b>${ps[0].axisValue}</b><br>Stock/consumo: <b>${fmt(ps[0].value, 1)}%</b>` },
    xAxis: { ...base().xAxis, type: "category", data: w.map((r) => campLabel(r.anio_comercial)) },
    yAxis: { ...base().yAxis, axisLabel: { color: css("--text-secondary"), formatter: (v) => v + "%" } },
    series: [line("Mundo", w.map((r) => r.stock_consumo_pct), color(SLOT[c]), { showSymbol: true })],
  }), true);
}

function renderShare(c) {
  const { rows, last } = balanceRows(c);
  const yr = rows.filter((r) => r.anio_comercial === last);
  const world = yr.find((r) => r.pais === "Mundo")?.exportaciones;
  const data = yr.filter((r) => r.pais !== "Mundo" && r.exportaciones > 0)
    .map((r) => [PAIS[r.pais], 100 * r.exportaciones / world]).sort((a, b) => a[1] - b[1]);
  const other = 100 - data.reduce((a, d) => a + d[1], 0);
  if (other > 0.5) data.unshift(["Resto", other]);
  chart("ch-share").setOption(base({
    grid: { left: 8, right: 48, top: 8, bottom: 8, containLabel: true },
    tooltip: { ...base().tooltip, trigger: "item", formatter: (p) => `${p.name}: <b>${fmt(p.value, 1)}%</b>` },
    xAxis: { ...base().xAxis, type: "value", splitLine: { lineStyle: { color: css("--grid") } }, axisLabel: { show: false } },
    yAxis: { ...base().yAxis, type: "category", data: data.map((d) => d[0]), splitLine: { show: false } },
    series: [{ type: "bar", barMaxWidth: 16, label: { show: true, position: "right", color: css("--text-secondary"), formatter: (p) => fmt(p.value, 1) + "%" },
      data: data.map(([n, v]) => ({ value: v, itemStyle: { borderRadius: [0, 4, 4, 0],
        color: n === "Argentina" ? color(SLOT[c]) : css("--text-muted"), opacity: n === "Argentina" ? 1 : 0.45 } })) }],
  }), true);
}

function renderInsight(c) {
  const k = kpi(c, ROSARIO), out = [];
  if (k) out.push(`Rosario cotiza <b>${fmt(k.usd_t, 1)} USD/t</b>, en el percentil <b>${fmt(k.percentil_5a)}</b> de los últimos 5 años (rango de 52 semanas: ${fmt(k.min_52s)}–${fmt(k.max_52s)} USD/t; promedio 5 años ${fmt(k.prom_5a)}).`);
  if (k && k.pct_estimativo_1a > 20) out.push(`Ojo: en el último año el <b>${fmt(k.pct_estimativo_1a)}%</b> de las ruedas no tuvo operaciones y la Cámara publicó un precio estimativo; la serie es menos representativa que la de soja o maíz.`);
  const cap = D.captura[c];
  if (cap?.length) {
    const lastC = cap[cap.length - 1][1] * 100, yr = cap.slice(-250), avg = 100 * yr.reduce((a, p) => a + p[1], 0) / yr.length;
    out.push(`El mercado local paga el <b>${fmt(lastC, 0)}%</b> del precio de Chicago, contra ${fmt(avg, 0)}% de promedio en el último año: ${lastC < avg - 2 ? "la brecha está más abierta que lo habitual" : lastC > avg + 2 ? "la brecha está más cerrada que lo habitual" : "en línea con lo habitual"}.`);
  }
  const est = D.estacionalidad.filter((r) => r.commodity === c);
  if (est.length === 12) {
    const m0 = new Date().getMonth(), next = [1, 2, 3].map((i) => est[(m0 + i) % 12]);
    const now = est[m0].desvio_pct, fut = next.reduce((a, r) => a + r.desvio_pct, 0) / 3;
    out.push(`Por estacionalidad, ${MES[next[0].mes - 1]}–${MES[next[2].mes - 1]} promedió <b>${pct(fut - now)}</b> frente a ${MES[m0]} (${est[0].anios} años completos; patrón orientativo, no se cumple todos los años).`);
  }
  const { cerradas, abiertas } = djveCampanias(c);
  const [p, q] = cerradas.slice(-2);
  if (q) {
    let s = `Ventas al exterior de grano (DJVE): la última campaña cerrada, ${campLabel(q.anio_inicio)}, registró <b>${mt(q.toneladas)}</b>`
      + (p ? ` (${pct(100 * (q.toneladas / p.toneladas - 1), 0)} vs ${campLabel(p.anio_inicio)})` : "") + ".";
    abiertas.forEach((r) => {
      s += r.estado === "en curso"
        ? ` La ${campLabel(r.anio_inicio)} está en curso, con <b>${mt(r.toneladas)}</b> registradas al ${fechaFuente(r.fecha_fuente)}.`
        : ` Para la ${campLabel(r.anio_inicio)}, cuyos embarques empiezan en ${MESES_LARGOS[(new Date(r.inicio_embarque + "T00:00")).getMonth()]}, ya se anotaron ${mt(r.toneladas)}.`;
    });
    out.push(s + " Las campañas abiertas siguen sumando: su total todavía no se compara con el de una cerrada.");
  }
  const { rows, last } = balanceRows(c);
  const w = rows.find((r) => r.pais === "Mundo" && r.anio_comercial === last), w0 = rows.find((r) => r.pais === "Mundo" && r.anio_comercial === last - 1);
  const ar = rows.find((r) => r.pais === "Argentina" && r.anio_comercial === last), ar0 = rows.find((r) => r.pais === "Argentina" && r.anio_comercial === last - 1);
  if (w && w0) out.push(`USDA ${campLabel(last)}: stock/consumo mundial <b>${fmt(w.stock_consumo_pct, 1)}%</b> (${fmt(w0.stock_consumo_pct, 1)}% la campaña anterior)${ar && ar0 ? `; Argentina produciría <b>${fmt(ar.produccion / 1000, 1)} Mt</b> (${pct(100 * (ar.produccion / ar0.produccion - 1), 0)})` : ""}.`);
  document.getElementById("insight").innerHTML = `<ul>${out.map((s) => `<li>${s}</li>`).join("")}</ul>`;
}

function renderDetail() {
  document.getElementById("det-title").textContent = `Detalle · ${D.commodities[sel]}`;
  document.getElementById("tabs").innerHTML = ORDER.map((c) =>
    `<button role="tab" aria-selected="${c === sel}" class="${c === sel ? "on" : ""}" data-c="${c}">${D.commodities[c]}</button>`).join("");
  document.querySelectorAll("#tabs button").forEach((b) => b.onclick = () => select(b.dataset.c));
  renderInsight(sel); renderPrecio(sel); renderCaptura(sel); renderEstac(sel); renderDjve(sel);
  renderVol(sel); renderBalance(sel); renderStock(sel); renderShare(sel);
}

/* ---------- Relaciones ---------- */
function renderRel() {
  const defs = [["soja_maiz", "Soja / Maíz", 1, "Más alto: la soja gana precio relativo frente al maíz; compararlo con la relación de rindes y costos."],
                ["girasol_soja", "Girasol / Soja", 2, "Girasol paga más por tonelada; compararlo con su diferencia de rinde."],
                ["trigo_maiz", "Trigo / Maíz", 3, "Prima del trigo sobre el maíz en Rosario."]];
  const el = document.getElementById("rel");
  if (!el.children.length) el.innerHTML = defs.map(([k, t]) =>
    `<figure class="chart-box"><figcaption><b>${t}</b><span id="rel-${k}-v"></span></figcaption><div class="chart" id="rel-${k}" style="height:200px"></div></figure>`).join("");
  defs.forEach(([k, t, i, note], j) => {
    const s = clip(D.relaciones.map((r) => [r[0], r[j + 1]]).filter((r) => r[1] != null));
    const lastV = s.length ? s[s.length - 1][1] : null, avg = s.reduce((a, p) => a + p[1], 0) / (s.length || 1);
    document.getElementById(`rel-${k}-v`).innerHTML = `Actual <b>${fmt(lastV, 2)}</b> · promedio del período ${fmt(avg, 2)}. ${note}`;
    chart(`rel-${k}`).setOption(base({
      tooltip: { ...base().tooltip, formatter: (ps) => tipDate(ps, (v) => fmt(v, 2)) },
      xAxis: { ...base().xAxis, type: "time" },
      series: [line(t, s, color(i), { markLine: { silent: true, symbol: "none", label: { show: false },
        lineStyle: { type: "dashed", color: css("--text-muted"), width: 1 }, data: [{ yAxis: avg }] } })],
    }), true);
  });
}

/* ---------- Tabla de mercados, calidad ---------- */
function renderTables() {
  const ks = [...D.kpis].sort((a, b) => ORDER.indexOf(a.commodity) - ORDER.indexOf(b.commodity));
  document.getElementById("tb-kpis").innerHTML = `<table><thead><tr><th>Grano</th><th>Mercado</th><th>Fecha</th><th>USD/t</th>
    <th>Día</th><th>7 días</th><th>30 días</th><th>Año</th><th>12 meses</th><th>Mín. 52s</th><th>Máx. 52s</th><th>Percentil 5a</th></tr></thead><tbody>
    ${ks.map((k) => `<tr><td class="lbl"><span class="swatch" style="background:${color(SLOT[k.commodity])}"></span> ${D.commodities[k.commodity]}</td>
      <td class="lbl">${k.mercado}</td><td>${fdate(k.fecha)}</td><td><b>${fmt(k.usd_t, 1)}</b></td>
      ${["var_1d", "var_7d", "var_30d", "var_ytd", "var_1a"].map((f) => `<td class="${cls(k[f])}">${pct(k[f])}</td>`).join("")}
      <td>${fmt(k.min_52s, 1)}</td><td>${fmt(k.max_52s, 1)}</td><td>${fmt(k.percentil_5a)}</td></tr>`).join("")}</tbody></table>`;
  const lab = { ok: "OK", warning: "Aviso", error: "Error" };
  const src = Object.entries(D.fuentes || {}).map(([n, s]) => ({ control: `Ingesta · ${n}`, nivel: s.ok ? "ok" : "error",
    detalle: s.ok ? `${fmt(s.filas)} filas en ${s.seg}s` : s.error }));
  document.getElementById("checks").innerHTML = [...src, ...D.calidad].map((c) =>
    `<li><span class="st ${c.nivel}">${c.nivel === "ok" ? "✓" : c.nivel === "warning" ? "!" : "✕"} ${lab[c.nivel]}</span><span>${c.control}<small>${c.detalle}</small></span></li>`).join("");
}

/* ---------- Orquestación ---------- */
function select(c) { sel = c; renderCards(); renderDetail(); }
function renderAll() { renderCards(); renderDetail(); renderRel(); renderTables(); }

document.querySelectorAll("#range button").forEach((b) => b.onclick = () => {
  document.querySelectorAll("#range button").forEach((x) => x.classList.toggle("on", x === b));
  rangeDays = +b.dataset.r; renderDetail(); renderRel();
});
document.getElementById("theme").onclick = () => {
  const r = document.documentElement, dark = r.dataset.theme ? r.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  r.dataset.theme = dark ? "light" : "dark";
  renderAll();
};
window.addEventListener("resize", () => Object.values(charts).forEach((c) => c.resize()));

fetch("data/dashboard.json", { cache: "no-cache" }).then((r) => r.json()).then((d) => {
  D = d;
  const g = new Date(d.generado);
  document.getElementById("updated").textContent =
    `Actualizado ${g.toLocaleString("es-AR", { dateStyle: "long", timeStyle: "short" })} · Rosario, Chicago, Ministerio de Agricultura y USDA`;
  document.getElementById("pipeline-info").textContent =
    "Pipeline: extracción diaria (Python) → capa raw en Parquet → modelo en DuckDB (staging y marts) → controles de calidad → JSON estático.";
  renderAll();
}).catch((e) => { document.getElementById("updated").textContent = "No se pudieron cargar los datos: " + e; });
