// Chile: el resto del mundo bajo el mapa, para que no termine en el borde de los hexágonos (data/mundo.json y
// data/mundo_relieve.png de chile/mundo.py). Fuera del rectángulo del mapa se pinta el relieve real de Sudamérica con el
// mismo tono «apagado» que la grilla le da a Argentina, Bolivia y Perú (world.js), con las fronteras y los nombres.
const EDGE = "rgba(200,210,225,.32)", COAST = "rgba(160,190,220,.22)";

// No espera sus datos: el cargador instala las extensiones en orden y las demás (capas, islas, vista de comuna) no
// deben quedar atrás de esta descarga.
// app.mundoListo: se cumple cuando la imagen del relieve ya cargó (la pantalla de carga espera esto).
export function install(app) {
  let listo;
  app.mundoListo = new Promise((ok) => (listo = ok));
  app.loadData("mundo").then((data) => { if (data?.countries?.length) montar(app, data, listo); else listo(); }).catch(() => listo());
}

function montar(app, data, listo) {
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
  if (!rel) listo();
  if (rel) {
    const im = new Image();
    im.onload = () => { img = im; app.w.tapaMundo = true; app.invalidate?.(); listo(); };
    im.onerror = () => listo();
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
    // Por tramos: los hexágonos seguidos de una fila que no son Chile van en un solo polígono (de a uno serían cientos de
    // miles de subtrazos y el recorte congela la página). Esquinas: 0 arriba-der, 1 abajo-der, 2 abajo, 3 abajo-izq,
    // 4 arriba-izq, 5 arriba; el contorno va en el mismo sentido que el rectángulo grande.
    const fuera = (i) => !(own[i] >= 0 || (w.water || w.raw.water)?.[i] === 3); // todo lo que no es Chile, salvo los lagos
    const P = (i, k) => [g.cx(i) + K[k][0], g.cy(i) + K[k][1]];
    // Donde los dos vecinos de arriba (o de abajo) tampoco son Chile, el borde va recto a la altura de la punta: se mete
    // en ellos, que igual son zona. Así el mar abierto son unos pocos tramos rectos y no cientos de miles de esquinas.
    const fueraN = (n) => n < 0 || fuera(n);
    const hw = (g.W / 2) * 1.03, tip = g.R * 1.03;
    let pts = [];
    const add = (x, y) => {
      const n = pts.length;
      // tramo horizontal: se estira el último punto en vez de agregar otro
      if (n >= 4 && pts[n - 1] === y && pts[n - 3] === y) pts[n - 2] = x;
      else pts.push(x, y);
    };
    for (let r = 0; r < g.rows; r++) {
      for (let c = 0; c < g.cols; c++) {
        const a = r * g.cols + c;
        if (!fuera(a)) continue;
        let b = a;
        while (c + 1 < g.cols && fuera(b + 1)) { b++; c++; }
        pts = [];
        for (let i = a; i <= b; i++) {
          if (fueraN(g.neighbour(i, 4)) && fueraN(g.neighbour(i, 5))) { const x = g.cx(i), y = g.cy(i) - tip; add(x - hw, y); add(x + hw, y); }
          else { add(...P(i, 4)); add(...P(i, 5)); }
        }
        add(...P(b, 0)); add(...P(b, 1));
        for (let i = b; i >= a; i--) {
          if (fueraN(g.neighbour(i, 1)) && fueraN(g.neighbour(i, 2))) { const x = g.cx(i), y = g.cy(i) + tip; add(x + hw, y); add(x - hw, y); }
          else { add(...P(i, 2)); add(...P(i, 3)); }
        }
        z.moveTo(pts[0], pts[1]);
        for (let k = 2; k < pts.length; k += 2) z.lineTo(pts[k], pts[k + 1]);
        z.closePath();
      }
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
