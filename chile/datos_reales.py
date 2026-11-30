"""DATOS REALES por comuna (las 346) que reemplazan la simulación de chile/simular_rm.py.

Uso:  python3 chile/datos_reales.py      (después de build.py, nacional y grillas finas)

Fuentes (en chile/raw/, ver los NOTAS.md de cada carpeta):
  * Censo 2024 (INE), base por manzana: ocupados, desocupados, rama de actividad (CAENES), oficio (CIUO), nivel educativo
    (CINE), medio de transporte al trabajo, tenencia de la vivienda, internet, inmigrantes, edades.
  * Censo 2024, tabulado P6: religión de la población de 15+ años.
  * Ministerio de Desarrollo Social, estimaciones SAE (Casen 2024): pobreza por ingresos y multidimensional.
  * Superintendencia de Salud (isapre, dic. 2024) y FONASA 2024 (vía BCN): % en isapre.
  * CONAF (incendios por comuna), SERNAGEOMIN (remociones en masa), SHOA/MOP (inundación por tsunami).
  * PIB por habitante: ESTIMADO en chile/economia.py (lo calcula build.py: campo gdp de cada ciudad).

Escribe el campo `sim` de cities.json con el mismo formato de antes (la ficha lo lee igual), más `sim_fuente` con el origen
de cada dato ("real" o "estimado"); los promedios de Chile en nation.json; los lentes reales en lenses.json; y
citizens.json (City View) con conteos del Censo.
"""
import csv
import json
import math
import os
import sys
import unicodedata
from collections import defaultdict

import openpyxl

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW = os.path.join(HERE, "raw")
DATA = os.path.join(ROOT, "web", "data")
sys.path.insert(0, HERE)
from simular_rm import GRUPOS_CZ, FIGURAS_CZ, REGLA_CZ, fila_de_conteos, especialistas, load, dump, detalles  # noqa: E402


def norm(s):
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower()
    for a, b in (("'", ""), ("-", " "), (".", ""), ("  ", " ")):
        s = s.replace(a, b)
    return s.strip()


def num(x):
    try:
        return float(str(x).replace(",", "."))
    except (TypeError, ValueError):
        return 0.0


# --------------------------------------------------------------------------------------------------- Censo por manzana
def censo_manzanas():
    p = os.path.join(RAW, "social", "censo2024_microdatos", "Base_manzana_entidad_CPV24.csv")
    suma = defaultdict(lambda: defaultdict(float))
    esc = defaultdict(lambda: [0.0, 0.0])  # escolaridad 18+: suma ponderada y peso
    edad = defaultdict(lambda: [0.0, 0.0])
    with open(p, encoding="utf-8-sig") as fh:
        head = fh.readline()
        sep = ";" if head.count(";") > head.count(",") else ","
        fh.seek(0)
        r = csv.DictReader(fh, delimiter=sep)
        campos = None
        for row in r:
            if campos is None:
                campos = [k for k in row if k and k.startswith("n_")]
            cut = int(num(row["CUT"]))
            s = suma[cut]
            for k in campos:
                s[k] += num(row[k])
            w18 = num(row["n_edad_18_24"]) + num(row["n_edad_25_44"]) + num(row["n_edad_45_59"]) + num(row["n_edad_60_mas"])
            if row.get("prom_escolaridad18") not in (None, "", "NA"):
                esc[cut][0] += num(row["prom_escolaridad18"]) * w18
                esc[cut][1] += w18
            if row.get("prom_edad") not in (None, "", "NA"):
                edad[cut][0] += num(row["prom_edad"]) * num(row["n_per"])
                edad[cut][1] += num(row["n_per"])
    for cut in suma:
        suma[cut]["_esc18"] = esc[cut][0] / esc[cut][1] if esc[cut][1] else None
        suma[cut]["_edad"] = edad[cut][0] / edad[cut][1] if edad[cut][1] else None
    return suma


def religion():
    ws = openpyxl.load_workbook(os.path.join(RAW, "social", "P6_Religion-o-credo.xlsx"), read_only=True)["2"]
    rows = list(ws.iter_rows(values_only=True))
    h = list(rows[3])
    out = {}
    for r in rows[4:]:
        if not r or not isinstance(r[4], (int, float)) or not r[4]:
            continue
        d = dict(zip(h, r))
        tot = num(d["Población de 15 años o más"]) - num(d["Religión o credo no declarado"])
        if tot <= 0:
            continue
        out[int(r[4])] = {"catolicos": num(d["Católica"]) / tot, "evangelicos": num(d["Evangélica o protestante"]) / tot,
                          "sin_religion": num(d["Ninguna"]) / tot}
    return out


