import { css } from "../color.js";
import { esc } from "../format.js";
import { isCapital } from "../world.js";
import { yieldGrid, saludRows, educacionRows, poblacionRows, camasRows, popLine, growthSpan, showPanel, hidePanel,
  SIM_SELLO, prosperidadRows, trabajoRows, educacionSimRows, vidaRows, feRows, riesgosRows, barList } from "./infoPanel.js";

/**
 * ctx: {w, nation, onClose, onPedia, onState(stateIndex)}
 */
export function openCityPanel(city, ctx) {
  const { w, nation } = ctx;
  const n = nation.nation;
  const owner = city.cell != null ? w.raw.owner[city.cell] : -1;
  const col = css(w.stateColor[owner] || [190, 190, 190]);

  // The city's states as links to their state panels.
  const states = (city.states || [])
    .map((abbr) => ({ abbr, i: w.raw.states.findIndex((s) => s.abbr === abbr) }))
    .map(({ abbr, i }) => (i >= 0 && ctx.onState
      ? `<button class="chip" data-state="${i}" title="Abrir ${esc(w.raw.states[i].name)}">${esc(abbr)}</button>`
      : `<span class="chip">${esc(abbr)}</span>`))
    .join("");

  const growth = growthSpan(city, n);

  showPanel({
    kind: "city",
    stripe: col,
    title: city.name,
    titleHtml: `${isCapital(city) ? `<span class="cap" title="Capital nacional">★</span> ` : ""}${esc(city.name)}`,
    sub: `${esc(city.full || "")}${(city.servicios_salud || []).length ? `<div>${esc(city.servicios_salud.join(" / "))}</div>` : ""}${states ? `<div class="chips">${states}</div>` : ""}`,
    headExtra: popLine(city.sim ? { ...city, employed: city.sim.trabajo.ocupados } : city, growth),
    sections: porRubro(city.sim && city.sim_real ? [
      { title: "Rendimientos", html: `<div class="yield-grid">${yieldGrid(nation, city.yields)}</div>` },
      { title: "Bienestar y vivienda", html: prosperidadRows(city, nation.sim || {}) },
      { title: "Dónde trabaja la gente", html: trabajoRows(city, nation.sim || {}) },
      { title: "Población", html: poblacionRows(city, n) },
      { title: "Salud", html: saludRows(city, n) },
      { title: "Camas de hospitales públicos", html: camasRows(city, n, nation.camas_nombres) },
      { title: "Educación", html: educacionRows(city, n) + educacionSimRows(city, nation.sim || {}) },
      { title: "Seguridad", html: seguridadRows(city) },
      { title: "Vida diaria", html: vidaRows(city, nation.sim || {}) },
      { title: "Fe", html: feRows(city, nation.sim || {}) },
      { title: "Riesgos", html: riesgosRows(city) },
    ] : city.sim ? [
      // mismo orden que usaciv: rendimientos → bienestar y vivienda → dónde trabaja la gente; el resto, plegado
      { title: "Rendimientos", html: `<div class="yield-grid">${yieldGrid(nation, city.yields)}</div>` },
      { title: `Bienestar y vivienda`, html: prosperidadRows(city, nation.sim || {}) },
      { title: `Dónde trabaja la gente`, html: trabajoRows(city, nation.sim || {}) },
      // el resto de los segmentos, como secciones normales (mismo título y estilo que usaciv)
      { title: "Población", html: poblacionRows(city, n) },
      { title: "Salud", html: saludRows(city, n) },
      { title: "Camas de hospitales públicos", html: camasRows(city, n, nation.camas_nombres) },
      { title: "Educación", html: educacionRows(city, n) + educacionSimRows(city, nation.sim || {}) },
      { title: "Vida diaria", html: vidaRows(city, nation.sim || {}) },
      { title: "Fe", html: feRows(city, nation.sim || {}) },
      { title: "Riesgos", html: riesgosRows(city) },
    ] : [
      { title: "Rendimientos", html: `<div class="yield-grid">${yieldGrid(nation, city.yields)}</div>` },
      city.sim && { title: `Prosperidad ${SIM_SELLO}`, html: prosperidadRows(city, nation.sim || {}) },
      city.sim && { title: `Dónde trabaja la gente ${SIM_SELLO}`, html: trabajoRows(city, nation.sim || {}) },
      { title: "Población", html: poblacionRows(city, n) },
      { title: "Salud", html: saludRows(city, n) },
      { title: "Camas de hospitales públicos", html: camasRows(city, n, nation.camas_nombres) },
      { title: "Educación", html: educacionRows(city, n) + (city.sim ? `<h4 class="sim-sub">Escolaridad ${SIM_SELLO}</h4>` + educacionSimRows(city, nation.sim || {}) : "") },
      city.sim && { title: `Vida diaria ${SIM_SELLO}`, html: vidaRows(city, nation.sim || {}) },
      city.sim && { title: `Fe ${SIM_SELLO}`, html: feRows(city, nation.sim || {}) },
      city.sim && { title: `Riesgos ${SIM_SELLO}`, html: riesgosRows(city) },
      (city.counties || []).length > 1 && { title: "Comunas", html: `<p class="muted">${esc(city.counties.map((g) => w.raw.counties.find((c) => c.geoid === g)?.name || g).join(", "))}</p>` },
    ]),
    foot: city.sim_real ? `Fuentes: ${esc(nation.vintage)} · ${esc(nation.sim?.vintage || "")}.` : `${city.sim ? `${SIM_SELLO} Bienestar, trabajo, vida diaria, fe y riesgos son datos inventados para ver cómo se mostrarían. ` : ""}Fuentes: ${esc(nation.vintage)}.`,
    onClose: ctx.onClose,
    onPedia: ctx.onPedia,
    wire(panel) {
      panel.querySelectorAll("[data-state]").forEach((b) => (b.onclick = () => ctx.onState(+b.dataset.state)));
      // filas de salud: encienden ese tipo de establecimiento de la comuna en el mapa (ext/rubros escucha)
      panel.querySelectorAll("[data-tipo]").forEach((b) => {
        const go = () => window.dispatchEvent(new CustomEvent("chile:tipo", { detail: { tipo: b.dataset.tipo, comuna: city.id } }));
        b.onclick = go;
        b.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } };
      });
      // filas de camas: laten los hospitales de la comuna que tienen ese tipo de cama y se listan bajo la fila
      panel.querySelectorAll("[data-cama]").forEach((b) => {
        const go = () => {
          const k = b.dataset.cama;
          const abierta = b.nextElementSibling?.classList.contains("cama-lista");
          panel.querySelectorAll(".cama-lista").forEach((l) => l.remove());
          if (abierta) return;
          const hs = ((window.chileRecursos?.() || window.__app?.data?.resources)?.items || [])
            .filter((it) => +it.cbsa === +city.id && it.camas?.[k] > 0)
            .sort((a, z) => z.camas[k] - a.camas[k]);
          const l = document.createElement("div");
          l.className = "cama-lista";
          l.innerHTML = hs.length ? hs.map((h) => `<div><span>${esc(h.name)}</span><b>${Math.round(h.camas[k]).toLocaleString("es-CL")}</b></div>`).join("")
            : `<div class="muted">Sin hospitales con camas de este tipo.</div>`;
          b.after(l);
          window.dispatchEvent(new CustomEvent("chile:tipo", { detail: { cama: k, comuna: city.id } }));
        };
        b.onclick = go;
        b.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } };
      });
    },
  });
}

