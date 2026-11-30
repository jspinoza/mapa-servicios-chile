// Shared building blocks for the city and state panels (both render into #city-panel).
import { compact, dollars, esc, int, money, pct, yieldValue } from "../format.js";
import { icon, glyph } from "./icon.js";

// Industry → a "district" glyph: SVG icons i-<key> from icons.js; these emoji are only the fallback.
export const DISTRICT_ICON = {
  agriculture: "🌾", mining: "⛏️", construction: "🏗️", manufacturing: "🏭", wholesale: "📦", retail: "🛍️",
  transportation: "🚢", utilities: "⚡", information: "📡", finance: "🏦", real_estate: "🏘️", professional: "🔬",
  management: "🏢", admin: "🗂️", education: "🎓", health: "🏥", arts: "🎭", accommodation: "🍽️", other: "🔧",
  public_admin: "🏛️",
};

const panelEl = () => document.getElementById("city-panel");

// Yield tiles; `ranks` (optional) adds "#3 of 49" under each.
// Chile: con un rubro elegido (ext/rubros) solo quedan sus casillas; si ninguna es del rubro, quedan todas.
const YIELD_RUBRO = { food: "salud", production: "salud", gold: "salud", science: "educacion", culture: "educacion" };
export function yieldGrid(nation, yields, ranks = null, rankOf = 0) {
  const r = document.body.dataset.rubro;
  const del = nation.yields.filter((y) => YIELD_RUBRO[y.key] === r);
  return (r && del.length ? del : nation.yields)
    .map((y) => {
      const v = yields?.[y.key];
      const r = ranks?.[y.key];
      const label = y.label;
      return `<div class="yield-tile" title="${esc(y.label)}: ${esc(y.description || "")}">
        <div class="ico" style="color:${esc(y.color)}">${glyph(y, 20)}</div>
        <div class="val" style="color:${esc(y.color)}">${yieldValue(y, v)}</div>
        <div class="lbl">${esc(label)}</div>
        ${r ? `<div class="rank" title="Lugar entre las ${rankOf} regiones (1 = la mayor)">#${r} de ${rankOf}</div>` : ""}</div>`;
    })
    .join("");
}

// One "value ▲ US value" row. higherIsGood: true / false / null (neutral).
export function statRow(ic, fallback, label, v, nv, fmt, higherIsGood) {
  let cmp = "";
  if (v != null && nv != null && nv !== 0) {
    const ratio = v / nv;
    const cls = Math.abs(ratio - 1) < 0.03 || higherIsGood == null ? "" : (higherIsGood ? ratio >= 1 : ratio <= 1) ? "good" : "bad";
    // Within 3% of the U.S. value reads as level: no arrow, no colour (the colour uses the same band).
    const arrow = Math.abs(ratio - 1) < 0.03 ? "≈" : ratio > 1 ? "▲" : "▼";
    cmp = `<span class="cmp ${cls}">${arrow} Chile ${fmt(nv)}</span>`;
  }
  return `<div class="stat-row"><span class="sl">${icon(ic, fallback, { size: 14 })}${label?.html ?? esc(label)}</span><span><b>${fmt(v)}</b>${cmp}</span></div>`;
}

export function amenities(o, n) {
  return `
    ${statRow("unemployment", "😐", "Unemployment", o.unemployment, n.unemployment, (x) => pct(x), false)}
    ${statRow("l-income", "💵", "Median household income", o.median_income, n.median_income, dollars, true)}
    ${statRow("l-home", "🏠", "Median home value", o.home_value, n.home_value, dollars, null)}
    ${statRow("l-homeownership", "🔑", "Median gross rent / mo", o.median_rent, n.median_rent, dollars, false)}
    ${statRow(null, "⚖️", "Rent ÷ income", o.rent_burden, n.rent_burden, (x) => pct(x), false)}`;
}