def csv_por_cut(nombre, campo):
    out = {}
    with open(os.path.join(RAW, "social", nombre), encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("cut") and row.get(campo) not in (None, ""):
                out[int(float(row["cut"]))] = num(row[campo])
    return out


def faltantes():
    """RSH por tramo (MDSF, oct. 2026), arriendo mediano (Casen 2017, solo con 30+ hogares en la muestra) y tiempos de
    viaje en hora punta (SIEDU/INE sobre las encuestas Origen-Destino de SECTRA, solo grandes ciudades)."""
    base = os.path.join(RAW, "faltantes")
    rsh, arr, tvi, t45 = {}, {}, {}, {}
    for r in csv.DictReader(open(os.path.join(base, "ingreso_comunal.csv"), encoding="utf-8")):
        if r["pct_hogares_tramo_0_40"]:
            rsh[int(r["cut"])] = float(r["pct_hogares_tramo_0_40"]) / 100
    for r in csv.DictReader(open(os.path.join(base, "arriendo_comunal.csv"), encoding="utf-8")):
        if r["variable"].endswith("mediana_ponderada") and int(r["n_muestral"] or 0) >= 30:
            arr[int(r["cut"])] = float(r["valor"]) / 1000
    for r in csv.DictReader(open(os.path.join(base, "traslado_comunal.csv"), encoding="utf-8")):
        if r["variable"].startswith("DE_16 "):
            tvi[int(r["cut"])] = float(r["valor"])
        elif r["variable"].startswith("DE_201 "):
            v = float(r["valor"])
            t45[int(r["cut"])] = v / 100 if v > 1 else v
    return rsh, arr, tvi, t45


# --------------------------------------------------------------------------------------------------- riesgos
def _anillos(geom):
    if geom["type"] == "Polygon":
        return [geom["coordinates"]]
    if geom["type"] == "MultiPolygon":
        return geom["coordinates"]
    return []


def _dentro(x, y, poly):
    """Punto en polígono con huecos (ray casting)."""
    def en(anillo):
        c = False
        n = len(anillo)
        for i in range(n):
            x1, y1 = anillo[i][:2]
            x2, y2 = anillo[i - 1][:2]
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                c = not c
        return c
    return en(poly[0]) and not any(en(h) for h in poly[1:])


class Comunas:
    def __init__(self):
        g = json.load(open(os.path.join(RAW, "comunas.geojson"), encoding="utf-8"))
        self.items = []
        self.area = {}
        for f in g["features"]:
            p = f["properties"]
            cut = int(p["cod_comuna"])
            polys = _anillos(f["geometry"])
            xs = [pt[0] for poly in polys for pt in poly[0]]
            ys = [pt[1] for poly in polys for pt in poly[0]]
            self.items.append((cut, (min(xs), min(ys), max(xs), max(ys)), polys))
            self.area[cut] = num(p.get("st_area_sh")) / 1e6  # km²

    def de(self, x, y):
        for cut, (x0, y0, x1, y1), polys in self.items:
            if x0 <= x <= x1 and y0 <= y <= y1 and any(_dentro(x, y, p) for p in polys):
                return cut
        return None


def _centro(geom):
    pts = [pt for poly in _anillos(geom) for pt in poly[0]] if geom["type"] != "Point" else [geom["coordinates"]]
    return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)


def _area_km2(geom):
    tot = 0.0
    for poly in _anillos(geom):
        ring = poly[0]
        lat0 = math.radians(sum(p[1] for p in ring) / len(ring))
        kx, ky = 111.32 * math.cos(lat0), 110.57
        a = 0.0
        for i in range(len(ring)):
            x1, y1 = ring[i - 1][0] * kx, ring[i - 1][1] * ky
            x2, y2 = ring[i][0] * kx, ring[i][1] * ky
            a += x1 * y2 - x2 * y1
        tot += abs(a) / 2
    return tot


def riesgos(com, nombre_a_cut):
    # incendios CONAF: promedio de las últimas 10 temporadas
    inc = defaultdict(lambda: [0.0, 0.0])
    temporadas = set()
    sin = set()
    with open(os.path.join(RAW, "riesgos", "conaf_incendios_por_comuna_1984_2024_tidy.csv"), encoding="utf-8") as fh:
        filas = list(csv.DictReader(fh))
    ult = sorted({f["temporada"] for f in filas})[-10:]
    for f in filas:
        if f["temporada"] not in ult:
            continue
        temporadas.add(f["temporada"])
        cut = nombre_a_cut(f["comuna"], f.get("region"))
        if cut is None:
            sin.add(f["comuna"])
            continue
        inc[cut][0] += num(f["n_incendios"])
        inc[cut][1] += num(f["superficie_total_ha"])
    nt = len(temporadas) or 1
    # remociones en masa (SERNAGEOMIN), desde 1990
    rem = defaultdict(int)
    g = json.load(open(os.path.join(RAW, "riesgos", "sernageomin_remociones_en_masa_1762_2021.geojson"), encoding="utf-8"))
    for f in g["features"]:
        if not f.get("geometry"):
            continue
        x, y = _centro(f["geometry"])
        c = com.de(x, y)
        if c:
            rem[c] += 1
    # inundación por tsunami (cartas SHOA vía MOP): km² de zona inundable en la comuna
    tsu = defaultdict(float)
    g = json.load(open(os.path.join(RAW, "riesgos", "shoa_citsu_inundacion_tsunami_mop.geojson"), encoding="utf-8"))
    for f in g["features"]:
        if not f.get("geometry"):
            continue
        x, y = _centro(f["geometry"])
        c = com.de(x, y)
        if c:
            tsu[c] += _area_km2(f["geometry"])
    return inc, nt, rem, tsu, sorted(sin), (ult[0], ult[-1])


