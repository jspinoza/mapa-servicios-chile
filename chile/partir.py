"""Parte las lentes nacionales para cargarlas por partes (se corre al final, después de todos los scripts que escriben
web/data/lenses.json, que sigue siendo el archivo completo del pipeline):
  web/data/lentes/index.json  → solo la descripción de cada lente (sin valores): lo que se baja al abrir
  web/data/lentes/<id>.json   → los valores de esa lente SOLO en los hexágonos de Chile (owner >= 0, en orden de índice);
                                el mapa la baja cuando se elige y la expande a la grilla completa."""
import json, os, shutil

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "data")
owner = json.load(open(os.path.join(DATA, "world.json"), encoding="utf-8"))["owner"]
chile = [i for i, o in enumerate(owner) if o >= 0]
lf = json.load(open(os.path.join(DATA, "lenses.json"), encoding="utf-8"))
out = os.path.join(DATA, "lentes")
shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
total = 0
for l in lf["lenses"]:
    v = l.pop("values")
    s = json.dumps([v[i] for i in chile], separators=(",", ":"))
    open(os.path.join(out, l["id"] + ".json"), "w").write(s)
    total += len(s)
json.dump(lf, open(os.path.join(out, "index.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(f"lentes: {len(lf['lenses'])} archivos, {total / 1e6:.1f} MB en total ({len(chile)} hexágonos de Chile de {len(owner)})")