// Chile: unidades de seguridad de la comuna (chile/seguridad.py), contadas desde los íconos del mapa; cada fila las enciende.
const SEG = [["carabineros", "g-carabineros", "🚓", "Cuarteles de Carabineros", "#2d6a2d"], ["pdi", "g-pdi", "🕵️", "Unidades de la PDI", "#1f3f7a"],
  ["bomberos", "g-bomberos", "🚒", "Compañías de Bomberos", "#c1121f"], ["militar", "g-militar", "🎖️", "Unidades de Defensa", "#5a5a32"]];
function seguridadRows(city) {
  const items = ((window.chileRecursos?.() || window.__app?.data?.resources)?.items || []).filter((it) => +it.cbsa === +city.id);
  const n = (t) => items.filter((it) => it.type === t).length;
  const per = (k) => (city.population ? ` · ${(n(k) / city.population * 1e5).toLocaleString("es-CL", { maximumFractionDigits: 1 })} por 100 mil hab.` : "");
  return barList(SEG.map(([k, ic, fb, label, color]) => ({ ic, fb, label, v: n(k), color, tipo: n(k) ? k : null, txt: `${n(k)}` })))
    + `<p class="muted" style="margin-top:6px">Carabineros${per("carabineros")}. Bomberos${per("bomberos")}. PDI: capa anterior a 2018. Defensa: OpenStreetMap (no hay listado oficial abierto).</p>`;
}

// Chile: con un rubro elegido (ext/rubros), solo sus secciones; Rendimientos y Comunas quedan siempre.
const RUBRO_DE = [
  ["Bienestar", "prosperidad"], ["Prosperidad", "prosperidad"], ["Dónde trabaja", "prosperidad"], ["Población", "poblacion"],
  ["Salud", "salud"], ["Camas", "salud"], ["Seguridad", "seguridad"], ["Educación", "educacion"], ["Vida diaria", "vida"], ["Fe", "fe"], ["Riesgos", "riesgos"],
];
function porRubro(sections) {
  const r = document.body.dataset.rubro;
  if (!r) return sections;
  return sections.filter((s) => {
    if (!s) return false;
    const k = RUBRO_DE.find(([pre]) => s.title.startsWith(pre));
    return !k || k[1] === r;
  });
}

export const closeCityPanel = hidePanel;
