"""RECURSOS REALES: centrales eléctricas y faenas mineras de todo Chile (reemplazan los recursos simulados de la RM).

Uso:  .venv/bin/python chile/recursos.py      (después de build.py, nacional y grillas finas)

Fuentes (chile/raw/recursos/NOTAS.md):
  * Centrales de generación (CNE, capa publicada por Esri Chile, act. 30-06-2024): 1.069 en operación, con potencia y tecnología.
  * Catastro de instalaciones mineras de SERNAGEOMIN (corte 08-04-2025): se agrupan por faena y quedan solo las ACTIVAS.
  * Embalses de la DGA: 289, como íconos de recurso hídrico.

Escribe:
  * resources.json (nacional y cada grilla fina): íconos de la categoría "recursos" (rubro Prosperidad).
  * web/data/recursos.json: dibujos de las centrales de 250 MW o más y de las faenas de gran minería (categoría A de
    SERNAGEOMIN con 20 o más instalaciones activas), que ext/maravillas pinta encima del mapa.
"""
import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
from pipeline.core.hexgrid import HexGrid  # noqa: E402
from datos_reales import Comunas  # noqa: E402
from simular_rm import proj, detalles  # noqa: E402
import islas  # noqa: E402

RAW = os.path.join(HERE, "raw", "recursos")
DATA = os.path.join(ROOT, "web", "data")

TIPOS = [  # id, nombre, emoji, ícono, color, descripción
    ("central_solar", "Central solar", "☀️", "r-solar", "#d9a21b", "Plantas fotovoltaicas y de concentración solar en operación (CNE, junio 2024)."),
    ("central_eolica", "Central eólica", "🌬️", "r-wind", "#4f8fb0", "Parques eólicos en operación (CNE, junio 2024)."),
    ("central_hidro", "Central hidroeléctrica", "💧", "r-hydro", "#2a6fb0", "Centrales hidroeléctricas de pasada y de embalse (CNE, junio 2024)."),
    ("central_carbon", "Central a carbón", "🏭", "r-coal-plant", "#4a4a4a", "Termoeléctricas a carbón o petcoke (CNE, junio 2024)."),
    ("central_gas", "Central a gas", "🔥", "r-gas-plant", "#b0622a", "Termoeléctricas a gas natural o ciclo combinado (CNE, junio 2024)."),
    ("central_diesel", "Central diésel", "🛢️", "r-oil", "#6b4a2a", "Termoeléctricas a diésel o fuel oil, casi todas de respaldo (CNE, junio 2024)."),
    ("central_bio", "Central de biomasa y geotermia", "🌱", "r-geothermal", "#5a8a3a", "Biomasa, biogás y geotermia (CNE, junio 2024)."),
    ("mina_cobre", "Mina de cobre", "🟠", "r-copper", "#b87333", "Faenas de cobre activas (SERNAGEOMIN, catastro abril 2025)."),
    ("mina_oro", "Mina de oro o plata", "🟡", "r-gold", "#c9a227", "Faenas de oro y plata activas (SERNAGEOMIN, abril 2025)."),
    ("mina_hierro", "Mina de hierro", "⚫", "r-iron", "#6b3f2a", "Faenas de hierro activas (SERNAGEOMIN, abril 2025)."),
    ("mina_litio", "Salar (litio y otros)", "🧂", "r-rare-earths", "#7fb7c9", "Salmueras, litio, potasio, boratos y caliche (SERNAGEOMIN, abril 2025)."),
    ("mina_carbon", "Mina de carbón", "⛏️", "r-coal-mine", "#333333", "Faenas de carbón activas (SERNAGEOMIN, abril 2025)."),
    ("mina_hidrocarburo", "Gas y petróleo", "🛢️", "r-gas", "#5a4a7a", "Pozos e instalaciones de gas natural y petróleo activos (SERNAGEOMIN, abril 2025)."),
    ("mina_otra", "Minería no metálica y otros", "🪨", "r-lead-zinc", "#8a8070", "Áridos, calizas, yeso, sílice, zinc, polimetálicos y otros activos (SERNAGEOMIN, abril 2025)."),
    ("embalse", "Embalse", "🌊", "r-pumped-storage", "#3a86c8", "Embalses de la Dirección General de Aguas (DGA)."),
    ("transito", "Conteo de tránsito", "🚛", "t-road", "#8a6a2a",
     "Estaciones del Plan Nacional de Censos de Tránsito de Vialidad (MOP, 2024-2025): tránsito medio diario anual (TMDA)."),
]
CATEGORIA = {"transito": "transporte"}  # el resto: "recursos"


