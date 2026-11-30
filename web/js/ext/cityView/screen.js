// The city screen: a docked dashboard (a bottom sheet on phones) with the header, Citizens (figure rows from
// citizens.json), Servicios (health and schools from cities.json), Economía, Trabajo, Lugares (the comuna's health
// sites) and Comparar. Plain HTML strings + inline SVG charts; render(el, model, handlers) fills `el`. citizens.json
// loads on demand (h.loadData) and fills its section when it arrives.
//
// Chile: a "city" is a comuna. Prosperity and work come from the real block `city.sim` (Censo 2024, SAE Casen 2024, SII;
// chile/datos_reales.py), compared with nation.sim = Chile averages. Ranks are among the comunas that have the value.
import { esc, int, pct } from "../../format.js";
import { compact, popShort, yieldValue } from "./fmt.js";
import { icon, glyph } from "../../ui/icon.js";
import { css } from "../../color.js";
import { isCapital } from "../../world.js";
import { sparkline, meter, bar } from "./charts.js";
import { popSeries, rankCount, resourceValue, LAND } from "./model.js";
import { citizensHtml, mountCitizens } from "./citizens.js";

const TABS = [
  ["citizens", "Habitantes", "pop"],
  ["services", "Servicios", "h-hospital"],
  ["economy", "Economía", "y-gold"],
  ["workforce", "Trabajo", "y-production"],
  ["resources", "Lugares", "resources"],
  ["compare", "Comparar", "layers"],
];

const signed = (g, d = 1) => (g == null ? "–" : `${g >= 0 ? "+" : "−"}${Math.abs(g * 100).toFixed(d).replace(".", ",")}%`);
const dec = (v, d = 1) => (v == null ? "–" : v.toFixed(d).replace(".", ","));
const pesosMil = (v) => (v == null ? "–" : `$${int(v)} mil`); // sim.prosperidad.ingreso / arriendo: miles de $ al mes
const millones = (v) => (v == null ? "–" : `$${dec(v, 1)} mill.`); // sim.prosperidad.pib_hab: millones de $ al año
const EST = `<span class="cv-sim est" title="Calculado a partir de datos reales: PIB regional del Banco Central repartido por los trabajadores de cada rubro (SII)">ESTIMADO</span>`;
const rankCache = new WeakMap();
function countOf(cities, key) {
  let m = rankCache.get(cities);
  if (!m) rankCache.set(cities, (m = new Map()));
  if (!m.has(key)) m.set(key, rankCount(cities, key));
  return m.get(key);
}

// Ranks of a simulated value (city.sim) among the comunas that have it: {rank, of} or null.
const simRankCache = new WeakMap();
function simRank(cities, city, get, low = false) {
  let m = simRankCache.get(cities);
  if (!m) simRankCache.set(cities, (m = new Map()));
  const key = get.toString() + low;
  if (!m.has(key)) {
    const list = cities.filter((c) => c.sim && Number.isFinite(get(c)))
      .sort((a, b) => (low ? get(a) - get(b) : get(b) - get(a)));
    m.set(key, new Map(list.map((c, k) => [c.id, k + 1])));
  }
  const r = m.get(key);
  return r.has(city.id) ? { rank: r.get(city.id), of: r.size } : null;
}

function rankBadge(rank, of, label, tip) {
  if (rank == null) return "";
  const tier = rank <= 10 ? "gold" : rank <= 50 ? "silver" : "bronze";
  return `<div class="cv-rank ${tier}" title="${esc(tip || `${label}: #${rank} de ${of} comunas (1 = el más alto)`)}">
    <span class="cv-medal">#${rank}</span><span class="cv-rank-l">${esc(label)}</span></div>`;
}

function lqBadge(lq) {
  if (lq == null) return "";
  const tip = `Cociente de localización: esta participación es ${dec(lq, 2)}× la de Chile`;
  const cls = lq >= 1.25 ? "hi" : lq <= 0.75 ? "lo" : "mid";
  return `<span class="cv-lq ${cls}" title="${esc(tip)}">×${dec(lq)}</span>`;
}

function medallion(id, fallback, bg, size = 18) {
  return `<span class="cv-med" style="--bg:${esc(bg)}">${icon(id, fallback, { size })}</span>`;
}

