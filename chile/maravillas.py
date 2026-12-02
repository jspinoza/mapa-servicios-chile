"""MARAVILLAS REALES y patrimonio (reemplazan las maravillas simuladas; los recursos —minas, centrales— siguen simulados).

Uso:  python3 chile/maravillas.py      (después de build.py y simular_rm.py)

  * web/data/maravillas.json: sitios de Patrimonio Mundial de la UNESCO en el mapa continental, parques nacionales de CONAF
    (SNASPE) y los lugares emblemáticos de Santiago; ext/maravillas los dibuja.
  * resources.json (nacional y detalle RM): Monumentos Nacionales del Consejo de Monumentos Nacionales como íconos
    (monumentos históricos, zonas típicas y santuarios de la naturaleza), del rubro Territorio.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
from pipeline.core.hexgrid import HexGrid  # noqa: E402
from simular_rm import proj, detalles  # noqa: E402
from islas import es_isla  # noqa: E402

MAR = os.path.join(HERE, "raw", "maravillas")
DATA = os.path.join(ROOT, "web", "data")

# Patrimonio Mundial en el mapa continental (Rapa Nui queda fuera del mapa; el Qhapaq Ñan es un camino de 1.000 km)
UNESCO = [
    ("unesco_valparaiso", "Barrio histórico de Valparaíso", -71.6290, -33.0400, 2003, "Patrimonio Mundial (UNESCO, 2003): el puerto, sus cerros y ascensores."),
    ("unesco_humberstone", "Salitreras Humberstone y Santa Laura", -69.7944, -20.2083, 2005, "Patrimonio Mundial (UNESCO, 2005): oficinas salitreras del desierto de Atacama."),
    ("unesco_sewell", "Campamento minero de Sewell", -70.3830, -34.0840, 2006, "Patrimonio Mundial (UNESCO, 2006): la ciudad de las escaleras, en la cordillera."),
    ("unesco_chiloe", "Iglesias de Chiloé", -73.7620, -42.4820, 2000, "Patrimonio Mundial (UNESCO, 2000): 16 iglesias de madera del archipiélago."),
    ("unesco_rapanui", "Parque Nacional Rapa Nui", -109.29, -27.125, 1995, "Patrimonio Mundial (UNESCO, 1995): los moai y la cultura rapanui."),
    ("unesco_chinchorro", "Cultura Chinchorro", -70.3230, -18.4870, 2021, "Patrimonio Mundial (UNESCO, 2021): las momias artificiales más antiguas del mundo."),
]
# lugares emblemáticos de Santiago (reales; antes estaban en la simulación)
SANTIAGO = [
    ("moneda", "Palacio de La Moneda", -70.6540, -33.4429, "Sede del gobierno (1805), obra de Joaquín Toesca."),
    ("gran_torre", "Gran Torre Santiago", -70.6063, -33.4171, "El edificio más alto de Sudamérica: 300 m."),
    ("virgen", "Cerro San Cristóbal", -70.6330, -33.4250, "La Virgen y el Parque Metropolitano, el parque urbano más grande de Chile."),
    ("yeso", "Embalse El Yeso", -70.0890, -33.6760, "Reserva de agua potable de Santiago, en el Cajón del Maipo."),
]
# Parques: nombre bien escrito (SNASPE los trae sin tildes ni apóstrofos) y el dibujo que le toca según el paisaje
NOMBRE_PARQUE = {
    "Bernardo OHiggins": "Bernardo O'Higgins", "Alberto D Agostini": "Alberto de Agostini",
    "Archipielago Juan Fernandez": "Archipiélago Juan Fernández", "Conguillio": "Conguillío", "Volcan Isluga": "Volcán Isluga",
    "Vicente Perez Rosales": "Vicente Pérez Rosales", "Rio Clarillo": "Río Clarillo", "Chiloe": "Chiloé",
    "Pan De Azucar": "Pan de Azúcar", "Cabo De Hornos": "Cabo de Hornos", "Laguna Del Laja": "Laguna del Laja",
    "Llanos De Challe": "Llanos de Challe", "Torres Del Paine": "Torres del Paine", "Isla Guamblin": "Isla Guamblin",
    "Kawesqar": "Kawésqar", "Hornopiren": "Hornopirén", "Pumalin": "Pumalín", "Nonguen": "Nonguén",
    "Pali-Aike": "Pali Aike", "Glaciares de Santiago": "Glaciares de Santiago",
}
DIBUJO_PARQUE = {
    "volcan": ["Villarrica", "Puyehue", "Volcán Isluga", "Lauca", "Nevado Tres Cruces", "Llullaillaco", "Vicente Pérez Rosales",
               "Melimoyu", "Corcovado", "Hornopirén", "Laguna del Laja"],
    "araucaria": ["Conguillío", "Nahuelbuta", "Tolhuaca", "Huerquehue"],
    "glaciar": ["Bernardo O'Higgins", "Laguna San Rafael", "Glaciares de Santiago", "Queulat", "Alberto de Agostini"],
    "torres": ["Torres del Paine", "Cerro Castillo"],
    "desierto": ["Pan de Azúcar", "Llanos de Challe", "Morro Moreno"],
    "flores": ["Desierto Florido"],
    "palmas": ["La Campana", "Fray Jorge"],
    "cascada": ["Radal Siete Tazas", "Río Clarillo"],
    "alerce": ["Alerce Andino", "Alerce Costero", "Pumalín", "Nonguén", "Chiloé"],
    "altiplano": ["Salar del Huasco"],
    "isla": ["Archipiélago Juan Fernández", "Isla Guamblin", "Isla Magdalena"],
    "fiordo": ["Kawésqar", "Yendegaia", "Cabo de Hornos"],
    "estepa": ["Pali Aike", "Patagonia"],
}
PARQUE_DIBUJO = {n: d for d, ns in DIBUJO_PARQUE.items() for n in ns}


CAT = {"Monumento Histórico": ("monumento", "Monumento histórico"), "Zona Típica o Pintoresca": ("zona_tipica", "Zona típica"),
       "Santuario de la Naturaleza": ("santuario", "Santuario de la naturaleza")}
TIPOS = [
    ("monumento", "Monumento histórico", "🏛️", "p-monumento", "#8a6a3a", "Monumentos históricos declarados (Consejo de Monumentos Nacionales, 2022)."),
    ("zona_tipica", "Zona típica", "🏘️", "p-zona", "#a0522d", "Zonas típicas o pintorescas: barrios y pueblos protegidos (CMN, 2022)."),
    ("santuario", "Santuario de la naturaleza", "🌿", "p-santuario", "#3a7d44", "Santuarios de la naturaleza (CMN, 2022)."),
]


def centro(geom):
    if geom["type"] in ("Point",):
        return geom["coordinates"][:2]
    if geom["type"] == "MultiPoint":
        return geom["coordinates"][0][:2]
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    ring = max((p[0] for p in polys), key=len)
    return sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)


def main():
    pr = json.load(open(os.path.join(DATA, "world.json"), encoding="utf-8"))["projection"]
    items = []
    for mid, name, lon, lat, anio, desc in UNESCO:
        x, y = proj(lon, lat, pr)
        items.append({"id": mid, "paint": mid, "name": name, "kind": "maravilla", "x": round(x, 3), "y": round(y, 3), "desc": desc})
    for mid, name, lon, lat, desc in SANTIAGO:
        x, y = proj(lon, lat, pr)
        items.append({"id": mid, "paint": mid, "name": name, "kind": "maravilla", "x": round(x, 3), "y": round(y, 3), "desc": desc})
    sn = json.load(open(os.path.join(MAR, "snaspe_conaf.geojson"), encoding="utf-8"))["features"]
    for f in sn:
        p = f["properties"]
        if p.get("CATEGORIA") != "Parque Nacional" or "Rapa Nui" in (p.get("NOMBRE_TOT") or ""):
            continue
        lon, lat = centro(f["geometry"])
        if lat > -17 or lat < -56 or (lon < -76 and not es_isla(lon, lat)):
            continue
        x, y = proj(lon, lat, pr)
        sup = (p.get("SUPERFICIE") or "").replace(".", "").replace(",", ".")
        desc = f"Parque nacional (CONAF, SNASPE)" + (f": {float(sup):,.0f} ha".replace(",", ".") if sup else "") + "."
        corto = (p.get("NOMBRE_TOT") or p.get("NOMBRE_UNI") or "").replace("Parque Nacional ", "").strip()
        corto = NOMBRE_PARQUE.get(corto, corto)
        nombre = "Parque Nacional " + corto
        if any(i["name"] == nombre for i in items):
            continue  # SNASPE parte algunos parques en dos polígonos: va un solo dibujo
        items.append({"id": "pn_" + str(p.get("OBJECTID")), "paint": PARQUE_DIBUJO.get(corto, "parque"), "name": nombre,
                      "kind": "maravilla", "x": round(x, 3), "y": round(y, 3), "desc": desc})
    with open(os.path.join(DATA, "maravillas.json"), "w", encoding="utf-8") as fh:
        json.dump({"items": items, "vintage": "UNESCO · CONAF (SNASPE, vía SMA)"}, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"maravillas: {len(items)} ({sum(i['paint'] == 'parque' for i in items)} parques nacionales)")

    # monumentos nacionales como íconos
    mn = json.load(open(os.path.join(MAR, "monumentos_nacionales_cmn_puntos.geojson"), encoding="utf-8"))["features"]
    abbr = {int(s["fips"]): s["abbr"] for s in json.load(open(os.path.join(DATA, "world.json"), encoding="utf-8"))["states"]}
    for base, solo in [(DATA, None)] + detalles():
        world = json.load(open(os.path.join(base, "world.json"), encoding="utf-8"))
        g = world["grid"]
        grid = HexGrid(g["radius"], g["cols"], g["rows"])
        ox, oy = g.get("ox", 0.0), g.get("oy", 0.0)
        rp = os.path.join(base, "resources.json")
        res = json.load(open(rp, encoding="utf-8"))
        ids = {t[0] for t in TIPOS}
        res["items"] = [it for it in res["items"] if it["type"] not in ids]
        res["types"] = [t for t in res["types"] if t["id"] not in ids]
        for tid, name, emo, ic, col, desc in TIPOS:
            res["types"].append({"id": tid, "name": name, "category": "patrimonio", "emoji": emo, "icon": ic, "color": col,
                                 "unit": None, "description": desc, "source": "cmn"})
        n = 0
        for f in mn:
            p = f["properties"]
            if p.get("categoria") not in CAT or not f.get("geometry"):
                continue
            try:
                cut = int(p.get("cut_com"))
            except (TypeError, ValueError):
                continue
            if solo and cut // 1000 != solo:
                continue
            lon, lat = centro(f["geometry"])
            x, y = proj(lon, lat, pr)
            cell = grid.cell_at(x - ox, y - oy)
            if cell is None or cell < 0:
                continue
            tid, det = CAT[p["categoria"]]
            res["items"].append({"type": tid, "name": p.get("nombre") or det, "value": None, "detail": det, "x": round(x, 2), "y": round(y, 2),
                                 "cell": cell, "state": abbr.get(cut // 1000), "cbsa": str(cut), "comuna": str(cut)})
            n += 1
        with open(rp, "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, separators=(",", ":"))
        print(f"  {os.path.relpath(rp, ROOT)}: {n} monumentos")


if __name__ == "__main__":
    main()