def tipo_central(t):
    t = t.upper()
    if "FOTOVOLTAICO" in t or "CSP" in t or t.startswith("SOLAR"):
        return "central_solar"
    if "EOLIC" in t:
        return "central_eolica"
    if "HIDRAULICA" in t or "HIDRO" in t:
        return "central_hidro"
    if "BIO" in t or "GEOTERM" in t:
        return "central_bio"
    if "CARBON" in t or "PETCOKE" in t:
        return "central_carbon"
    if "GAS" in t or "PROPANO" in t or "COGENERACION" in t:
        return "central_gas"
    return "central_diesel"


def tipo_mina(s):
    s = s.upper()
    if "COBRE" in s:
        return "mina_cobre"
    if "ORO" in s or "PLATA" in s:
        return "mina_oro"
    if "HIERRO" in s:
        return "mina_hierro"
    if any(k in s for k in ("SALMUERA", "LITIO", "CALICHE", "ULEXITA", "POTAS", "BORAT", "NITRAT", "YODO", "SAL ")) or s == "SAL":
        return "mina_litio"
    if "CARBÓN" in s or "CARBON" in s:
        return "mina_carbon"
    if "GAS" in s or "PETRÓLEO" in s or "PETROLEO" in s:
        return "mina_hidrocarburo"
    return "mina_otra"


TEC = {"central_solar": "solar", "central_eolica": "eolica", "central_hidro": "alfalfal", "central_carbon": "renca_gas",
       "central_gas": "renca_gas", "central_diesel": "renca_gas", "central_bio": "renca_gas"}


def nombre_faena(f, emp):
    f = re.sub(r"\s+", " ", f).strip()
    m = re.match(r"(?:CODELCO CHILE )?DIVISI[OÓ]N (.+)", f, re.I)
    if m:
        return m.group(1).title() + (" (Codelco)" if "COBRE" in emp.upper() else "")
    f = re.sub(r"^(FAENA|FAENAS|MINA|MINERA)\s+", "", f, flags=re.I)
    return f.title().replace(" De ", " de ").replace(" La ", " la ").replace(" Del ", " del ")


def centrales():
    out = []
    for r in csv.DictReader(open(os.path.join(RAW, "centrales.csv"), encoding="utf-8")):
        try:
            lat, lon, mw = float(r["lat"]), float(r["lon"]), float(r["mw"] or 0)
        except ValueError:
            continue
        t = tipo_central(r["tecnologia"])
        tec = r["tecnologia"].split(" (")[0]
        det = f"{mw:,.1f} MW · {tec}".replace(",", "X").replace(".", ",").replace("X", ".") + (f" · {r['empresa'].title()}" if r["empresa"] else "")
        out.append(dict(tipo=t, nombre=r["nombre"].title(), det=det, lon=lon, lat=lat,
                        valor=3 if mw >= 250 else 2 if mw >= 50 else 1, mw=mw))
    return out


def faenas():
    grupos = defaultdict(list)
    for r in csv.DictReader(open(os.path.join(RAW, "minas.csv"), encoding="utf-8")):
        if r["estado"] != "ACTIVA":
            continue
        try:
            lat, lon = float(r["lat"]), float(r["lon"])
        except ValueError:
            continue
        grupos[(r["faena"] or r["nombre"], r["empresa"])].append((r, lon, lat))
    out = []
    for (faena, emp), rs in grupos.items():
        cat = sorted(r["tamano"] for r, _, _ in rs)[0]  # "CATEGORIA A" < "CATEGORIA B"…
        sus = Counter(r["sustancia"] for r, _, _ in rs).most_common(1)[0][0]
        # posición: el rajo o la mina si la hay; si no, el centro de las instalaciones
        nucleo = [(lo, la) for r, lo, la in rs if re.search(r"RAJO|MINA|SUBTERR|POZO|SALAR", r["tipo_instalacion"] or "", re.I)] \
            or [(lo, la) for _, lo, la in rs]
        lon = sum(p[0] for p in nucleo) / len(nucleo)
        lat = sum(p[1] for p in nucleo) / len(nucleo)
        letra = cat.split()[-1] if cat.startswith("CATEGORIA") else "–"
        det = f"{sus.title()} · categoría {letra} · {len(rs)} instalaciones activas · {emp.title()}"
        out.append(dict(tipo=tipo_mina(sus), nombre=nombre_faena(faena, emp), det=det, lon=lon, lat=lat,
                        valor={"A": 3, "B": 2}.get(letra, 1), cat=letra, n=len(rs), sus=sus))
    return out