// --- header --------------------------------------------------------------------------------------------------------
function header(m, ver = null) {
  const c = m.city, sim = c.sim;
  const cities = m.cityList;
  const col = css(m.stateRGB);
  const chips = m.states.map((s) => (s.index >= 0
    ? `<button class="chip" data-state="${s.index}" title="Abrir ${esc(s.name)}">${esc(s.abbr)}</button>`
    : `<span class="chip">${esc(s.abbr)}</span>`)).join("");
  const g = Number.isFinite(c.growth) ? c.growth : null;
  const growth = g == null ? "" : `<span class="cv-growth ${g >= 0 ? "good" : "bad"}">${g >= 0 ? "▲" : "▼"} ${dec(Math.abs(g * 100))}%</span>`;
  const r = c.ranks || {};
  const N = (k) => countOf(cities, k);
  const ing = sim?.prosperidad?.ingreso ?? null;
  const pob = sim?.prosperidad?.pobreza ?? null;
  const ingR = ing != null ? simRank(cities, c, (x) => x.sim?.prosperidad?.ingreso) : null;
  const pobR = simRank(cities, c, (x) => x.sim?.prosperidad?.pobreza, true);
  const nsp = m.nation.sim?.prosperidad || {};
  // Second box: the household income where there is one, else poverty (SAE), else the health network.
  const sal = c.salud || {};
  const box2 = ing != null
    ? `<div class="cv-big"><span class="lbl">${icon("l-income", "💵", { size: 13 })} Ingreso del hogar</span><b>${pesosMil(ing)}</b><span class="cv-sub">al mes · Chile ${pesosMil(nsp.ingreso)}</span></div>`
    : pob != null
    ? `<div class="cv-big"><span class="lbl">${icon("l-poverty", "📉", { size: 13 })} Pobreza</span><b>${pct(pob)}</b><span class="cv-sub">por ingresos · Chile ${pct(nsp.pobreza)} · SAE Casen 2024</span></div>`
    : `<div class="cv-big"><span class="lbl">${icon("h-hospital", "🏥", { size: 13 })} Salud</span><b>${int((sal.hospitales || 0) + (sal.clinicas || 0))}</b><span class="cv-sub">hospitales y clínicas · ${int((sal.cesfam || 0) + (sal.cecosf || 0) + (sal.postas || 0))} de atención primaria</span></div>`;
  const kind = [c.conurbacion, c.regional_capital ? "capital regional" : ""].filter(Boolean).join(" · ");
  return `
  <div class="sheet-grip cv-grip" aria-hidden="true"></div>
  <header class="cv-head" style="--sc:${col}">
    <div class="cv-ribbon" aria-hidden="true"></div>
    <button class="icon-btn cv-close" data-close aria-label="Cerrar la vista de comuna (Esc)" title="Volver al mapa (Esc)">${icon("close", "✕", { size: 13 })}</button>
    <div class="cv-kind">Vista de comuna${kind ? ` · ${esc(kind)}` : ""}</div>
    <div class="cv-title">
      <div class="cv-crest" aria-hidden="true"><span>${esc(popShort(c.population))}</span></div>
      <div class="cv-tt">
        <h2 class="cv-name" tabindex="-1">${isCapital(c) ? `<span class="cv-cap" title="Capital nacional">★</span> ` : ""}${esc(c.name)}</h2>
        <div class="cv-full">${esc(c.full || "")}</div>
        ${chips ? `<div class="chips">${chips}</div>` : ""}
      </div>
    </div>
    <div class="cv-headline">
      <div class="cv-big"><span class="lbl">${icon("pop", "👥", { size: 13 })} Población</span><b>${int(c.population)}</b>${growth}<span class="cv-sub">Censo 2024</span></div>
      ${box2}
    </div>
    <div class="cv-ranks" aria-label="Lugar entre las comunas">
      ${rankBadge(r.population, N("population"), "Población")}
      ${ingR ? rankBadge(ingR.rank, ingR.of, "Ingreso", `Ingreso del hogar: #${ingR.rank} de ${ingR.of} comunas`)
        : pobR ? rankBadge(pobR.rank, pobR.of, "Menos pobreza", `Pobreza por ingresos: #${pobR.rank} de ${pobR.of} comunas (1 = la más baja)`) : ""}
      ${document.body.dataset.rubro === "educacion" ? "" : rankBadge(r.food, N("food"), "Atención primaria")}
      ${document.body.dataset.rubro === "salud" ? "" : rankBadge(r.science, N("science"), "Colegios")}
    </div>
  </header>
  <nav class="cv-tabs" aria-label="Secciones de la vista de comuna">
    ${TABS.filter(([id]) => !ver || ver.includes(id)).map(([id, label, ic]) => `<button type="button" data-tab="${id}">${icon(ic, "•", { size: 14 })}<span>${label}</span></button>`).join("")}
  </nav>`;
}

// --- citizens ------------------------------------------------------------------------------------------------------
function citizens(m) {
  const c = m.city, n = m.nation.nation, ns = m.nation.sim || {};
  const sim = c.sim;
  const series = popSeries(c);
  const ch = series.length >= 2 ? series.at(-1).value / series[0].value - 1 : null;
  // sub: the small line beside the value; by default the reference (Chile or RM) value, left out when there is none.
  const row = (ic, fb, label, v, ref, fmt, better, max, refLbl = "Chile", sub = ref != null ? `${refLbl} ${fmt(ref)}` : "") => `
    <div class="cv-stat">
      <div class="cv-stat-top"><span class="sl">${icon(ic, fb, { size: 14 })}${esc(label)}</span>
        <span class="sv"><b>${v == null ? "–" : fmt(v)}</b>${sub ? `<small>${sub}</small>` : ""}</span></div>
      ${meter(v, ref, max ?? Math.max(v || 0, ref || 0) * 1.35, better)}
    </div>`;
  const e = c.edades || {}, ne = n.edades || {};
  const p = (x) => pct(x);
  const simRows = sim ? `
      ${row("pop", "👥", "Personas ocupadas", sim.trabajo?.ocupados, null, int, null, c.population, "Chile",
        c.population ? `${pct(sim.trabajo.ocupados / c.population)} de los habitantes` : "")}
      ${row("unemployment", "😐", "Desocupación", sim.prosperidad?.desempleo, ns.prosperidad?.desempleo, p, "low")}
      ${sim.prosperidad?.ingreso != null ? row("l-income", "💵", "Ingreso del hogar / mes", sim.prosperidad.ingreso, ns.prosperidad?.ingreso, pesosMil, "high") : ""}
      ${row("l-poverty", "📉", "Pobreza por ingresos", sim.prosperidad?.pobreza, ns.prosperidad?.pobreza, p, "low")}
      ${row("l-poverty", "🧩", "Pobreza multidimensional", sim.prosperidad?.pobreza_multi, ns.prosperidad?.pobreza_multi, p, "low")}
      ${sim.prosperidad?.arriendo != null ? row("l-homeownership", "🔑", "Arriendo mediano / mes (Casen 2017)", sim.prosperidad.arriendo, ns.prosperidad?.arriendo, pesosMil) : ""}
      ${sim.prosperidad?.rsh_40 != null ? row("l-poverty", "🧾", "Hogares del RSH en el 40% más vulnerable", sim.prosperidad.rsh_40, ns.prosperidad?.rsh_40, p, "low", 1) : ""}
      ${sim.vida?.traslado != null ? row("l-commute", "⏱️", "Viaje en hora punta (min)", sim.vida.traslado, ns.vida?.traslado, (x) => `${Math.round(x)} min`, "low") : ""}
      ${row("l-homeownership", "🔑", "Hogares arrendatarios", sim.prosperidad?.arrendatarios, ns.prosperidad?.arrendatarios, p, null, 1)}
      ${row("l-home", "🏠", "Hogares propietarios", sim.vida?.propietarios, ns.vida?.propietarios, p, null, 1)}` : "";
  const multi = m.tiles.length > 1;
  const tilesNote = multi
    ? `En el mapa cada hexágono de la comuna muestra <b>≈ habitantes</b> (densidad × área del hexágono, una estimación) y
       su <b>uso de suelo principal</b> (parte del suelo del hexágono)${m.residentsSum > 0
        ? `. Entre los ${m.tiles.length} hexágonos suman unas ${compact(m.residentsSum)} personas según esa estimación` : ""}.`
    : `Esta comuna cabe en un hexágono del mapa (unos ${compact(m.hexArea)} km²), dibujado con su nombre.`;
  return `
  <section class="cv-sec" id="cv-citizens" data-sec="citizens" aria-labelledby="cv-h-citizens">
    <h3 id="cv-h-citizens">${icon("pop", "👥", { size: 15 })}Habitantes</h3>
    <div class="cv-citizens" data-citizens>${citizensHtml(m, undefined)}</div>
    ${series.length >= 2 ? `<h4 class="cv-h4">Población</h4>
    <div class="cv-card">
      <div class="cv-card-h"><span>Población ${series[0].year}–${series.at(-1).year}</span>${
        ch != null ? `<span class="${ch >= 0 ? "good" : "bad"}">${signed(ch)}</span>` : ""}</div>
      ${sparkline(series, { fmt: (v) => popShort(v), title: `Población de ${c.name} por año` })}
    </div>` : ""}
    <h4 class="cv-h4">Edades y hogares <span class="muted">vs. Chile</span></h4>
    <div class="cv-stats">
      ${row("people", "🧒", "Niños (0–14)", e.ninos, ne.ninos, p, null, 0.4)}
      ${row("l-age", "🧓", "Personas mayores (65+)", e.mayores, ne.mayores, p, null, 0.4)}
      ${row("l-age", "⚖️", "Envejecimiento (65+ por 100 niños)", c.envejecimiento, n.envejecimiento, (x) => dec(x), null)}
      ${simRows}
    </div>
    <div class="cv-legend-tiles">${tileLegend(m)}<p>${tilesNote}</p></div>
  </section>`;
}

function tileLegend(m) {
  const counts = new Map();
  for (const t of m.tiles) if (t.land) counts.set(t.land.key, (counts.get(t.land.key) || 0) + 1);
  return `<div class="cv-tl">${LAND.filter((g) => counts.has(g.key)).map((g) =>
    `<span class="cv-tl-i"><i style="background:${esc(m.landColor(g.key))}"></i>${esc(LAND_ES[g.key] || g.label)} <small>${counts.get(g.key)}</small></span>`).join("")}</div>`;
}
const LAND_ES = { built: "Urbano", farm: "Agrícola", forest: "Bosque", open: "Terreno abierto" };

// --- services (usaciv's Districts: Chile has no BLS QCEW, so the tab shows the comuna's health and schools) -------
const SERVICES = [
  ["hospitales", "Hospitales públicos", "h-hospital", "🏥", "#7a2f2f"],
  ["clinicas", "Clínicas", "h-clinica", "🩺", "#6e3a5e"],
  ["urgencias", "Urgencias", "h-urgencia", "🚑", "#8a5426"],
  ["cesfam", "CESFAM y consultorios", "h-cesfam", "🏠", "#2a5f86"],
  ["cecosf", "CECOSF", "h-cecosf", "🏡", "#25557e"],
  ["postas", "Postas rurales", "h-posta", "⛺", "#4f7a2a"],
  ["cosam", "COSAM (salud mental)", "h-cosam", "🧠", "#5b3a7e"],
];

function services(m, parte = null) {
  const c = m.city, n = m.nation.nation;
  // Chile: con un rubro elegido, solo su parte ("salud" o "educacion")
  const sal = parte === "educacion" ? null : c.salud, edu = parte === "salud" ? null : c.educacion;
  const per10k = (v) => (c.population > 0 && v != null ? (v / c.population) * 1e4 : null);
  const card = (label, ic, fb, color, v, sub, tip) => `<div class="cv-bld" title="${esc(tip || label)}">
      ${medallion(ic, fb, color, 17)}
      <div class="cv-bld-t"><span class="cv-bld-n">${esc(label)}</span>
        <span class="cv-bld-v">${v == null ? "–" : int(v)} <small>${sub || ""}</small></span></div>
    </div>`;
  const salCards = sal ? SERVICES.map(([k, label, ic, fb, color]) => card(label, ic, fb, color, sal[k],
    sal[k] ? `${dec(per10k(sal[k]), 2)} por 10 mil hab.` : "",
    `${label}: ${int(sal[k])} en ${c.name} (${int(n.salud?.[k])} en Chile)`)).join("") : "";
  const camas = c.camas_total != null ? `
    <div class="cv-gdp">
      <div><span class="lbl">Camas</span><b>${int(c.camas_total)}</b><small>en hospitales públicos (REM20)</small></div>
      <div><span class="lbl">Camas críticas</span><b>${dec(c.camas_criticas_100k)}</b><small>por 100 mil hab. · Chile ${dec(n.camas_criticas_100k)}</small></div>
      <div><span class="lbl">APS</span><b>${dec(sal?.aps_10k, 2)}</b><small>centros por 10 mil hab. · Chile ${dec(n.salud?.aps_10k, 2)}</small></div>
    </div>` : "";
  const eduCards = edu ? [
    card("Colegios", "l-degrees", "🏫", "#2a3f7a", edu.colegios, `${int(edu.publicos)} públicos`, "Establecimientos escolares en funcionamiento (Mineduc)"),
    card("Matrícula", "people", "🎒", "#3d5f73", edu.matricula,
      c.population ? `${pct(edu.matricula / c.population, 0)} de los habitantes` : "", "Estudiantes matriculados en los colegios de la comuna"),
  ].join("") : "";
  const vint = m.nation.vintage ? esc(m.nation.vintage) : "DEIS-MINSAL · Mineduc";
  return `
  <section class="cv-sec" id="cv-services" data-sec="services" aria-labelledby="cv-h-services">
    <h3 id="cv-h-services">${icon("h-hospital", "🏥", { size: 15 })}Servicios</h3>
    ${sal || edu ? "" : `<p class="muted cv-note">Esta comuna no tiene datos de salud ni de colegios.</p>`}
    ${sal ? `<h4 class="cv-h4">Salud <span class="muted">establecimientos vigentes</span></h4><div class="cv-blds">${salCards}</div>${camas}` : ""}
    ${edu ? `<h4 class="cv-h4">Educación</h4><div class="cv-blds">${eduCards}</div>` : ""}
    <p class="cv-note">${vint}. Cada establecimiento de salud está en el mapa (pestaña Lugares).</p>
  </section>`;
}

// --- economy -------------------------------------------------------------------------------------------------------
function economy(m) {
  const c = m.city, nat = m.nation, ns = nat.sim || {};
  const r = c.ranks || {};
  const cities = m.cityList;
  const yields = nat.yields.map((y) => {
    const v = c.yields?.[y.key];
    const rk = r[y.key];
    return `<div class="cv-yield" style="--yc:${esc(y.color)}" title="${esc(y.label)}: ${esc(y.description || "")}">
      <div class="ico">${glyph(y, 20)}</div><div class="val">${yieldValue(y, v)}</div>
      <div class="lbl">${esc(y.label)}</div>
      ${rk != null ? `<div class="rk">#${rk} <small>de ${countOf(cities, y.key)}</small></div>` : ""}</div>`;
  }).join("");
  const pr = c.sim?.prosperidad;
  const rk = (get, low) => {
    const x = simRank(cities, c, get, low);
    return x ? `<small>#${x.rank} de ${x.of} comunas</small>` : "";
  };
  const prosperity = pr ? `
    <h4 class="cv-h4">Prosperidad</h4>
    <div class="cv-gdp">
      ${pr.ingreso != null ? `<div><span class="lbl">Ingreso del hogar</span><b>${pesosMil(pr.ingreso)}</b><small class="${pr.ingreso >= (ns.prosperidad?.ingreso ?? 0) ? "good" : "bad"}">Chile ${pesosMil(ns.prosperidad?.ingreso)}</small>${rk((x) => x.sim?.prosperidad?.ingreso)}</div>` : ""}
      <div><span class="lbl">PIB por habitante ${EST}</span><b>${millones(pr.pib_hab)}</b><small class="${(pr.pib_hab ?? 0) >= (ns.prosperidad?.pib_hab ?? 0) ? "good" : "bad"}">al año · Chile ${millones(ns.prosperidad?.pib_hab)}</small>${rk((x) => x.sim?.prosperidad?.pib_hab)}</div>
      <div><span class="lbl">Pobreza</span><b>${pct(pr.pobreza)}</b><small>Chile ${pct(ns.prosperidad?.pobreza)}</small><small>multidimensional ${pct(pr.pobreza_multi)}</small>${rk((x) => x.sim?.prosperidad?.pobreza, true)}</div>
      ${pr.rsh_40 != null ? `<div><span class="lbl">RSH 40% más vulnerable</span><b>${pct(pr.rsh_40)}</b><small>de los hogares inscritos · Chile ${pct(ns.prosperidad?.rsh_40)}</small>${rk((x) => x.sim?.prosperidad?.rsh_40, true)}</div>` : ""}
      <div><span class="lbl">Empresas</span><b>${compact(pr.empresas)}</b><small>${c.population && pr.empresas != null ? `${dec((pr.empresas / c.population) * 1000, 0)} por mil hab.` : ""}</small>${rk((x) => (x.sim?.prosperidad?.empresas ?? NaN) / x.population)}</div>
    </div>`
    : `<p class="muted cv-note">No hay datos de prosperidad para esta comuna.</p>`;
  return `
  <section class="cv-sec" id="cv-economy" data-sec="economy" aria-labelledby="cv-h-economy">
    <h3 id="cv-h-economy">${icon("y-gold", "💰", { size: 15 })}Economía</h3>
    ${prosperity}
    <h4 class="cv-h4">Rendimientos <span class="muted">lugar entre las comunas</span></h4>
    <div class="cv-yields">${yields}</div>
    <p class="cv-note">Rendimientos: ${esc(nat.vintage || "")}.${pr ? ` Prosperidad: ${esc(ns.vintage || "")}; el PIB por habitante es una estimación y sale inflado en comunas con muchas casas matrices.` : ""}</p>
  </section>`;
}

