// El Almanaque: what every number means and exactly where it comes from.
import { resolveTables } from "../terrain.js";
import { esc } from "../format.js";
import { parseHex, luminance } from "../color.js";
import { icon, glyph } from "./icon.js";

const COVER_ICON = { forest_deciduous: "l-forest", forest_evergreen: "l-forest", forest_mixed: "l-forest", cropland: "l-farmland", pasture: "l-farmland", urban: "l-developed" };
// Glyph colour that reads on a resource medallion (dark on light faces such as nuclear yellow or silver).
const inkOn = (hex) => {
  try { return /^#[0-9a-f]{6}$/i.test(hex || "") && luminance(parseHex(hex)) > 0.4 ? "#1c1710" : "#f8f0d8"; } catch { return "#f8f0d8"; }
};
const CATEGORY = { energy: "Energía", mineral: "Minerales", agri: "Agricultura", salud: "Salud", other: "Otros" };
const SCALE = { log: "logarítmica", linear: "lineal" };

export function initPedia(data) {
  const modal = document.getElementById("pedia");
  const card = modal.querySelector(".modal-card");
  const nav = document.getElementById("pedia-nav");
  const body = document.getElementById("pedia-body");
  const srcName = (id) => data.sources?.find((s) => s.id === id)?.title || id || "";
  let restoreFocus = null;

  const h2 = (ic, fb, text) => `<h2>${icon(ic, fb, { size: 24 })}<span>${esc(text)}</span></h2>`;

  const pages = {
    "Sobre este mapa": () => `
      ${h2("pedia", "📖", "Sobre este mapa")}
      <p>Este es Chile real, dibujado como un juego de estrategia. Nada es inventado: cada casilla, ciudad y número
      viene de datos públicos, listados en <i>Fuentes</i>. Creado por <b>Jorge Espinoza</b> con <b>Kira Code</b>,
      adaptado de <a href="https://karpathy.ai/usaciv/" target="_blank" rel="noopener">usaciv</a>
      de Andrej Karpathy (código original MIT).</p>
      <h4>Cómo se construye</h4>
      <p>Chile continental se proyecta (Albers equivalente) y se divide en ${data.world.grid.cols}×${data.world.grid.rows}
      hexágonos de ${data.world.grid.radius} km de radio. Cada hexágono pertenece a la región y comuna bajo su centro.
      El terreno sale del relieve dentro de cada hexágono. Quedan fuera Isla de Pascua, Juan Fernández y el Territorio Antártico.</p>
      <p>Los <b>rendimientos</b> del juego aquí son servicios: Atención primaria, Hospitales y clínicas, Urgencias, Colegios y Matrícula.</p>
      <h4>Controles</h4>
      <p>Arrastra o usa flechas / WASD para mover · rueda, +/– o doble clic para acercar · clic en una ciudad o región para abrirla ·
      / o ⌘K para buscar · L para cambiar de lente · R para mostrar u ocultar establecimientos de salud · ? para todos los atajos · Esc para cerrar.</p>
      <p>La barra de direcciones siempre tiene un enlace a lo que estás viendo (lente, selección y vista); usa <i>Compartir</i> para copiarlo
      o descargar una imagen.</p>`,
    Rendimientos: () => `
      ${h2("y-production", "⚙️", "Rendimientos")}
      <p>Los rendimientos de Civilization convertidos en servicios reales de salud y educación.</p>
      <table>${data.nation.yields.map((y) => `<tr><td class="ic" style="color:${esc(y.color)}">${glyph(y, 26)}</td><td><b style="color:${esc(y.color)}">${esc(y.label)}</b><br>${esc(y.description)}</td></tr>`).join("")}</table>`,
    Regiones: () => `
      ${h2("terrain", "🗺️", "Regiones")}
      <p>Haz clic en cualquier hexágono de tierra sin ciudad para abrir su región. Las cifras de una región son sus totales
      (${esc(data.nation.vintage)}), no la suma de sus ciudades, así que las zonas rurales también cuentan.</p>
      <p><b>Rankings</b> ("#3 de 16") comparan las 16 regiones; 1 es la mayor.</p>
      ${data.states ? "" : `<p class="muted">Estos datos no traen states.json, así que los paneles de región muestran solo nombres y ciudades.</p>`}`,
    Terreno: () => {
      const t = data.w?.tables || resolveTables(data.world.tables);
      const hasCover = Array.isArray(data.world.cover);
      const row = (x) => `<tr><td class="nm">${x.color ? `<span class="swatch" style="background:${esc(x.color)}"></span>` : ""}${
        COVER_ICON[x.key] ? icon(COVER_ICON[x.key], "", { size: 15 }) + " " : ""}<b>${esc(x.name)}</b></td><td>${esc(x.rule || "")}</td></tr>`;
      return `
      ${h2("terrain", "🗺️", "Terreno")}
      <p>Cada hexágono promedia las muestras de elevación (Terrarium/AWS) que caen dentro. El relieve sale de la elevación media
      y la rugosidad (desviación estándar) de esas muestras; el sombreado, de la diferencia de altura con los hexágonos vecinos,
      iluminado desde el noroeste.</p>
      <h4>${icon("l-forest", "🌲", { size: 16 })} Cobertura del suelo</h4>
      ${hasCover
        ? `<p>El color base de cada hexágono es su grupo de cobertura dominante (ESA WorldCover 2021): el mayor entre las muestras de tierra.
           Símbolos pequeños muestran la mezcla: los árboles crecen con la proporción de bosque, y campos, juncos, matorrales y pastos
           marcan cultivos, humedales, matorral y pradera.</p>
           <table>${t.cover.filter((x) => x.id > 0).map(row).join("")}</table>`
        : `<p class="muted">Estos datos aún no traen capa de cobertura; la tierra se colorea por elevación.</p>`}
      <h4>Relieve</h4>
      <table>${t.relief.map(row).join("")}</table>
      <h4>${icon("r-hydro", "💧", { size: 16 })} Agua</h4>
      <table>${t.water.filter((x) => x.id > 0).map(row).join("")}</table>
      <h4>Fuera de las fronteras</h4>
      <p class="muted">El territorio extranjero (Perú, Bolivia y Argentina) se dibuja bajo una niebla suave: se muestra como
      contexto y no se mapea en detalle.</p>`;
    },
    Lentes: () => `
      ${h2("layers", "▤", "Lentes")}
      <p>Los lentes recolorean el mapa según una medida, construida con datos comunales (${esc(data.lenses.vintage)}). Cada hexágono
      se muestrea en 7 puntos; una comuna que cubre algunos de ellos cubre esa proporción del hexágono. Las comunas pequeñas y densas
      que ninguna muestra toca se suman al hexágono que contiene su centro.</p>
      <p>La leyenda muestra cuántos hexágonos caen en cada valor. Pasa o arrastra sobre ella para ver solo ese rango en el mapa.</p>
      ${(data.lenses.groups || [{ id: null, name: "" }]).map((g) => {
        const ls = data.lenses.lenses.filter((l) => !g.id || l.group === g.id);
        if (!ls.length) return "";
        return `${g.name ? `<h3 class="grp">${icon(`g-${g.id}`, "", { size: 16 })} ${esc(g.name)}</h3>` : ""}${ls.map((l) => `
          <div class="lens-entry"><div class="le-ic">${glyph(l, 26)}</div><div>
          <h4>${esc(l.name)}</h4><p>${esc(l.description)}<br>
          <i class="le-ramp" style="background:linear-gradient(90deg, ${(l.ramp || []).map(esc).join(",")})"></i>
          <span class="muted">Escala: ${esc(SCALE[l.scale] || l.scale)}, ${l.domain[0].toLocaleString("es-CL")}–${l.domain[1].toLocaleString("es-CL")} ${esc(l.unit)}${
            l.higher_is === "good" ? " · más alto es mejor" : l.higher_is === "bad" ? " · más alto es peor" : ""}${l.source ? " · " + esc(srcName(l.source)) : ""}</span></p></div></div>`).join("")}`;
      }).join("")}`,
    Salud: () => {
      const r = data.resources;
      if (!r?.types?.length) return `${h2("resources", "⛏️", "Salud")}<p class="muted">Estos datos no traen capa de establecimientos de salud.</p>`;
      const count = new Map();
      for (const it of r.items || []) count.set(it.type, (count.get(it.type) || 0) + 1);
      const cats = [...new Set(r.types.map((t) => t.category || "other"))];
      return `
      ${h2("resources", "⛏️", "Salud")}
      <p>Los establecimientos de salud (DEIS-MINSAL) se marcan en las casillas donde están. Al alejar, cada hexágono muestra
      su establecimiento de mayor rango; acerca para ver más. Presiona <b>R</b> para mostrarlos u ocultarlos.</p>
      ${cats.map((c) => `<h4>${esc(CATEGORY[c] || c)}</h4><table class="res-table">
        <tr><th></th><th>Tipo</th><th>Qué cuenta</th><th>Sitios</th></tr>
        ${r.types.filter((t) => (t.category || "other") === c).map((t) => `<tr>
          <td class="ic"><span class="res-ic" style="background:${esc(t.color || "#24384f")};color:${inkOn(t.color)}">${glyph(t, 20)}</span></td>
          <td class="nm"><b>${esc(t.name)}</b>${t.unit ? `<br><span class="muted">valor en ${esc(t.unit)}</span>` : ""}</td>
          <td>${esc(t.description || "")}<br><span class="muted">Fuente: ${esc(srcName(t.source))}</span></td>
          <td class="num">${count.get(t.id) || 0}</td></tr>`).join("")}</table>`).join("")}`;
    },
    Fuentes: () => `
      ${h2("pedia", "📖", "Fuentes")}
      <p>DEIS-MINSAL (establecimientos de salud, corte 25-11-2026) · Mineduc (Directorio 2026) · INE (Censo 2024) ·
      BCN (límites comunales) · ESA WorldCover 2021 (cobertura del suelo) · Terrarium/AWS (relieve) ·
      Natural Earth (rutas, ríos, puertos, aeropuertos).</p>
      ${data.sources.map((s) => `
        <h4>${esc(s.title)}</h4>
        <p>${esc(s.description)}<br>
        <span class="muted">${esc(s.publisher)} · ${esc(s.license)}${s.vintage ? " · " + esc(s.vintage) : ""} ·
        <a href="${esc(s.homepage)}" target="_blank" rel="noopener">sitio web</a></span></p>
        <table>${(s.files || []).map((f) => `<tr><td><code>${esc(f.url)}</code></td><td class="muted" style="white-space:nowrap">${esc((f.retrieved || "").slice(0, 10))}<br>${((f.bytes || 0) / 1e6).toFixed(1).replace(".", ",")} MB</td></tr>`).join("")}</table>`).join("")}`,
  };

  const show = (name) => {
    if (!pages[name]) name = "Sobre este mapa";
    body.innerHTML = pages[name]();
    body.scrollTop = 0;
    nav.querySelectorAll("button").forEach((b) => {
      const on = b.dataset.page === name;
      b.classList.toggle("active", on);
      b.setAttribute("aria-current", on ? "page" : "false");
    });
  };
  nav.innerHTML = `<div class="hd">Almanaque</div>` + Object.keys(pages).map((p) => `<button data-page="${esc(p)}">${esc(p)}</button>`).join("");
  nav.onclick = (e) => {
    const b = e.target.closest("button[data-page]");
    if (b) show(b.dataset.page);
  };
  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restoreFocus && document.contains(restoreFocus)) restoreFocus.focus();
    restoreFocus = null;
  };
  modal.onclick = (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  };
  // Keep Tab inside the dialog.
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    const f = [...card.querySelectorAll("button, a[href], [tabindex]:not([tabindex='-1'])")].filter((x) => x.offsetParent);
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });

  return {
    open(page = "Sobre este mapa") {
      if (modal.hidden) restoreFocus = document.activeElement;
      show(page);
      modal.hidden = false;
      (nav.querySelector("button.active") || card.querySelector("[data-close]"))?.focus();
    },
    close,
    get isOpen() {
      return !modal.hidden;
    },
  };
}
