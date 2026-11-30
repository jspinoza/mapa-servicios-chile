"""OBSOLETO como generador: ya no quedan datos simulados. Este módulo se conserva solo como biblioteca (proyección `proj`,
`detalles()`, `load`/`dump` y las reglas de City View que usa chile/datos_reales.py). No lo corras: su main() se niega.

Antes: SIMULACIÓN (datos inventados) de los segmentos nuevos para las comunas de la RM, para ver cómo se mostrarían.

Escribe un campo `sim` en cities.json (nacional y detalle RM), los promedios RM en nation.json, lentes simulados en
lenses.json, web/data/simulado_maravillas.json y web/data/citizens.json (City View). Nada de esto es dato real: cada valor sale de un índice
socioeconómico aproximado de la comuna más ruido fijo. Se reemplaza segmento a segmento por las fuentes reales.
"""
import json, math, os, random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "web", "data")
DET = os.path.join(DATA, "detalle", "13")

# índice socioeconómico aproximado (0 = más vulnerable, 1 = más acomodado); el resto de las comunas: 0,38
ISE = {
    "Vitacura": .98, "Las Condes": .95, "Lo Barnechea": .9, "Providencia": .92, "La Reina": .85, "Ñuñoa": .82,
    "Santiago": .65, "San Miguel": .6, "Macul": .55, "Pirque": .58, "La Florida": .52, "Peñalolén": .5, "Maipú": .5,
    "Huechuraba": .5, "Colina": .45, "Calera de Tango": .47, "Estación Central": .45, "Quilicura": .45,
    "Independencia": .42, "Pudahuel": .42, "Puente Alto": .42, "Cerrillos": .42, "La Cisterna": .44, "Padre Hurtado": .4,
    "San Joaquín": .4, "Quinta Normal": .4, "Recoleta": .38, "San Bernardo": .38, "Conchalí": .36, "Renca": .35,
    "Lo Prado": .34, "El Bosque": .33, "Pedro Aguirre Cerda": .33, "La Granja": .32, "Cerro Navia": .3,
    "San Ramón": .3, "Lo Espejo": .3, "La Pintana": .25, "Alhué": .3, "María Pinto": .32, "San Pedro": .3,
}
RURAL = {"Alhué", "María Pinto", "San Pedro", "Curacaví", "Melipilla", "Tiltil", "Lampa", "Paine", "Buin", "Isla de Maipo",
         "El Monte", "Talagante", "Peñaflor", "Pirque", "San José de Maipo", "Calera de Tango", "Colina", "Padre Hurtado"}
RAMAS = ["comercio", "industria", "construccion", "transporte", "educacion", "salud", "profesionales", "finanzas",
         "administracion", "agricultura", "mineria", "hogar"]
RAMA_NOMBRE = {"comercio": "Comercio", "industria": "Industria manufacturera", "construccion": "Construcción",
               "transporte": "Transporte y logística", "educacion": "Enseñanza", "salud": "Salud", "profesionales": "Actividades profesionales",
               "finanzas": "Finanzas y seguros", "administracion": "Administración pública", "agricultura": "Agricultura",
               "mineria": "Minería", "hogar": "Trabajo en hogares"}
RAMA_ICONO = {"comercio": "retail", "industria": "manufacturing", "construccion": "construction", "transporte": "transportation",
              "educacion": "education", "salud": "health", "profesionales": "professional", "finanzas": "finance",
              "administracion": "public_admin", "agricultura": "agriculture", "mineria": "mining", "hogar": "other"}


