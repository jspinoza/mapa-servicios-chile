// Chile: botón "Rubro ▾" en el dock de lentes (como "Mapa"), con un menú chico. Un rubro (Salud, Educación…) enfoca
// todo el mapa en él:
//   * lentes: la fila rápida y el selector muestran solo los de sus grupos, y se pinta su lente principal;
//   * íconos: los establecimientos de salud solo con Todos o Salud; maravillas y recursos solo con Todos o Territorio
//     (ext/maravillas lee app.rubro);
//   * ficha de la comuna: solo las secciones de ese rubro (ui/cityPanel.js lee document.body.dataset.rubro);
//   * con Salud, el mismo menú trae los tipos de establecimiento ("Ver solo": hospital, clínica, CESFAM…), que
//     reemplazan a la barra flotante de ext/salud.
// "Todos" vuelve a mostrar todo. Se guarda en el hash (rubro=; el tipo de salud sigue en solo=, de ext/salud).
import { svgIcon } from "../../icons.js";

export const RUBROS = [
  { id: "", label: "Todos", emoji: "✦" },
  { id: "salud", label: "Salud", emoji: "🏥", groups: ["salud"], lens: "d_hospital", resources: "salud" },
  { id: "seguridad", label: "Seguridad", emoji: "🚓", groups: ["seguridad"], lens: null, resources: "seguridad" },
  { id: "educacion", label: "Educación", emoji: "🎓", groups: ["knowledge"], lens: "d_colegio", resources: "educacion" },
  { id: "prosperidad", label: "Prosperidad", emoji: "💵", groups: ["prosperity"], lens: "pib_hab", resources: "recursos" },
  { id: "poblacion", label: "Población", emoji: "👥", groups: ["people"], lens: "density" },
  { id: "vida", label: "Vida diaria", emoji: "🚌", groups: ["life"], lens: "tpublico", resources: "transporte" },
  { id: "fe", label: "Fe", emoji: "⛪", groups: ["faith"], lens: "evangelicos" },
  { id: "riesgos", label: "Riesgos", emoji: "⚠️", groups: ["hazards"], lens: "incendio" },
  { id: "territorio", label: "Territorio", emoji: "⛰️", groups: ["land"], lens: null, maravillas: true, resources: "patrimonio" },
];
const CORTO = { hospital: "Hospital", clinica: "Clínica", urgencia: "Urgencia", cesfam: "CESFAM", cecosf: "CECOSF", posta: "Posta", cosam: "COSAM",
  carabineros: "Carabineros", pdi: "PDI", bomberos: "Bomberos", militar: "Defensa",
  monumento: "Monumento histórico", zona_tipica: "Zona típica", santuario: "Santuario" };