// Workforce by industry with location quotients vs. the nation ("specialisation"). limit = max rows (0 = all).
export function industries(o, nation, limit = 0) {
  const n = nation.nation;
  const total = o.employed || 1;
  const nTotal = n.employed || 1;
  let rows = Object.entries(o.jobs || {})
    .filter(([, v]) => v > 0)
    .sort((a, b) => b[1] - a[1]);
  if (limit) rows = rows.slice(0, limit);
  if (!rows.length) return `<p class="muted">No industry data.</p>`;
  const maxShare = rows[0][1] / total;
  return rows
    .map(([k, v]) => {
      const share = v / total;
      const nShare = (n.jobs?.[k] || 0) / nTotal;
      const lq = nShare > 0 ? share / nShare : 1;
      const tip = `Share of jobs is ${lq.toFixed(1)}× the national share`;
      const badge = lq >= 1.3 ? `<span class="lq hi" title="${tip}">×${lq.toFixed(1)}</span>`
        : lq <= 0.6 ? `<span class="lq lo" title="${tip}">×${lq.toFixed(1)}</span>` : "";
      return `<div class="ind"><span aria-hidden="true">${icon(`i-${k}`, DISTRICT_ICON[k] || "•")}</span>
        <span>${esc(nation.industries?.[k] || k)}${badge}</span><span class="n">${compact(v)} · ${pct(share, 0)}</span>
        <div class="bar"><i style="width:${(share / maxShare) * 100}%;background:${lq >= 1.3 ? "#9fd76a" : "#c9a45c"}"></i></div></div>`;
    })
    .join("");
}

export const gdpRow = (o) =>
  o.gdp != null
    ? `<div class="stat-row"><span class="sl">${icon("y-gold", "💰", { size: 14 })}GDP${o.gdp_year ? ` (${o.gdp_year})` : ""}</span><span><b>${money(o.gdp)}</b>${
        o.population ? `<span class="cmp">${money(o.gdp / o.population)} per person</span>` : ""}</span></div>`
    : "";

// " · ▲ 3.4% since 2021" from growth / growth_years (cities and states), compared with the U.S. in the tooltip.
// Empty when growth is missing (null means "not measured", never zero).
export function growthSpan(o, n = null) {
  if (!Number.isFinite(o?.growth)) return "";
  const yrs = Array.isArray(o.growth_years) && o.growth_years.length === 2 ? o.growth_years : null;
  const p = (g) => `${g >= 0 ? "+" : "−"}${Math.abs(g * 100).toFixed(1)}%`;
  const period = yrs ? `${yrs[0]}–${yrs[1]}` : "the last few years";
  const us = Number.isFinite(n?.growth) ? ` (U.S. ${p(n.growth)})` : "";
  const tip = `Population change ${period}, Census population estimates: ${p(o.growth)}${us}`;
  const cls = o.growth >= 0 ? "good" : "bad";
  return ` · <span class="growth ${cls}" title="${esc(tip)}">${o.growth >= 0 ? "▲" : "▼"} ${Math.abs(o.growth * 100).toFixed(1)}%${
    yrs ? ` <span class="since">since ${yrs[0]}</span>` : ""}</span>`;
}

export const popLine = (o, extra = "") =>
  `<div class="cp-pop">${icon("pop", "👥", { size: 16 })} <b>${int(o.population)}</b> habitantes${o.employed != null ? ` · ${int(o.employed)} ocupados` : ""}${extra}</div>`;


// Lista con ícono, valor y barra, al estilo de "Districts · where people work" (clase .ind de usaciv).
// items: [{ic, fb, label, v, txt?, color?, badge?}]; las barras van relativas al mayor.
// x.tipo (opcional): la fila se puede pulsar para encender ese tipo de establecimiento en el mapa (ext/rubros).
export function barList(items, { max = null } = {}) {
  const m = max ?? Math.max(1e-9, ...items.map((x) => x.v || 0));
  return items.map((x) => `<div class="ind${x.tipo || x.cama ? " ind-clic" : ""}"${x.tipo ? ` data-tipo="${x.tipo}"` : ""}${x.cama ? ` data-cama="${x.cama}"` : ""}${x.tipo || x.cama ? ` role="button" tabindex="0" title="Ver en el mapa"` : ""}><span aria-hidden="true">${icon(x.ic, x.fb, { size: 16 })}</span>
    <span>${esc(x.label)}${x.badge || ""}</span><span class="n">${x.txt ?? int(x.v)}</span>
    <div class="bar"><i style="width:${Math.max(x.v ? 2 : 0, ((x.v || 0) / m) * 100)}%;background:${x.color || "#c9a45c"}"></i></div></div>`).join("");
}

