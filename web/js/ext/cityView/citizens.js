// City View "Citizens" rows: the comuna's people as rows of small figures (citizens.json; Chile: Censo 2024 counts for every
// comuna, compared with all of Chile).
//
//   citizensHtml(m, data) → HTML      the rows (placeholders for the figure canvases)
//   mountCitizens(host, m, data)       paints the figures and wires the hover / focus read-out
//
// Each row: N figures (workforce 20, ages 10, commute 10 from the file; education and origins 10, rounded here with
// the same largest-remainder method), a caption ("cada figura ≈ 3,9 mil ocupados"), a read-out line that a hovered or
// focused figure fills ("1 de cada 6 ocupados en Providencia es profesional o científico (RM: 1 de cada 9)"), and a
// thin RM bar for comparison. A row the file leaves out is said so, never drawn as zeros. The category keys are
// usaciv's (figures.js draws by key); only the words are Chilean (commute: carpool = otro, other = bicicleta).
import { esc, int, pct } from "../../format.js";
import { compact } from "./fmt.js";
import { CATEGORY_COLOR, figureCanvas, loadPainter } from "./figures.js";

const ROWS = [
  { id: "workforce", title: "Trabajo", sub: "por oficio", noun: ["ocupado", "ocupados"], n: null },
  { id: "age", title: "Generaciones", sub: "por edad", noun: ["habitante", "habitantes"], n: null },
  { id: "commute", title: "Traslado", sub: "cómo van al trabajo", noun: ["ocupado", "ocupados"], n: null },
  { id: "education", title: "Educación", sub: "adultos de 25 años o más", noun: ["adulto", "adultos de 25+"], n: 10 },
  { id: "nativity", title: "Orígenes", sub: "dónde nacieron", noun: ["habitante", "habitantes"], n: 10 },
];

// [singular verb phrase, plural verb phrase] per category, for "1 de cada 7 ocupados en X es …" / "7 de cada 10 … son …".
const PHRASE = {
  workforce: {
    executive: ["es directivo o gerente", "son directivos o gerentes"],
    engineer: ["es profesional o científico", "son profesionales o científicos"],
    scholar: ["trabaja en docencia, arte o comunicaciones", "trabajan en docencia, arte o comunicaciones"],
    healer: ["trabaja en salud", "trabajan en salud"],
    service: ["trabaja en servicios (alimentación, aseo, cuidado o seguridad)", "trabajan en servicios (alimentación, aseo, cuidado o seguridad)"],
    clerk: ["trabaja en comercio o en una oficina", "trabajan en comercio u oficinas"],
    farmer: ["trabaja en agricultura, pesca o forestal", "trabajan en agricultura, pesca o forestal"],
    builder: ["construye, instala o repara", "construyen, instalan o reparan"],
    maker: ["es operario o trabaja en transporte o bodega", "son operarios o trabajan en transporte o bodegas"],
  },
  age: {
    child: ["es niño o niña (menor de 15)", "son niños (menores de 15)"],
    young: ["es joven (15–34)", "son jóvenes (15–34)"],
    midlife: ["es adulto (35–64)", "son adultos (35–64)"],
    elder: ["tiene 65 años o más", "tienen 65 años o más"],
  },
  commute: {
    drove_alone: ["va al trabajo en auto", "van al trabajo en auto"],
    carpool: ["va en colectivo, taxi, moto u otro medio", "van en colectivo, taxi, moto u otro medio"],
    transit: ["va en micro o metro", "van en micro o metro"],
    walk: ["va a pie", "van a pie"],
    other: ["va en bicicleta", "van en bicicleta"],
    home: ["trabaja desde la casa", "trabajan desde la casa"],
  },
  education: {
    less_than_hs: ["llegó a lo más a educación básica", "llegaron a lo más a educación básica"],
    high_school: ["terminó o cursó la media, sin estudios superiores", "terminaron o cursaron la media, sin estudios superiores"],
    some_college: ["tiene educación técnica superior", "tienen educación técnica superior"],
    bachelors: ["tiene educación universitaria", "tienen educación universitaria"],
  },
  nativity: {
    born_in_state: ["nació en Chile", "nacieron en Chile"],
    foreign_born: ["nació en el extranjero", "nacieron en el extranjero"],
  },
};

// Short legend labels (the file's labels are long).
const SHORT = {
  workforce: { executive: "Directivos", engineer: "Profesionales", scholar: "Docencia y arte", healer: "Salud", service: "Servicios",
    clerk: "Comercio y oficina", farmer: "Agricultura", builder: "Construcción", maker: "Operarios y transporte" },
  age: { child: "0–14", young: "15–34", midlife: "35–64", elder: "65+" },
  commute: { drove_alone: "Auto", carpool: "Otro", transit: "Micro y metro", walk: "A pie", other: "Bicicleta", home: "Desde casa" },
  education: { less_than_hs: "Básica", high_school: "Media", some_college: "Técnica", bachelors: "Universitaria" },
  nativity: { born_in_state: "Chile", foreign_born: "Extranjero" },
};

