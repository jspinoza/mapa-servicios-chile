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
      const px = Math.max(56, Math.min(170, Rpx * 0.9)); // tamaño del dibujo en px de pantalla
      const v = cam.view();
      const placas = []; // rectángulos (px de pantalla) de las placas ya puestas: una que se monte sobre otra no va
      for (const it of data.items) {
        if (!on[it.kind]) continue;
        // con un rubro elegido: maravillas solo con Territorio; recursos solo con Prosperidad
        if (app.rubro && app.rubro !== (it.kind === "recurso" ? "prosperidad" : "territorio")) continue;
        const k = px / s / 100; // 100 unidades de dibujo = px de pantalla
        if (it.x < v.x0 - 100 * k || it.x > v.x1 + 100 * k || it.y < v.y0 - 100 * k || it.y > v.y1 + 100 * k) continue;
        ctx.save();
        ctx.translate(it.x, it.y);
        ctx.scale(k, k);
        (PAINT[it.paint] || PAINT[it.id] || (it.paint?.startsWith("unesco") && PAINT.unesco) || PAINT._default)(ctx);
        ctx.restore();
        // la placa va siempre a tamaño de lectura (px de pantalla), bajo el dibujo; si choca con otra, solo el dibujo
        const sx = (it.x - v.x0) * s, sy = (it.y - v.y0) * s + 34 * k * s;
        const pw = placaAncho(ctx, it), r = [sx - pw / 2 - 4, sy - 2, sx + pw / 2 + 4, sy + 29];
        if (placas.some((q) => r[0] < q[2] && r[2] > q[0] && r[1] < q[3] && r[3] > q[1])) continue;
        placas.push(r);
        ctx.save();
        ctx.translate(it.x, it.y + (34 * k));
        ctx.scale(1 / s, 1 / s);
        ctx.translate(0, -38);
        plaque(ctx, it);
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
// Placa con el nombre: los parques sin el «Parque Nacional» delante (lo dice la franja verde); a la izquierda, una franja del
// color de lo que es: verde parque, azul Patrimonio Mundial, dorado gran recurso, piedra lugar emblemático.
const placaTexto = (it) => (it.id?.startsWith("pn_") ? it.name.replace(/^Parque Nacional /, "") : it.name);
function placaAncho(ctx, it) {
  ctx.save(); ctx.font = "600 11px Georgia, serif";
  const w = Math.max(ctx.measureText(placaTexto(it)).width, 62) + 22;
  ctx.restore();
  return w;
}
function plaque(ctx, it) {
  const parque = it.id?.startsWith("pn_");
  const unesco = it.paint?.startsWith("unesco");
  const text = placaTexto(it);
  const sello = it.kind === "recurso" ? "#c9a45c" : parque ? "#5fa04e" : unesco ? "#3a7bd5" : "#bfae86";
  const sub = parque ? "PARQUE NACIONAL" : unesco ? "PATRIMONIO MUNDIAL" : "";
  ctx.font = "600 11px Georgia, serif";
  ctx.letterSpacing = "0px";
  const w = Math.max(ctx.measureText(text).width, sub ? 62 : 0) + 22;
  const y = 38, h = sub ? 25 : 17;
  ctx.fillStyle = "rgba(0,0,0,.3)";
  ctx.beginPath(); ctx.roundRect(-w / 2 + 1.5, y + 2, w, h, 3); ctx.fill();
  ctx.fillStyle = it.kind === "recurso" ? "rgba(40,28,12,.92)" : "rgba(20,25,33,.92)";
  ctx.strokeStyle = it.kind === "recurso" ? "#c9a45c" : "rgba(216,196,138,.85)";
  ctx.lineWidth = 1;
  ctx.beginPath(); ctx.roundRect(-w / 2, y, w, h, 3); ctx.fill(); ctx.stroke();
  ctx.fillStyle = sello;
  ctx.beginPath(); ctx.roundRect(-w / 2, y, 5, h, [3, 0, 0, 3]); ctx.fill();
  ctx.textAlign = "center"; ctx.textBaseline = "middle";
  if (sub) {
    ctx.font = "700 6.5px system-ui, sans-serif";
    ctx.fillStyle = sello;
    ctx.fillText(sub.split("").join(String.fromCharCode(8202)), 2.5, y + 7.5);
  }
  ctx.font = "600 11px Georgia, serif";
  ctx.fillStyle = "#f3e8c8";
  ctx.fillText(text, 2.5, y + (sub ? 17 : 9));
}
// piezas que comparten varios dibujos
function cerro(ctx, x, h, w, col = "#7d8a96", nieve = 0.32, y = 14) {
  ctx.fillStyle = col;
  ctx.beginPath(); ctx.moveTo(x - w, y); ctx.lineTo(x, y - h); ctx.lineTo(x + w, y); ctx.fill();
  ctx.fillStyle = shade(col, -0.18); // ladera en sombra
  ctx.beginPath(); ctx.moveTo(x, y - h); ctx.lineTo(x + w, y); ctx.lineTo(x + w * 0.25, y); ctx.fill();
  if (nieve > 0) {
    ctx.fillStyle = "#f4f6f8";
    ctx.beginPath(); ctx.moveTo(x - w * nieve, y - h * (1 - nieve)); ctx.lineTo(x, y - h); ctx.lineTo(x + w * nieve, y - h * (1 - nieve));
    ctx.lineTo(x + w * nieve * 0.4, y - h * (1 - nieve * 0.7)); ctx.lineTo(x - w * nieve * 0.2, y - h * (1 - nieve * 1.1)); ctx.fill();
  }
}
function pino(ctx, x, y, h, col = "#2f6b34") {
  ctx.fillStyle = col;
  ctx.beginPath(); ctx.moveTo(x - h * 0.3, y); ctx.lineTo(x, y - h); ctx.lineTo(x + h * 0.3, y); ctx.fill();
  ctx.fillStyle = shade(col, -0.25);
  ctx.beginPath(); ctx.moveTo(x, y - h); ctx.lineTo(x + h * 0.3, y); ctx.lineTo(x + h * 0.05, y); ctx.fill();
}
function araucaria(ctx, x, y, h) { // tronco recto y copa de paraguas en pisos
  ctx.strokeStyle = "#5a4330"; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x, y - h); ctx.stroke();
  ctx.fillStyle = "#2e5a2a";
  for (let k = 0; k < 3; k++) {
    const yy = y - h + k * h * 0.16, ww = h * (0.22 + k * 0.1);
    ctx.beginPath(); ctx.moveTo(x - ww, yy + 3); ctx.quadraticCurveTo(x, yy - 4, x + ww, yy + 3); ctx.quadraticCurveTo(x, yy, x - ww, yy + 3); ctx.fill();
  }
}
function agua(ctx, x, y, rx, ry, a = "#5fb8d8", b = "#2f7fa8") {
  const g = ctx.createLinearGradient(0, y - ry, 0, y + ry);
  g.addColorStop(0, a); g.addColorStop(1, b);
  ctx.fillStyle = g; ctx.beginPath(); ctx.ellipse(x, y, rx, ry, 0, 0, TAU); ctx.fill();
  ctx.strokeStyle = "rgba(255,255,255,.45)"; ctx.lineWidth = 0.8;
  ctx.beginPath(); ctx.moveTo(x - rx * 0.4, y - ry * 0.1); ctx.lineTo(x + rx * 0.1, y - ry * 0.1); ctx.stroke();
}