// Chile: salud y educación de una ciudad, región o el país (campos `salud` y `educacion` de chile/build.py).
const f1 = (x) => (x == null ? "–" : x.toLocaleString("es-CL", { maximumFractionDigits: 1 }));
export function saludRows(o, n) {
  const s = o.salud || {}, ns = n.salud || {};
  const it = (ic, fb, label, v, color, tipo) => ({ ic, fb, label, v: v || 0, color, tipo: v ? tipo : null });
  return barList([
    it("h-hospital", "🏥", "Hospitales públicos", s.hospitales, "#d62828", "hospital"),
    it("h-clinica", "⚕️", "Clínicas", s.clinicas, "#7b2cbf", "clinica"),
    it("h-urgencia", "🚑", "Urgencias (SAPU, SAR, SUR)", s.urgencias, "#f77f00", "urgencia"),
    it("h-cesfam", "🏠", "CESFAM y consultorios", s.cesfam, "#1d6fd8", "cesfam"),
    it("h-cecosf", "🏡", "CECOSF", s.cecosf, "#00a3a3", "cecosf"),
    it("h-posta", "⛺", "Postas rurales", s.postas, "#2b9348", "posta"),
    it("h-cosam", "🧠", "COSAM (salud mental)", s.cosam, "#e0529c", "cosam"),
  ]) + `
    ${statRow("h-hospital", "🏥", "Hospitales por 100 mil hab.", s.hosp_100k, ns.hosp_100k, f1, true)}
    ${statRow("h-cesfam", "🏠", "Atención primaria por 10 mil hab.", s.aps_10k, ns.aps_10k, f1, true)}`;
}
const p1 = (x) => (x == null ? "–" : (x * 100).toLocaleString("es-CL", { maximumFractionDigits: 1 }) + "%");
export function poblacionRows(o, n) {
  const e = o.edades || {}, ne = n.edades || {};
  return `
    ${statRow("people", "🧒", "Población infantil (0 a 14)", e.ninos, ne.ninos, p1, null)}
    ${statRow("pop", "🧑", "Población adulta (15 a 64)", e.adultos, ne.adultos, p1, null)}
    ${statRow("l-age", "🧓", "Adultos mayores (65 y más)", e.mayores, ne.mayores, p1, null)}
    ${statRow("people", "👶", `Natalidad${o.natalidad_ambito === "región" ? " (de la región)" : ""}, por mil hab.`, o.natalidad, n.natalidad, f1, null)}
    ${statRow("l-age", "⌛", "Envejecimiento (65+ por 100 menores de 15)", o.envejecimiento, n.envejecimiento, f1, null)}
    ${statRow("people", "🍼", "Hijos nacidos vivos por mujer de 15+", o.hijos_por_mujer, n.hijos_por_mujer, (x) => (x == null ? "–" : x.toLocaleString("es-CL", { maximumFractionDigits: 2 })), null)}`;
}
// Camas de hospitales públicos por tipo (REM20). `faltan`: tipos sin camas (solo regiones).
export function camasRows(o, n, nombres = {}) {
  const c = o.camas || {};
  const orden = ["uci_adulto", "uti_adulto", "uci_ped", "uti_ped", "neo_uci", "neo_uti", "neo_basica", "obstetricia", "pediatria", "psiq_adulto", "psiq_infantil", "adultos"];
  // 0 = sus hospitales públicos informan el REM20 y no tienen camas de ese tipo; "–" = no hay hospital público que informe
  const informa = (o.camas_total || 0) > 0;
  const val = (k) => (c[k] ? Math.round(c[k]).toLocaleString("es-CL") : informa ? `<span class="muted" title="Sus hospitales públicos no tienen camas de este tipo">0</span>` : "–");
  const filas = barList(orden.map((k) => ({
    ic: "h-hospital", fb: "🛏️", label: nombres[k] || k, v: c[k] || 0, cama: c[k] ? k : null,
    txt: c[k] ? Math.round(c[k]).toLocaleString("es-CL") : informa ? `<span class="muted" title="Sus hospitales públicos no tienen camas de este tipo">0</span>` : "–",
    color: k.startsWith("uci") || k.startsWith("neo_uci") ? "#d9534f" : k.startsWith("uti") || k === "neo_uti" ? "#e8914a" : "#c9a45c",
  })));
  const nota = informa
    ? `<p class="muted" style="margin-top:6px">0 = sus hospitales públicos no tienen camas de ese tipo. No incluye clínicas privadas (no informan el REM20).</p>`
    : `<p class="muted" style="margin-top:6px">Sin hospital público que informe camas (REM20). Las clínicas privadas no informan.</p>`;
  const faltan = (o.camas_faltan || []).length
    ? `<p class="muted" style="margin-top:8px"><b style="color:#e8826a">No hay en la región:</b> ${esc(o.camas_faltan.join(", "))}.</p>` : "";
  return `${statRow("h-hospital", "🛏️", "Camas críticas (UCI + UTI adultos) por 100 mil hab.", o.camas_criticas_100k, n.camas_criticas_100k, f1, true)}
    <div class="stat-row"><span class="sl">${icon("h-hospital", "🛏️", { size: 14 })}Total de camas públicas</span><span><b>${o.camas_total ? Math.round(o.camas_total).toLocaleString("es-CL") : "–"}</b></span></div>
    <div style="margin-top:8px">${filas}</div>${faltan}${nota}`;
}
export function educacionRows(o, n) {
  const e = o.educacion || {};
  return `
    ${statRow("l-degrees", "🎓", "Colegios", e.colegios, null, int, null)}
    ${statRow("l-degrees", "🏫", "Colegios públicos (municipales y SLEP)", e.publicos, null, int, null)}
    ${statRow("people", "🎒", "Matrícula", e.matricula, null, int, null)}
    `;
}

