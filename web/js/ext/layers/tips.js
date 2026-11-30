// Hover tooltips for the map-art layers (HTML strings; every data value is escaped). Each says where the number comes
// from and the caveat that matters for it (FAF values are model estimates; bases have no published headcount; the
// trade arc is a drawing aid; curated landmarks are an editorial pick).
import { esc, compact, int, pct } from "../../format.js";
import { FORT_KINDS, fortKind, WONDER_KINDS } from "../../render/art/sites.js";
import { MODE_STYLE } from "../../render/art/improvements.js";

const muted = (s) => `<span class="muted">${s}</span>`;
const num = (n, d = 1) => (n == null || !Number.isFinite(n) ? "–" : compact(n));
const sign = (x) => (x > 0 ? "+" : x < 0 ? "−" : "±");

function usd(n) {
  if (n == null || !Number.isFinite(n)) return "–";
  const a = Math.abs(n);
  if (a >= 1e12) return `$${(n / 1e12).toFixed(2).replace(".", ",")} billones`;
  if (a >= 1e9) return `$${(n / 1e9).toFixed(a >= 1e10 ? 1 : 2).replace(".", ",")} mil millones`;
  if (a >= 1e6) return `$${(n / 1e6).toFixed(1).replace(".", ",")} millones`;
  return `$${int(n)}`;
}

const HUB_NAME = { L: "Aeropuerto principal", M: "Aeropuerto mediano", S: "Aeródromo", N: "Aeródromo" };
const PORT_TYPE = { coastal: "Puerto marítimo", great_lakes: "Puerto lacustre", inland: "Puerto fluvial" };