const PAINT = {
  _default(ctx) { base(ctx); },
  // --- parques nacionales, según su paisaje (chile/maravillas.py: DIBUJO_PARQUE) ---
  volcan(ctx) { // cono nevado con fumarola, bosque al pie
    base(ctx, "#6f9a4a", 48, 15);
    cerro(ctx, -2, 50, 38, "#6e6660", 0.34);
    ctx.fillStyle = "#4e4844"; ctx.beginPath(); ctx.ellipse(-2, -36, 5, 1.6, 0, 0, TAU); ctx.fill();
    ctx.fillStyle = "rgba(235,235,240,.75)";
    for (let k = 0; k < 3; k++) { ctx.beginPath(); ctx.arc(-1 + k * 5, -41 - k * 7, 4 + k * 1.6, 0, TAU); ctx.fill(); }
    for (const [x, y, h] of [[-38, 20, 16], [-28, 23, 20], [24, 21, 18], [34, 18, 14], [14, 24, 15]]) pino(ctx, x, y, h);
  },
  araucaria(ctx) { // araucarias delante de un volcán nevado
    base(ctx, "#78a050", 48, 15);
    cerro(ctx, 8, 44, 32, "#7a7470", 0.36, 10);
    agua(ctx, 22, 21, 13, 4);
    for (const [x, y, h] of [[-32, 22, 36], [-18, 18, 30], [-4, 24, 26], [36, 20, 24]]) araucaria(ctx, x, y, h);
  },
  glaciar(ctx) { // lengua de hielo azul que baja al agua, con témpanos
    base(ctx, "#6e8f9c", 50, 15);
    cerro(ctx, -24, 44, 26, "#6d7680", 0.5, 12);
    cerro(ctx, 22, 50, 28, "#77808a", 0.5, 12);
    const g = ctx.createLinearGradient(0, -30, 0, 16);
    g.addColorStop(0, "#f4f8fb"); g.addColorStop(1, "#8fd0ea");
    ctx.fillStyle = g;
    ctx.beginPath(); ctx.moveTo(-8, -30); ctx.quadraticCurveTo(-4, -6, -20, 14); ctx.lineTo(18, 14); ctx.quadraticCurveTo(4, -6, 6, -30); ctx.fill();
    ctx.strokeStyle = "rgba(80,150,190,.6)"; ctx.lineWidth = 0.8;
    for (const x of [-6, 0, 6]) { ctx.beginPath(); ctx.moveTo(x * 0.5, -20); ctx.quadraticCurveTo(x, 0, x * 1.6, 13); ctx.stroke(); }
    agua(ctx, 0, 22, 36, 7, "#4fa3c7", "#22607e");
    ctx.fillStyle = "#e8f6fb";
    for (const [x, y, w] of [[-22, 21, 5], [14, 23, 4], [26, 19, 3]]) { ctx.beginPath(); ctx.moveTo(x - w, y); ctx.lineTo(x - w * 0.4, y - w); ctx.lineTo(x + w, y); ctx.fill(); }
  },
  torres(ctx) { // tres agujas de granito con cumbre oscura sobre una laguna turquesa
    base(ctx, "#8a9a6a", 48, 15);
    for (const [x, h, w] of [[-18, 56, 8], [0, 66, 9], [17, 52, 8]]) {
      ctx.fillStyle = "#c9b9a2";
      ctx.beginPath(); ctx.moveTo(x - w, 12); ctx.lineTo(x - w * 0.6, 12 - h); ctx.lineTo(x + w * 0.5, 12 - h - 3); ctx.lineTo(x + w, 12); ctx.fill();
      ctx.fillStyle = "#4a4040"; // cumbre de roca oscura
      ctx.beginPath(); ctx.moveTo(x - w * 0.6, 12 - h); ctx.lineTo(x + w * 0.5, 12 - h - 3); ctx.lineTo(x + w * 0.62, 12 - h + 10); ctx.lineTo(x - w * 0.66, 12 - h + 9); ctx.fill();
      ctx.fillStyle = "rgba(0,0,0,.16)"; ctx.beginPath(); ctx.moveTo(x + w * 0.1, 12 - h); ctx.lineTo(x + w, 12); ctx.lineTo(x + w * 0.2, 12); ctx.fill();
    }
    cerro(ctx, -36, 22, 16, "#7d8070", 0); cerro(ctx, 36, 20, 16, "#7d8070", 0);
    agua(ctx, 4, 21, 30, 6, "#5fd0c8", "#2a8f9a");
  },
  desierto(ctx) { // acantilado costero de roca ocre, cactus y mar
    base(ctx, "#cfb48a", 50, 15);
    agua(ctx, 26, 22, 24, 6, "#4f9fd0", "#24608e");
    ctx.fillStyle = "#b8865a";
    ctx.beginPath(); ctx.moveTo(-46, 18); ctx.lineTo(-40, -8); ctx.lineTo(-18, -18); ctx.lineTo(4, -12); ctx.lineTo(12, 4); ctx.lineTo(14, 18); ctx.fill();
    ctx.fillStyle = "#9a6c46"; ctx.beginPath(); ctx.moveTo(4, -12); ctx.lineTo(12, 4); ctx.lineTo(14, 18); ctx.lineTo(2, 18); ctx.fill();
    ctx.strokeStyle = "rgba(255,230,190,.35)"; ctx.lineWidth = 0.8;
    for (const y of [-4, 4, 11]) { ctx.beginPath(); ctx.moveTo(-40, y); ctx.lineTo(8, y + 1); ctx.stroke(); }
    ctx.strokeStyle = "#4f7a3a"; ctx.lineCap = "round"; ctx.lineWidth = 3.4; // copao
    for (const [x, h] of [[-26, 16], [-8, 12]]) {
      ctx.beginPath(); ctx.moveTo(x, -16 + 18); ctx.lineTo(x, -16 + 18 - h); ctx.stroke();
      ctx.lineWidth = 2.4; ctx.beginPath(); ctx.moveTo(x, -6); ctx.lineTo(x - 5, -6); ctx.lineTo(x - 5, -11); ctx.stroke(); ctx.lineWidth = 3.4;
    }
    ctx.lineCap = "butt";
  },
  flores(ctx) { // desierto florido: suelo ocre cubierto de flores fucsia y amarillas
    base(ctx, "#c9ad84", 50, 15);
    cerro(ctx, 20, 26, 26, "#b99370", 0, 12); cerro(ctx, -22, 20, 22, "#ab8763", 0, 12);
    const cols = ["#d6409f", "#e86bb8", "#f2c230", "#b04fc8"];
    for (let k = 0; k < 46; k++) {
      const a = k * 2.399, r = Math.sqrt(k / 46);
      const x = Math.cos(a) * r * 40, y = 18 + Math.sin(a) * r * 11;
      ctx.fillStyle = cols[k % 4]; ctx.beginPath(); ctx.arc(x, y, 2.1, 0, TAU); ctx.fill();
    }
  },
  palmas(ctx) { // cerros secos de la costa central con palmas chilenas y bosque de niebla
    base(ctx, "#93a060", 48, 15);
    cerro(ctx, 6, 40, 34, "#8d8a66", 0, 12);
    ctx.fillStyle = "rgba(240,244,248,.55)"; // neblina
    ctx.beginPath(); ctx.ellipse(-6, -12, 34, 6, 0, 0, TAU); ctx.fill();
    for (const [x, y, h] of [[-30, 22, 34], [-14, 18, 28], [26, 21, 30]]) {
      ctx.strokeStyle = "#7d6a55"; ctx.lineWidth = 3.2; ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + 1, y - h); ctx.stroke();
      ctx.strokeStyle = "#3f7a3a"; ctx.lineWidth = 2.2; ctx.lineCap = "round";
      for (let k = 0; k < 7; k++) {
        const a = Math.PI * (1.05 + k * 0.15);
        ctx.beginPath(); ctx.moveTo(x + 1, y - h); ctx.quadraticCurveTo(x + 1 + Math.cos(a) * 8, y - h + Math.sin(a) * 8 - 2, x + 1 + Math.cos(a) * 13, y - h + Math.sin(a) * 6 + 5); ctx.stroke();
      }
      ctx.lineCap = "butt";
    }
  },
  cascada(ctx) { // río que cae en pozones escalonados entre bosque
    base(ctx, "#6f9a4a", 48, 15);
    ctx.fillStyle = "#7a7062";
    ctx.beginPath(); ctx.moveTo(-36, 18); ctx.lineTo(-26, -28); ctx.lineTo(24, -30); ctx.lineTo(34, 18); ctx.fill();
    const g = ctx.createLinearGradient(0, -30, 0, 20);
    g.addColorStop(0, "#e8f6fb"); g.addColorStop(1, "#5fb8d8");
    ctx.fillStyle = g;
    for (const [y, w] of [[-26, 7], [-12, 9], [2, 11]]) {
      ctx.fillRect(-w / 2, y, w, 12);
      ctx.fillStyle = "#3d9fc0"; ctx.beginPath(); ctx.ellipse(0, y + 13, w + 4, 3, 0, 0, TAU); ctx.fill(); ctx.fillStyle = g;
    }
    agua(ctx, 0, 21, 18, 4);
    for (const [x, y, h] of [[-40, 20, 18], [-30, 23, 22], [-20, 22, 14], [22, 22, 16], [32, 20, 22], [42, 19, 15]]) pino(ctx, x, y, h, "#2c6a36");
  },
  alerce(ctx) { // bosque húmedo de alerces altos, con helechos
    base(ctx, "#5e8c45", 48, 15);
    for (const [x, y, h, c] of [[-30, 20, 40, "#2b5e30"], [-12, 16, 52, "#244f2a"], [6, 20, 46, "#2f6b34"], [24, 16, 50, "#264f2b"], [38, 22, 32, "#33703a"]]) {
      ctx.fillStyle = "#6b4a32"; ctx.fillRect(x - 1.6, y - h * 0.35, 3.2, h * 0.35);
      ctx.fillStyle = c; ctx.beginPath(); ctx.ellipse(x, y - h * 0.62, h * 0.16, h * 0.36, 0, 0, TAU); ctx.fill();
      ctx.fillStyle = shade(c, 0.12); ctx.beginPath(); ctx.ellipse(x - h * 0.05, y - h * 0.7, h * 0.07, h * 0.2, 0, 0, TAU); ctx.fill();
    }
    ctx.fillStyle = "#5fa04e";
    for (const x of [-38, -20, -2, 16, 32]) { ctx.beginPath(); ctx.ellipse(x, 24, 7, 3, 0, 0, TAU); ctx.fill(); }
  },
  altiplano(ctx) { // salar blanco con lagunas rosadas y volcanes del altiplano
    base(ctx, "#c4b08a", 50, 15);
    cerro(ctx, -22, 40, 26, "#8a6f62", 0.3, 10); cerro(ctx, 18, 34, 24, "#97786a", 0.3, 10);
    ctx.fillStyle = "#f3f0e8"; ctx.beginPath(); ctx.ellipse(0, 18, 42, 9, 0, 0, TAU); ctx.fill();
    agua(ctx, -10, 18, 14, 4, "#e9a0b4", "#c76f8c");
    agua(ctx, 16, 20, 10, 3, "#7fd0d8", "#3f9fae");
    ctx.fillStyle = "#eb6f8e"; // flamencos, de puntito
    for (const [x, y] of [[-14, 17], [-8, 18], [-4, 17]]) { ctx.beginPath(); ctx.arc(x, y - 2, 1.4, 0, TAU); ctx.fill(); ctx.fillRect(x - 0.3, y - 1, 0.6, 2); }
  },
  isla(ctx) { // isla escarpada con acantilados verdes en mar abierto
    ctx.fillStyle = "rgba(10,30,50,.35)"; ctx.beginPath(); ctx.ellipse(3, 24, 48, 15, 0, 0, TAU); ctx.fill();
    agua(ctx, 0, 20, 48, 15, "#4f9fd0", "#1f5a86");
    ctx.fillStyle = "#e8f4fb"; ctx.beginPath(); ctx.ellipse(0, 18, 30, 7, 0, 0, TAU); ctx.fill(); // rompiente
    ctx.fillStyle = "#4f7d3a";
    ctx.beginPath(); ctx.moveTo(-28, 17); ctx.lineTo(-22, -10); ctx.lineTo(-8, -26); ctx.lineTo(4, -14); ctx.lineTo(14, -30); ctx.lineTo(24, -6); ctx.lineTo(28, 17); ctx.fill();
    ctx.fillStyle = "#6f5a44"; ctx.beginPath(); ctx.moveTo(-28, 17); ctx.lineTo(-24, 4); ctx.lineTo(26, 4); ctx.lineTo(28, 17); ctx.fill();
    ctx.fillStyle = "#3b6a2c"; ctx.beginPath(); ctx.moveTo(14, -30); ctx.lineTo(24, -6); ctx.lineTo(16, -6); ctx.fill();
  },
  fiordo(ctx) { // canal angosto entre paredes nevadas, el sur austral
    base(ctx, "#5f7f86", 50, 15);
    cerro(ctx, -24, 46, 26, "#56606a", 0.42, 16);
    cerro(ctx, 24, 42, 26, "#5e6a74", 0.42, 16);
    ctx.fillStyle = "#2f6f9a";
    ctx.beginPath(); ctx.moveTo(-4, -2); ctx.lineTo(4, -2); ctx.lineTo(22, 26); ctx.lineTo(-22, 26); ctx.fill();
    ctx.strokeStyle = "rgba(255,255,255,.35)"; ctx.lineWidth = 0.8;
    for (const y of [6, 14]) { ctx.beginPath(); ctx.moveTo(-y * 0.3, y); ctx.lineTo(y * 0.3, y); ctx.stroke(); }
    for (const [x, y, h] of [[-40, 22, 14], [-32, 24, 12], [34, 23, 13], [42, 21, 11]]) pino(ctx, x, y, h, "#2a5a36");
  },
  estepa(ctx) { // estepa patagónica: pasto amarillo, cráter bajo y cielo abierto
    base(ctx, "#b9a96a", 50, 15);
    ctx.fillStyle = "#8a7a52"; ctx.beginPath(); ctx.ellipse(-6, 10, 26, 9, 0, 0, TAU); ctx.fill();
    ctx.fillStyle = "#6a5a3c"; ctx.beginPath(); ctx.ellipse(-6, 9, 15, 4.5, 0, 0, TAU); ctx.fill();
    cerro(ctx, 30, 22, 18, "#857a5e", 0.25, 12);
    ctx.strokeStyle = "#d9c47a"; ctx.lineWidth = 1;
    for (let k = 0; k < 26; k++) {
      const x = -42 + ((k * 37) % 84), y = 16 + ((k * 13) % 12);
      ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x - 1.5, y - 5); ctx.moveTo(x, y); ctx.lineTo(x + 1.5, y - 5); ctx.stroke();
    }
  },
  // --- Patrimonio Mundial, cada uno con su dibujo ---
  unesco_valparaiso(ctx) { // casas de colores colgadas del cerro, con ascensor y el puerto
    base(ctx, "#8a9a6a", 50, 15);
    ctx.fillStyle = "#7d8a5a"; ctx.beginPath(); ctx.moveTo(-46, 18); ctx.quadraticCurveTo(-10, -40, 40, -30); ctx.lineTo(46, 18); ctx.fill();
    const cols = ["#e94f4f", "#f2c230", "#3a9ad9", "#5fbf6a", "#e98a3a", "#b06ad9", "#f0f0e8"];
    let k = 0;
    for (let r = 0; r < 4; r++) for (let c = 0; c < 6 - r; c++) {
      const x = -34 + c * 12 + r * 8, y = 6 - r * 11;
      box(ctx, x, y, 9, 7, 3, shade(cols[k % 7], 0.3), cols[k % 7], shade(cols[k % 7], -0.25)); k++;
    }
    ctx.strokeStyle = "#555"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(-38, 16); ctx.lineTo(-22, -16); ctx.stroke(); // ascensor
    box(ctx, -32, 0, 6, 5, 2, "#c94040", "#a83232", "#7a2424");
    agua(ctx, 30, 22, 18, 4, "#4f9fd0", "#24608e");
  },
  unesco_humberstone(ctx) { // oficina salitrera: galpón de calaminas y chimenea en el desierto
    base(ctx, "#cdb48a", 50, 15);
    box(ctx, -34, -6, 40, 22, 9, "#a9a29a", "#8f877c", "#6f675d");
    ctx.strokeStyle = "rgba(60,50,40,.35)"; ctx.lineWidth = 0.6;
    for (let x = -32; x < 6; x += 3) { ctx.beginPath(); ctx.moveTo(x, -5); ctx.lineTo(x, 15); ctx.stroke(); }
    ctx.fillStyle = "#7a4a2e"; ctx.fillRect(14, -48, 7, 64);
    ctx.fillStyle = "#5e3820"; ctx.fillRect(13, -50, 9, 3);
    box(ctx, 26, 6, 14, 10, 5, "#c9b090", "#ad9474", "#8a7254");
    ctx.strokeStyle = "#8a6a4a"; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(-40, 20); ctx.lineTo(40, 20); ctx.stroke(); // línea férrea
  },
  unesco_sewell(ctx) { // la ciudad de las escaleras: casas de colores en terrazas de la montaña
    base(ctx, "#8a8a78", 50, 15);
    cerro(ctx, 0, 60, 46, "#7d7468", 0.25, 16);
    const cols = ["#d84a3a", "#3a8ad9", "#e9b43a", "#4fae6a", "#e8e2d2"];
    for (let r = 0; r < 4; r++) for (let c = 0; c < 4; c++) {
      const x = -28 + c * 13 + (r % 2) * 5, y = 8 - r * 10;
      box(ctx, x, y, 9, 6, 3, shade(cols[(r + c) % 5], 0.3), cols[(r + c) % 5], shade(cols[(r + c) % 5], -0.25));
    }
    ctx.strokeStyle = "#c9b28a"; ctx.lineWidth = 1.6; ctx.beginPath(); ctx.moveTo(-6, 18); ctx.lineTo(-6, -26); ctx.stroke(); // escalera
    ctx.lineWidth = 0.6; for (let y = 16; y > -26; y -= 3) { ctx.beginPath(); ctx.moveTo(-8, y); ctx.lineTo(-4, y); ctx.stroke(); }
  },
  unesco_chiloe(ctx) { // iglesia de madera con torre, tejuelas y palafitos en el agua
    base(ctx, "#6f9a4a", 48, 15);
    agua(ctx, 24, 22, 22, 5, "#4f9fd0", "#24608e");
    box(ctx, -30, -6, 34, 22, 10, "#d8d0c0", "#f0e6c8", "#c9bd98");
    ctx.fillStyle = "#6a4a3a"; ctx.beginPath(); ctx.moveTo(-31, -6); ctx.lineTo(-13, -20); ctx.lineTo(-3, -26); ctx.lineTo(14, -12); ctx.lineTo(5, -6); ctx.fill();
    box(ctx, -18, -34, 10, 28, 4, "#e8dcc0", "#f6eed6", "#d6c9a8"); // torre
    ctx.fillStyle = "#5a3a2e"; ctx.beginPath(); ctx.moveTo(-18, -34); ctx.lineTo(-11, -52); ctx.lineTo(-4, -36); ctx.fill();
    ctx.fillStyle = "#3a5a8a"; ctx.fillRect(-15, -26, 4, 5); ctx.fillRect(-24, 4, 4, 8);
    for (const [x, c] of [[18, "#e94f4f"], [30, "#f2c230"]]) { // palafitos
      ctx.strokeStyle = "#5a4330"; ctx.lineWidth = 1; for (const dx of [1, 7]) { ctx.beginPath(); ctx.moveTo(x + dx, 10); ctx.lineTo(x + dx, 22); ctx.stroke(); }
      box(ctx, x, 2, 9, 8, 3, shade(c, 0.3), c, shade(c, -0.25));
    }
  },
  unesco_rapanui(ctx) { // ahu con moai mirando tierra adentro, isla con pasto y mar
    agua(ctx, 0, 20, 48, 15, "#4f9fd0", "#1f5a86");
    ctx.fillStyle = "#6f9a4a"; ctx.beginPath(); ctx.ellipse(0, 16, 38, 11, 0, 0, TAU); ctx.fill();
    ctx.fillStyle = "#7a7268"; ctx.fillRect(-30, 8, 60, 6); // ahu
    for (let k = 0; k < 5; k++) {
      const x = -24 + k * 12, h = 26 + (k % 2) * 4;
      ctx.fillStyle = "#6a6058";
      ctx.beginPath(); ctx.moveTo(x - 4.5, 8); ctx.lineTo(x - 4, 8 - h * 0.55); ctx.lineTo(x - 3.5, 8 - h); ctx.lineTo(x + 3.5, 8 - h); ctx.lineTo(x + 4.5, 8); ctx.fill();
      ctx.fillStyle = "#4e4640"; ctx.fillRect(x - 3.5, 8 - h * 0.78, 7, 2); // ceja
      ctx.fillRect(x - 1, 8 - h * 0.7, 2, h * 0.22); // nariz
      if (k % 2 === 0) { ctx.fillStyle = "#a0523a"; ctx.fillRect(x - 3.5, 8 - h - 4, 7, 4); } // pukao
    }
  },
  unesco_chinchorro(ctx) { // costa desértica de Arica con el morro y las momias en su tumba
    base(ctx, "#cfb48a", 50, 15);
    agua(ctx, 30, 22, 20, 5, "#4f9fd0", "#24608e");
    ctx.fillStyle = "#a8805a"; ctx.beginPath(); ctx.moveTo(-6, 18); ctx.lineTo(4, -26); ctx.lineTo(18, -30); ctx.lineTo(22, 18); ctx.fill(); // morro
    ctx.fillStyle = "#8a6646"; ctx.beginPath(); ctx.moveTo(18, -30); ctx.lineTo(22, 18); ctx.lineTo(14, 18); ctx.fill();
    ctx.fillStyle = "#5a4330"; ctx.beginPath(); ctx.ellipse(-24, 16, 18, 6, 0, 0, TAU); ctx.fill(); // tumba
    for (const x of [-32, -24, -16]) {
      ctx.fillStyle = "#2a2420"; ctx.beginPath(); ctx.ellipse(x, 15, 2.6, 7, 0, 0, TAU); ctx.fill(); // momia de pasta negra
      ctx.fillStyle = "#c9a45c"; ctx.fillRect(x - 1.4, 10, 2.8, 1);
    }
  },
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
export { PAINT, plaque }; // para dev/maravillas.html (muestrario)
