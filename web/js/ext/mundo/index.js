// Chile: el resto del mundo bajo el mapa, para que no termine en el borde de los hexágonos (data/mundo.json y
// data/mundo_relieve.png de chile/mundo.py). Fuera del rectángulo del mapa se pinta el relieve real de Sudamérica con el
// mismo tono «apagado» que la grilla le da a Argentina, Bolivia y Perú (world.js), con las fronteras y los nombres.
const EDGE = "rgba(200,210,225,.32)", COAST = "rgba(160,190,220,.22)";

export async function install(app) {
  const data = await app.loadData("mundo").catch(() => null);
  if (!data?.countries?.length) return;
  const paises = data.countries.map((c) => {
    const path = new Path2D();
    let area = 0, cx = 0, cy = 0;
    for (const r of c.rings) {
      path.moveTo(r[0], r[1]);
      for (let i = 2; i < r.length; i += 2) path.lineTo(r[i], r[i + 1]);
      path.closePath();
      let a = 0, ax = 0, ay = 0; // centro del anillo más grande, para el nombre
      for (let i = 0; i < r.length; i += 2) {
        const j = (i + 2) % r.length, f = r[i] * r[j + 1] - r[j] * r[i + 1];
        a += f; ax += (r[i] + r[j]) * f; ay += (r[i + 1] + r[j + 1]) * f;
      }
      if (Math.abs(a) > Math.abs(area)) { area = a; cx = ax / (3 * a); cy = ay / (3 * a); }
    }
    return { name: c.name, path, x: cx, y: cy, area: Math.abs(area / 2) };
  });
  // relieve (imagen en km del mapa); mientras carga, la silueta va en color plano
  const rel = data.relieve;
  let img = null;
  if (rel) {
    const im = new Image();
    im.onload = () => { img = im; app.invalidate?.(); };
    im.src = `data/${rel.src}`;
  }
  app.registerStaticLayer({
    // sobre la niebla del borde (z 70), recortada a lo que queda FUERA del rectángulo del mapa: dentro, la grilla ya
    // dibuja los países vecinos con sus hexágonos
    id: "mundo", z: 72,
    sig: () => (img ? "img" : "plano"),
    draw(ctx, vp, w) {
      const s = vp.s, W = w.raw.width, H = w.raw.height, big = 1e5;
      const fuera = new Path2D();
      fuera.rect(-big, -big, 2 * big + W, 2 * big + H);
      fuera.rect(0, 0, W, H);
      ctx.save();
      ctx.clip(fuera, "evenodd");
      if (img) {
        ctx.imageSmoothingQuality = "high";
        ctx.drawImage(img, rel.x0, rel.y0, rel.x1 - rel.x0, rel.y1 - rel.y0);
      } else {
        ctx.fillStyle = "#3e4652";
        for (const p of paises) ctx.fill(p.path);
      }
      ctx.lineJoin = "round";
      ctx.strokeStyle = COAST; ctx.lineWidth = 2.5 / s;
      for (const p of paises) ctx.stroke(p.path);
      ctx.strokeStyle = EDGE; ctx.lineWidth = 1 / s; ctx.setLineDash([5 / s, 4 / s]);
      for (const p of paises) ctx.stroke(p.path);
      ctx.setLineDash([]);
      ctx.restore(); // los nombres, sin recorte
      // nombres de los países que se ven grandes, en mayúsculas espaciadas
      ctx.font = `600 ${13 / s}px Georgia, serif`;
      ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.lineWidth = 3 / s; ctx.strokeStyle = "rgba(15,22,32,.6)"; ctx.fillStyle = "rgba(225,230,238,.7)";
      for (const p of paises) {
        if (p.area * s * s < 9000 || (p.x > 0 && p.x < W && p.y > 0 && p.y < H)) continue;
        const t = p.name.toUpperCase().split("").join(" ");
        ctx.strokeText(t, p.x, p.y); ctx.fillText(t, p.x, p.y);
      }
    },
  });
}