/**
 * Fill and show the panel.
 * spec: {kind: "city"|"state", stripe, title, sub, headExtra, sections: [{title, html}], foot, onClose, onPedia, wire(panel)}
 */
export function showPanel(spec) {
  const panel = panelEl();
  panel.dataset.kind = spec.kind;
  panel.setAttribute("aria-label", `${spec.kind === "state" ? "State" : "City"}: ${spec.title}`);
  panel.innerHTML = `
    <div class="sheet-grip" aria-hidden="true"></div>
    <div class="cp-head">
      <div class="stripe" style="background:${spec.stripe}"></div>
      <button class="icon-btn cp-close" aria-label="Cerrar (Esc)" title="Cerrar (Esc)">${icon("close", "✕", { size: 13 })}</button>
      <div class="cp-kind">${spec.kind === "state" ? "Región" : "Ciudad"}</div>
      <h2 class="cp-name">${spec.titleHtml ?? esc(spec.title)}</h2>
      ${spec.sub ? `<div class="cp-full">${spec.sub}</div>` : ""}
      ${spec.headExtra || ""}
    </div>
    ${spec.sections.filter(Boolean).map((s) => `<section class="cp-section"><h3>${s.title}</h3>${s.html}</section>`).join("")}
    <div class="cp-foot">${spec.foot || ""} <a href="#" data-pedia>Almanaque ›</a></div>`;
  panel.hidden = false;
  panel.scrollTop = 0;
  panel.classList.remove("dragging-sheet");
  panel.style.transform = "";
  document.body.classList.add("panel-open");
  panel.querySelector(".cp-close").onclick = spec.onClose;
  panel.querySelector("[data-pedia]").onclick = (e) => {
    e.preventDefault();
    spec.onPedia?.();
  };
  spec.wire?.(panel);
}

export function hidePanel() {
  const panel = panelEl();
  panel.hidden = true;
  panel.innerHTML = "";
  delete panel.dataset.kind;
  document.body.classList.remove("panel-open");
}

