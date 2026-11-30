"""Economía: PIB regional del Banco Central (oficial) y PIB comunal ESTIMADO.

El PIB comunal no existe como estadística oficial. Se estima repartiendo el PIB de cada actividad de la región entre sus
comunas según el peso de cada comuna en esa actividad:
  * la mayoría de las actividades, por trabajadores dependientes del rubro (SII, ponderados por meses trabajados);
  * vivienda y administración pública, por población (son servicios que siguen a la gente).
Así la minería de Antofagasta queda en Antofagasta aunque la casa matriz esté en Santiago (se reparte dentro de la región).
"""
import csv
import os
import unicodedata
from collections import defaultdict

import openpyxl

HERE = os.path.dirname(os.path.abspath(__file__))
ECO = os.path.join(HERE, "raw", "economia")

# orden de las filas del Banco Central (norte a sur) → código de región
BC_ORDEN = [15, 1, 2, 3, 4, 5, 13, 6, 7, 16, 8, 9, 14, 10, 11, 12]
ROMANO = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10, "XI": 11, "XII": 12,
          "RM": 13, "XIII": 13, "XIV": 14, "XV": 15, "XVI": 16}
# actividades del Banco Central (fila del cuadro por región) → clave
ACT = [("agro", "Agropecuario-silvícola"), ("pesca", "Pesca"), ("mineria", "Minería"), ("industria", "Industria manufacturera"),
       ("egua", "Electricidad, gas, agua y gestión de desechos"), ("construccion", "Construcción"), ("comercio", "Comercio"),
       ("restaurantes", "Restaurantes y hoteles"), ("transporte", "Transporte, información y comunicaciones"),
       ("financieros", "Servicios financieros y empresariales"), ("vivienda", "Servicios de vivienda e inmobiliarios"),
       ("personales", "Servicios personales"), ("publica", "Administración pública")]
NOMBRE_ACT = dict(ACT)
# rubro SII (letra) → actividad del Banco Central
RUBRO_ACT = {"A": ("agro", "pesca"), "B": ("mineria",), "C": ("industria",), "D": ("egua",), "E": ("egua",), "F": ("construccion",),
             "G": ("comercio",), "I": ("restaurantes",), "H": ("transporte",), "J": ("transporte",), "K": ("financieros",),
             "M": ("financieros",), "N": ("financieros",), "L": ("vivienda",), "O": ("publica",), "P": ("personales",),
             "Q": ("personales",), "R": ("personales",), "S": ("personales",), "T": ("personales",), "U": ("personales",)}
POR_POBLACION = {"vivienda", "publica"}


def norm(s):
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower()
    for a, b in (("'", ""), ("-", " "), (".", ""), ("  ", " ")):
        s = s.replace(a, b)
    return s.strip()


ALIAS = {"marchigue": "marchihue", "aisen": "aysen", "la calera": "calera", "titil": "tiltil", "til til": "tiltil", "llaillay": "llay llay", "paiguano": "paihuano",
         "cabo de hornos(ex navarino)": "cabo de hornos", "o higgins": "ohiggins", "coihaique": "coyhaique",
         "padre las casas": "padre las casas", "trehuaco": "treguaco"}


def _num(x):
    x = (x or "").strip().replace(",", ".")
    try:
        return float(x)
    except ValueError:
        return 0.0


def _cuadro(path):
    """Filas (descripción, {año: valor}) de un Excel del Banco Central."""
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True).active
    rows = list(ws.iter_rows(values_only=True))
    head = next(r for r in rows if r and r[0] == "Reg")
    years = [(i, v.year) for i, v in enumerate(head) if hasattr(v, "year")]
    out = []
    for r in rows[rows.index(head) + 1:]:
        if not r or r[1] is None:
            continue
        out.append((str(r[1]).replace("\xa0", "").strip(), {y: float(r[i]) for i, y in years if r[i] is not None}))
    return out


def regional():
    """{rcod: {"gdp": {año: miles de millones corrientes}, "vol": {año: encadenado}, "act": {clave: {año: corriente}}}}"""
    out = {}
    for tag, key in (("CCNN2018_PIB_REGIONAL_N.xlsx", "gdp"), ("CCNN2018_PIB_REGIONAL.xlsx", "vol")):
        filas = _cuadro(os.path.join(ECO, "bcch", tag))
        for k, (_, vals) in enumerate(filas[:16]):
            out.setdefault(BC_ORDEN[k], {})[key] = vals
    carpeta = os.path.join(ECO, "bcch", "por_actividad")
    for f in os.listdir(carpeta):
        if not f.endswith("_ACT_N.xlsx"):
            continue
        rc = ROMANO[f.split("_PIB_")[1].split("_ACT")[0]]
        act = {}
        for desc, vals in _cuadro(os.path.join(carpeta, f)):
            for clave, nombre in ACT:
                if desc.startswith(nombre):
                    act[clave] = vals
        out.setdefault(rc, {})["act"] = act
    return out