/** Largest-remainder rounding of counts into n figures (the pipeline's method, for rows without figures). */
export function largestRemainder(counts, keys, n) {
  const tot = keys.reduce((a, k) => a + (counts[k] || 0), 0);
  if (!(tot > 0)) return null;
  const raw = keys.map((k) => ((counts[k] || 0) / tot) * n);
  const out = raw.map(Math.floor);
  let left = n - out.reduce((a, v) => a + v, 0);
  const order = raw.map((v, j) => [v - Math.floor(v), j]).sort((a, b) => b[0] - a[0] || a[1] - b[1]);
  for (let k = 0; k < left; k++) out[order[k][1]]++;
  return Object.fromEntries(keys.map((k, j) => [k, out[j]]));
}

/** "1 de cada 7", "3 de cada 10", "menos de 1 de cada 1.000". */
export function oneIn(share) {
  if (share == null || !Number.isFinite(share)) return null;
  if (share <= 0) return { text: "ninguno", plural: false };
  if (share < 0.001) return { text: "menos de 1 de cada 1.000", plural: false };
  if (share >= 0.3) {
    const k = Math.round(share * 10);
    return k >= 10 ? { text: "casi todos los", plural: true } : { text: `${k} de cada 10`, plural: k !== 1 };
  }
  const n = Math.round(1 / share);
  return { text: `1 de cada ${int(n)}`, plural: false };
}

const dec1 = (v) => v.toFixed(1).replace(".", ",");

function sentence(rowId, key, share, natShare, cityName, noun) {
  const a = oneIn(share);
  if (!a) return "";
  const ph = PHRASE[rowId]?.[key] || ["está en este grupo", "están en este grupo"];
  const us = oneIn(natShare);
  const lead = a.text.charAt(0).toUpperCase() + a.text.slice(1);
  return `${lead} ${noun[1]} en ${cityName} ${a.plural ? ph[1] : ph[0]}${us ? ` (Chile: ${us.text})` : ""}`;
}

function rowModel(rowDef, row, nat, groups, figuresN) {
  const keys = (groups[rowDef.id] || []).map((g) => g.key);
  const n = figuresN[rowDef.id] ?? rowDef.n ?? 10;
  const figs = row.figures || largestRemainder(row.counts || {}, keys, n);
  const natFigs = nat?.figures || (nat ? largestRemainder(nat.counts || {}, keys, n) : null);
  return { keys, n, figs, natFigs };
}

// Specialists by row/key from the file (ratios from unrounded shares).
function specMap(city) {
  const m = new Map();
  for (const s of city?.specialists || []) m.set(`${s.row}|${s.key}`, s);
  return m;
}