// --- workforce -----------------------------------------------------------------------------------------------------
// Jobs by branch from city.sim.trabajo (Censo 2024, rama CAENES), with a location quotient against all of Chile.
function workforce(m) {
  const c = m.city, ns = m.nation.sim;
  const t = c.sim?.trabajo;
  if (!t?.ramas) {
    return `
  <section class="cv-sec" id="cv-workforce" data-sec="workforce" aria-labelledby="cv-h-workforce">
    <h3 id="cv-h-workforce">${icon("y-production", "⚙️", { size: 15 })}Trabajo</h3>
    <p class="muted cv-note">No hay datos de trabajo por rama para esta comuna.</p>
  </section>`;
  }
  const tot = Object.values(t.ramas).reduce((a, v) => a + v, 0) || 1;
  const nr = ns?.trabajo?.ramas || {};
  const ntot = Object.values(nr).reduce((a, v) => a + v, 0) || 1;
  const cards = Object.entries(t.ramas).sort((a, b) => b[1] - a[1]).map(([k, v]) => {
    const share = v / tot, natShare = (nr[k] || 0) / ntot;
    const lq = natShare > 0 ? share / natShare : null;
    const ic = `i-${ns?.ramas_icono?.[k] || "other"}`;
    const label = ns?.ramas_nombre?.[k] || k;
    return `<div class="cv-bld${lq != null && lq >= 1.25 ? " spec" : ""}" title="${esc(label)}: ${int(v)} personas ocupadas (${pct(share)}; Chile ${pct(natShare)})">
      ${medallion(ic, "•", RAMA_COLOR[k] || "#3a4a5e", 17)}
      <div class="cv-bld-t"><span class="cv-bld-n">${esc(label)}</span>
        <span class="cv-bld-v">${compact(v)} <small>${pct(share, 1)}</small></span></div>
      ${lqBadge(lq)}
    </div>`;
  }).join("");
  return `
  <section class="cv-sec" id="cv-workforce" data-sec="workforce" aria-labelledby="cv-h-workforce">
    <h3 id="cv-h-workforce">${icon("y-production", "⚙️", { size: 15 })}Trabajo</h3>
    <p class="cv-lead">En qué trabajan las ${int(t.ocupados)} personas ocupadas que viven en la comuna, por rama. <span class="cv-lq hi">×N</span> compara la participación de una rama con la de Chile.</p>
    <div class="cv-blds">${cards}</div>
    <p class="cv-note">Censo 2024 (INE): personas ocupadas que viven en la comuna, por rama de actividad (CAENES).</p>
  </section>`;
}
const RAMA_COLOR = {
  comercio: "#8a6a1e", industria: "#9a5a22", construccion: "#8a5426", transporte: "#3d5f73", educacion: "#2a3f7a",
  salud: "#7a2f2f", profesionales: "#2b4f8a", finanzas: "#7a6420", administracion: "#3a5a4a", agricultura: "#4f7a2a",
  mineria: "#6a5038", hogar: "#4b4b4b",
};

