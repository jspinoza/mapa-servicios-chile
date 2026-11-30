// Chile: maravillas reales (data/maravillas.json de chile/maravillas.py: UNESCO, parques nacionales, Santiago) y los
// grandes recursos reales (data/recursos.json de chile/recursos.py: centrales de 250 MW o más y la gran minería), dibujados en el estilo del mapa. Van como overlay (encima del detalle fino y del mapa nacional), con su interruptor en "Mapa".
// Cada dibujo se pinta en km alrededor de (x, y) con un tamaño en px de pantalla que crece con el zoom.

const TAU = Math.PI * 2;

export async function install(app) {
  // maravillas reales (chile/maravillas.py: UNESCO, parques nacionales, Santiago) + grandes recursos (chile/recursos.py)
  const real = await app.loadData("maravillas").catch(() => null);
  const rec = await app.loadData("recursos").catch(() => null);
  const data = { items: [...(real?.items || []), ...(rec?.items || [])] };
  if (!data.items.length) return;
  const on = { maravilla: true, recurso: true };
  for (const [id, label, icon, title] of [
    ["maravilla", "Maravillas", "w-landmark", "Patrimonio Mundial UNESCO, parques nacionales (CONAF) y lugares emblemáticos"],
    ["recurso", "Grandes recursos", "⛏️", "Centrales de 250 MW o más (CNE) y gran minería (SERNAGEOMIN, categoría A)"],
  ]) {
    app.ui.addMapToggle({ id: "sim-" + id, label, icon, title, default: true, get: () => on[id], set: (v) => { on[id] = !!v; app.requestDraw(); } });
  }
  app.registerOverlay({
    id: "maravillas-sim", z: 40,
    draw(ctx, cam) {
      const s = cam.scale;
      const Rpx = app.w.grid.R * s; // radio del hexágono nacional en px
      if (Rpx < 14) return;
      const px = Math.max(34, Math.min(120, Rpx * 0.55)); // tamaño del dibujo en px de pantalla
      const v = cam.view();
      for (const it of data.items) {
        if (!on[it.kind]) continue;
        // con un rubro elegido: maravillas solo con Territorio; recursos solo con Prosperidad
        if (app.rubro && app.rubro !== (it.kind === "recurso" ? "prosperidad" : "territorio")) continue;
        const k = px / s / 100; // 100 unidades de dibujo = px de pantalla
        if (it.x < v.x0 - 100 * k || it.x > v.x1 + 100 * k || it.y < v.y0 - 100 * k || it.y > v.y1 + 100 * k) continue;
        ctx.save();
        ctx.translate(it.x, it.y);
        ctx.scale(k, k);
        (PAINT[it.paint || it.id] || PAINT._default)(ctx);
        plaque(ctx, it.name, it.kind);
        ctx.restore();
      }
    },
  });
}

// --- utilidades de dibujo (unidades: el dibujo mide ~100 de ancho, centrado en 0, base en y = 20) ---------------
function base(ctx, col = "#7fa55a", w = 46, h = 15) {
  ctx.fillStyle = "rgba(20,30,10,.35)";
  ctx.beginPath(); ctx.ellipse(3, 24, w, h, 0, 0, TAU); ctx.fill();
  const g = ctx.createLinearGradient(0, 8, 0, 32);
  g.addColorStop(0, col); g.addColorStop(1, shade(col, -0.35));
  ctx.fillStyle = g;
  ctx.beginPath(); ctx.ellipse(0, 20, w, h, 0, 0, TAU); ctx.fill();
  ctx.strokeStyle = "rgba(255,255,230,.25)"; ctx.lineWidth = 1.2; ctx.stroke();
}
function shade(hex, f) {
  const n = parseInt(hex.slice(1), 16);
  const c = [n >> 16, (n >> 8) & 255, n & 255].map((v) => Math.round(f < 0 ? v * (1 + f) : v + (255 - v) * f));
  return `rgb(${c[0]},${c[1]},${c[2]})`;
}
function box(ctx, x, y, w, h, d, top, left, right) { // caja isométrica: frente (left), lado (right), techo (top)
  ctx.fillStyle = left; ctx.fillRect(x, y, w, h);
  ctx.fillStyle = right;
  ctx.beginPath(); ctx.moveTo(x + w, y); ctx.lineTo(x + w + d, y - d * 0.6); ctx.lineTo(x + w + d, y + h - d * 0.6); ctx.lineTo(x + w, y + h); ctx.fill();
  ctx.fillStyle = top;
  ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + d, y - d * 0.6); ctx.lineTo(x + w + d, y - d * 0.6); ctx.lineTo(x + w, y); ctx.fill();
}
function plaque(ctx, text, kind) {
  ctx.font = "600 11px Georgia, serif";
  const w = ctx.measureText(text).width + 16;
  const y = 40;
  ctx.fillStyle = kind === "recurso" ? "rgba(40,28,12,.88)" : "rgba(22,26,34,.88)";
  ctx.strokeStyle = kind === "recurso" ? "#c9a45c" : "#d8c48a";
  ctx.lineWidth = 1;
  ctx.beginPath(); ctx.roundRect(-w / 2, y, w, 17, 3); ctx.fill(); ctx.stroke();
  ctx.fillStyle = "#f3e8c8"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
  ctx.fillText(text, 0, y + 9);
}