def percentil(d, keys):
    """0..1 según el lugar entre las comunas (0 = sin riesgo registrado)."""
    vals = sorted(v for v in (d.get(k, 0) for k in keys) if v > 0)
    out = {}
    for k in keys:
        v = d.get(k, 0)
        if v <= 0 or not vals:
            out[k] = 0.0
        else:
            i = sum(1 for x in vals if x <= v)
            out[k] = round(i / len(vals), 2)
    return out


# --------------------------------------------------------------------------------------------------- armado
RAMAS = [("comercio", "Comercio", "retail", "G"), ("industria", "Industria manufacturera", "manufacturing", "C"),
         ("construccion", "Construcción", "construction", "F"), ("transporte", "Transporte y logística", "transportation", "H"),
         ("educacion", "Enseñanza", "education", "P"), ("salud", "Salud y asistencia social", "health", "Q"),
         ("profesionales", "Actividades profesionales y técnicas", "professional", "M"),
         ("administrativos", "Servicios administrativos y de apoyo", "admin", "N"),
         ("finanzas", "Finanzas, seguros e inmobiliarias", "finance", "KL"), ("administracion", "Administración pública", "public_admin", "O"),
         ("alojamiento", "Alojamiento y comidas", "accommodation", "I"), ("informacion", "Información y comunicaciones", "information", "J"),
         ("agricultura", "Agricultura, ganadería y pesca", "agriculture", "A"), ("mineria", "Minería", "mining", "B"),
         ("energia", "Electricidad, gas y agua", "utilities", "DE"), ("hogar", "Trabajo en hogares", "other", "T"),
         ("otros", "Arte, recreación y otros servicios", "arts", "RSU")]

GRUPOS_REAL = {
    "workforce": [("executive", "Directores y gerentes", "c-executive", "1"), ("engineer", "Profesionales y científicos", "c-engineer", "2"),
                  ("scholar", "Técnicos y profesionales de nivel medio", "c-scholar", "3"), ("clerk", "Apoyo administrativo", "c-clerk", "4"),
                  ("service", "Servicios y comercio", "c-service", "5"), ("farmer", "Agricultura, pesca y forestal", "c-farmer", "6"),
                  ("builder", "Artesanos y operarios de oficios", "c-builder", "7"), ("maker", "Operadores de máquinas y conductores", "c-maker", "8"),
                  ("healer", "Ocupaciones elementales y FF.AA.", "c-service", "90")],
    "age": [("child", "Niños (0 a 13)", "c-child"), ("young", "Jóvenes (14 a 24)", "c-young"),
            ("midlife", "Adultos (25 a 59)", "c-midlife"), ("elder", "Personas mayores (60+)", "c-elder")],
    "commute": [("drove_alone", "Auto", "c-car"), ("transit", "Transporte público", "c-transit"), ("walk", "A pie", "c-walk"),
                ("other", "Bicicleta", "c-bike"), ("home", "Sin traslado declarado", "c-home"), ("carpool", "Moto, lancha y otros", "c-carpool")],
    "education": [("less_than_hs", "Primaria o menos", "c-edu0"), ("high_school", "Secundaria", "c-edu1"),
                  ("bachelors", "Educación superior", "c-edu3")],
    "nativity": [("born_in_state", "Nacidos en Chile", "c-local"), ("foreign_born", "Nacidos en el extranjero", "c-immigrant")],
}