// --- resources (Chile: the comuna's health sites from resources.json) ----------------------------------------------
const SITES_MAX = 40;
function resources(m) {
  const one = (s, k) => {
    const t = s.type;
    const val = resourceValue(s.item, t, compact);
    return `<button type="button" class="cv-site" data-site="${k}" title="Ir a ${esc(s.item.name)}">
      <span class="cv-med" style="--bg:${esc(t?.color || "#3a4a5e")}">${glyph(t, 16)}</span>
      <span class="cv-site-t"><b>${esc(s.item.name)}</b><small>${esc(t?.name || s.item.type)}${s.item.sistema ? ` · ${esc(s.item.sistema)}` : ""}</small>
        ${s.item.detail ? `<small class="cv-site-d">${esc(s.item.detail)}</small>` : ""}</span>
      <span class="cv-site-v">${esc(val)}<i aria-hidden="true">›</i></span>
    </button>`;
  };
  const first = m.sites.slice(0, SITES_MAX).map((s, k) => one(s, k)).join("");
  const rest = m.sites.length > SITES_MAX
    ? `<details class="cv-more"><summary>Los otros ${m.sites.length - SITES_MAX}</summary><div class="cv-sites">${
      m.sites.slice(SITES_MAX).map((s, k) => one(s, k + SITES_MAX)).join("")}</div></details>` : "";
  const summary = m.sites.length
    ? `<p class="cv-lead">${m.sites.length} lugar${m.sites.length === 1 ? "" : "es"} en el mapa. Haz clic en uno para ir allí.</p>`
    : `<p class="muted cv-note">No hay lugares de este rubro en el mapa para esta comuna.</p>`;
  return `
  <section class="cv-sec" id="cv-resources" data-sec="resources" aria-labelledby="cv-h-resources">
    <h3 id="cv-h-resources">${icon("resources", "📍", { size: 15 })}Lugares</h3>
    ${summary}
    <div class="cv-sites">${first}</div>
    ${rest}
  </section>`;
}