def _encoding_ok():
    # los .txt del SII vienen en latin-1 o utf-8 según la versión: se prueba cuál deja "Año"
    with open(os.path.join(ECO, "sii", "PUB_COMU.txt"), "rb") as fh:
        b = fh.read(40)
    return "utf-8" if b"A\xc3\xb1o" in b else "latin-1"


def estimar(comunas, pop_of):
    """comunas: lista de dicts con cod, rcod, name. pop_of(cod) → habitantes.
    Devuelve (por comuna, por región, meta)."""
    reg = regional()
    anio = max(max(v["gdp"]) for v in reg.values())
    anio_sii = anio  # mismo año comercial si existe
    enc = _encoding_ok()
    por_rubro, totales = _sii(anio_sii, enc)
    if not totales:
        anio_sii -= 1
        por_rubro, totales = _sii(anio_sii, enc)
    nombres = {}
    for c in comunas:
        n = norm(c["name"])
        nombres[c["cod"]] = ALIAS.get(n, n)
    sii_keys = {ALIAS.get(k, k): k for k in totales}
    faltan = [c["name"] for c in comunas if nombres[c["cod"]] not in sii_keys]
    # peso de cada comuna en cada actividad, dentro de su región
    peso = defaultdict(lambda: defaultdict(float))  # (rcod, act) → {cod: peso}
    for c in comunas:
        k = sii_keys.get(nombres[c["cod"]])
        rub = por_rubro.get(k, {}) if k else {}
        for letra, acts in RUBRO_ACT.items():
            for a in acts:
                peso[(c["rcod"], a)][c["cod"]] += rub.get(letra, 0) / len(acts)
        for a in POR_POBLACION:
            peso[(c["rcod"], a)][c["cod"]] = pop_of(c["cod"]) or 0
    y0 = anio - 5
    com = {}
    for c in comunas:
        r = reg.get(c["rcod"])
        if not r:
            continue
        by = {}
        for a, _ in ACT:
            pa = peso[(c["rcod"], a)]
            tot = sum(pa.values())
            v = (r["act"].get(a, {}).get(anio) or 0) * (pa.get(c["cod"], 0) / tot if tot else 0)
            by[a] = round(v * 1e3, 1)  # miles de millones → millones de pesos
        k = sii_keys.get(nombres[c["cod"]])
        com[c["cod"]] = dict(gdp=round(sum(by.values()), 1), by=by, sii=totales.get(k) if k else None)
    regiones = {}
    for rc, r in reg.items():
        g = r["gdp"]
        v = r["vol"]
        regiones[rc] = dict(gdp=round(g[anio] * 1e3, 1), by={a: round(r["act"].get(a, {}).get(anio, 0) * 1e3, 1) for a, _ in ACT},
                            growth=round((v[anio] / v[y0]) ** (1 / (anio - y0)) - 1, 4) if v.get(y0) else None,
                            serie={y: round(x * 1e3, 1) for y, x in g.items()})
    meta = dict(anio=anio, anio_sii=anio_sii, y0=y0, faltan=faltan, nombres=NOMBRE_ACT)
    return com, regiones, meta


def _sii(anio, enc):
    por_rubro = defaultdict(lambda: defaultdict(float))
    with open(os.path.join(ECO, "sii", "PUB_COMURUBR.txt"), encoding=enc) as fh:
        r = csv.reader(fh, delimiter="\t")
        next(r)
        for row in r:
            if row[0] != str(anio):
                continue
            letra = row[4][:1]
            if letra in RUBRO_ACT and row[4][1:4] == " - ":
                por_rubro[norm(row[1])][letra] += _num(row[9])
    totales = {}
    with open(os.path.join(ECO, "sii", "PUB_COMU.txt"), encoding=enc) as fh:
        r = csv.reader(fh, delimiter="\t")
        next(r)
        for row in r:
            if row[0] == str(anio):
                totales[norm(row[1])] = dict(empresas=int(_num(row[4])), ventas_uf=round(_num(row[5])), trabajadores=int(_num(row[6])),
                                             renta_uf=round(_num(row[7])))
    return por_rubro, totales