def sim_comuna(name, pop):
    r = random.Random(name)
    x = ISE.get(name, .38)
    j = lambda a=.06: 1 + r.uniform(-a, a)
    rural = name in RURAL
    ing = (650 + 3900 * x ** 2.2) * j()            # ingreso del hogar, miles de $ al mes
    ocup = pop * (.44 + .12 * x) * j(.03)
    pesos = {
        "comercio": 18 - 4 * x, "industria": 11 - 5 * x + (3 if rural else 0), "construccion": 10 - 4 * x,
        "transporte": 9 - 3 * x, "educacion": 8 + 2 * x, "salud": 7 + 2 * x, "profesionales": 3 + 14 * x,
        "finanzas": 1 + 9 * x, "administracion": 5 + 1 * x, "agricultura": (9 if rural else .4) * (1 - x),
        "mineria": .6 + (2 if name in ("Lo Barnechea", "Tiltil") else 0), "hogar": 6 - 5 * x,
    }
    tot = sum(pesos.values())
    jobs = {k: round(ocup * v / tot * j(.1)) for k, v in pesos.items()}
    return {
        "prosperidad": {
            "ingreso": round(ing), "pobreza": round(max(.02, .26 - .25 * x) * j(.12), 3),
            "pobreza_multi": round(max(.04, .33 - .3 * x) * j(.12), 3), "desempleo": round(.089 * (1.25 - .5 * x) * j(.08), 3),
            "empresas": round(pop / 1000 * (25 + 160 * x ** 2) * j(.15)), "arriendo": round((230 + 900 * x ** 1.8) * j()),
        },
        "trabajo": {"ocupados": round(ocup), "ramas": jobs},
        "educacion": {"escolaridad": round((9.8 + 6 * x) * j(.03), 1), "superior": round((.12 + .55 * x) * j(.08), 3)},
        "vida": {"propietarios": round((.52 + .25 * (1 - abs(x - .5)) - (.08 if not rural and x < .4 else 0)) * j(.06), 3),
                 "traslado": round((28 + 38 * (1 - x) - (10 if rural else 0)) * j(.1)),
                 "internet": round(min(.99, (.62 + .36 * x) * j(.04)), 3), "isapre": round((.06 + .7 * x ** 1.6) * j(.1), 3)},
        "fe": {"catolicos": round((.45 + .1 * x - (.05 if rural else 0)) * j(.06), 3),
               "evangelicos": round((.22 - .17 * x + (.04 if rural else 0)) * j(.1), 3),
               "sin_religion": round((.24 + .12 * x) * j(.08), 3)},
        "riesgos": {"incendio": round(min(1, (.75 if rural or name in ("Lo Barnechea", "La Reina", "Peñalolén", "Puente Alto") else .15) * j(.3)), 2),
                    "inundacion": round(min(1, (.5 if name in ("Santiago", "Providencia", "Las Condes", "Vitacura", "Quinta Normal",
                                                               "Lo Barnechea", "San José de Maipo", "Cerro Navia", "Renca") else .15) * j(.3)), 2),
                    "remocion": round(min(1, (.8 if name in ("San José de Maipo", "Lo Barnechea", "Pirque") else .05) * j(.3)), 2)},
    }


def detalles():
    """Las grillas finas generadas: [(carpeta, código de región)] de web/data/detalle/<cod>/."""
    base = os.path.join(DATA, "detalle")
    out = []
    for d in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        if d.isdigit() and os.path.exists(os.path.join(base, d, "world.json")):
            out.append((os.path.join(base, d), int(d)))
    return out


def load(p):
    return json.load(open(p, encoding="utf-8"))


def dump(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, separators=(",", ":"))