// --- compare -------------------------------------------------------------------------------------------------------
const COMPARE = {
  size: [
    ["Población", (c) => c.population, (v) => popShort(v)],
    ["APS", (c) => c.yields?.food ?? null, (v) => int(v)],
    ["Hosp. y clín.", (c) => c.yields?.production ?? null, (v) => int(v)],
    ["Colegios", (c) => c.yields?.science ?? null, (v) => int(v)],
  ],
  prosperity: [
    ["PIB/hab. (est.)", (c) => c.sim?.prosperidad?.pib_hab ?? null, millones],
    ["Pobreza", (c) => c.sim?.prosperidad?.pobreza ?? null, (v) => pct(v, 0)],
    ["Desempleo", (c) => c.sim?.prosperidad?.desempleo ?? null, (v) => pct(v)],
    ["Ed. superior", (c) => c.sim?.educacion?.superior ?? null, (v) => pct(v, 0)],
  ],
};

export function compareTable(m, set = "size") {
  const rows = [m.city, ...m.peers];
  const cols = COMPARE[set] || COMPARE.size;
  const max = cols.map(([, f]) => Math.max(...rows.map((c) => Math.abs(f(c) ?? 0))) || 1);
  return `<div class="cv-cmp" role="table" aria-label="${esc(m.city.name)} y comunas parecidas">
    <div class="cv-cmp-r cv-cmp-h" role="row"><span role="columnheader">Comuna</span>${cols.map(([l]) => `<span role="columnheader">${esc(l)}</span>`).join("")}</div>
    ${rows.map((c, k) => `<div class="cv-cmp-r${k === 0 ? " me" : ""}" role="row">
      <span role="cell">${k === 0 ? `<b class="cv-cmp-n">${esc(c.name)}</b>` : `<button type="button" class="cv-cmp-n" data-peer="${esc(c.id)}" title="Abrir ${esc(c.full || c.name)} en la vista de comuna">${esc(c.name)}</button>`}<small>${esc((c.states || []).join("–"))}</small></span>
      ${cols.map(([, f, fmt], j) => {
        const v = f(c);
        const col = v != null && v < 0 ? "#f08a6a" : k === 0 ? "#ecd08e" : "#8fa6bd";
        return `<span role="cell"><em>${v == null ? "–" : esc(fmt(v))}</em>${bar(v == null ? 0 : Math.abs(v) / max[j], col)}</span>`;
      }).join("")}
    </div>`).join("")}
  </div>`;
}

