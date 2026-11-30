// Chile: barra "Ver solo" sobre el dock de lentes. Un clic deja en el mapa solo ese tipo de establecimiento de
// salud (todos, a cualquier zoom); otro clic o "Todos" vuelve a mostrarlos todos. Se guarda en el hash (solo=).
import { svgIcon } from "../../icons.js";

export function install(app) {
  try { installSelector(app); } catch (e) { console.error(e); }
  const res = app.data?.resources;
  if (!res?.types?.length) return;
  const area = document.getElementById("lens-area");
  const bar = document.createElement("div");
  bar.id = "salud-filtro";
  bar.className = "panel salud-filtro";
  bar.setAttribute("role", "toolbar");
  bar.setAttribute("aria-label", "Ver solo un tipo de establecimiento de salud");
  area.prepend(bar);

  const count = {};
  for (const it of res.items) count[it.type] = (count[it.type] || 0) + 1;
  let solo = null;
  const fmt = (n) => n.toLocaleString("es-CL");
  const CORTO = { hospital: "Hospital", clinica: "Clínica", urgencia: "Urgencia", cesfam: "CESFAM", cecosf: "CECOSF", posta: "Posta", cosam: "COSAM" };
  const corto = (t) => CORTO[t.id] || t.name;

  function render() {
    bar.innerHTML = `<span class="sf-lbl">Ver solo</span><button data-t="" class="${solo ? "" : "on"}">Todos</button>` +
      res.types.map((t) => `<button data-t="${t.id}" class="${solo === t.id ? "on" : ""}" title="${t.name}: ${t.description}">
        ${svgIcon(t.icon, { size: 16 })}${corto(t)} <small>${fmt(count[t.id] || 0)}</small></button>`).join("");
  }
  function set(t, push = true) {
    solo = t || null;
    app.setResourceFilter(solo ? { types: new Set([solo]) } : null);
    if (solo) app.setShowResources?.(true);
    render();
    if (push) app.hash?.update?.();
  }
  bar.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (b) set(solo === (b.dataset.t || null) ? null : b.dataset.t || null);
  });
  app.hash?.register?.("solo", { get: () => solo, set: (v) => set(v && res.types.some((t) => t.id === v) ? v : null, false) });
  render();
}

// Selector de región y comuna en la barra superior (con hexágonos de 5 km, el clic en el mapa cae en una comuna).
// Menús propios con el estilo de "Rubro ▾" (no <select>), para que se vean y se usen igual que los demás.
export function installSelector(app) {
  const w = app.data.world, cities = app.data.cities || [];
  const bar = document.getElementById("topbar");
  const box = document.createElement("div");
  box.className = "sel-region";
  bar.insertBefore(box, document.getElementById("turn"));
  let regIdx = -1, lista = [];

  function menu(id, label, vacio) {
    const wrap = document.createElement("div");
    wrap.className = "sel-wrap";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.id = id;
    btn.className = "sel-btn";
    btn.setAttribute("aria-haspopup", "true");
    btn.setAttribute("aria-expanded", "false");
    btn.setAttribute("aria-label", label);
    const pop = document.createElement("div");
    pop.className = "panel map-layers-pop sel-pop";
    pop.setAttribute("role", "menu");
    pop.setAttribute("aria-label", label);
    pop.hidden = true;
    wrap.append(btn, pop);
    box.append(wrap);
    const m = {
      btn, pop, items: [], valor: "", onPick: null,
      set(texto, valor = "") { m.valor = valor; btn.innerHTML = `<span>${texto}</span><span class="caret" aria-hidden="true">▾</span>`; btn.classList.toggle("active", !!valor); },
      fill(items, head) {
        m.items = items;
        pop.innerHTML = (head ? `<div class="ml-head">${head}</div>` : "") + items.map((x) =>
          `<button type="button" class="ml-row${x.v === m.valor ? " on" : ""}" role="menuitemradio" aria-checked="${x.v === m.valor}" data-v="${x.v}">
            <span class="ml-lbl">${x.t}</span><span class="rb-dot" aria-hidden="true"></span></button>`).join("");
      },
      open() { document.querySelectorAll(".sel-pop").forEach((p) => { p.hidden = true; }); const r = btn.getBoundingClientRect(); pop.style.top = `${r.bottom + 6}px`; pop.style.left = `${r.left}px`; pop.hidden = false; btn.setAttribute("aria-expanded", "true"); m.fill(m.items, m.head); pop.querySelector(".on")?.scrollIntoView({ block: "center" }); },
      close() { pop.hidden = true; btn.setAttribute("aria-expanded", "false"); },
    };
    btn.onclick = () => { if (btn.disabled) return; pop.hidden ? m.open() : m.close(); };
    pop.onclick = (e) => {
      const b = e.target.closest("[data-v]");
      if (!b) return;
      m.close();
      m.onPick?.(b.dataset.v);
    };
    m.set(vacio);
    return m;
  }

  const reg = menu("sel-reg", "Ir a región", "Región");
  const com = menu("sel-com", "Ir a comuna", "Comuna");
  reg.head = "Región";
  reg.fill(w.states.map((s, i) => ({ v: String(i), t: s.name })), reg.head);
  com.btn.disabled = true;

  reg.onPick = (v) => {
    regIdx = +v;
    const st = w.states[regIdx];
    reg.set(st.name, v);
    lista = cities.filter((c) => (c.states || []).includes(st.abbr)).sort((a, b) => a.name.localeCompare(b.name, "es"));
    com.head = `Comuna (${lista.length})`;
    com.fill(lista.map((c) => ({ v: c.id, t: c.name })), com.head);
    com.set("Comuna");
    com.btn.disabled = false;
    app.selectState(regIdx);
  };
  com.onPick = (v) => {
    const c = cities.find((x) => x.id === v);
    if (!c) return;
    com.set(c.name, v);
    app.selectCity(c);
  };
  document.addEventListener("pointerdown", (e) => { if (!box.contains(e.target)) { reg.close(); com.close(); } });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") { reg.close(); com.close(); } });
}