// Bottom-sheet swipe-down to close (mobile). Installed once.
export function installSheetSwipe(onClose) {
  const panel = panelEl();
  let start = null;
  panel.addEventListener("pointerdown", (e) => {
    if (e.pointerType === "mouse" || !matchMedia("(max-width: 700px)").matches) return;
    // Only from the grip/head, or anywhere while the sheet is scrolled to the top.
    const fromHead = e.target.closest(".sheet-grip, .cp-head");
    if (!fromHead && panel.scrollTop > 0) return;
    if (e.target.closest("button, a, input")) return;
    start = { y: e.clientY, id: e.pointerId, dy: 0, head: !!fromHead };
  });
  panel.addEventListener("pointermove", (e) => {
    if (!start || e.pointerId !== start.id) return;
    start.dy = Math.max(0, e.clientY - start.y);
    if (start.dy > 6 && (start.head || panel.scrollTop <= 0)) {
      panel.classList.add("dragging-sheet");
      panel.style.transform = `translateY(${start.dy}px)`;
    }
  });
  const end = (e) => {
    if (!start || e.pointerId !== start.id) return;
    const dy = start.dy;
    start = null;
    panel.classList.remove("dragging-sheet");
    panel.style.transform = "";
    if (dy > 80) onClose();
  };
  panel.addEventListener("pointerup", end);
  panel.addEventListener("pointercancel", end);
}

// SIMULACIÓN (chile/simular_rm.py): segmentos nuevos con datos inventados, para ver cómo se mostrarían.
// `ns` = promedios RM (nation.sim). Cada sección lleva el sello SIMULADO.
// ESTIMADO: calculado a partir de datos reales (p. ej. el PIB regional repartido por comuna); `como` explica el cálculo.
export const estSello = (como = "Calculado a partir de datos reales; no es una medición directa") =>
  `<span class="sim-sello est-sello" title="${esc(como)}">ESTIMADO</span>`;