function compare(m) {
  return `
  <section class="cv-sec" id="cv-compare" data-sec="compare" aria-labelledby="cv-h-compare">
    <h3 id="cv-h-compare">${icon("layers", "⚖️", { size: 15 })}Comparar</h3>
    <p class="cv-lead">Las ${m.peers.length} comunas más parecidas en población. Haz clic en una para abrirla.</p>
    <div class="cv-seg" role="group" aria-label="Indicadores">
      <button type="button" data-set="size" aria-pressed="true">Tamaño y servicios</button>
      <button type="button" data-set="prosperity" aria-pressed="false">Prosperidad</button>
    </div>
    <div data-compare>${compareTable(m, "size")}</div>
  </section>`;
}

function footer(m) {
  const nat = m.nation;
  return `<div class="cv-foot">Fuentes: ${esc(nat.vintage || "")}${nat.sim?.vintage ? ` · ${esc(nat.sim.vintage)}` : ""}.
    Los puestos (#) son entre las ${m.cityList.length} comunas del mapa.
    <a href="#" data-pedia>Almanaque ›</a></div>`;
}

/**
 * Fill the dock. handlers: {onClose, onState(idx), onPeer(id), onSite(site), onSiteHover(site|null), onPedia,
 * loadData(name) → Promise<data|null>}.
 */