def embalses():
    out = []
    p = os.path.join(RAW, "embalses.csv")
    if not os.path.exists(p):
        return out
    for r in csv.DictReader(open(p, encoding="utf-8")):
        try:
            lat, lon = float(r["lat"]), float(r["lon"])
        except (ValueError, KeyError):
            continue
        area = r.get("area_km2") or ""
        det = "Embalse (DGA)" + (f" · {float(area):.1f} km²".replace(".", ",") if area else "")
        out.append(dict(tipo="embalse", nombre=(r.get("nombre") or "Embalse").title(), det=det, lon=lon, lat=lat, valor=1))
    return out


def transito():
    out = []
    p = os.path.join(HERE, "raw", "faltantes", "transito_carretera.csv")
    for r in csv.DictReader(open(p, encoding="utf-8")) if os.path.exists(p) else []:
        try:
            lat, lon, t = float(r["lat"]), float(r["lon"]), int(float(r["tmda"] or 0))
        except ValueError:
            continue
        det = f"Ruta {r['ruta']} · {t:,} vehículos al día (TMDA {r['año']})".replace(",", ".")
        out.append(dict(tipo="transito", nombre=f"Estación {r['estacion']}", det=det, lon=lon, lat=lat,
                        valor=3 if t >= 20000 else 2 if t >= 5000 else 1))
    return out


def main():
    com = Comunas()
    pts = centrales() + faenas() + embalses() + transito()
    items = []
    for p in pts:
        if not (-56.5 < p["lat"] < -17 or islas.es_isla(p["lon"], p["lat"])):
            continue
        cut = com.de(p["lon"], p["lat"])
        if cut is None:
            continue
        p["cut"] = cut
        items.append(p)
    print(f"recursos: {len(items)} de {len(pts)} dentro de Chile ({Counter(p['tipo'] for p in items).most_common()})")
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
        for tid, name, emo, ic, col, desc in TIPOS:
            res["types"].append({"id": tid, "name": name, "category": CATEGORIA.get(tid, "recursos"), "emoji": emo, "icon": ic, "color": col,
                                 "unit": None, "description": desc, "source": "recursos"})
        n = 0
        for p in items:
            if solo and p["cut"] // 1000 != solo:
                continue
            x, y = proj(*islas.fwd(p["lon"], p["lat"]), pr)
            cell = grid.cell_at(x - ox, y - oy)
            if cell is None or cell < 0:
                continue
            res["items"].append({"type": p["tipo"], "name": p["nombre"], "value": p["valor"], "detail": p["det"],
                                 "x": round(x, 2), "y": round(y, 2), "cell": cell, "state": abbr.get(p["cut"] // 1000),
                                 "cbsa": str(p["cut"]), "comuna": str(p["cut"])})
            n += 1
        with open(rp, "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, separators=(",", ":"))
        print(f"  {os.path.relpath(rp, ROOT)}: {n} recursos")

    # dibujos de los grandes
    dib = []
    for p in items:
        if p["tipo"] == "transito":
            continue
        grande = (p["tipo"].startswith("central_") and p["mw"] >= 250) or \
                 (p["tipo"].startswith("mina_") and p.get("cat") == "A" and p.get("n", 0) >= 20)
        if not grande:
            continue
        x, y = proj(*islas.fwd(p["lon"], p["lat"]), pr)
        paint = TEC.get(p["tipo"]) or ("solar" if p["tipo"] == "mina_litio" else "los_bronces")
        if p["tipo"] == "mina_litio":
            paint = "salar"
        dib.append({"id": "rec_%d" % len(dib), "name": p["nombre"], "kind": "recurso", "paint": paint,
                    "x": round(x, 3), "y": round(y, 3), "desc": p["det"], "comuna": str(p["cut"])})
    with open(os.path.join(DATA, "recursos.json"), "w", encoding="utf-8") as fh:
        json.dump({"items": dib, "fuente": "CNE (centrales, jun. 2024) · SERNAGEOMIN (catastro minero, abr. 2025)"}, fh,
                  ensure_ascii=False, separators=(",", ":"))
    print(f"  recursos.json: {len(dib)} dibujos ({sum(d['paint'] == 'los_bronces' for d in dib)} minas)")
    sim = os.path.join(DATA, "simulado_maravillas.json")
    if os.path.exists(sim):
        os.remove(sim)


if __name__ == "__main__":
    main()