export function install(app) {
  const dock = document.getElementById("lens-dock");
  const area = document.getElementById("lens-area");
  if (!dock || !area) return;
  // la barra flotante "Ver solo" de ext/salud queda escondida: sus tipos viven en este menú
  const sf = document.getElementById("salud-filtro");
  if (sf) sf.style.display = "none";

  window.chileRecursos = () => app.data?.resources; // la ficha (ui/cityPanel.js) lista los hospitales con un tipo de cama
  // los íconos llegan después del arranque (app.cargarIconos): el conteo se arma cuando están
  const count = {};
  let contados = null;
  const contar = () => {
    const res = app.data?.resources;
    if (!res || res === contados) return;
    contados = res;
    for (const k in count) delete count[k];
    for (const it of res.items || []) count[it.type] = (count[it.type] || 0) + 1;
    for (const t of res.types || []) COLOR[t.id] = t.color || "#e8c46a";
  };
  const hayLente = (id) => !id || (app.data.lenses?.lenses || []).some((l) => l.id === id);
  let actual = "";
  let solo = null; // tipo de establecimiento (solo con Salud o Seguridad)
  const catDe = (t) => t.category || "salud";
  const tiposDe = (cat) => (app.data?.resources?.types || []).filter((t) => catDe(t) === cat);
  // filtro de íconos: el tipo elegido o, si no, todos los del rubro
  const filtroRubro = () => {
    const r = rubro();
    if (solo) return { types: new Set([solo]) };
    if (r.resources) return { types: new Set(tiposDe(r.resources).map((t) => t.id)) };
    // "Todos": salud y seguridad; el patrimonio (1.300 monumentos) solo con Territorio y los recursos (3.000 centrales,
    // faenas y embalses) solo con Prosperidad
    return { types: new Set((app.data?.resources?.types || []).filter((t) => !["patrimonio", "recursos", "transporte", "educacion"].includes(catDe(t))).map((t) => t.id)) };
  };

  const btn = document.createElement("button");
  btn.type = "button";
  btn.id = "btn-rubro";
  btn.className = "lens-btn res-toggle map-layers-btn";
  btn.setAttribute("aria-haspopup", "true");
  btn.setAttribute("aria-expanded", "false");
  btn.title = "Ver el mapa por rubro: salud, educación, prosperidad…";
  dock.insertBefore(btn, dock.firstChild);
  const pop = document.createElement("div");
  pop.id = "rubro-pop";
  pop.className = "panel map-layers-pop";
  pop.hidden = true;
  pop.setAttribute("role", "menu");
  pop.setAttribute("aria-label", "Rubro");
  area.insertBefore(pop, area.firstChild);

  const rubro = () => RUBROS.find((r) => r.id === actual) || RUBROS[0];
  function render() {
    contar();
    const r = rubro();
    btn.classList.toggle("active", !!r.id);
    btn.innerHTML = `<span aria-hidden="true">${r.emoji}</span><span>${r.id ? r.label : "Rubro"}</span><span class="caret" aria-hidden="true">▾</span>`;
    btn.setAttribute("aria-label", `Rubro: ${r.label}`);
    if (pop.hidden) return;
    const fila = (attr, on, ic, label, extra = "") => `<button type="button" class="ml-row${on ? " on" : ""}" role="menuitemradio" aria-checked="${on}" ${attr}>
      <span class="ml-ic">${ic}</span><span class="ml-lbl">${label}</span>${extra}<span class="rb-dot" aria-hidden="true"></span></button>`;
    pop.innerHTML = `<div class="ml-head">Rubro</div>` +
      RUBROS.map((x) => fila(`data-r="${x.id}"`, x.id === actual, x.emoji, x.label)).join("") +
      (rubro().resources && tiposDe(rubro().resources).length
        ? `<div class="ml-head" style="margin-top:6px">${{ seguridad: "Tipo de unidad", patrimonio: "Patrimonio", recursos: "Energía, minería y agua", transporte: "Tránsito en carreteras", educacion: "Dependencia" }[rubro().resources] || "Tipo de establecimiento"}</div>` +
          fila(`data-t=""`, !solo, "✦", "Todos los tipos") +
          tiposDe(rubro().resources).map((t) => fila(`data-t="${t.id}"`, solo === t.id, svgIcon(t.icon, { size: 16 }), CORTO[t.id] || t.name,
            `<small class="rb-n">${(count[t.id] || 0).toLocaleString("es-CL")}</small>`)).join("")
        : "");
  }
  function setSolo(t, push = true) {
    solo = t || null;
    app.setResourceFilter?.(filtroRubro());
    render();
    if (push) app.hash?.update?.();
  }
  function set(id, push = true) {
    const r = RUBROS.find((x) => x.id === id) || RUBROS[0];
    actual = r.id;
    app.rubro = r.id || null;
    document.body.dataset.rubro = r.id;
    app.lensDock?.setFilter?.(r.groups || null);
    app.setLens(r.id && hayLente(r.lens) ? r.lens : null);
    // sin rubro elegido el mapa parte limpio: los íconos aparecen al elegir un rubro (o con el botón Íconos)
    app.setShowResources?.(!!r.id && !!r.resources);
    if (solo && !tiposDe(r.resources || "").some((t) => t.id === solo)) solo = null;
    app.setResourceFilter?.(filtroRubro());
    // la ficha abierta se vuelve a armar con las secciones del rubro
    const c = app.state?.selectedCity;
    if (c) app.selectCity(c, { fly: false });
    render();
    app.requestDraw();
    if (push) app.hash?.update?.();
  }

  const open = () => { pop.hidden = false; btn.setAttribute("aria-expanded", "true"); render(); };
  const close = () => { pop.hidden = true; btn.setAttribute("aria-expanded", "false"); };
  btn.onclick = () => (pop.hidden ? open() : close());
  pop.onclick = (e) => {
    const b = e.target.closest("[data-r], [data-t]");
    if (!b) return;
    if (b.dataset.r != null) { set(b.dataset.r); if (!rubro().resources) close(); }
    else setSolo(b.dataset.t);
  };
  document.addEventListener("pointerdown", (e) => {
    if (!pop.hidden && !pop.contains(e.target) && !btn.contains(e.target)) close();
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !pop.hidden) close(); });
  // --- fila del panel pulsada: ese tipo de establecimiento de la comuna late en el mapa unos segundos ---------------
  const COLOR = {}; // se llena en contar(), cuando llegan los íconos
  let pulso = null; // {items, color, t0, hasta}
  let rafPulso = 0;
  const DURA = 6000;
  app.registerOverlay({
    id: "pulso-tipo", z: 95,
    draw(ctx, cam) {
      if (!pulso) return;
      const t = performance.now() - pulso.t0;
      const s = cam.scale;
      // sobre el ícono dibujado (el mapa los acomoda dentro del hexágono); si no se dibujó, en su dirección real
      // (el detalle de la RM trae sus propios objetos: se reconocen por tipo y nombre)
      const clave = (i) => `${i.type}|${i.name}`;
      const dib = new Map((app.drawnResources?.() || []).map((p) => [clave(p.item), p]));
      for (const it0 of pulso.items) {
        const it = dib.get(clave(it0)) || it0;
        for (let k = 0; k < 3; k++) { // tres ondas desfasadas
          const f = ((t / 1100) + k / 3) % 1;
          ctx.beginPath();
          ctx.arc(it.x, it.y, (14 + 34 * f) / s, 0, Math.PI * 2);
          ctx.strokeStyle = pulso.color;
          ctx.globalAlpha = 0.9 * (1 - f);
          ctx.lineWidth = (3.5 - 2 * f) / s;
          ctx.stroke();
        }
        ctx.globalAlpha = 1;
        ctx.beginPath(); // aro fijo
        ctx.arc(it.x, it.y, 15 / s, 0, Math.PI * 2);
        ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 2.5 / s; ctx.stroke();
      }
    },
  });
  function latir() {
    if (!pulso) return;
    if (performance.now() > pulso.hasta) { terminarPulso(); return; }
    app.requestDraw();
    rafPulso = requestAnimationFrame(latir);
  }
  function terminarPulso() {
    cancelAnimationFrame(rafPulso);
    pulso = null;
    app.setResourceFilter?.(filtroRubro()); // vuelve el filtro del menú
    app.requestDraw();
  }
  app.on?.("data", (d) => { if (d?.name === "resources") render(); });
  window.addEventListener("chile:tipo", async (e) => {
    const { tipo, comuna, cama } = e.detail || {};
    if (!app.data.resources) await app.cargarIconos?.();
    // las urgencias de la ficha incluyen el servicio de urgencia de los hospitales (it.urgencia), que se dibujan con su H
    const items = (app.data.resources?.items || []).filter((it) => +it.cbsa === +comuna && (cama ? it.camas?.[cama] > 0 : it.type === tipo || (tipo === "urgencia" && it.urgencia)));
    const tipos = new Set(items.map((it) => it.type));
    if (!items.length) return;
    app.setShowResources?.(true);
    app.setResourceFilter?.({ types: tipos }); // solo esos íconos, mientras late
    pulso = { items, color: cama ? (cama.includes("uci") ? "#d9534f" : cama.includes("uti") ? "#e8914a" : COLOR.hospital || "#e8c46a") : COLOR[tipo] || "#e8c46a", t0: performance.now(), hasta: performance.now() + DURA };
    // si alguno queda fuera de la vista, encuadra todos
    const v = app.cam.view();
    if (items.some((it) => it.x < v.x0 || it.x > v.x1 || it.y < v.y0 || it.y > v.y1)) {
      const xs = items.map((i) => i.x), ys = items.map((i) => i.y);
      app.fitBounds(Math.min(...xs) - 1.5, Math.min(...ys) - 1.5, Math.max(...xs) + 1.5, Math.max(...ys) + 1.5, { padRight: 490, maxScale: app.cam.maxScale });
    }
    cancelAnimationFrame(rafPulso);
    latir();
  });

  app.hash?.register?.("rubro", { get: () => actual || null, set: (v) => set(RUBROS.some((r) => r.id === v) ? v : "", false) });
  app.setResourceFilter?.(filtroRubro()); // de entrada, sin el patrimonio
  render();
}
