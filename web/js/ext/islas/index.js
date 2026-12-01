// Chile: marcos de los recuadros de las islas oceánicas (world.json → insets, de chile/islas.py y chile/build.py).
// Rapa Nui, Juan Fernández, las Desventuradas y el Territorio Chileno Antártico se dibujan en el mar frente a su latitud, agrandadas: el marco punteado y
// el rótulo dicen que no están ahí ni a esa escala.
export function install(app) {
  // la Antártica va a tamaño real, en su lugar: sin marco
  const insets = (app.data?.world?.insets || []).filter((b) => b.id !== "antartica");
  if (!insets.length) return;
  app.registerOverlay({
    id: "islas-recuadros", z: 30,
    draw(ctx, cam) {
      const s = cam.scale;
      if (app.w.grid.R * s < 0.4) return; // también en la vista general: que se entienda que no están ahí
      ctx.save();
      for (const b of insets) {
        ctx.setLineDash([6 / s, 4 / s]);
        ctx.lineWidth = 1.6 / s;
        ctx.strokeStyle = "rgba(243,210,122,.85)";
        ctx.strokeRect(b.x0, b.y0, b.x1 - b.x0, b.y1 - b.y0);
        ctx.setLineDash([]);
        if (app.w.grid.R * s < 1.2) continue; // de lejos, solo el marco (los nombres se amontonarían)
        const fs = Math.max(9, Math.min(13, app.w.grid.R * s * 0.9)) / s;
        ctx.font = `600 ${fs}px Georgia, serif`;
        ctx.textBaseline = "bottom";
        const t1 = b.name, t2 = `${b.dist} · ×${b.scale}`;
        ctx.lineWidth = 3 / s; ctx.strokeStyle = "rgba(12,22,34,.85)"; ctx.fillStyle = "#f3d27a";
        ctx.strokeText(t1, b.x0, b.y0 - fs * 1.15); ctx.fillText(t1, b.x0, b.y0 - fs * 1.15);
        ctx.font = `${fs * 0.85}px Georgia, serif`; ctx.fillStyle = "#d9cfae";
        ctx.strokeText(t2, b.x0, b.y0 - 2 / s); ctx.fillText(t2, b.x0, b.y0 - 2 / s);
      }
      ctx.restore();
    },
  });
}