SEG = [  # (id, grupo, nombre, ícono, emoji, unidad, formato, dominio, rampa, más alto es, extractor, descripción)
    ("sim_ingreso", "prosperity", "Ingreso del hogar", "l-income", "💵", "mil $ / mes", "int", [600, 4500], "good",
     lambda s: s["prosperidad"]["ingreso"], "Ingreso mensual promedio del hogar. Real: Casen 2022 + estimación para áreas pequeñas (MDSF)."),
    ("sim_pobreza", "prosperity", "Pobreza por ingresos", "l-poverty", "📉", "% de personas", "pct", [2, 25], "bad",
     lambda s: s["prosperidad"]["pobreza"] * 100, "Personas bajo la línea de pobreza. Real: SAE comunal (MDSF)."),
    ("sim_pobreza_multi", "prosperity", "Pobreza multidimensional", "l-poverty", "🧩", "% de personas", "pct", [4, 32], "bad",
     lambda s: s["prosperidad"]["pobreza_multi"] * 100, "Real: SAE comunal (MDSF)."),
    ("sim_empresas", "prosperity", "Empresas por mil hab.", "y-gold", "🏢", "por mil hab.", "float", [20, 200], "good",
     lambda s: s["prosperidad"]["empresas"] / max(1, s["_pop"]) * 1000, "Real: SII, estadísticas de empresas por comuna."),
    ("sim_superior", "knowledge", "Con educación superior", "l-degrees", "🎓", "% de 25+ años", "pct", [10, 70], "good",
     lambda s: s["educacion"]["superior"] * 100, "Real: Censo 2024."),
    ("sim_escolaridad", "knowledge", "Años de escolaridad", "l-degrees", "📚", "años", "float", [9, 16.5], "good",
     lambda s: s["educacion"]["escolaridad"], "Real: Censo 2024."),
    ("sim_internet", "knowledge", "Hogares con internet", "l-broadband", "📡", "% de hogares", "pct", [55, 99], "good",
     lambda s: s["vida"]["internet"] * 100, "Real: Censo 2024 / Subtel."),
    ("sim_traslado", "life", "Tiempo de traslado al trabajo", "l-commute", "🚌", "min", "int", [25, 70], "bad",
     lambda s: s["vida"]["traslado"], "Real: Encuesta Origen-Destino / Censo 2024."),
    ("sim_propietarios", "life", "Hogares propietarios", "l-home", "🔑", "% de hogares", "pct", [45, 80], "neutral",
     lambda s: s["vida"]["propietarios"] * 100, "Real: Censo 2024."),
    ("sim_isapre", "life", "Afiliados a isapre", "h-clinica", "🩺", "% de personas", "pct", [5, 75], "neutral",
     lambda s: s["vida"]["isapre"] * 100, "Real: Casen (previsión de salud)."),
    ("sim_evangelicos", "faith", "Evangélicos", "l-faith", "⛪", "% de 15+ años", "pct", [5, 28], "neutral",
     lambda s: s["fe"]["evangelicos"] * 100, "Real: Censo 2024."),
    ("sim_sin_religion", "faith", "Sin religión", "l-faith", "🕊️", "% de 15+ años", "pct", [20, 40], "neutral",
     lambda s: s["fe"]["sin_religion"] * 100, "Real: Censo 2024."),
    ("sim_incendio", "hazards", "Riesgo de incendio forestal", "l-disaster", "🔥", "índice 0–100", "int", [0, 100], "bad",
     lambda s: s["riesgos"]["incendio"] * 100, "Real: CONAF / Senapred (interfaz urbano-forestal)."),
    ("sim_inundacion", "hazards", "Riesgo de inundación", "l-disaster", "🌊", "índice 0–100", "int", [0, 100], "bad",
     lambda s: s["riesgos"]["inundacion"] * 100, "Real: Senapred / DOH."),
]
RAMPAS = {"good": ["#d73027", "#fc8d59", "#fee08b", "#d9ef8b", "#91cf60", "#1a9850"],
          "bad": ["#1a9850", "#91cf60", "#d9ef8b", "#fee08b", "#fc8d59", "#d73027"],
          "neutral": ["#f7fbff", "#c6dbef", "#9ecae1", "#6baed6", "#3182bd", "#08519c"]}
GRUPOS = [("prosperity", "Prosperidad · simulado"), ("knowledge", "Educación"), ("life", "Vida diaria · simulado"),
          ("faith", "Fe · simulado"), ("hazards", "Riesgos · simulado")]

# maravillas y recursos de la RM (lon, lat)
MARAVILLAS = [
    ("moneda", "Palacio de La Moneda", -70.6540, -33.4429, "maravilla", "Sede del gobierno (1805), obra de Joaquín Toesca."),
    ("gran_torre", "Gran Torre Santiago", -70.6063, -33.4171, "maravilla", "El edificio más alto de Sudamérica: 300 m."),
    ("virgen", "Cerro San Cristóbal", -70.6330, -33.4250, "maravilla", "La Virgen y el Parque Metropolitano, el parque urbano más grande de Chile."),
    ("yeso", "Embalse El Yeso", -70.0890, -33.6760, "maravilla", "Reserva de agua potable de Santiago, en el Cajón del Maipo."),
    ("los_bronces", "Mina Los Bronces", -70.2840, -33.1480, "recurso", "Mina de cobre a cielo abierto (simulado: ubicación aproximada)."),
    ("alfalfal", "Central Alfalfal", -70.2060, -33.4960, "recurso", "Central hidroeléctrica de pasada."),
    ("renca_gas", "Central Nueva Renca", -70.7320, -33.4110, "recurso", "Central de ciclo combinado a gas."),
    ("solar", "Parque solar (simulado)", -70.9700, -33.1100, "recurso", "Planta fotovoltaica."),
]