def citizens_de(s):
    g = lambda k: s.get(k, 0)
    wf = {k: g(f"n_ciuo_{code}") if len(code) == 1 else g("n_ciuo_9") + g("n_ciuo_0") for k, _, _, code in GRUPOS_REAL["workforce"]}
    age = {"child": g("n_edad_0_5") + g("n_edad_6_13"), "young": g("n_edad_14_17") + g("n_edad_18_24"),
           "midlife": g("n_edad_25_44") + g("n_edad_45_59"), "elder": g("n_edad_60_mas")}
    tr = {"drove_alone": g("n_transporte_auto"), "transit": g("n_transporte_publico"), "walk": g("n_transporte_camina"),
          "other": g("n_transporte_bicicleta"),
          "carpool": g("n_transporte_motocicleta") + g("n_transporte_cab_lan_bote") + g("n_transporte_otros")}
    tr["home"] = max(0, g("n_ocupado") - sum(tr.values()))
    edu = {"less_than_hs": g("n_cine_nunca_curso_primera_infancia") + g("n_cine_primaria") + g("n_cine_especial_diferencial"),
           "high_school": g("n_cine_secundaria"), "bachelors": g("n_cine_terciaria_maestria_doctorado")}
    nat = {"foreign_born": g("n_inmigrantes"), "born_in_state": max(0, g("n_per") - g("n_inmigrantes"))}
    out = {}
    for row, cnt in (("workforce", wf), ("age", age), ("commute", tr), ("education", edu), ("nativity", nat)):
        out[row] = fila_de_conteos(row, {k: int(round(v)) for k, v in cnt.items()})
    out["age"]["median"] = round(s["_edad"], 1) if s.get("_edad") else None
    e = out["education"]
    e["bachelors_plus"] = e["shares"]["bachelors"]
    n = out["nativity"]
    n["foreign_born"], n["born_in_state"] = n["shares"]["foreign_born"], n["shares"]["born_in_state"]
    return out