/**
 * Scrolls the dock to a section (its tab id, e.g. "services"). Citizens arrive later and change the
 * heights above, so the section is re-aligned as they do, for up to 4 s or until the user scrolls themselves.
 */
export function goToSection(el, id) {
  const sec = el?.querySelector(`[data-sec="${id}"]`);
  if (!sec) return false;
  const align = () => {
    const nav = el.querySelector(".cv-tabs");
    el.scrollTop = Math.max(0, sec.offsetTop - (nav?.offsetHeight || 0) - 4);
    el.onscroll?.(); // the tab spy (a scroll event is not always sent for a programmatic jump)
  };
  align();
  let ro = null;
  const stop = () => {
    ro?.disconnect();
    ro = null;
    for (const t of ["wheel", "touchstart", "keydown", "pointerdown"]) el.removeEventListener(t, stop);
  };
  for (const t of ["wheel", "touchstart", "keydown", "pointerdown"]) el.addEventListener(t, stop, { passive: true });
  if (typeof ResizeObserver === "function") {
    ro = new ResizeObserver(() => { if (sec.isConnected) align(); else stop(); });
    for (const c of el.children) ro.observe(c);
  }
  setTimeout(stop, 4000);
  return true;
}

// Chile: secciones de cada rubro (ext/rubros deja el rubro en document.body.dataset.rubro). Sin rubro, todas.
const POR_RUBRO = {
  salud: ["services", "resources"], seguridad: ["resources"], territorio: ["resources", "citizens"],
  educacion: ["services", "citizens", "compare"], prosperidad: ["economy", "workforce", "compare"],
  poblacion: ["citizens", "compare"], vida: ["citizens", "workforce"], fe: ["citizens"], riesgos: ["citizens"],
};
const CAT_RUBRO = { salud: "salud", seguridad: "seguridad", territorio: "patrimonio" };

