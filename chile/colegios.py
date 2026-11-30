"""COLEGIOS como íconos del mapa (rubro Educación): los establecimientos en funcionamiento del directorio Mineduc 2026.

Uso:  .venv/bin/python chile/colegios.py      (después de build.py, nacional y grillas finas)

Un ícono por colegio en su coordenada, con su color según la dependencia y su matrícula en el detalle.
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
from pipeline.core.hexgrid import HexGrid  # noqa: E402
from simular_rm import proj, detalles  # noqa: E402
import islas  # noqa: E402

DATA = os.path.join(ROOT, "web", "data")
TIPOS = [  # COD_DEPE2 del directorio Mineduc
    ("col_municipal", "Colegio municipal", "🏫", "d-campus", "#2a5f86", "Colegios municipales y de corporaciones municipales (Mineduc 2026).", "1"),
    ("col_subvencionado", "Particular subvencionado", "🏫", "d-campus", "#3f7a4a", "Colegios particulares subvencionados (Mineduc 2026).", "2"),
    ("col_pagado", "Particular pagado", "🏫", "d-campus", "#7a4a8a", "Colegios particulares pagados (Mineduc 2026).", "3"),
    ("col_delegada", "Administración delegada", "🏫", "d-campus", "#8a6a2a", "Liceos técnicos de administración delegada (Mineduc 2026).", "4"),
    ("col_slep", "Servicio Local (SLEP)", "🏫", "d-campus", "#1f4f9a", "Colegios de los Servicios Locales de Educación Pública (Mineduc 2026).", "5"),
]
POR_DEPE = {t[6]: t[0] for t in TIPOS}


def num(x):
    try:
        return float(str(x).strip().replace(",", "."))
    except ValueError:
        return None


def main():
    pts = []
    for r in csv.DictReader(open(os.path.join(HERE, "raw", "colegios.csv"), encoding="utf-8-sig"), delimiter=";"):
        if r["ESTADO_ESTAB"].strip() != "1":
            continue
        lat, lon = num(r["LATITUD"]), num(r["LONGITUD"])
        if lat is None or lon is None or lat == 0:
            continue
        t = POR_DEPE.get(r["COD_DEPE2"].strip())
        if not t:
            continue
        mat = int(num(r["MAT_TOTAL"]) or 0)
        rural = " · rural" if r["RURAL_RBD"].strip() == "1" else ""
        pago = r["PAGO_MENSUAL"].strip().title()
        det = f"RBD {r['RBD']} · {mat:,} estudiantes".replace(",", ".") + rural + (f" · mensualidad {pago.lower()}" if pago else "")
        pts.append((t, r["NOM_RBD"].strip().title(), det, lon, lat, 3 if mat >= 1000 else 2 if mat >= 300 else 1, int(r["COD_COM_RBD"])))
    print(f"colegios: {len(pts)} en funcionamiento con coordenadas")
    pr = json.load(open(os.path.join(DATA, "world.json"), encoding="utf-8"))["projection"]
    abbr = {int(s["fips"]): s["abbr"] for s in json.load(open(os.path.join(DATA, "world.json"), encoding="utf-8"))["states"]}
    ids = {t[0] for t in TIPOS}
    for base, solo in [(DATA, None)] + detalles():
        world = json.load(open(os.path.join(base, "world.json"), encoding="utf-8"))
        g = world["grid"]
        grid = HexGrid(g["radius"], g["cols"], g["rows"])
        ox, oy = g.get("ox", 0.0), g.get("oy", 0.0)
        rp = os.path.join(base, "resources.json")
        res = json.load(open(rp, encoding="utf-8"))
        res["items"] = [it for it in res["items"] if it["type"] not in ids]
        res["types"] = [t for t in res["types"] if t["id"] not in ids]
        for tid, name, emo, ic, col, desc, _ in TIPOS:
            res["types"].append({"id": tid, "name": name, "category": "educacion", "emoji": emo, "icon": ic, "color": col,
                                 "unit": None, "description": desc, "source": "mineduc"})
        n = 0
        for tipo, nombre, det, lon, lat, val, cut in pts:
            if solo and cut // 1000 != solo:
                continue
            x, y = proj(*islas.fwd(lon, lat), pr)
            cell = grid.cell_at(x - ox, y - oy)
            if cell is None or cell < 0:
                continue
            res["items"].append({"type": tipo, "name": nombre, "value": val, "detail": det, "x": round(x, 2), "y": round(y, 2),
                                 "cell": cell, "state": abbr.get(cut // 1000), "cbsa": str(cut), "comuna": str(cut)})
            n += 1
        with open(rp, "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, separators=(",", ":"))
        print(f"  {os.path.relpath(rp, ROOT)}: {n} colegios")


if __name__ == "__main__":
    main()