export const tips = {
  port(p, m) {
    const yr = p.year ?? "";
    const lines = [
      `<b>${esc(p.name)}</b> ${muted(`${esc(PORT_TYPE[p.type] || "Puerto")}, ${esc(p.state || "")}`)}`,
    ];
    if (p.tons != null) lines.push(`#${esc(p.rank)} por tonelaje · <b>${num(p.tons)}</b> toneladas (${esc(yr)})`);
    if (p.foreign != null || p.domestic != null) lines.push(`Exterior ${num(p.foreign)} · nacional ${num(p.domestic)}`);
    if (p.imports != null || p.exports != null) lines.push(`Importaciones ${num(p.imports)} · exportaciones ${num(p.exports)}`);
    lines.push(muted("Puertos de Natural Earth; ubicados en el centro del área portuaria."));
    return lines.join("<br>");
  },
  airport(a) {
    const lines = [`<b>${esc(a.id)} · ${esc(a.name)}</b> ${muted(esc([a.city, a.state].filter(Boolean).join(", ")))}`];
    lines.push(a.hub ? esc(HUB_NAME[a.hub] || a.hub) : "Aeropuerto de carga (no es de pasajeros principal)");
    if (a.enplanements != null) {
      let ch = "";
      if (a.enplanements_prev > 0) {
        const r = a.enplanements / a.enplanements_prev - 1;
        ch = ` (${sign(r)}${Math.abs(r * 100).toFixed(1).replace(".", ",")}% vs. ${a.year - 1})`;
      }
      lines.push(`<b>${num(a.enplanements)}</b> embarques en ${esc(a.year)}${ch}`);
    }
    if (a.cargo_lbs != null) lines.push(`Carga aterrizada ${num(a.cargo_lbs)} lb`);
    lines.push(muted("Aeropuertos de Natural Earth."));
    return lines.join("<br>");
  },
  fort(f, m) {
    const comp = m.data.military?.components?.find((c) => c.id === f.component);
    const name = comp?.name || FORT_KINDS[fortKind(f.component)]?.name || "Sitio de defensa";
    const tier = { major: "Instalación mayor", base: "Base", site: "Sitio" }[f.tier] || "";
    const status = { act: "", semi: " · semiactiva", care: " · en mantención" }[f.status] ?? "";
    const lines = [
      `<b>${esc(f.name)}</b> ${muted(esc(f.state || ""))}`,
      `${esc(name)}${f.joint ? " · base conjunta" : ""} · ${esc(tier)}${esc(status)}`,
    ];
    if (f.area_km2 != null) lines.push(`Superficie ${int(f.area_km2)} km²`);
    lines.push(muted("Tamaño según superficie: no se publica dotación por base."));
    return lines.join("<br>");
  },
  range(r, m) {
    const comp = m.data.military?.components?.find((c) => c.id === r.component);
    return [
      `<b>${esc(r.name)}</b> ${muted(esc(r.state || ""))}`,
      `Terreno restringido · ${esc(comp?.name || "")} · ${int(r.area_km2)} km²`,
      muted("Uno de los terrenos restringidos más grandes, dibujado en los hexágonos que cubre."),
    ].join("<br>");
  },
  wonder(x, m) {
    const k = WONDER_KINDS[x.kind]?.name || "Maravilla";
    const rule = m.data.wonders?.rules?.find((r) => r.id === x.rule);
    const mt = x.metrics || {};
    const lines = [`<b>${esc(x.name)}</b> ${muted(esc([x.state].filter(Boolean).join("")))}`];
    if (x.kind === "university") {
      lines.push(`${esc(k)} · #${esc(x.rank)} por gasto en investigación`);
      if (mt.rd_usd != null) lines.push(`I+D ${usd(mt.rd_usd)} (${esc(mt.year)})${mt.federal_usd != null ? `, ${pct(mt.federal_usd / mt.rd_usd, 0)} público` : ""}`);
      if (mt.enrollment != null) lines.push(`${int(mt.enrollment)} estudiantes (${esc(mt.enrollment_year)})`);
    } else if (x.curated) {
      lines.push(`${esc(k)} · selección editorial (no ordenada por datos)`);
      if (mt.visits != null) lines.push(`${num(mt.visits)} visitas (${esc(mt.year)})`);
      if (mt.designated) lines.push(`Monumento histórico desde ${esc(mt.designated)}`);
    } else {
      lines.push(`${esc(k)} · #${esc(x.rank)} por visitas${mt.unit_type ? ` entre ${esc(mt.unit_type === "National Park" ? "parques nacionales" : "otras áreas protegidas")}` : ""}`);
      if (mt.visits != null) lines.push(`<b>${num(mt.visits)}</b> visitas (${esc(mt.year)})${mt.visits_of ? ` ${muted(`(${esc(mt.visits_of)})`)}` : ""}`);
      if (mt.area_km2 != null) lines.push(`${int(mt.area_km2)} km²`);
    }
    if (rule?.text) lines.push(muted(esc(rule.text)));
    return lines.join("<br>");
  },
  route(rt, m) {
    const r = rt.route;
    const t = m.data.trade || {};
    const a = rt.a?.short || rt.a?.name || r.a, b = rt.b?.short || rt.b?.name || r.b;
    // Chile (chile/flujos.py): personas, carga marítima y vuelos nacionales
    if (r.kind) {
      const n = (x) => Math.round(x).toLocaleString("es-CL");
      const head = `<b>${esc(a)} ⇄ ${esc(b)}</b> ${muted(`#${esc(r.rank)} ${r.kind === "personas" ? "entre comunas" : r.kind === "maritima" ? "ruta marítima" : "ruta aérea"}`)}`;
      const body = r.kind === "personas" ? `<b>${n(r.personas)}</b> personas viajan a trabajar entre estas comunas (ambos sentidos, Censo 2024)`
        : r.kind === "maritima" ? `<b>${n(r.toneladas)}</b> toneladas de cabotaje al año (DIRECTEMAR 2025) · ${esc(t.commodities?.[r.top_commodity] || "")}`
        : `<b>${n(r.pasajeros)}</b> pasajeros y ${n(r.toneladas)} t de carga en 12 meses (JAC)`;
      return [head, body, muted(esc(t.path_note || ""))].join("<br>");
    }
    const modes = Object.entries(r.modes || {}).filter(([, v]) => v >= 0.05).sort((p, q) => q[1] - p[1])
      .map(([k, v]) => `${esc(MODE_STYLE[k]?.label || k)} ${Math.round(v * 100)}%`).join(" · ");
    const com = t.commodities?.[r.top_commodity];
    const lines = [
      `<b>${esc(a)} ⇄ ${esc(b)}</b> ${muted(`ruta comercial #${esc(r.rank)}`)}`,
      `<b>${usd(r.value_musd * 1e6)}</b> de carga al año, ${num(r.tons_k * 1e3)} toneladas (estimación ${esc(t.year ?? "")})`,
    ];
    if (modes) lines.push(modes);
    if (com) lines.push(`Producto principal: ${esc(com)}`);
    lines.push(muted("Ambos sentidos sumados. Se dibuja como arco entre la ciudad más grande de cada zona: indica origen y destino, no la ruta."));
    return lines.join("<br>");
  },
};