export function render(el, m, h) {
  el.classList.add("cv-dock");
  el.style.setProperty("--sc", css(m.stateRGB));
  const rubro = document.body.dataset.rubro || "";
  const ver = POR_RUBRO[rubro] || null;
  if (CAT_RUBRO[rubro]) m = { ...m, sites: m.sites.filter((s) => (s.type?.category || "salud") === CAT_RUBRO[rubro]) };
  const parte = rubro === "salud" || rubro === "educacion" ? rubro : null;
  const sec = (id, html) => (!ver || ver.includes(id) ? html : "");
  el.innerHTML = header(m, ver) + sec("citizens", citizens(m)) + sec("services", services(m, parte)) + sec("economy", economy(m))
    + sec("workforce", workforce(m)) + sec("resources", resources(m)) + sec("compare", compare(m)) + footer(m);
  el.scrollTop = 0;

  el.querySelector("[data-close]").onclick = () => h.onClose();
  el.querySelectorAll("[data-state]").forEach((b) => (b.onclick = () => h.onState(+b.dataset.state)));
  el.querySelector("[data-pedia]").onclick = (e) => { e.preventDefault(); h.onPedia(); };

  // Sites: hover lights the hex on the map, click flies there.
  el.querySelectorAll("[data-site]").forEach((b) => {
    const s = m.sites[+b.dataset.site];
    b.onclick = () => h.onSite(s);
    b.onmouseenter = b.onfocus = () => h.onSiteHover(s);
    b.onmouseleave = b.onblur = () => h.onSiteHover(null);
  });

  // Compare: metric sets and peer links (delegated, the table is re-rendered).
  const cmp = el.querySelector("[data-compare]");
  if (cmp) el.querySelectorAll("[data-set]").forEach((b) => (b.onclick = () => {
    el.querySelectorAll("[data-set]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    cmp.innerHTML = compareTable(m, b.dataset.set);
  }));
  cmp?.addEventListener("click", (e) => {
    const b = e.target.closest("[data-peer]");
    if (b) h.onPeer(b.dataset.peer);
  });

  // Tabs scroll to their section; the active tab follows the scroll position.
  const nav = el.querySelector(".cv-tabs");
  const tabs = [...el.querySelectorAll("[data-tab]")];
  const secs = tabs.map((t) => el.querySelector(`[data-sec="${t.dataset.tab}"]`));
  tabs.forEach((t, k) => (t.onclick = () => {
    const top = secs[k].offsetTop - nav.offsetHeight - 4;
    el.scrollTo({ top, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  }));
  const spy = () => {
    const y = el.scrollTop + nav.offsetHeight + 24;
    let k = 0;
    secs.forEach((s, j) => { if (s.offsetTop <= y) k = j; });
    if (el.scrollTop + el.clientHeight >= el.scrollHeight - 4) k = secs.length - 1;
    tabs.forEach((t, j) => t.classList.toggle("on", j === k));
  };
  el.onscroll = spy;
  spy();

  // Citizens arrive with their file (loaded once, on demand).
  const czHost = el.querySelector("[data-citizens]");
  if (czHost) Promise.resolve(h.loadData?.("citizens")).then((data) => {
    if (!czHost.isConnected) return;
    czHost.innerHTML = citizensHtml(m, data ?? null);
    mountCitizens(czHost, m, data);
  }, () => { if (czHost.isConnected) czHost.innerHTML = citizensHtml(m, null); });
}