# proyección del mapa (la misma de chile/build.py)
RE = 6371.0088
LAT1, LAT2, LAT0, LON0 = -22.0, -48.0, -37.0, -71.0
p1, p2, p0 = map(math.radians, (LAT1, LAT2, LAT0))
NN = (math.sin(p1) + math.sin(p2)) / 2
CC = math.cos(p1) ** 2 + 2 * NN * math.sin(p1)
RHO0 = RE * math.sqrt(CC - 2 * NN * math.sin(p0)) / NN


def proj(lon, lat, pr):
    try:  # islas oceánicas en sus recuadros (chile/islas.py)
        import islas
        lon, lat = islas.fwd(lon, lat)
        if islas.es_plano(lon):
            x, y = islas.plano(lon, lat)
            return float(x) - pr["min_x"] + pr["margin"], pr["max_y"] - float(y) + pr["margin"]
    except ImportError:
        pass
    rho = RE * math.sqrt(CC - 2 * NN * math.sin(math.radians(lat))) / NN
    th = NN * (math.radians(lon) - math.radians(LON0))
    x, y = rho * math.sin(th), RHO0 - rho * math.cos(th)
    return x - pr["min_x"] + pr["margin"], pr["max_y"] - y + pr["margin"]


# --- citizens.json (City View): las filas de monitos, con el mismo formato que el citizens.json de usaciv ---------
# Las claves de cada categoría son las de usaciv (el dibujo de figures.js va por clave); las etiquetas, chilenas.
# commute: carpool = "otro" (colectivo, taxi, moto) y other = bicicleta, para usar el monito que corresponde.
GRUPOS_CZ = {
    "workforce": [("executive", "Directivos y gerentes", "c-executive"), ("engineer", "Profesionales y científicos", "c-engineer"),
                  ("scholar", "Docentes, arte y comunicaciones", "c-scholar"), ("healer", "Trabajadores de la salud", "c-healer"),
                  ("service", "Servicios (alimentación, aseo, cuidado, seguridad)", "c-service"),
                  ("clerk", "Comercio y oficina", "c-clerk"), ("farmer", "Agricultura, pesca y forestal", "c-farmer"),
                  ("builder", "Construcción y reparación", "c-builder"), ("maker", "Operarios, transporte y bodega", "c-maker")],
    "age": [("child", "Niños (menores de 15)", "c-child"), ("young", "Jóvenes (15-34)", "c-young"),
            ("midlife", "Adultos (35-64)", "c-midlife"), ("elder", "Personas mayores (65+)", "c-elder")],
    "commute": [("drove_alone", "Auto", "c-car"), ("transit", "Transporte público (micro y metro)", "c-transit"),
                ("walk", "A pie", "c-walk"), ("other", "Bicicleta", "c-bike"), ("home", "Desde la casa", "c-home"),
                ("carpool", "Otro (colectivo, taxi, moto)", "c-carpool")],
    "education": [("less_than_hs", "Básica o menos", "c-edu0"), ("high_school", "Media", "c-edu1"),
                  ("some_college", "Técnica superior", "c-edu2"), ("bachelors", "Universitaria", "c-edu3")],
    "nativity": [("born_in_state", "Nacidos en Chile", "c-local"), ("foreign_born", "Nacidos en el extranjero", "c-immigrant")],
}
FIGURAS_CZ = {"workforce": 20, "age": 10, "commute": 10}
EXTRANJEROS = {"Santiago": .28, "Independencia": .3, "Estación Central": .22, "Recoleta": .17, "Quilicura": .15,
               "Quinta Normal": .14, "San Miguel": .1, "Ñuñoa": .09, "Providencia": .1, "Las Condes": .08}