/** The Citizens rows. data = citizens.json (or null / undefined while loading). */
export function citizensHtml(m, data) {
  const c = m.city;
  if (data === undefined) return `<p class="muted cv-note">Cargando a los habitantes…</p>`;
  if (!data || !data.cities) return `<p class="muted cv-note">Las filas de habitantes no están disponibles.</p>`;
  const row0 = data.cities[c.id];
  if (!row0) {
    return `<p class="muted cv-note">No hay conteos del Censo para ${esc(c.name)}.</p>`;
  }
  const nat = data.national || {};
  const groups = data.groups || {};
  const specs = specMap(row0);
  const label = Object.fromEntries(Object.entries(groups).map(([r, gs]) => [r, Object.fromEntries(gs.map((g) => [g.key, g.label]))]));

  // Headline: median age, degrees, foreign-born, and the "great person" call-out (the strongest specialist).
  const med = row0.age?.median, usMed = nat.age?.median;
  const ba = row0.education?.bachelors_plus, usBa = nat.education?.bachelors_plus;
  const fb = row0.nativity?.foreign_born ?? row0.nativity?.shares?.foreign_born;
  const usFb = nat.nativity?.foreign_born ?? nat.nativity?.shares?.foreign_born;
  const chip = (v, us, fmt, lbl, tip) => (v == null ? "" : `<div class="cv-cz-chip" title="${esc(tip)}"><b>${fmt(v)}</b><span>${esc(lbl)}</span>${us != null ? `<small>Chile ${fmt(us)}</small>` : ""}</div>`);
  const top = (row0.specialists || []).find((s) => s.ratio >= (data.rule?.specialist_high ?? 1.5));
  const topRow = ROWS.find((r) => r.id === top?.row);
  const great = top && topRow ? `<div class="cv-great" style="--fc:${esc(CATEGORY_COLOR[top.row]?.[top.key] || "#c9a45c")}">
      <span class="cv-great-fig" data-great="${esc(top.row)}|${esc(top.key)}" aria-hidden="true"></span>
      <div><small>Habitantes destacados</small><b>${esc(label[top.row]?.[top.key] || top.key)}</b>
      <span>${pct(top.share, 1)} de los ${esc(topRow.noun[1])} aquí, ${pct(top.national, 1)} en Chile: ${top.ratio.toFixed(1).replace(".", ",")}× la participación de Chile.</span></div></div>` : "";

  const rows = ROWS.map((rd) => {
    const row = row0[rd.id];
    const head = `<div class="cv-cz-h"><b>${esc(rd.title)}</b><span>${esc(rd.sub)}</span></div>`;
    if (!row) {
      return `<div class="cv-cz-row missing" data-row="${rd.id}">${head}
        <p class="muted cv-note">No hay datos de esta fila para ${esc(c.name)}, así que se omite.</p></div>`;
    }
    const { keys, n, figs, natFigs } = rowModel(rd, row, nat[rd.id], groups, data.figures || {});
    if (!figs) return `<div class="cv-cz-row missing" data-row="${rd.id}">${head}<p class="muted cv-note">Sin conteos para esta fila.</p></div>`;
    const per = row.total / n;
    const cells = [];
    for (const k of keys) {
      for (let j = 0; j < (figs[k] || 0); j++) {
        const sp = specs.get(`${rd.id}|${k}`);
        const mark = sp ? (sp.ratio >= 1 ? "up" : "down") : "";
        // One tab stop per category (its first figure), not one per figure.
        cells.push(`<span class="cv-fig${mark ? ` ${mark}` : ""}" tabindex="${j ? -1 : 0}" role="img" data-k="${esc(k)}" aria-label="${esc(label[rd.id]?.[k] || k)}"></span>`);
      }
    }
    // Legend: every category, with its share, the RM share and a chevron for specialists. Categories that
    // round to no figure are still listed (greyed), so nothing silently disappears.
    const legend = keys.map((k) => {
      const sh = row.shares?.[k], us = nat[rd.id]?.shares?.[k];
      const sp = specs.get(`${rd.id}|${k}`);
      const chev = sp ? `<em class="${sp.ratio >= 1 ? "up" : "down"}" title="${sp.ratio.toFixed(1).replace(".", ",")}× la participación de Chile">${sp.ratio >= 1 ? "▲" : "▼"}</em>` : "";
      return `<span class="cv-cz-k${figs[k] ? "" : " zero"}" data-k="${esc(k)}" title="${esc(label[rd.id]?.[k] || k)}: ${sh != null ? pct(sh, 1) : "–"}${us != null ? ` (Chile ${pct(us, 1)})` : ""}${figs[k] ? "" : ". No alcanza a una figura."}"><i style="background:${esc(CATEGORY_COLOR[rd.id]?.[k] || "#888")}"></i>${esc(SHORT[rd.id]?.[k] || k)} <small>${sh != null ? pct(sh, 0) : "–"}</small>${chev}</span>`;
    }).join("");
    // RM comparison bar (shares), aligned with the figures' order.
    const usBar = nat[rd.id]?.shares ? `<div class="cv-cz-us" title="Mezcla de Chile, mismo orden"><span>Chile</span><div>${keys.map((k) => {
      const s = nat[rd.id].shares[k] || 0;
      return s > 0 ? `<i style="flex:${s};background:${esc(CATEGORY_COLOR[rd.id]?.[k] || "#888")}" title="${esc(SHORT[rd.id]?.[k] || k)}: ${pct(s, 1)} en Chile"></i>` : "";
    }).join("")}</div></div>` : "";
    const cap = `Cada figura ≈ ${compact(per)} ${rd.noun[1]} · ${compact(row.total)} en total${rd.n && !row.figures ? " · redondeado aquí" : ""}`;
    const extra = rd.id === "age" && med != null ? ` · edad mediana ${dec1(med)}${usMed != null ? ` (Chile ${dec1(usMed)})` : ""}` : "";
    return `<div class="cv-cz-row" data-row="${rd.id}" style="--n:${n}">${head}
      <div class="cv-figs" role="group" aria-label="${esc(rd.title)}: ${keys.filter((k) => figs[k]).map((k) => `${figs[k]} de ${n} ${SHORT[rd.id]?.[k] || k}`).join(", ")}">${cells.join("")}</div>
      ${usBar}
      <div class="cv-cz-out" aria-live="polite" data-default="${esc(cap + extra)}">${esc(cap + extra)}</div>
      <div class="cv-cz-legend">${legend}</div>
    </div>`;
  }).join("");

  const unreliable = row0.reliable === false
    ? `<p class="cv-warn">Comuna pequeña: estas cifras son muy aproximadas.</p>` : "";
  return `
    <div class="cv-cz-top">
      ${chip(med, usMed, dec1, "edad mediana", "Edad mediana (Censo 2024)")}
      ${chip(ba, usBa, (v) => pct(v, 0), "con educación superior", "Personas con educación terciaria, magíster o doctorado (Censo 2024)")}
      ${chip(fb, usFb, (v) => pct(v, 0), "nacidos en el extranjero", "Habitantes nacidos en otro país (Censo 2024)")}
    </div>
    ${great}
    ${unreliable}
    <div class="cv-cz${row0.reliable === false ? " unreliable" : ""}">${rows}</div>
    <p class="cv-note">${esc(data.vintage || "Censo 2024")}: conteos reales por comuna. Las figuras se redondean (resto mayor) para que cada fila sume; pasa el mouse o toca una figura para ver su participación. ▲▼ = al menos 1,5× o a lo más 0,67× la participación de Chile. El traslado cuenta personas ocupadas, no a todos los habitantes.</p>`;
}

/** Paint the figure canvases and wire the read-outs. */
export function mountCitizens(host, m, data) {
  if (!host || !data?.cities?.[m.city.id]) return;
  const row0 = data.cities[m.city.id];
  const nat = data.national || {};
  const dpr = Math.min(3, Math.max(1, Math.round((devicePixelRatio || 1) * 2) / 2));
  const paintAll = () => {
    host.querySelectorAll(".cv-cz-row[data-row]").forEach((rowEl) => {
      const rid = rowEl.dataset.row;
      rowEl.querySelectorAll(".cv-fig").forEach((el) => {
        const src = figureCanvas(rid, el.dataset.k, 36, dpr);
        const cv = document.createElement("canvas");
        cv.width = src.width;
        cv.height = src.height;
        cv.getContext("2d").drawImage(src, 0, 0);
        el.replaceChildren(cv);
      });
    });
    const g = host.querySelector("[data-great]");
    if (g) {
      const [rid, k] = g.dataset.great.split("|");
      const src = figureCanvas(rid, k, 36, dpr);
      const cv = document.createElement("canvas");
      cv.width = src.width;
      cv.height = src.height;
      cv.getContext("2d").drawImage(src, 0, 0);
      g.replaceChildren(cv);
    }
  };
  paintAll();
  // Once the citizen painter (render/art/people.js) loads, repaint the figures.
  loadPainter().then(() => { if (host.isConnected) paintAll(); });

  host.querySelectorAll(".cv-cz-row[data-row]").forEach((rowEl) => {
    const rid = rowEl.dataset.row;
    const rd = ROWS.find((r) => r.id === rid);
    const row = row0[rid];
    const out = rowEl.querySelector(".cv-cz-out");
    if (!row || !out) return;
    const show = (k) => {
      rowEl.querySelectorAll("[data-k]").forEach((el) => el.classList.toggle("lit", el.dataset.k === k));
      rowEl.classList.toggle("focus", !!k);
      if (!k) {
        out.textContent = out.dataset.default;
        out.classList.remove("on");
        return;
      }
      const sh = row.shares?.[k], us = nat[rid]?.shares?.[k];
      out.innerHTML = `${esc(sentence(rid, k, sh, us, m.city.name, rd.noun))}<small>${sh != null ? pct(sh, 1) : "–"} aquí${us != null ? ` · ${pct(us, 1)} en Chile` : ""}${row.counts?.[k] != null ? ` · ≈${compact(row.counts[k])} personas` : ""}</small>`;
      out.classList.add("on");
    };
    let pinned = null;
    rowEl.addEventListener("pointerover", (e) => {
      const el = e.target.closest("[data-k]");
      if (el && rowEl.contains(el)) show(el.dataset.k);
    });
    rowEl.addEventListener("pointerleave", () => show(pinned));
    rowEl.addEventListener("focusin", (e) => {
      const el = e.target.closest("[data-k]");
      if (el) show(el.dataset.k);
    });
    rowEl.addEventListener("focusout", () => show(pinned));
    // A tap pins the category (phones have no hover); another tap on it lets go.
    rowEl.addEventListener("click", (e) => {
      const el = e.target.closest("[data-k]");
      if (!el) return;
      pinned = pinned === el.dataset.k ? null : el.dataset.k;
      show(pinned);
    });
  });
}
