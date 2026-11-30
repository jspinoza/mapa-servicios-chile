"""Escribe web/data/detalle/index.json: la caja (en km del mapa) de cada grilla fina, para que main.js cargue la región que se mira."""
import json, math, os
from simular_rm import detalles, DATA

out = []
for d, r in detalles():
    g = json.load(open(os.path.join(d, "world.json"), encoding="utf-8"))["grid"]
    R = g["radius"]
    out.append({"region": r, "radius": R, "x0": round(g["ox"], 1), "y0": round(g["oy"], 1),
                "x1": round(g["ox"] + (g["cols"] + .5) * math.sqrt(3) * R, 1), "y1": round(g["oy"] + (g["rows"] + .5) * 1.5 * R, 1)})
json.dump(out, open(os.path.join(DATA, "detalle", "index.json"), "w"), separators=(",", ":"))
print("detalle/index.json:", ", ".join(f"{o['region']} ({o['radius']} km)" for o in out))