def main():
    import simular_rm
    # las filas de City View con las categorías del Censo
    simular_rm.GRUPOS_CZ.clear()
    simular_rm.GRUPOS_CZ.update({row: [(k, lbl, ic) for k, lbl, ic, *_ in gs] for row, gs in GRUPOS_REAL.items()})

    natc = load(os.path.join(DATA, "cities.json"))
    print("censo por manzana…")
    cz = censo_manzanas()
    rel = religion()
    pob = csv_por_cut("sae_pobreza_ingresos_2024.csv", "tasa_pobreza")
    pobm = csv_por_cut("sae_pobreza_multidimensional_2024.csv", "tasa_pobreza")
    isa = csv_por_cut("isapre_beneficiarios_comunal_dic2024.csv", "beneficiarios_isapre")
    fon = csv_por_cut("fonasa_beneficiarios_comunal_2024.csv", "beneficiarios_fonasa")
    rsh, arr_med, tviaje, t45 = faltantes()

    com = Comunas()
    por_nombre = defaultdict(list)
    for cut, *_ in com.items:
        pass
    nombres = {int(c["id"]): c["name"] for c in natc}
    ALIAS = {"marchigue": "marchihue", "aisen": "aysen", "til til": "tiltil", "llaillay": "llay llay", "paiguano": "paihuano",
             "treguaco": "trehuaco", "la calera": "calera", "coihaique": "coyhaique", "san juan de la costa": "san juan de la costa",
             "o higgins": "ohiggins", "cabo de hornos (ex navarino)": "cabo de hornos",
             "alto bio bio": "alto biobio", "chol chol": "cholchol", "entre lagos": "puyehue", "peyuhue": "puyehue",
             "guaytecas": "guaitecas", "mincha": "canela", "navarino": "cabo de hornos", "puerto natales": "natales",
             "san vicente tagua tagua": "san vicente"}
    for cut, n in nombres.items():
        k = norm(n)
        por_nombre[ALIAS.get(k, k)].append(cut)

    def nombre_a_cut(n, reg=None):
        k = norm(n)
        cs = por_nombre.get(ALIAS.get(k, k)) or []
        return cs[0] if len(cs) == 1 else (cs[0] if cs else None)

    print("riesgos…")
    inc, nt, rem, tsu, sin_calce, (t0, t1) = riesgos(com, nombre_a_cut)
    if sin_calce:
        print("  CONAF sin calce:", ", ".join(sin_calce[:20]))
    cuts = list(nombres)
    inc_dens = {c: inc[c][1] / nt / max(com.area.get(c, 1), 1) for c in cuts}  # ha quemadas al año por km²
    p_inc = percentil(inc_dens, cuts)
    p_rem = percentil({c: rem[c] / max(com.area.get(c, 1), 1) ** .5 for c in cuts}, cuts)
    p_tsu = percentil({c: tsu[c] for c in cuts}, cuts)

    reales = {}
    for c in natc:
        cut = int(c["id"])
        s = cz.get(cut, {})
        g = lambda k: s.get(k, 0)
        pop = c["population"] or g("n_per") or 1
        ocup, deso = g("n_ocupado"), g("n_desocupado")
        hog = g("n_hog") or 1
        ten = g("n_tenencia_propia_pagada") + g("n_tenencia_propia_pagandose")
        arr = g("n_tenencia_arrendada_contrato") + g("n_tenencia_arrendada_sin_contrato")
        cine = sum(g(k) for k in ("n_cine_nunca_curso_primera_infancia", "n_cine_primaria", "n_cine_secundaria",
                                  "n_cine_terciaria_maestria_doctorado", "n_cine_especial_diferencial")) or 1
        trans = sum(g(k) for k in ("n_transporte_auto", "n_transporte_publico", "n_transporte_camina", "n_transporte_bicicleta",
                                   "n_transporte_motocicleta", "n_transporte_cab_lan_bote", "n_transporte_otros")) or 1
        ramas = {k: int(sum(g(f"n_caenes_{l}") for l in letras)) for k, _, _, letras in RAMAS}
        r = rel.get(cut) or {}
        emp = (c.get("empresas") or {}).get("empresas")
        reales[c["id"]] = {
            "prosperidad": {"pib_hab": round(c["gdp"] / pop, 2) if c.get("gdp") else None,
                            "pobreza": round(pob[cut], 3) if cut in pob else None,
                            "pobreza_multi": round(pobm[cut], 3) if cut in pobm else None,
                            "desempleo": round(deso / (ocup + deso), 3) if ocup + deso else None,
                            "arrendatarios": round(arr / hog, 3), "empresas": emp,
                            "rsh_40": round(rsh[cut], 3) if cut in rsh else None,
                            "arriendo": round(arr_med[cut]) if cut in arr_med else None},
            "trabajo": {"ocupados": int(ocup), "ramas": ramas},
            "educacion": {"escolaridad": round(s["_esc18"], 1) if s.get("_esc18") else None,
                          "superior": round(g("n_cine_terciaria_maestria_doctorado") / cine, 3)},
            "vida": {"propietarios": round(ten / hog, 3), "transporte_publico": round(g("n_transporte_publico") / trans, 3),
                     "internet": round(g("n_internet") / hog, 3),
                     "traslado": tviaje.get(cut), "viajes_45": round(t45[cut], 3) if cut in t45 else None,
                     "isapre": round(isa[cut] / (isa[cut] + fon[cut]), 3) if cut in isa and cut in fon and isa[cut] + fon[cut] else None},
            "fe": {k: round(v, 3) for k, v in r.items()} if r else {"catolicos": None, "evangelicos": None, "sin_religion": None},
            "riesgos": {"incendio": p_inc[cut], "inundacion": p_tsu[cut], "remocion": p_rem[cut],
                        "detalle": {"ha_anio": round(inc[cut][1] / nt, 1), "incendios_anio": round(inc[cut][0] / nt, 1),
                                    "temporadas": f"{t0} a {t1}", "remociones": rem[cut], "tsunami_km2": round(tsu[cut], 2),
                                    "costa": cut in tsu}},
        }
    fuente = {"prosperidad.pib_hab": "estimado"}

    for lst, p in [(natc, os.path.join(DATA, "cities.json"))] + [(load(os.path.join(d, "cities.json")), os.path.join(d, "cities.json")) for d, _ in detalles()]:
        for c in lst:
            if c["id"] in reales:
                c["sim"] = reales[c["id"]]
                c["sim_fuente"] = fuente
                c["sim_real"] = True
        dump(p, lst)

    # promedios de Chile (ponderados por población) para comparar en la ficha
    pops = {c["id"]: c["population"] or 0 for c in natc}

    def prom(f):
        n = d = 0
        for k, s in reales.items():
            v = f(s)
            if v is not None:
                n += v * pops[k]
                d += pops[k]
        return n / d if d else None
    nat = load(os.path.join(DATA, "nation.json"))
    tot_gdp = sum(c.get("gdp") or 0 for c in natc)
    nat["sim"] = {
        "ambito": "Chile", "real": True,
        "prosperidad": {"pib_hab": round(tot_gdp / sum(pops.values()), 2),
                        **{k: prom(lambda s, k=k: s["prosperidad"][k]) for k in ("pobreza", "pobreza_multi", "desempleo", "arrendatarios", "rsh_40", "arriendo")}},
        "educacion": {k: prom(lambda s, k=k: s["educacion"][k]) for k in ("escolaridad", "superior")},
        "vida": {k: prom(lambda s, k=k: s["vida"][k]) for k in ("propietarios", "transporte_publico", "internet", "isapre", "traslado", "viajes_45")},
        "fe": {k: prom(lambda s, k=k: s["fe"][k]) for k in ("catolicos", "evangelicos", "sin_religion")},
        "trabajo": {"ocupados": sum(s["trabajo"]["ocupados"] for s in reales.values()),
                    "ramas": {k: sum(s["trabajo"]["ramas"][k] for s in reales.values()) for k, *_ in RAMAS}},
        "ramas_nombre": {k: n for k, n, *_ in RAMAS}, "ramas_icono": {k: i for k, _, i, _ in RAMAS},
        "vintage": "Censo 2024 (INE) · SAE Casen 2024 y RSH oct. 2026 (MDSF) · SIEDU (INE) · Superintendencia de Salud y FONASA 2024 · CONAF "
                   f"{t0} a {t1} · SERNAGEOMIN · SHOA",
    }
    dump(os.path.join(DATA, "nation.json"), nat)

    # lentes reales (reemplazan a los sim_*)
    LENTES = [
        ("pobreza", "prosperity", "Pobreza por ingresos", "l-poverty", "📉", "% de personas", "bad", lambda s: s["prosperidad"]["pobreza"], 100,
         "Personas bajo la línea de pobreza (estimación SAE del Ministerio de Desarrollo Social, Casen 2024).", "mdsf_sae"),
        ("pobreza_multi", "prosperity", "Pobreza multidimensional", "l-poverty", "🧩", "% de personas", "bad",
         lambda s: s["prosperidad"]["pobreza_multi"], 100, "Personas en pobreza multidimensional (SAE, Casen 2024).", "mdsf_sae"),
        ("desempleo", "prosperity", "Desocupación", "unemployment", "😐", "% de la fuerza de trabajo", "bad",
         lambda s: s["prosperidad"]["desempleo"], 100, "Desocupados sobre ocupados más desocupados (Censo 2024). No es comparable con la ENE.", "ine_censo"),
        ("rsh40", "prosperity", "Hogares en el 40% más vulnerable", "l-poverty", "🧾", "% de los hogares del RSH", "bad",
         lambda s: s["prosperidad"]["rsh_40"], 100, "Hogares inscritos en el Registro Social de Hogares que quedan en el tramo 0-40% "
         "de la calificación socioeconómica (MDSF, octubre 2026). Solo cuenta a los hogares inscritos. Es lo más cercano a un "
         "ingreso por comuna: el SII publica la renta solo por región.", "mdsf_rsh"),
        ("arriendo", "prosperity", "Arriendo mediano", "l-homeownership", "🔑", "miles de $ al mes (2017)", "neutral",
         lambda s: s["prosperidad"]["arriendo"], 1, "Arriendo pagado por los hogares arrendatarios, mediana (Casen 2017, pesos de 2017). "
         "Solo comunas con 30 o más hogares arrendatarios en la muestra: la Casen no es representativa por comuna.", "casen2017"),
        ("traslado", "life", "Tiempo de viaje en hora punta", "l-commute", "⏱️", "minutos", "bad",
         lambda s: s["vida"]["traslado"], 1, "Tiempo de viaje típico en la punta de la mañana (SIEDU del INE, sobre las encuestas "
         "Origen-Destino de SECTRA; año distinto según la ciudad). Solo las grandes ciudades.", "siedu"),
        ("escolaridad", "knowledge", "Años de escolaridad", "l-degrees", "📚", "años (18+)", "good",
         lambda s: s["educacion"]["escolaridad"], 1, "Promedio de años de estudio de las personas de 18 años o más (Censo 2024).", "ine_censo"),
        ("superior", "knowledge", "Con educación superior", "l-degrees", "🎓", "% de las personas", "good",
         lambda s: s["educacion"]["superior"], 100, "Personas cuyo nivel más alto es educación terciaria, magíster o doctorado (Censo 2024, CINE).", "ine_censo"),
        ("internet", "knowledge", "Hogares con internet", "l-broadband", "📡", "% de hogares", "good",
         lambda s: s["vida"]["internet"], 100, "Hogares con acceso a internet fija, móvil o satelital (Censo 2024).", "ine_censo"),
        ("tpublico", "life", "Va al trabajo en transporte público", "l-commute", "🚌", "% de quienes se trasladan", "neutral",
         lambda s: s["vida"]["transporte_publico"], 100, "Ocupados que usan micro, metro o tren para ir a trabajar (Censo 2024). "
         "El Censo no preguntó el tiempo de traslado (ver «Tiempo de viaje en hora punta»).", "ine_censo"),
        ("propietarios", "life", "Hogares propietarios", "l-home", "🔑", "% de hogares", "neutral",
         lambda s: s["vida"]["propietarios"], 100, "Hogares en vivienda propia, pagada o pagándose (Censo 2024).", "ine_censo"),
        ("isapre", "life", "Afiliados a isapre", "h-clinica", "🩺", "% de personas", "neutral", lambda s: s["vida"]["isapre"], 100,
         "Beneficiarios de isapre sobre isapre más FONASA (Superintendencia de Salud dic. 2024, FONASA 2024). No incluye FF.AA. ni personas sin previsión.", "supersalud"),
        ("evangelicos", "faith", "Evangélicos", "l-faith", "⛪", "% de 15+ años", "neutral", lambda s: s["fe"]["evangelicos"], 100,
         "Población de 15 años o más que se declara evangélica o protestante (Censo 2024).", "ine_censo"),
        ("sin_religion", "faith", "Sin religión", "l-faith", "🕊️", "% de 15+ años", "neutral", lambda s: s["fe"]["sin_religion"], 100,
         "Población de 15 años o más sin religión ni credo (Censo 2024).", "ine_censo"),
        ("incendio", "hazards", "Incendios forestales", "l-disaster", "🔥", "ha quemadas al año por km²", "bad",
         lambda s: s["riesgos"]["detalle"]["ha_anio"], 1, f"Hectáreas quemadas al año, promedio de las temporadas {t0} a {t1} (CONAF), "
         "dividido por la superficie de la comuna.", "conaf"),
        ("tsunami", "hazards", "Zona inundable por tsunami", "l-disaster", "🌊", "km²", "bad", lambda s: s["riesgos"]["detalle"]["tsunami_km2"], 1,
         "Superficie de la comuna dentro de las cartas de inundación por tsunami del SHOA. Solo hay cartas para algunas localidades costeras.", "shoa"),
        ("remocion", "hazards", "Remociones en masa", "l-disaster", "⛰️", "eventos registrados", "bad",
         lambda s: s["riesgos"]["detalle"]["remociones"], 1, "Aluviones, derrumbes y deslizamientos del catastro de SERNAGEOMIN dentro de la comuna.", "sernageomin"),
    ]
    RAMPAS = {"good": ["#d73027", "#fc8d59", "#fee08b", "#d9ef8b", "#91cf60", "#1a9850"],
              "bad": ["#1a9850", "#91cf60", "#d9ef8b", "#fee08b", "#fc8d59", "#d73027"],
              "neutral": ["#f7fbff", "#c6dbef", "#9ecae1", "#6baed6", "#3182bd", "#08519c"]}
    GRUPOS = [("prosperity", "Prosperidad"), ("knowledge", "Educación"), ("life", "Vida diaria"), ("faith", "Fe"), ("hazards", "Riesgos")]
    areas = {str(c): com.area.get(c, 1) for c in cuts}
    for base in [DATA] + [d for d, _ in detalles()]:
        world = load(os.path.join(base, "world.json"))
        lf = load(os.path.join(base, "lenses.json"))
        ids = {l[0] for l in LENTES}
        lf["lenses"] = [l for l in lf["lenses"] if not l["id"].startswith("sim_") and l["id"] not in ids]
        for gr in lf["groups"]:
            gr["name"] = gr["name"].replace(" · simulado", "")
        known = {g["id"] for g in lf["groups"]}
        for gid, gname in GRUPOS:
            if gid not in known:
                lf["groups"].append({"id": gid, "name": gname})
        geo = [c["geoid"] for c in world["counties"]]
        for lid, grp, name, ic, emo, unit, hi, f, k, desc, src in LENTES:
            per = {}
            for cid, s in reales.items():
                v = f(s)
                if v is None:
                    continue
                if lid == "incendio":
                    v = v / max(areas.get(str(int(cid)), 1), 1)
                per[str(int(cid))] = v * k
            vs = sorted(v for v in per.values() if v is not None)
            dom = [vs[int(.02 * (len(vs) - 1))], vs[int(.98 * (len(vs) - 1))]] if vs else [0, 1]
            if dom[1] <= dom[0]:
                dom[1] = dom[0] + 1
            vals = []
            for i, o in enumerate(world["owner"]):
                kk = world["county"][i]
                v = per.get(str(int(geo[kk]))) if o >= 0 and kk is not None and kk >= 0 else None
                vals.append(None if v is None else round(v, 3))
            lf["lenses"].append({"id": lid, "group": grp, "name": name, "name_es": name, "icon": ic, "emoji": emo, "unit": unit,
                                 "format": "float", "scale": "linear", "domain": [round(dom[0], 3), round(dom[1], 3)],
                                 "ramp": RAMPAS[hi], "higher_is": hi, "source": src, "description": desc, "values": vals})
        dump(os.path.join(base, "lenses.json"), lf)

    # City View: conteos reales del Censo, para todas las comunas
    filas = {c["id"]: citizens_de(cz[int(c["id"])]) for c in natc if int(c["id"]) in cz}
    nacional = {}
    for row in GRUPOS_REAL:
        cnt = {k: sum(f[row]["counts"][k] for f in filas.values()) for k, *_ in GRUPOS_REAL[row]}
        nacional[row] = fila_de_conteos(row, cnt)
    pt = sum(f["age"]["total"] for f in filas.values())
    nacional["age"]["median"] = round(sum((f["age"]["median"] or 0) * f["age"]["total"] for f in filas.values()) / pt, 1)
    e = nacional["education"]
    e["bachelors_plus"] = e["shares"]["bachelors"]
    n = nacional["nativity"]
    n["foreign_born"], n["born_in_state"] = n["shares"]["foreign_born"], n["shares"]["born_in_state"]
    nacional["specialists"] = []
    for f in filas.values():
        f["specialists"] = especialistas(f, nacional)
        f["reliable"] = f["age"]["total"] >= 1000
    dump(os.path.join(DATA, "citizens.json"), {
        "version": 1, "vintage": "Censo 2024 (INE), base por manzana", "year": 2024, "sources": ["ine_censo"],
        "figures": FIGURAS_CZ,
        "rows": {"workforce": "Personas ocupadas por oficio (CIUO)", "age": "Habitantes por edad",
                 "commute": "Personas ocupadas según cómo van al trabajo", "education": "Personas por nivel educativo más alto (CINE)",
                 "nativity": "Habitantes por lugar de nacimiento"},
        "groups": {row: [{"key": k, "label": lbl, "icon": ic, "lines": "Censo 2024"} for k, lbl, ic, *_ in gs] for row, gs in GRUPOS_REAL.items()},
        "rule": {**REGLA_CZ, "text": "Conteos del Censo 2024 (INE) por comuna, sumando la base por manzana. Las figuras se redondean por "
                 "resto mayor para que cada fila sume exacto. Un rasgo destacado es una categoría con al menos 1,5× o a lo más 0,67× "
                 "la participación de Chile (se omiten las que están bajo 1%); se listan hasta 4 sobre y 2 bajo el promedio. "
                 "«Sin traslado declarado» son ocupados que no informaron medio de transporte (incluye quienes trabajan en su casa)."},
        "national": nacional, "cities": filas,
    })

    # fuentes nuevas
    src = load(os.path.join(DATA, "sources.json"))
    lst = src if isinstance(src, list) else src.get("sources", [])
    have = {s["id"] for s in lst}
    NUEVAS = [
        ("mdsf_sae", "Estimaciones comunales de pobreza (SAE)", "Ministerio de Desarrollo Social y Familia", "https://observatorio.ministeriodesarrollosocial.gob.cl/",
         "Datos públicos del MDSF", "Tasa de pobreza por ingresos y multidimensional por comuna, con estimación para áreas pequeñas sobre Casen 2024.", ["Pobreza"], "2024"),
        ("supersalud", "Cartera de beneficiarios de isapre por comuna", "Superintendencia de Salud", "https://www.superdesalud.gob.cl/",
         "Datos públicos", "Beneficiarios de isapre a diciembre de 2024, cruzados con los beneficiarios de FONASA 2024 (BCN).", ["Afiliados a isapre"], "2024"),
        ("conaf", "Ocurrencia y daño de incendios forestales por comuna", "CONAF", "https://www.conaf.cl/incendios-forestales/incendios-forestales-en-chile/estadisticas-historicas/",
         "Datos públicos de CONAF", f"Número de incendios y hectáreas quemadas por comuna y temporada; se usa el promedio de {t0} a {t1}.", ["Incendios forestales"], t1),
        ("sernageomin", "Catastro de remociones en masa", "SERNAGEOMIN", "https://www.sernageomin.cl/", "Datos públicos",
         "Aluviones, derrumbes y deslizamientos registrados (1762-2021), con ubicación.", ["Remociones en masa"], "2021"),
        ("mdsf_rsh", "Registro Social de Hogares: hogares por tramo de calificación socioeconómica", "Ministerio de Desarrollo Social y Familia",
         "https://datosabiertos.ministeriodesarrollosocial.gob.cl/", "Datos abiertos MDSF",
         "Hogares inscritos en el RSH por comuna y tramo (0-40% … 91-100%), octubre 2026.", ["Hogares en el 40% más vulnerable"], "2026"),
        ("casen2017", "Casen 2017, microdatos con comuna", "Ministerio de Desarrollo Social y Familia", "https://observatorio.ministeriodesarrollosocial.gob.cl/",
         "Datos públicos", "Arriendo pagado (v18) de los hogares arrendatarios, mediana ponderada por comuna.", ["Arriendo mediano"], "2017"),
        ("siedu", "Sistema de Indicadores y Estándares de Desarrollo Urbano (SIEDU)", "INE y Consejo Nacional de Desarrollo Urbano",
         "https://www.ine.gob.cl/herramientas/portal-de-mapas/siedu", "Datos públicos",
         "Tiempo de viaje en hora punta y viajes de 45 minutos o más, sobre las encuestas Origen-Destino de SECTRA.", ["Tiempo de viaje en hora punta"], "2018-2019"),
        ("shoa", "Cartas de inundación por tsunami (CITSU)", "SHOA, publicadas por el MOP", "https://www.shoa.cl/", "Datos públicos",
         "Zonas inundables por tsunami de 67 cartas costeras.", ["Zona inundable por tsunami"], "SHOA"),
    ]
    for a, b, c, d, e2, f, g, h in NUEVAS:
        if a not in have:
            lst.append({"id": a, "title": b, "publisher": c, "homepage": d, "license": e2, "description": f, "used_for": g, "vintage": h, "files": []})
    dump(os.path.join(DATA, "sources.json"), src)
    print(f"reales: {len(reales)} comunas, {len(LENTES)} lentes, citizens de {len(filas)} comunas")


if __name__ == "__main__":
    main()