REGLA_CZ = {"specialist_high": 1.5, "specialist_low": 0.67, "min_share": 0.01, "max_high": 4, "max_low": 2}


def resto_mayor(counts, keys, n):
    """Redondeo por resto mayor de los conteos en n figuras (cada fila suma exacto)."""
    tot = sum(counts[k] for k in keys)
    if tot <= 0:
        return None
    raw = [counts[k] / tot * n for k in keys]
    out = [math.floor(v) for v in raw]
    orden = sorted(range(len(keys)), key=lambda j: (-(raw[j] - out[j]), j))
    for j in orden[:n - sum(out)]:
        out[j] += 1
    return dict(zip(keys, out))


def fila_cz(row, total, shares):
    """Una fila {total, counts, shares, figures?} desde participaciones (se normalizan)."""
    keys = [g[0] for g in GRUPOS_CZ[row]]
    s = sum(shares[k] for k in keys)
    counts = {k: round(total * shares[k] / s) for k in keys}
    return fila_de_conteos(row, counts)


def fila_de_conteos(row, counts):
    keys = [g[0] for g in GRUPOS_CZ[row]]
    tot = sum(counts.values())
    out = {"total": tot, "counts": counts, "shares": {k: round(counts[k] / tot, 3) if tot else 0 for k in keys}}
    if row in FIGURAS_CZ:
        out["figures"] = resto_mayor(counts, keys, FIGURAS_CZ[row])
    return out


def citizens_comuna(c, s):
    r = random.Random("cz" + c["name"])
    name, pop = c["name"], c["population"] or 0
    x, rural = ISE.get(name, .38), name in RURAL
    j = lambda a=.08: 1 + r.uniform(-a, a)
    ed = c.get("edades") or {"ninos": .18, "adultos": .68, "mayores": .14}
    jov = ed["adultos"] * (.42 - .06 * x) * j(.05)    # 15-34 de los adultos (15-64); el resto, 35-64
    age = fila_cz("age", pop, {"child": ed["ninos"], "young": jov, "midlife": ed["adultos"] - jov, "elder": ed["mayores"]})
    age["median"] = round(36 + 45 * (ed["mayores"] - .14) - 30 * (ed["ninos"] - .18), 1)
    wf = fila_cz("workforce", s["trabajo"]["ocupados"], {
        "executive": (.03 + .12 * x) * j(), "engineer": (.03 + .13 * x) * j(), "scholar": (.05 + .08 * x) * j(),
        "healer": (.04 + .04 * x) * j(), "service": (.17 - .08 * x) * j(), "clerk": (.2 - .03 * x) * j(),
        "farmer": ((.09 if rural else .004) * (1 - x)) * j(.2), "builder": (.1 - .06 * x) * j(), "maker": (.14 - .09 * x) * j()})
    cm = fila_cz("commute", s["trabajo"]["ocupados"], {
        "drove_alone": (.12 + .45 * x + (.1 if rural else 0)) * j(), "transit": (.55 - .35 * x - (.2 if rural else 0)) * j(),
        "walk": (.1 - .03 * x + (.05 if rural else 0)) * j(), "other": (.03 + .03 * x) * j(.2),
        "home": (.03 + .12 * x) * j(.15), "carpool": .06 * j(.2)})
    sup = s["educacion"]["superior"]
    uni = sup * (.45 + .4 * x)
    media = (1 - sup) * (.55 + .1 * x)
    edu = fila_cz("education", pop * (ed["adultos"] + ed["mayores"]) * .82,
                  {"less_than_hs": 1 - sup - media, "high_school": media, "some_college": sup - uni, "bachelors": uni})
    edu["bachelors_plus"] = round(edu["shares"]["some_college"] + edu["shares"]["bachelors"], 4)
    fb = EXTRANJEROS.get(name, .04 + .03 * x) * j(.1)
    nat = fila_cz("nativity", pop, {"born_in_state": 1 - fb, "foreign_born": fb})
    nat["foreign_born"], nat["born_in_state"] = nat["shares"]["foreign_born"], nat["shares"]["born_in_state"]
    return {"workforce": wf, "age": age, "commute": cm, "education": edu, "nativity": nat}