export const SIM_SELLO = `<span class="sim-sello" title="Datos inventados para ver cómo se mostraría; se reemplazan por la fuente real">SIMULADO</span>`;
const clp = (x) => (x == null ? "–" : "$" + Math.round(x * 1000).toLocaleString("es-CL"));
const pc = (x) => (x == null ? "–" : (x * 100).toLocaleString("es-CL", { maximumFractionDigits: 1 }) + "%");
const n1 = (x) => (x == null ? "–" : x.toLocaleString("es-CL", { maximumFractionDigits: 1 }));
// Compara con el ámbito de ns (Chile con los datos reales; RM en la simulación anterior).
const cmpRM = (row, ns = {}) => (ns.ambito && ns.ambito !== "Chile" ? row.replace(/Chile /g, `${ns.ambito} `) : row);
const mill = (x) => (x == null ? "–" : `$${x.toLocaleString("es-CL", { maximumFractionDigits: 1 })} mill.`);
export function prosperidadRows(o, ns) {
  const p = o.sim.prosperidad, np = ns.prosperidad || {};
  if (!o.sim_real) {
    return cmpRM(`
    ${statRow("l-income", "💵", "Ingreso promedio del hogar", p.ingreso, np.ingreso, clp, true)}
    ${statRow("l-poverty", "📉", "Pobreza por ingresos", p.pobreza, np.pobreza, pc, false)}
    ${statRow("l-poverty", "🧩", "Pobreza multidimensional", p.pobreza_multi, np.pobreza_multi, pc, false)}
    ${statRow("unemployment", "😐", "Desempleo", p.desempleo, np.desempleo, pc, false)}
    ${statRow("l-home", "🏠", "Arriendo promedio", p.arriendo, np.arriendo, clp, false)}
    ${statRow("y-gold", "🏢", "Empresas", p.empresas, null, int, null)}`, ns);
  }
  const est = estSello("PIB regional del Banco Central repartido entre las comunas según sus trabajadores por rubro (SII). Las comunas con muchas casas matrices salen infladas.");
  return cmpRM(`
    ${statRow("y-gold", "💰", { html: `PIB por habitante ${est}` }, p.pib_hab, np.pib_hab, mill, true)}
    ${statRow("l-poverty", "📉", "Pobreza por ingresos", p.pobreza, np.pobreza, pc, false)}
    ${statRow("l-poverty", "🧩", "Pobreza multidimensional", p.pobreza_multi, np.pobreza_multi, pc, false)}
    ${statRow("unemployment", "😐", "Desocupación (Censo)", p.desempleo, np.desempleo, pc, false)}
    ${statRow("l-home", "🏠", "Hogares que arriendan", p.arrendatarios, np.arrendatarios, pc, null)}
    ${p.arriendo != null ? statRow("l-homeownership", "🔑", "Arriendo mediano (Casen 2017)", p.arriendo, np.arriendo, clp, null) : ""}
    ${p.rsh_40 != null ? statRow("l-poverty", "🧾", "Hogares del RSH en el 40% más vulnerable", p.rsh_40, np.rsh_40, pc, false) : ""}
    ${statRow("y-gold", "🏢", "Empresas (casa matriz)", p.empresas, null, int, null)}`, ns);
}
export function trabajoRows(o, ns) {
  const t = o.sim.trabajo, nt = ns.trabajo || {};
  const tot = t.ocupados || 1, ntot = nt.ocupados || 1;
  const rows = Object.entries(t.ramas).sort((a, b) => b[1] - a[1]);
  const max = rows[0][1] / (o.sim_real ? Object.values(t.ramas).reduce((a, b) => a + b, 0) || 1 : tot);
  const amb = ns.ambito === "Chile" ? "de Chile" : "de la RM";
  const sumR = Object.values(t.ramas).reduce((a, b) => a + b, 0) || 1;
  return `<p class="muted" style="margin:0 0 6px">${int(t.ocupados)} ocupados${o.sim_real ? " · rama de actividad donde trabajan los que viven aquí (Censo 2024)" : ""}</p>` + rows.filter(([, v]) => v > 0).map(([k, v]) => {
    const share = v / (o.sim_real ? sumR : tot), lq = share / ((nt.ramas?.[k] || 0) / (o.sim_real ? Object.values(nt.ramas || {}).reduce((a, b) => a + b, 0) || 1 : ntot) || share);
    const badge = lq >= 1.3 ? `<span class="lq hi" title="${lq.toFixed(1)}× la proporción ${amb}">×${lq.toFixed(1)}</span>`
      : lq <= 0.6 ? `<span class="lq lo" title="${lq.toFixed(1)}× la proporción ${amb}">×${lq.toFixed(1)}</span>` : "";
    const ik = ns.ramas_icono?.[k];
    return `<div class="ind"><span aria-hidden="true">${icon(`i-${ik}`, DISTRICT_ICON[ik] || "•")}</span>
      <span>${esc(ns.ramas_nombre?.[k] || k)}${badge}</span><span class="n">${compact(v)} · ${pct(share, 0)}</span>
      <div class="bar"><i style="width:${(share / max) * 100}%;background:${lq >= 1.3 ? "#9fd76a" : "#c9a45c"}"></i></div></div>`;
  }).join("");
}
export function educacionSimRows(o, ns) {
  const e = o.sim.educacion, ne = ns.educacion || {};
  return cmpRM(`
    ${statRow("l-degrees", "📚", o.sim_real ? "Años de escolaridad (18+)" : "Años de escolaridad (25+)", e.escolaridad, ne.escolaridad, n1, true)}
    ${statRow("l-degrees", "🎓", o.sim_real ? "Con educación superior" : "Con educación superior (25+)", e.superior, ne.superior, pc, true)}`, ns);
}
export function vidaRows(o, ns) {
  const v = o.sim.vida, nv = ns.vida || {};
  return cmpRM(`
    ${statRow("l-home", "🔑", "Hogares propietarios", v.propietarios, nv.propietarios, pc, null)}
    ${o.sim_real ? statRow("l-commute", "🚌", "Va al trabajo en transporte público", v.transporte_publico, nv.transporte_publico, pc, null)
      : statRow("l-commute", "🚌", "Traslado al trabajo (min)", v.traslado, nv.traslado, (x) => (x == null ? "–" : Math.round(x) + " min"), false)}
    ${o.sim_real && v.traslado != null ? statRow("l-commute", "⏱️", "Viaje en hora punta (SIEDU)", v.traslado, nv.traslado, (x) => (x == null ? "–" : Math.round(x) + " min"), false) : ""}
    ${statRow("l-broadband", "📡", "Hogares con internet", v.internet, nv.internet, pc, true)}
    ${statRow("h-clinica", "🩺", "Afiliados a isapre", v.isapre, nv.isapre, pc, null)}`, ns);
}
export function feRows(o, ns) {
  const f = o.sim.fe, nf = ns.fe || {};
  if (f.catolicos == null) return `<p class="muted">Sin dato.</p>`;
  const otros = Math.max(0, 1 - f.catolicos - f.evangelicos - f.sin_religion);
  const lq = (v, nv) => (nv ? v / nv : 1);
  const b = (v, nv) => { const q = lq(v, nv); return q >= 1.3 ? `<span class="lq hi">×${q.toFixed(1)}</span>` : q <= 0.7 ? `<span class="lq lo">×${q.toFixed(1)}</span>` : ""; };
  return barList([
    { ic: "l-faith", fb: "⛪", label: "Católicos", v: f.catolicos, txt: pc(f.catolicos), color: "#d8c48a", badge: b(f.catolicos, nf.catolicos) },
    { ic: "l-faith", fb: "✝️", label: "Evangélicos", v: f.evangelicos, txt: pc(f.evangelicos), color: "#8fb6d8", badge: b(f.evangelicos, nf.evangelicos) },
    { ic: "l-faith", fb: "🕊️", label: "Sin religión", v: f.sin_religion, txt: pc(f.sin_religion), color: "#a7a7a7", badge: b(f.sin_religion, nf.sin_religion) },
    { ic: "l-faith", fb: "🔹", label: "Otras", v: otros, txt: pc(otros), color: "#7d8a99" },
  ], { max: 1 });
}
export function riesgosRows(o) {
  const r = o.sim.riesgos;
  const nivel = (x) => (x >= 0.6 ? ["Alto", "#e8826a"] : x >= 0.3 ? ["Medio", "#e8c46a"] : ["Bajo", "#9fd76a"]);
  const it = (fb, label, x) => { const [t, c] = nivel(x); return { ic: "l-disaster", fb, label, v: x, txt: `<b style="color:${c}">${t}</b>`, color: c }; };
  const d = r.detalle;
  if (!d) return barList([it("🔥", "Incendio forestal", r.incendio), it("🌊", "Inundación", r.inundacion), it("⛰️", "Remoción en masa", r.remocion)], { max: 1 });
  const n1d = (x) => x.toLocaleString("es-CL", { maximumFractionDigits: 1 });
  return barList([
    { ...it("🔥", "Incendios forestales", r.incendio), txt: `<b style="color:${nivel(r.incendio)[1]}">${nivel(r.incendio)[0]}</b> · ${n1d(d.ha_anio)} ha/año` },
    { ...it("🌊", "Inundación por tsunami", r.inundacion), txt: d.costa ? `<b style="color:${nivel(r.inundacion)[1]}">${nivel(r.inundacion)[0]}</b> · ${n1d(d.tsunami_km2)} km²` : `<span class="muted">sin carta SHOA</span>` },
    { ...it("⛰️", "Remociones en masa", r.remocion), txt: `<b style="color:${nivel(r.remocion)[1]}">${nivel(r.remocion)[0]}</b> · ${d.remociones} eventos` },
  ], { max: 1 }) + `<p class="muted" style="margin-top:6px">Nivel = lugar de la comuna entre las de Chile. Incendios: CONAF, promedio ${esc(d.temporadas)}. Tsunami: cartas SHOA (solo algunas localidades). Remociones: catastro SERNAGEOMIN.</p>`;
}
