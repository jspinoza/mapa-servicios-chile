// Chile: el resto del mundo bajo el mapa, para que no termine en el borde de los hexágonos (data/mundo.json y
// data/mundo_relieve.png de chile/mundo.py). Fuera del rectángulo del mapa se pinta el relieve real de Sudamérica con el
// mismo tono «apagado» que la grilla le da a Argentina, Bolivia y Perú (world.js), con las fronteras y los nombres.
const EDGE = "rgba(200,210,225,.32)", COAST = "rgba(160,190,220,.22)";

// No espera sus datos: el cargador instala las extensiones en orden y las demás (capas, islas, vista de comuna) no
// deben quedar atrás de esta descarga.
export function install(app) {
  app.loadData("mundo").then((data) => { if (data?.countries?.length) montar(app, data); }).catch(() => {});
}

function montar(app, data) {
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
  // Zona donde va el mundo: todo lo que está fuera del rectángulo del mapa MÁS los hexágonos de la grilla que no son
  // Chile (Argentina, Bolivia, Perú y el mar; los lagos no), para que el resto del mundo se vea igual a ambos lados del borde. Enrollado: el
  // rectángulo grande en un sentido, el del mapa en el otro (hueco) y los hexágonos en el primero (rellenan).
  let zona = null;
  const zonaDe = (w) => {
    if (zona) return zona;
    const W = w.raw.width, H = w.raw.height, big = 1e5, g = w.grid, own = w.raw.owner;
    const z = new Path2D();
    z.moveTo(-big, -big); z.lineTo(W + big, -big); z.lineTo(W + big, H + big); z.lineTo(-big, H + big); z.closePath();
    z.moveTo(0, 0); z.lineTo(0, H); z.lineTo(W, H); z.lineTo(W, 0); z.closePath();
    const K = g.corners.map(([x, y]) => [x * 1.03, y * 1.03]);
    const orden = [0, 1, 2, 3, 4, 5]; // ángulo creciente con y hacia abajo: mismo sentido que el rectángulo grande
    for (let i = 0; i < g.size; i++) {
      if (own[i] >= 0 || (w.water || w.raw.water)?.[i] === 3) continue; // todo lo que no es Chile, salvo los lagos
      const x = g.cx(i), y = g.cy(i);
      orden.forEach((k, n) => (n ? z.lineTo : z.moveTo).call(z, x + K[k][0], y + K[k][1]));
      z.closePath();
    }
    return (zona = z);
  };
  app.registerStaticLayer({
    // después de la tierra y la grilla (z 40) y antes de ríos y fronteras (z 50): la frontera amarilla de Chile queda
    // encima. Va sobre los hexágonos extranjeros y fuera del mapa.
    id: "mundo", z: 45,
    sig: () => (img ? "img" : "plano"),
    draw(ctx, vp, w) {
      if (w !== app.w) return; // la grilla fina no
      const s = vp.s, W = w.raw.width, H = w.raw.height;
      ctx.save();
      ctx.clip(zonaDe(w), "nonzero");
      if (img) {
        // más allá de la imagen, el mismo océano profundo que trae ella en sus bordes
        ctx.fillStyle = "rgb(17,37,61)";
        ctx.fillRect(-1e5, -1e5, 2e5 + W, 2e5 + H);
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