def especialistas(fila, nacional):
    """Categorías con al menos 1,5× o a lo más 0,67× la participación RM (como la regla de usaciv)."""
    hi, lo = [], []
    for row, gs in GRUPOS_CZ.items():
        a, b = fila[row], nacional[row]
        for k, _, _ in gs:
            sh = a["counts"][k] / a["total"] if a["total"] else 0
            ns = b["counts"][k] / b["total"] if b["total"] else 0
            if ns <= 0 or (sh < REGLA_CZ["min_share"] and ns < REGLA_CZ["min_share"]):
                continue
            ratio = sh / ns
            e = {"row": row, "key": k, "share": round(sh, 3), "national": round(ns, 3), "ratio": round(ratio, 2)}
            if ratio >= REGLA_CZ["specialist_high"]:
                hi.append(e)
            elif ratio <= REGLA_CZ["specialist_low"]:
                lo.append(e)
    hi.sort(key=lambda e: -e["ratio"])
    lo.sort(key=lambda e: e["ratio"])
    return hi[:REGLA_CZ["max_high"]] + lo[:REGLA_CZ["max_low"]]


def citizens(detc, sims):
    """Escribe web/data/citizens.json (SIMULADO) para las comunas de la RM; national = toda la RM."""
    filas = {c["id"]: citizens_comuna(c, sims[c["id"]]) for c in detc if c["id"] in sims}
    nacional = {}
    for row in GRUPOS_CZ:
        counts = {k: sum(f[row]["counts"][k] for f in filas.values()) for k, _, _ in GRUPOS_CZ[row]}
        nacional[row] = fila_de_conteos(row, counts)
    pop = sum(f["age"]["total"] for f in filas.values())
    nacional["age"]["median"] = round(sum(f["age"]["median"] * f["age"]["total"] for f in filas.values()) / pop, 1)
    e = nacional["education"]
    e["bachelors_plus"] = round((e["counts"]["some_college"] + e["counts"]["bachelors"]) / e["total"], 4)
    n = nacional["nativity"]
    n["foreign_born"], n["born_in_state"] = n["shares"]["foreign_born"], n["shares"]["born_in_state"]
    nacional["specialists"] = []
    for f in filas.values():
        f["specialists"] = especialistas(f, nacional)
        f["reliable"] = True
    out = {
        "version": 1, "vintage": "SIMULADO · promedios RM", "year": 2026, "sources": ["simulado"],
        "figures": FIGURAS_CZ,
        "rows": {"workforce": "Personas ocupadas por oficio", "age": "Habitantes por edad",
                 "commute": "Personas ocupadas según cómo van al trabajo", "education": "Adultos de 25+ años por nivel educativo",
                 "nativity": "Habitantes por lugar de nacimiento"},
        "groups": {row: [{"key": k, "label": lbl, "icon": ic, "lines": "simulado"} for k, lbl, ic in gs] for row, gs in GRUPOS_CZ.items()},
        "rule": {**REGLA_CZ, "text": "SIMULADO: datos inventados desde un índice socioeconómico aproximado de cada comuna, para ver "
                 "cómo se mostrarían. Las figuras se redondean por resto mayor para que cada fila sume exacto. Un rasgo destacado "
                 "es una categoría con al menos 1,5× o a lo más 0,67× la participación de la RM (se omiten las que están bajo 1% "
                 "en la comuna y en la RM); se listan hasta 4 sobre y 2 bajo el promedio. El traslado cuenta personas ocupadas."},
        "national": nacional, "cities": filas,
    }
    dump(os.path.join(DATA, "citizens.json"), out)
    return len(filas)