const PAINT = {
  _default(ctx) { base(ctx); },
  unesco(ctx) { // templete clásico con el sello de Patrimonio Mundial
    base(ctx, "#b8a77a", 40, 13);
    ctx.fillStyle = "#e9e1c8"; ctx.fillRect(-24, 4, 48, 6); ctx.fillRect(-20, -22, 40, 5);
    ctx.fillStyle = "#d8cfb2";
    for (let i = 0; i < 5; i++) ctx.fillRect(-19 + i * 9, -17, 4.5, 21);
    ctx.fillStyle = "#c9bd98"; ctx.beginPath(); ctx.moveTo(-24, -22); ctx.lineTo(0, -36); ctx.lineTo(24, -22); ctx.fill();
    ctx.fillStyle = "#1d5fa8"; ctx.beginPath(); ctx.arc(0, -29, 5, 0, TAU); ctx.fill();
    ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.rect(-2.6, -31.6, 5.2, 5.2); ctx.stroke();
  },
  parque(ctx) { // montaña nevada con bosque y laguna
    base(ctx, "#6f9a4a", 48, 15);
    ctx.fillStyle = "#7d8a96"; ctx.beginPath(); ctx.moveTo(-34, 14); ctx.lineTo(-6, -34); ctx.lineTo(24, 14); ctx.fill();
    ctx.fillStyle = "#f4f6f8"; ctx.beginPath(); ctx.moveTo(-14, -20); ctx.lineTo(-6, -34); ctx.lineTo(3, -20); ctx.lineTo(-3, -23); ctx.fill();
    ctx.fillStyle = "#4fa3c7"; ctx.beginPath(); ctx.ellipse(18, 20, 12, 4, 0, 0, TAU); ctx.fill();
    ctx.fillStyle = "#2f6b34";
    for (const [x, y, h] of [[-36, 18, 18], [-26, 22, 22], [-14, 20, 16], [26, 12, 20], [36, 16, 16]]) {
      ctx.beginPath(); ctx.moveTo(x - 6, y); ctx.lineTo(x, y - h); ctx.lineTo(x + 6, y); ctx.fill();
    }
  },
  moneda(ctx) { // palacio neoclásico blanco, columnas y bandera
    base(ctx, "#8a9a6a", 50, 14);
    box(ctx, -38, -4, 70, 22, 10, "#efe9dc", "#e2d9c4", "#b9ad94");
    box(ctx, -12, -14, 22, 10, 6, "#f6f1e6", "#e9e1cf", "#c3b79d");
    ctx.fillStyle = "#cfc4ab";
    for (let i = -34; i < 30; i += 7) ctx.fillRect(i, 1, 2.2, 15);
    ctx.fillStyle = "#5a4a3a"; ctx.fillRect(-4, 8, 7, 10);
    ctx.strokeStyle = "#555"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(0, -14); ctx.lineTo(0, -38); ctx.stroke();
    ctx.fillStyle = "#1d4fa0"; ctx.fillRect(0, -38, 7, 5); ctx.fillStyle = "#fff"; ctx.fillRect(7, -38, 9, 5);
    ctx.fillStyle = "#d52b1e"; ctx.fillRect(0, -33, 16, 5); ctx.fillStyle = "#fff"; ctx.fillRect(2, -37, 2, 2);
  },
  gran_torre(ctx) { // torre de vidrio alta que se afina
    base(ctx, "#7c8a76", 34, 11);
    const g = ctx.createLinearGradient(-12, 0, 14, 0);
    g.addColorStop(0, "#5f8db8"); g.addColorStop(0.5, "#a9cbe6"); g.addColorStop(1, "#3c6a94");
    ctx.fillStyle = g;
    ctx.beginPath(); ctx.moveTo(-12, 20); ctx.lineTo(-7, -70); ctx.lineTo(3, -78); ctx.lineTo(9, -66); ctx.lineTo(14, 20); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = "rgba(255,255,255,.35)"; ctx.lineWidth = 0.6;
    for (let y = 14; y > -64; y -= 6) { ctx.beginPath(); ctx.moveTo(-11 + (20 - y) * 0.055, y); ctx.lineTo(13 - (20 - y) * 0.055, y); ctx.stroke(); }
    ctx.strokeStyle = "#2c4f72"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(3, -78); ctx.lineTo(3, -92); ctx.stroke();
    box(ctx, -30, 6, 16, 14, 5, "#cfd6dc", "#aab4bd", "#7f8a94");
    box(ctx, 18, 9, 14, 11, 5, "#cfd6dc", "#aab4bd", "#7f8a94");
  },
  virgen(ctx) { // cerro verde con la Virgen blanca en la cima
    base(ctx, "#6f9b4e", 48, 15);
    ctx.fillStyle = "#5f8a3e";
    ctx.beginPath(); ctx.moveTo(-44, 20); ctx.quadraticCurveTo(-18, -34, 2, -36); ctx.quadraticCurveTo(26, -30, 44, 20); ctx.fill();
    ctx.fillStyle = "#4b7430";
    for (const [x, y] of [[-26, 2], [-14, -10], [18, -6], [28, 6], [-4, 4], [10, 10]]) { ctx.beginPath(); ctx.arc(x, y, 5, 0, TAU); ctx.fill(); }
    ctx.fillStyle = "#f4f1ea";
    ctx.beginPath(); ctx.moveTo(-4, -36); ctx.lineTo(4, -36); ctx.lineTo(2, -52); ctx.lineTo(-2, -52); ctx.fill();
    ctx.beginPath(); ctx.arc(0, -55, 3, 0, TAU); ctx.fill();
    ctx.fillRect(-6, -50, 12, 2);
    ctx.strokeStyle = "rgba(255,240,200,.5)"; ctx.lineWidth = 0.8; ctx.beginPath(); ctx.arc(0, -55, 5.5, 0, TAU); ctx.stroke();
  },
  yeso(ctx) { // laguna turquesa entre montañas nevadas
    base(ctx, "#8e8a78", 50, 15);
    for (const [x, h, w] of [[-26, 46, 26], [8, 58, 30], [32, 40, 20]]) {
      ctx.fillStyle = "#7d7468";
      ctx.beginPath(); ctx.moveTo(x - w, 14); ctx.lineTo(x, 14 - h); ctx.lineTo(x + w, 14); ctx.fill();
      ctx.fillStyle = "#f2f4f6";
      ctx.beginPath(); ctx.moveTo(x - w * 0.3, 14 - h * 0.7); ctx.lineTo(x, 14 - h); ctx.lineTo(x + w * 0.3, 14 - h * 0.7); ctx.fill();
    }
    const g = ctx.createLinearGradient(0, 10, 0, 30);
    g.addColorStop(0, "#5fd0c8"); g.addColorStop(1, "#2a8f9a");
    ctx.fillStyle = g; ctx.beginPath(); ctx.ellipse(0, 20, 32, 8, 0, 0, TAU); ctx.fill();
    ctx.strokeStyle = "rgba(255,255,255,.5)"; ctx.lineWidth = 0.8; ctx.beginPath(); ctx.moveTo(-14, 19); ctx.lineTo(-2, 19); ctx.stroke();
  },
  los_bronces(ctx) { // rajo abierto en terrazas, con camión
    base(ctx, "#a48a6a", 50, 16);
    for (let k = 0; k < 5; k++) {
      ctx.fillStyle = k % 2 ? "#8a6f52" : "#a3866a";
      ctx.beginPath(); ctx.ellipse(0, 16 + k * 1.2, 40 - k * 7.5, 13 - k * 2.4, 0, 0, TAU); ctx.fill();
    }
    ctx.fillStyle = "#3e6f73"; ctx.beginPath(); ctx.ellipse(0, 22, 6, 2, 0, 0, TAU); ctx.fill();
    ctx.fillStyle = "#e0a52a"; ctx.fillRect(18, 4, 12, 6); ctx.fillRect(28, 2, 5, 6);
    ctx.fillStyle = "#222"; ctx.beginPath(); ctx.arc(21, 11, 2.2, 0, TAU); ctx.arc(30, 11, 2.2, 0, TAU); ctx.fill();
    ctx.fillStyle = "#b87333"; ctx.beginPath(); ctx.arc(-30, -2, 4, 0, TAU); ctx.fill(); // cobre
  },
  alfalfal(ctx) { // central hidroeléctrica: tubería por el cerro y casa de máquinas
    base(ctx, "#7a8d5e", 46, 14);
    ctx.fillStyle = "#6d6656"; ctx.beginPath(); ctx.moveTo(-46, 18); ctx.lineTo(-20, -40); ctx.lineTo(10, 18); ctx.fill();
    ctx.strokeStyle = "#9aa3ab"; ctx.lineWidth = 3.2; ctx.beginPath(); ctx.moveTo(-22, -34); ctx.lineTo(4, 8); ctx.stroke();
    box(ctx, 0, 2, 26, 14, 7, "#dcd6c8", "#bfb7a5", "#958d7b");
    ctx.fillStyle = "#4aa3d8"; ctx.beginPath(); ctx.moveTo(26, 16); ctx.quadraticCurveTo(38, 18, 46, 24); ctx.lineTo(40, 26); ctx.quadraticCurveTo(32, 21, 24, 19); ctx.fill();
    ctx.fillStyle = "#f2c230"; ctx.beginPath(); ctx.moveTo(10, -6); ctx.lineTo(6, 0); ctx.lineTo(10, 0); ctx.lineTo(7, 6); ctx.lineTo(14, -2); ctx.lineTo(10, -2); ctx.fill();
  },
  renca_gas(ctx) { // central de ciclo combinado: chimeneas con vapor
    base(ctx, "#8a8f7a", 46, 14);
    box(ctx, -30, 0, 40, 16, 8, "#c9cdd2", "#a7adb4", "#80878f");
    for (const x of [16, 26]) {
      ctx.fillStyle = "#b5b9be"; ctx.fillRect(x, -30, 6, 46);
      ctx.fillStyle = "#c0392b"; ctx.fillRect(x, -30, 6, 3);
      ctx.fillStyle = "rgba(240,240,245,.75)";
      for (let k = 0; k < 3; k++) { ctx.beginPath(); ctx.arc(x + 3 + k * 4, -36 - k * 7, 5 + k * 1.5, 0, TAU); ctx.fill(); }
    }
    ctx.fillStyle = "#4b6e8f"; ctx.beginPath(); ctx.ellipse(-12, 0, 8, 3, 0, 0, TAU); ctx.fill();
  },
  eolica(ctx) { // parque eólico: aerogeneradores blancos
    base(ctx, "#8fa46a", 48, 15);
    for (const [x, y, h] of [[-26, 16, 46], [2, 10, 54], [28, 18, 42]]) {
      ctx.fillStyle = "#eef1f4"; ctx.fillRect(x - 1.4, y - h, 2.8, h);
      ctx.save(); ctx.translate(x, y - h);
      for (let k = 0; k < 3; k++) {
        ctx.rotate(TAU / 3);
        ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(-2, -4); ctx.lineTo(0, -h * 0.42); ctx.lineTo(2, -4); ctx.fill();
      }
      ctx.fillStyle = "#c9ced4"; ctx.beginPath(); ctx.arc(0, 0, 2.4, 0, TAU); ctx.fill();
      ctx.restore();
    }
  },
  salar(ctx) { // salar: costra blanca con pozas de evaporación turquesa
    base(ctx, "#cdbf9c", 50, 15);
    ctx.fillStyle = "#f2efe6"; ctx.beginPath(); ctx.ellipse(-6, 16, 38, 10, 0, 0, TAU); ctx.fill();
    const cols = ["#5fd0c8", "#8fe0d0", "#3fb3b8", "#a6e8dc"];
    for (let r = 0; r < 2; r++) for (let c = 0; c < 4; c++) {
      ctx.fillStyle = cols[(r + c) % 4];
      ctx.fillRect(-30 + c * 13 + r * 5, 8 + r * 7, 11, 5);
    }
    ctx.fillStyle = "#7d7468"; ctx.beginPath(); ctx.moveTo(10, 4); ctx.lineTo(30, -24); ctx.lineTo(48, 6); ctx.fill();
    ctx.fillStyle = "#f2f4f6"; ctx.beginPath(); ctx.moveTo(25, -17); ctx.lineTo(30, -24); ctx.lineTo(35, -17); ctx.fill();
  },
  solar(ctx) { // parque fotovoltaico: filas de paneles
    base(ctx, "#b9a77e", 48, 15);
    for (let r = 0; r < 4; r++) for (let c = 0; c < 5; c++) {
      const x = -36 + c * 15 + r * 4, y = 6 + r * 5;
      ctx.fillStyle = "#1f3f7a"; ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + 12, y); ctx.lineTo(x + 15, y - 4); ctx.lineTo(x + 3, y - 4); ctx.fill();
      ctx.strokeStyle = "rgba(160,200,255,.6)"; ctx.lineWidth = 0.5; ctx.stroke();
    }
    ctx.fillStyle = "#f6d24a"; ctx.beginPath(); ctx.arc(30, -22, 6, 0, TAU); ctx.fill();
  },
};
