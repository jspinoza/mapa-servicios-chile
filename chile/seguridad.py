"""SEGURIDAD: Carabineros, PDI, Bomberos y Defensa como íconos del mapa (se suman a los establecimientos de salud).

Uso:  python3 chile/seguridad.py      (después de build.py; agrega los tipos a resources.json nacional y al detalle RM)

Fuentes (chile/raw/seguridad/NOTAS.md):
  * Carabineros: cuarteles (comisarías, subcomisarías, tenencias y retenes) con su comuna; sin prefecturas ni zonas.
  * Bomberos: compañías de todo Chile (bomberos.cl, oct. 2024).
  * PDI: unidades operativas (capa antigua, anterior a la región de Ñuble: puede estar incompleta).
  * Defensa: OpenStreetMap, filtrado a bases, cuarteles, bases navales y aeródromos con nombre (no hay listado oficial abierto).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
from pipeline.core.hexgrid import HexGrid  # noqa: E402
from datos_reales import Comunas  # noqa: E402
from simular_rm import proj, detalles  # noqa: E402

SEG = os.path.join(HERE, "raw", "seguridad")
DATA = os.path.join(ROOT, "web", "data")

TIPOS = [
    ("carabineros", "Carabineros", "🚓", "g-carabineros", "#2d6a2d",
     "Cuarteles de Carabineros de Chile: comisarías, subcomisarías, tenencias y retenes (SENAPRED, 2024)."),
    ("pdi", "PDI", "🕵️", "g-pdi", "#1f3f7a", "Unidades operativas de la Policía de Investigaciones (capa anterior a 2018: puede estar incompleta)."),
    ("bomberos", "Bomberos", "🚒", "g-bomberos", "#c1121f", "Compañías de Bomberos de Chile (bomberos.cl, octubre 2024)."),
    ("militar", "Defensa", "🎖️", "g-militar", "#5a5a32",
     "Bases, cuarteles, bases navales y aeródromos militares con nombre (OpenStreetMap: no hay listado oficial abierto)."),
]
VALOR = {"COMISARIA": 3, "SUBCOMISARIA": 2, "TENENCIA": 1, "TENENCIA DE CARRETERAS": 1, "RETEN": 1}


def feats(nombre):
    return json.load(open(os.path.join(SEG, nombre), encoding="utf-8"))["features"]


def puntos():
    out = []
    for f in feats("carabineros_cuarteles.geojson"):
        p = f["properties"]
        tipo = (p.get("tipo") or "").upper()
        if tipo not in VALOR:
            continue  # prefecturas y zonas: unidades administrativas
        out.append(("carabineros", p["nombre"].title(), tipo.title(), p["lon"], p["lat"], VALOR[tipo]))
    for f in feats("bomberos_companias.geojson"):
        p = f["properties"]
        det = f"Cuerpo de Bomberos de {p.get('cuerpo') or p.get('comuna')}" + (f" · {p['direccion']}" if p.get("direccion") else "")
        out.append(("bomberos", p["nombre"], det, p["longitud"], p["latitud"], 1))
    for f in feats("pdi_unidades_operativas.geojson"):
        p = f["properties"]
        det = (p.get("TIPO_UNID") or "").title() + (f" · {p['NOM_VIAL'].title()} {p.get('NUM_2') or ''}".rstrip() if p.get("NOM_VIAL") else "")
        out.append(("pdi", (p.get("NOM_UNID") or "PDI").title(), det, p["POINT_X"], p["POINT_Y"], 2 if p.get("TIPO_UNID") == "CUARTEL" else 1))
    osm = json.load(open(os.path.join(SEG, "osm_military.json"), encoding="utf-8"))["elements"]
    UTIL = {"barracks", "base", "naval_base", "airfield", "office", "training_area"}
    for e in osm:
        t = e.get("tags", {})
        if t.get("military") not in UTIL or not t.get("name"):
            continue
        lat = e.get("lat") or (e.get("center") or {}).get("lat")
        lon = e.get("lon") or (e.get("center") or {}).get("lon")
        if lat is None:
            continue
        det = {"barracks": "Cuartel", "base": "Base", "naval_base": "Base naval", "airfield": "Aeródromo militar",
               "office": "Oficina", "training_area": "Zona de entrenamiento"}[t["military"]]
        out.append(("militar", t["name"], det, lon, lat, 2 if t["military"] in ("base", "naval_base", "airfield") else 1))
    return out


def main():
    com = Comunas()
    pts = puntos()
    base_items = []
    for tipo, nombre, det, lon, lat, val in pts:
        cut = com.de(lon, lat)
        if cut is None:
            continue
        base_items.append((tipo, nombre, det, lon, lat, val, cut))
    print(f"seguridad: {len(base_items)} de {len(pts)} puntos dentro de Chile")
    for base, solo_region in [(DATA, None)] + detalles():
        world = json.load(open(os.path.join(base, "world.json"), encoding="utf-8"))
        g = world["grid"]
        grid = HexGrid(g["radius"], g["cols"], g["rows"])
        ox, oy = g.get("ox", 0.0), g.get("oy", 0.0)
        pr = json.load(open(os.path.join(DATA, "world.json"), encoding="utf-8"))["projection"]
        abbr = {int(s["fips"]): s["abbr"] for s in json.load(open(os.path.join(DATA, "world.json"), encoding="utf-8"))["states"]}
        rp = os.path.join(base, "resources.json")
        res = json.load(open(rp, encoding="utf-8"))
        res["items"] = [it for it in res["items"] if it["type"] not in {t[0] for t in TIPOS}]
        res["types"] = [t for t in res["types"] if t["id"] not in {t[0] for t in TIPOS}]
        for tid, name, emo, ic, col, desc in TIPOS:
            res["types"].append({"id": tid, "name": name, "category": "seguridad", "emoji": emo, "icon": ic, "color": col,
                                 "unit": None, "description": desc, "source": "seguridad"})
        n = 0
        for tipo, nombre, det, lon, lat, val, cut in base_items:
            if solo_region and cut // 1000 != solo_region:
                continue
            x, y = proj(lon, lat, pr)
            cell = grid.cell_at(x - ox, y - oy)
            if cell is None or cell < 0:
                continue
            res["items"].append({"type": tipo, "name": nombre, "value": val, "detail": det, "x": round(x, 2), "y": round(y, 2),
                                 "cell": cell, "state": abbr.get(cut // 1000), "cbsa": str(cut), "comuna": str(cut)})
            n += 1
        with open(rp, "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, separators=(",", ":"))
        print(f"  {os.path.relpath(rp, ROOT)}: {n} de seguridad")


if __name__ == "__main__":
    main()