def main():
    raise SystemExit("simular_rm.py ya no se corre: todo es dato real (chile/datos_reales.py, recursos.py, colegios.py…).")
    natc, detc = load(os.path.join(DATA, "cities.json")), load(os.path.join(DET, "cities.json"))
    sims = {}
    for c in detc:
        s = sim_comuna(c["name"], c["population"] or 0)
        s["_pop"] = c["population"] or 0
        sims[c["id"]] = s
    for lst, p in ((natc, os.path.join(DATA, "cities.json")), (detc, os.path.join(DET, "cities.json"))):
        for c in lst:
            if c["id"] in sims:
                c["sim"] = {k: v for k, v in sims[c["id"]].items() if k != "_pop"}
        dump(p, lst)

    # promedios RM (ponderados por población) para comparar en la ficha
    tot = sum(s["_pop"] for s in sims.values())
    def prom(f):
        return sum(f(s) * s["_pop"] for s in sims.values()) / tot
    nat = load(os.path.join(DATA, "nation.json"))
    nat["sim"] = {
        "ambito": "RM",
        "prosperidad": {"ingreso": round(prom(lambda s: s["prosperidad"]["ingreso"])), "pobreza": prom(lambda s: s["prosperidad"]["pobreza"]),
                        "pobreza_multi": prom(lambda s: s["prosperidad"]["pobreza_multi"]), "desempleo": prom(lambda s: s["prosperidad"]["desempleo"]),
                        "arriendo": round(prom(lambda s: s["prosperidad"]["arriendo"]))},
        "educacion": {"escolaridad": prom(lambda s: s["educacion"]["escolaridad"]), "superior": prom(lambda s: s["educacion"]["superior"])},
        "vida": {k: prom(lambda s, k=k: s["vida"][k]) for k in ("propietarios", "traslado", "internet", "isapre")},
        "fe": {k: prom(lambda s, k=k: s["fe"][k]) for k in ("catolicos", "evangelicos", "sin_religion")},
        "trabajo": {"ocupados": round(sum(s["trabajo"]["ocupados"] for s in sims.values())),
                    "ramas": {k: sum(s["trabajo"]["ramas"][k] for s in sims.values()) for k in RAMAS}},
        "ramas_nombre": RAMA_NOMBRE, "ramas_icono": RAMA_ICONO,
    }
    dump(os.path.join(DATA, "nation.json"), nat)

    # lentes: valor por hexágono según su comuna (fuera de la RM, sin dato)
    for base in (DATA, DET):
        world = load(os.path.join(base, "world.json"))
        lf = load(os.path.join(base, "lenses.json"))
        lf["lenses"] = [l for l in lf["lenses"] if not l["id"].startswith("sim_")]
        known = {g["id"] for g in lf["groups"]}
        for gid, gname in GRUPOS:
            if gid not in known:
                lf["groups"].append({"id": gid, "name": gname})
        geo = [int(c["geoid"]) for c in world["counties"]]
        for (lid, grp, name, ic, emo, unit, fmt, dom, hi, f, desc) in SEG:
            per = {int(k): f(s) for k, s in sims.items()}
            vals = []
            for i, o in enumerate(world["owner"]):
                k = world["county"][i]
                v = per.get(geo[k]) if o >= 0 and k is not None and k >= 0 else None
                vals.append(None if v is None else round(v, 2))
            lf["lenses"].append({"id": lid, "group": grp, "name": name + " (simulado)", "name_es": name, "icon": ic, "emoji": emo,
                                 "unit": unit, "format": "float" if fmt == "pct" else fmt, "scale": "linear", "domain": dom,
                                 "ramp": RAMPAS[hi], "higher_is": hi, "source": "simulado",
                                 "description": "SIMULADO: datos inventados para ver cómo se mostraría. " + desc, "values": vals})
        dump(os.path.join(base, "lenses.json"), lf)

    pr = load(os.path.join(DATA, "world.json"))["projection"]
    out = []
    for mid, name, lon, lat, kind, desc in MARAVILLAS:
        x, y = proj(lon, lat, pr)
        out.append({"id": mid, "name": name, "kind": kind, "x": round(x, 3), "y": round(y, 3), "desc": desc})
    dump(os.path.join(DATA, "simulado_maravillas.json"), {"simulado": True, "items": out})
    ncz = citizens(detc, sims)
    print(f"simulado: {len(sims)} comunas, {len(SEG)} lentes, {len(out)} maravillas y recursos, citizens.json de {ncz} comunas")


if __name__ == "__main__":
    main()
