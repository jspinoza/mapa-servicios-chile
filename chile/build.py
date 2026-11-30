"""Chile para el motor de usaciv (Karpathy): genera web/data/*.json con datos públicos chilenos.

Uso:  .venv/bin/python chile/build.py        (necesita numpy; las fuentes están en chile/raw/)

Mismo contrato que docs/DATA_CONTRACTS.md: "state" = región, "county" = comuna, "city" = ciudad o conurbación.
Los rendimientos (yields) del juego se usan para servicios: atención primaria, hospitales, urgencias, colegios y matrícula.
"""
from __future__ import annotations

import csv, glob, json, math, os, struct, sys, zlib
from collections import Counter, defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW = os.path.join(HERE, "raw")
# Grilla fina de una región (modo detalle):  CHILE_REGION=13 CHILE_R=0.5 .venv/bin/python chile/build.py → web/data/detalle/13/
REGION = int(os.environ["CHILE_REGION"]) if os.environ.get("CHILE_REGION") else None
WEB = os.path.join(ROOT, "web", "data", *(("detalle", str(REGION)) if REGION else ()))
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
from pipeline.core.geo import Shape, ShapeIndex  # noqa: E402
from pipeline.core.hexgrid import HexGrid  # noqa: E402
import xl  # noqa: E402
import islas  # noqa: E402  (Rapa Nui, Juan Fernández y otras islas oceánicas en recuadros)

R_HEX = float(os.environ.get("CHILE_R", 5.0))   # radio del hexágono, km (5 en el mapa nacional; ~0,5 en el detalle)
MARGIN = 150.0
LON_MIN = -76.5       # deja fuera Isla de Pascua, Juan Fernández, Salas y Gómez
WATER, FOREIGN = -1, -2
LAND, OCEAN, COAST, LAKE = range(4)
FLAT, HILLS, MOUNTAINS, PEAKS = range(4)
SOURCES_USED = set()


def say(*a):
    print(*a, flush=True)


def jdump(name, obj):
    os.makedirs(WEB, exist_ok=True)
    with open(os.path.join(WEB, name), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    say(f"   → {name} {os.path.getsize(os.path.join(WEB, name)) / 1e6:.2f} MB")


def num(s):
    try:
        return float(str(s).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None


# ----------------------------------------------------------------------------------------------- proyección
RE = 6371.0088
LAT1, LAT2, LAT0, LON0 = -22.0, -48.0, -37.0, -71.0
_p1, _p2, _p0 = map(math.radians, (LAT1, LAT2, LAT0))
NN = (math.sin(_p1) + math.sin(_p2)) / 2
CC = math.cos(_p1) ** 2 + 2 * NN * math.sin(_p1)
RHO0 = RE * math.sqrt(CC - 2 * NN * math.sin(_p0)) / NN


def albers(lon, lat):
    """numpy o float → (x este, y norte) en km. Los pares «codificados» de la Antártica (islas.PLANO) ya son del plano."""
    pl = islas.es_plano(lon)
    la = np.where(pl, -45.0, lat)
    rho = RE * np.sqrt(CC - 2 * NN * np.sin(np.radians(la))) / NN
    th = NN * (np.radians(np.where(pl, LON0, lon)) - math.radians(LON0))
    px, py = islas.plano(lon, lat)
    x, y = np.where(pl, px, rho * np.sin(th)), np.where(pl, py, RHO0 - rho * np.cos(th))
    return (float(x), float(y)) if np.ndim(x) == 0 else (x, y)


ANT_Y = -2500.0   # km: al sur de esto (bajo el cabo de Hornos) el plano es la Antártica a tamaño real


class Proj:
    def __init__(self, min_x, max_y, margin):
        self.min_x, self.max_y, self.margin = min_x, max_y, margin

    def __call__(self, lon, lat):
        x, y = albers(lon, lat)
        return x - self.min_x + self.margin, self.max_y - y + self.margin

    def inverse(self, x, y):
        X = x + self.min_x - self.margin
        Y = self.max_y + self.margin - y
        if Y < ANT_Y:   # la Antártica a tamaño real: coordenadas reales por la inversa polar
            lo, la = islas.polar_inv(X, Y)
            return float(lo), float(la)
        dy = RHO0 - Y
        rho = math.hypot(X, dy)
        th = math.atan2(X, dy)
        if NN < 0:
            th -= math.copysign(math.pi, th if th != 0 else 1.0)
        s = (CC - (rho * NN / RE) ** 2) / (2 * NN)
        return math.degrees(math.radians(LON0) + th / NN), math.degrees(math.asin(max(-1, min(1, s))))

    def to_dict(self):
        return {"min_x": self.min_x, "max_y": self.max_y, "margin": self.margin,
                "lat1": LAT1, "lat2": LAT2, "lat0": LAT0, "lon0": LON0}


class OffsetGrid(HexGrid):
    """HexGrid con origen en (ox, oy) km: la grilla fina del detalle (web/js/hex.js lee "ox", "oy")."""
    ox = 0.0
    oy = 0.0

    def center(self, col, row):
        x, y = super().center(col, row)
        return x + self.ox, y + self.oy

    def cell_at(self, x, y):
        return super().cell_at(x - self.ox, y - self.oy)

    def to_dict(self):
        return {**super().to_dict(), "ox": round(self.ox, 4), "oy": round(self.oy, 4)}


def cells_at(grid, x, y):
    """Versión numpy de HexGrid.cell_at (−1 fuera de la grilla)."""
    R = grid.radius
    x = x - getattr(grid, "ox", 0.0); y = y - getattr(grid, "oy", 0.0)
    q = (math.sqrt(3) / 3 * x - y / 3) / R
    r = (2 / 3 * y) / R
    cx, cz = q, r
    cy = -cx - cz
    rx, ry, rz = np.floor(cx + .5), np.floor(cy + .5), np.floor(cz + .5)
    dx, dy, dz = np.abs(rx - cx), np.abs(ry - cy), np.abs(rz - cz)
    a = (dx > dy) & (dx > dz)
    b = ~a & (dy <= dz)
    rx = np.where(a, -ry - rz, rx)
    rz = np.where(b, -rx - ry, rz)
    row = rz.astype(np.int64)
    col = rx.astype(np.int64) + (row - (row & 1)) // 2
    ok = (col >= 0) & (col < grid.cols) & (row >= 0) & (row < grid.rows)
    return np.where(ok, row * grid.cols + col, -1)


# ----------------------------------------------------------------------------------------------- PNG (Terrarium)
def png_rgb(path):
    data = open(path, "rb").read()
    pos, idat = 8, b""
    while pos < len(data):
        ln, typ = struct.unpack(">I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            w, h, _, ct = struct.unpack(">IIBB", chunk[:10])
            bpp = 3 if ct == 2 else 4
        elif typ == b"IDAT":
            idat += chunk
        pos += 12 + ln
    raw = np.frombuffer(zlib.decompress(idat), dtype=np.uint8).reshape(h, 1 + w * bpp)
    out = np.zeros((h, w * bpp), dtype=np.int32)
    prev = np.zeros(w * bpp, dtype=np.int32)
    for y in range(h):
        f = raw[y, 0]; line = raw[y, 1:].astype(np.int32)
        if f == 0:
            cur = line
        elif f == 2:
            cur = (line + prev) & 255
        else:  # 1, 3, 4: secuenciales por píxel
            cur = np.zeros_like(line)
            for k in range(w * bpp):
                a = cur[k - bpp] if k >= bpp else 0
                b = prev[k]; c = prev[k - bpp] if k >= bpp else 0
                if f == 1: p = a
                elif f == 3: p = (a + b) // 2
                else:
                    pp = a + b - c; pa, pb, pc = abs(pp - a), abs(pp - b), abs(pp - c)
                    p = a if pa <= pb and pa <= pc else b if pb <= pc else c
                cur[k] = (line[k] + p) & 255
        out[y] = cur; prev = cur
    img = out.reshape(h, w, bpp)
    return img[..., 0] * 256 + img[..., 1] + img[..., 2] / 256 - 32768


# =============================================================================================== 1. comunas y regiones
say("1. comunas y regiones")
REG = {  # código: (abreviatura, nombre corto, nombre oficial)
    15: ("AP", "Arica y Parinacota", "Región de Arica y Parinacota"),
    1: ("TA", "Tarapacá", "Región de Tarapacá"),
    2: ("AN", "Antofagasta", "Región de Antofagasta"),
    3: ("AT", "Atacama", "Región de Atacama"),
    4: ("CO", "Coquimbo", "Región de Coquimbo"),
    5: ("VA", "Valparaíso", "Región de Valparaíso"),
    13: ("RM", "Metropolitana", "Región Metropolitana de Santiago"),
    6: ("LI", "O'Higgins", "Región del Libertador General Bernardo O'Higgins"),
    7: ("ML", "Maule", "Región del Maule"),
    16: ("NB", "Ñuble", "Región de Ñuble"),
    8: ("BI", "Biobío", "Región del Biobío"),
    9: ("AR", "La Araucanía", "Región de La Araucanía"),
    14: ("LR", "Los Ríos", "Región de Los Ríos"),
    10: ("LL", "Los Lagos", "Región de Los Lagos"),
    11: ("AI", "Aysén", "Región de Aysén del General Carlos Ibáñez del Campo"),
    12: ("MA", "Magallanes", "Región de Magallanes y de la Antártica Chilena"),
}
ORDER = [15, 1, 2, 3, 4, 5, 13, 6, 7, 16, 8, 9, 14, 10, 11, 12]

censo = {}
for r in xl.read(os.path.join(RAW, "censo_d2.xlsx"), 3):
    if r.get("G") == "Total Comuna":
        censo[int(r["E"])] = dict(pop=int(r["H"]), n014=int(r["I"]), n1564=int(r["J"]), n65=int(r["K"]),
                                  env=num(r["L"]), nombre=r["F"])
SOURCES_USED.add("ine_censo")

gj = json.load(open(os.path.join(RAW, "comunas.geojson"), encoding="utf-8"))
comunas = []
for f in gj["features"]:
    p = f["properties"]
    if int(p["codregion"]) == 0:
        continue
    g = f["geometry"]
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    rings = [ring if ring[0][0] >= LON_MIN else [list(islas.fwd(lo, la)) for lo, la, *_ in ring]
             for poly in polys for ring in poly
             if ring[0][0] >= LON_MIN or (REGION is None and islas.es_isla(ring[0][0], ring[0][1]))]  # el detalle, sin recuadros
    if not rings:
        continue
    cod = int(p["cod_comuna"])
    ce = censo.get(cod, {})
    comunas.append(dict(cod=cod, geoid=f"{cod:05d}", rcod=int(p["codregion"]), name=ce.get("nombre") or p["Comuna"],
                        rings=rings, census=ce))
if REGION is None:
    # comuna Antártica (12202): la BCN no la trae; su tierra es la Antártida de Natural Earth recortada al sector chileno
    from shapely.geometry import shape as _shape, box as _box
    for f in json.load(open(os.path.join(RAW, "ne", "ne_50m_admin_0_countries.geojson"), encoding="utf-8"))["features"]:
        if f["properties"].get("ADM0_A3") != "ATA":
            continue
        # con las barreras de hielo (Ronne, Larsen…: Natural Earth las trae aparte), que son parte del territorio
        from shapely.ops import unary_union as _union
        _hielo = [_shape(h["geometry"]) for h in json.load(open(os.path.join(RAW, "ne", "ne_10m_antarctic_ice_shelves.geojson"), encoding="utf-8"))["features"]]
        _ata = _union([_shape(f["geometry"]).buffer(0)] + [h.buffer(0) for h in _hielo])
        sector = _ata.intersection(_box(islas.ANT["lon0"], -90, islas.ANT["lon1"], islas.ANT["lat_max"]))
        geoms = getattr(sector, "geoms", [sector])
        rings = [[list(islas.fwd(lo, la)) for lo, la in g.exterior.coords] for g in geoms if g.geom_type == "Polygon" and g.area > 0.01]
        ce = censo.get(12202, {})
        comunas.append(dict(cod=12202, geoid="12202", rcod=12, name=ce.get("nombre") or "Antártica", rings=rings, census=ce))
        say(f"   Antártica: {len(rings)} polígonos del sector chileno")
comunas.sort(key=lambda c: c["geoid"])
SOURCES_USED.add("bcn_comunas")
say(f"   {len(comunas)} comunas continentales")

# ----------------------------------------------------------------------------------------------- grilla
xs, ys = [], []
for c in comunas:
    for ring in c["rings"]:
        a = np.array(ring)
        x, y = albers(a[:, 0], a[:, 1])
        xs.append(x); ys.append(y)
xs = np.concatenate(xs); ys = np.concatenate(ys)
proj = Proj(float(xs.min()), float(ys.max()), MARGIN)
if REGION is not None:
    # el detalle usa exactamente la proyección del mapa nacional (que incluye los recuadros de islas y la Antártica)
    _pn = json.load(open(os.path.join(ROOT, "web", "data", "world.json"), encoding="utf-8"))["projection"]
    proj = Proj(_pn["min_x"], _pn["max_y"], _pn["margin"])
width = float(xs.max() - xs.min()) + 2 * MARGIN
height = float(ys.max() - ys.min()) + 2 * MARGIN
if REGION is None:
    grid = HexGrid.covering(width, height, R_HEX)
else:
    # solo la región, con su grilla corrida (ox, oy) dentro de las mismas coordenadas del mapa nacional; el resto de Chile
    # queda como "extranjero" para que el detalle se recorte en el límite regional
    rx, ry = [], []
    for c in comunas:
        if c["rcod"] == REGION:
            for ring in c["rings"]:
                a = np.array(ring); x, y = proj(a[:, 0], a[:, 1]); rx.append(x); ry.append(y)
    rx = np.concatenate(rx); ry = np.concatenate(ry)
    pad = 4 * R_HEX
    grid = OffsetGrid.covering(float(rx.max() - rx.min()) + 2 * pad, float(ry.max() - ry.min()) + 2 * pad, R_HEX)
    object.__setattr__(grid, "ox", float(rx.min()) - pad)
    object.__setattr__(grid, "oy", float(ry.min()) - pad)
N = grid.size
say(f"   grilla {grid.cols}×{grid.rows} = {N} hexágonos de {R_HEX:g} km")
CX = np.array([grid.center(*grid.col_row(i))[0] for i in range(N)])
CY = np.array([grid.center(*grid.col_row(i))[1] for i in range(N)])
LONLAT = [proj.inverse(CX[i], CY[i]) for i in range(N)]
LAT = np.array([ll[1] for ll in LONLAT]); LON = np.array([ll[0] for ll in LONLAT])


def proj_rings(rings):
    out = []
    for ring in rings:
        a = np.array(ring)
        x, y = proj(a[:, 0], a[:, 1])
        out.append(list(zip(x.tolist(), y.tolist())))
    return out


otras_regiones = []
if REGION is not None:
    otras_regiones = [Shape(proj_rings(c["rings"])) for c in comunas if c["rcod"] != REGION]
    comunas = [c for c in comunas if c["rcod"] == REGION]
    say(f"   detalle: {len(comunas)} comunas de la región {REGION}")
county_idx = ShapeIndex([Shape(proj_rings(c["rings"])) for c in comunas], cell_km=30)

# vecinos y lagos (Natural Earth)
def ne(name):
    return json.load(open(os.path.join(RAW, "ne", name + ".geojson"), encoding="utf-8"))["features"]


def in_window(lon, lat):
    return -82 <= lon <= -60 and -58 <= lat <= -15


foreign_shapes, lake_shapes = [], []
for f in ne("ne_50m_admin_0_countries"):
    if f["properties"].get("ADM0_A3") == "CHL":
        continue
    g = f["geometry"]
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    rings = [poly[0] for poly in polys if any(in_window(lo, la) for lo, la in poly[0][::5])]
    if rings:
        foreign_shapes.append(Shape(proj_rings(rings)))
for f in ne("ne_10m_lakes"):
    g = f["geometry"]
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    rings = [poly[0] for poly in polys if any(in_window(lo, la) for lo, la in poly[0][::3])]
    if rings:
        lake_shapes.append(Shape(proj_rings(rings)))
foreign_shapes += otras_regiones
foreign_idx = ShapeIndex(foreign_shapes, cell_km=150)
lake_idx = ShapeIndex(lake_shapes, cell_km=40)
SOURCES_USED.add("natural_earth")

# =============================================================================================== 2. relieve
say("2. relieve (Terrarium)")
n_all = np.zeros(N); s_all = np.zeros(N); q_all = np.zeros(N)
n_land = np.zeros(N); s_land = np.zeros(N); q_land = np.zeros(N)
n_below = np.zeros(N); s_below = np.zeros(N)
e_max = np.full(N, -1e9); e_min = np.full(N, 1e9)
land_samples = defaultdict(list)
Z = int(os.environ.get("CHILE_Z", 10)) if REGION else 6
TILES = sorted(glob.glob(os.path.join(RAW, "terrarium" + (f"_z{Z}" if Z != 6 else ""), "*.png")))
if REGION is None:
    TILES += sorted(glob.glob(os.path.join(RAW, "terrarium_islas", "*.png")))   # islas oceánicas (z10)
    TILES += sorted(glob.glob(os.path.join(RAW, "terrarium_antartica", "*.png")))   # Territorio Antártico (z6)
else:
    # detalle: solo las teselas que tocan la región (la carpeta trae las de todas)
    _lo = [p[0] for c in comunas if c["rcod"] == REGION for r in c["rings"] for p in r]
    _la = [p[1] for c in comunas if c["rcod"] == REGION for r in c["rings"] for p in r]
    def _toca(path):
        z, x, y = (int(v) for v in os.path.basename(path)[:-4].split("_"))
        lo0, lo1 = x / 2 ** z * 360 - 180, (x + 1) / 2 ** z * 360 - 180
        la0 = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1) / 2 ** z))))
        la1 = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / 2 ** z))))
        return lo1 >= min(_lo) - .05 and lo0 <= max(_lo) + .05 and la1 >= min(_la) - .05 and la0 <= max(_la) + .05
    TILES = [t for t in TILES if _toca(t)]
for path in TILES:
    tz, tx, ty = (int(v) for v in os.path.basename(path)[:-4].split("_"))
    Z = tz
    elev = png_rgb(path)
    h, w = elev.shape
    py, px = np.mgrid[0:h, 0:w]
    lon = (tx + (px + .5) / w) / 2 ** Z * 360 - 180
    lat = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * (ty + (py + .5) / h) / 2 ** Z))))
    X, Y = islas.proj_muestras(proj, lon, lat)
    ci = cells_at(grid, X, Y).ravel(); e = elev.ravel()
    ok = ci >= 0
    ci, e = ci[ok], e[ok]
    np.add.at(n_all, ci, 1); np.add.at(s_all, ci, e); np.add.at(q_all, ci, e * e)
    lm = e >= -100
    np.add.at(n_land, ci[lm], 1); np.add.at(s_land, ci[lm], e[lm]); np.add.at(q_land, ci[lm], e[lm] ** 2)
    bm = e < 0
    np.add.at(n_below, ci[bm], 1); np.add.at(s_below, ci[bm], e[bm])
    np.maximum.at(e_max, ci[lm], e[lm]); np.minimum.at(e_min, ci[lm], e[lm])
SOURCES_USED.add("terrarium")


def mean_std(n, s, q, i):
    if not n[i]:
        return None, None
    m = s[i] / n[i]
    return m, math.sqrt(max(0.0, q[i] / n[i] - m * m))


# =============================================================================================== 3. tierra, agua, dueños
say("3. tierra y agua")
offsets = [(0.0, 0.0)] + [(0.6 * R_HEX * math.cos(math.radians(60 * k - 30)), 0.6 * R_HEX * math.sin(math.radians(60 * k - 30)))
                          for k in range(6)]
reg_index = {code: k for k, code in enumerate(ORDER)}
county_state = [reg_index[c["rcod"]] for c in comunas]
owner = [WATER] * N
water = [OCEAN] * N
county_samples = [[] for _ in range(N)]
# las 7 muestras de cada hexágono, de una vez (shapely): lago, comuna y país vecino u otra región
_SX = (CX[:, None] + np.array([o[0] for o in offsets])[None, :]).ravel()
_SY = (CY[:, None] + np.array([o[1] for o in offsets])[None, :]).ravel()
_LAGO = lake_idx.locate_many(_SX, _SY).reshape(N, len(offsets))
_COM = county_idx.locate_many(_SX, _SY).reshape(N, len(offsets))
_EXT = foreign_idx.locate_many(_SX, _SY).reshape(N, len(offsets))
say("   muestras clasificadas")
for i in range(N):
    kinds, cs = [], []
    for j in range(len(offsets)):
        if _LAGO[i, j] >= 0:
            kinds.append("lake"); cs.append(-1); continue
        k = int(_COM[i, j])
        if k >= 0:
            kinds.append(county_state[k]); cs.append(k); continue
        cs.append(-1)
        kinds.append(FOREIGN if _EXT[i, j] >= 0 else "sea")
    land = [k for k in kinds if not isinstance(k, str)]
    m_all = s_all[i] / n_all[i] if n_all[i] else None
    share_below = n_below[i] / n_all[i] if n_all[i] else 0
    tidal = kinds[0] == "sea" and m_all is not None and (m_all <= 0 or share_below >= .5)
    if len(land) * 2 > len(kinds) and not tidal:
        cl = [k for k in land if k >= 0]
        if len(cl) > len(land) - len(cl) or (len(cl) == len(land) - len(cl) and kinds[0] != FOREIGN):
            owner[i] = Counter(cl).most_common(1)[0][0] if kinds[0] not in cl else kinds[0]
            county_samples[i] = cs
        else:
            owner[i] = FOREIGN
        water[i] = LAND
    else:
        wet = [k for k in kinds if isinstance(k, str)]
        water[i] = LAKE if "lake" in wet and (wet.count("lake") * 2 >= len(wet) or (m_all or 0) > 0) else OCEAN

# huecos: agua con media sobre el mar y rodeada de tierra pasa a tierra
fixed = 0
for i in range(N):
    if water[i] != OCEAN or not n_all[i]:
        continue
    m = s_all[i] / n_all[i]
    nb = [owner[j] for j in grid.neighbours(i) if water[j] == LAND]
    border = FOREIGN in nb and any(o >= 0 for o in nb)
    if m > 0 and n_below[i] / n_all[i] < .5 and (len(nb) >= 4 or border):
        owner[i] = Counter(nb).most_common(1)[0][0]; water[i] = LAND; fixed += 1
        if owner[i] >= 0:
            county_samples[i] = [k for j in grid.neighbours(i) for k in county_samples[j] if k >= 0][:7]
say(f"   {fixed} hexágonos de borde pasaron a tierra")
if REGION is not None:
    # detalle: los polígonos de la BCN dejan rendijas (cauces, bordes entre comunas); a 1 km se verían como agujeros
    tapados = 0
    for _ in range(4):
        for i in range(N):
            if water[i] == LAND or lake_idx.locate(CX[i], CY[i]) >= 0:
                continue
            # solo si el relieve dice tierra: en los fiordos y el estrecho de Magallanes el mar es real
            if not n_all[i] or n_below[i] / n_all[i] >= .5:
                continue
            nb = [j for j in grid.neighbours(i) if water[j] == LAND and owner[j] >= 0]
            if len(nb) >= 3:
                owner[i] = Counter(owner[j] for j in nb).most_common(1)[0][0]; water[i] = LAND; tapados += 1
                county_samples[i] = [k for j in nb for k in county_samples[j] if k >= 0][:7]
    say(f"   {tapados} rendijas tapadas")

county = [-1] * N
for i in range(N):
    if owner[i] < 0:
        continue
    smp = [k for k in county_samples[i] if k >= 0]
    if not smp:
        nb = [county[j] for j in grid.neighbours(i) if county[j] >= 0 and owner[j] == owner[i]]
        if nb:
            county[i] = Counter(nb).most_common(1)[0][0]
        continue
    same = [k for k in smp if county_state[k] == owner[i]] or smp
    c0 = county_samples[i][0]
    county[i] = c0 if c0 in same else Counter(same).most_common(1)[0][0]
for i in range(N):  # segunda pasada para los que quedaron sin comuna
    if owner[i] >= 0 and county[i] < 0:
        nb = [county[j] for j in grid.neighbours(i) if county[j] >= 0]
        county[i] = Counter(nb).most_common(1)[0][0] if nb else -1
cells_of = defaultdict(list)
for i in range(N):
    if county[i] >= 0:
        cells_of[county[i]].append(i)
# comunas más chicas que un hexágono: toman el hexágono más cercano a su centro que tenga una comuna con varios
for k, c in enumerate(comunas):
    if cells_of.get(k):
        continue
    ring = max(proj_rings(c["rings"]), key=len)
    mx = sum(p[0] for p in ring) / len(ring); my = sum(p[1] for p in ring) / len(ring)
    cand = [i for i in range(N) if owner[i] >= 0 and len(cells_of.get(county[i], [])) > 1 and (CX[i] - mx) ** 2 + (CY[i] - my) ** 2 < 900]
    if not cand:
        continue
    i = min(cand, key=lambda i: (CX[i] - mx) ** 2 + (CY[i] - my) ** 2)
    cells_of[county[i]].remove(i)
    county[i] = k; cells_of[k] = [i]; owner[i] = county_state[k]
    county_samples[i] = [k] * 7
say(f"   {sum(1 for o in owner if o >= 0)} hexágonos chilenos; {len(cells_of)} de {len(comunas)} comunas con hexágono propio")

# =============================================================================================== 4. elevación y relieve
elev = [0] * N; relief = [FLAT] * N; elev_max = [0] * N
for i in range(N):
    if water[i] == LAND:
        m, sd = mean_std(n_land, s_land, q_land, i)
        if m is None:
            m, sd = mean_std(n_all, s_all, q_all, i)
        if m is None:
            continue
        elev[i] = round(m)
        rng = e_max[i] - e_min[i]
        # Como el original (desvío 85 / 260 m, cumbres sobre 2.700 m), pero el altiplano plano no es "cumbre":
        if m >= 2700 and sd >= 180:
            relief[i] = PEAKS
        elif sd >= 260 or (m >= 2300 and sd >= 120):
            relief[i] = MOUNTAINS
        elif sd >= 85:
            relief[i] = HILLS
        elev_max[i] = max(0, round(e_max[i])) if e_max[i] > -1e8 else 0
    else:
        if n_all[i]:
            m = s_all[i] / n_all[i]
            elev[i] = round(s_below[i] / n_below[i]) if water[i] != LAKE and n_below[i] else min(round(m), 0)
        else:
            elev[i] = -4000
        if water[i] == OCEAN:
            near = any(water[j] == LAND for j in grid.neighbours(i))
            water[i] = COAST if near or elev[i] > -200 else OCEAN

# =============================================================================================== 5. cobertura (WorldCover)
say("5. cobertura del suelo (ESA WorldCover 2021)")
WC = {10: 0, 20: 1, 30: 2, 40: 3, 50: 4, 60: 5, 70: 6, 80: 7, 90: 8, 95: 8, 100: 9}   # → índice de clase
NCL = 10   # tree shrub grass crop built bare snow water wetland moss
wcount = np.zeros((N, NCL))
lut = np.full(256, -1, dtype=np.int64)
for k, v in WC.items():
    lut[k] = v
for path in sorted(glob.glob(os.path.join(RAW, "worldcover", "*.npz"))):
    n = os.path.basename(path)[:-4]
    lat0 = (-1 if n[0] == "S" else 1) * int(n[1:3]); lon0 = (-1 if n[3] == "W" else 1) * int(n[4:7])
    a = np.load(path)["a"][::1 if REGION else 2, ::1 if REGION else 2]
    h, w = a.shape
    py, px = np.mgrid[0:h, 0:w]
    lat = lat0 + 3 - (py + .5) * 3 / h
    lon = lon0 + (px + .5) * 3 / w
    X, Y = islas.proj_muestras(proj, lon, lat)
    ci = cells_at(grid, X, Y).ravel(); cl = lut[a.ravel()]
    ok = (ci >= 0) & (cl >= 0)
    np.add.at(wcount, (ci[ok], cl[ok]), 1)
SOURCES_USED.add("worldcover")

PCT = {"forest": [0], "crop": [3], "pasture": [], "grass": [2, 9], "shrub": [1], "wetland": [8], "developed": [4]}
pct = {k: [0] * N for k in PCT}
cover = [0] * N
built_share = np.zeros(N)
for i in range(N):
    if owner[i] < 0:
        continue
    cnt = wcount[i]
    land = cnt.sum() - cnt[7]
    if land <= 0:
        if REGION is None and islas.en_antartica_mapa(LON[i], LAT[i]):
            cover[i] = 11   # WorldCover no cubre la Antártida: hielo
        continue
    sh = cnt / land
    lat = LAT[i]
    grass_is_pasture = -44.5 < lat < -35.5     # en el sur, el pasto es potrero (ganadería)
    pct["forest"][i] = round(100 * sh[0])
    pct["crop"][i] = round(100 * sh[3])
    pct["shrub"][i] = round(100 * sh[1])
    pct["wetland"][i] = round(100 * sh[8])
    pct["developed"][i] = round(100 * sh[4])
    g = round(100 * (sh[2] + sh[9]))
    if grass_is_pasture:
        pct["pasture"][i] = g
    else:
        pct["grass"][i] = g
    built_share[i] = sh[4]
    if 100 * sh[4] >= 22:
        cover[i] = 9
        continue
    groups = {"forest": sh[0], "scrub": sh[1], "grass": sh[2] + sh[9], "crop": sh[3], "barren": sh[5], "ice": sh[6], "wet": sh[8]}
    best = max(groups, key=groups.get)
    if best == "forest":
        cover[i] = 1 if lat < -47 else 2 if lat < -36.5 else 3     # lenga al sur, selva valdiviana, bosque esclerófilo
    elif best == "scrub":
        cover[i] = 4
    elif best == "grass":
        cover[i] = 6 if grass_is_pasture else 5
    elif best == "crop":
        cover[i] = 7
    elif best == "barren":
        cover[i] = 10 if (sh[1] + sh[2]) < .12 else 4
    elif best == "ice":
        cover[i] = 11
    else:
        cover[i] = 8
    if cover[i] not in (11,) and elev_max[i] > 5600 - (abs(lat) - 18) * 125 and elev[i] > 3000:
        cover[i] = 11

# =============================================================================================== 6. ríos
def proj_line(coords):
    a = np.array(coords)
    x, y = proj(a[:, 0], a[:, 1])
    return list(zip(x.tolist(), y.tolist()))


rivers = []
for f in ne("ne_10m_rivers_lake_centerlines"):
    p = f["properties"]
    g = f["geometry"]
    lines = g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]
    for ln in lines:
        if not any(in_window(lo, la) for lo, la in ln[::4]):
            continue
        pts = [(x, y) for x, y in proj_line(ln) if 0 <= x <= width and 0 <= y <= height]
        if len(pts) < 2:
            continue
        simp = [pts[0]] + [q for q in pts[1:-1] if True] + [pts[-1]]
        out = [simp[0]]
        for q in simp[1:]:
            if math.dist(q, out[-1]) >= 2.5:
                out.append(q)
        if len(out) >= 2:
            rivers.append({"name": p.get("name_es") or p.get("name") or "", "rank": int(p.get("scalerank") or 9),
                           "pts": [round(v, 1) for q in out for v in q]})

# =============================================================================================== 7. salud y colegios
say("7. salud y colegios")


def tipo_salud(t):
    if t == "Hospital": return "hospital"
    if t == "Clínica": return "clinica"
    if t in ("Centro de Salud Familiar (CESFAM)", "Consultorio General Urbano (CGU)", "Consultorio General Rural (CGR)"): return "cesfam"
    if t == "Centro Comunitario de Salud Familiar (CECOSF)": return "cecosf"
    if t.startswith("Servicio de Atención Primaria de Urgencia") or t == "Servicio de Urgencia Rural (SUR)": return "urgencia"
    if t == "Posta de Salud Rural (PSR)": return "posta"
    if t == "Centro Comunitario de Salud Mental  (COSAM)": return "cosam"
    return None


def nearest_land(x, y, ring=3):
    i = grid.cell_at(x, y)
    if i >= 0 and owner[i] >= 0:
        return i
    best, bd = -1, 1e18
    if i < 0:
        return -1
    frontier = {i}; seen = {i}
    for _ in range(ring):
        nxt = set()
        for a in frontier:
            for b in grid.neighbours(a):
                if b not in seen:
                    seen.add(b); nxt.add(b)
        frontier = nxt
        for b in frontier:
            if owner[b] >= 0:
                d = (CX[b] - x) ** 2 + (CY[b] - y) ** 2
                if d < bd:
                    bd, best = d, b
        if best >= 0:
            return best
    return -1


geo_to_k = {c["geoid"]: k for k, c in enumerate(comunas)}
cod_to_k = {c["cod"]: k for k, c in enumerate(comunas)}
salud = []
for r in csv.DictReader(open(os.path.join(RAW, "salud.csv"), encoding="utf-8"), delimiter=";"):
    if not r["EstadoFuncionamiento"].lower().startswith("vigente"):
        continue
    t = tipo_salud(r["TipoEstablecimientoGlosa"])
    if not t:
        continue
    la, lo = num(r["Latitud"]), num(r["Longitud"])
    if la is None or lo is None or not (-57 < la < -17 or islas.es_isla(lo, la)) or (lo < LON_MIN and not islas.es_isla(lo, la)):
        continue
    lo, la = islas.fwd(lo, la)
    x, y = proj(lo, la)
    x, y = float(x), float(y)
    sistema = r["TipoSistemaSaludGlosa"]
    if t == "hospital" and sistema == "Privado":
        t = "clinica"           # el DEIS llama "hospital" a algunos privados: aquí cuentan como clínica
    comp = r["NivelComplejidadEstabGlosa"]
    salud.append(dict(t=t, code=r["EstablecimientoCodigo"].strip(), name=r["EstablecimientoGlosa"].strip(), x=x, y=y, cell=nearest_land(x, y),
                      comuna=int(r["ComunaCodigo"] or 0), sistema=sistema, comp=comp,
                      urg=r["TieneServicioUrgencia"] == "SI", glosa=r["TipoEstablecimientoGlosa"],
                      servicio=r["SeremiSaludGlosa_ServicioDeSaludGlosa"]))
SOURCES_USED.add("deis_establecimientos")
say("   ", Counter(s["t"] for s in salud))

DEP = {"1": "Municipal", "2": "Particular subvencionado", "3": "Particular pagado", "4": "Administración delegada", "5": "SLEP"}
colegios = []
for r in csv.DictReader(open(os.path.join(RAW, "colegios.csv"), encoding="utf-8-sig"), delimiter=";"):
    if r["ESTADO_ESTAB"].strip() != "1":
        continue
    la, lo = num(r["LATITUD"]), num(r["LONGITUD"])
    if la is None or lo is None or not (-57 < la < -17 or islas.es_isla(lo, la)) or (lo < LON_MIN and not islas.es_isla(lo, la)):
        continue
    lo, la = islas.fwd(lo, la)
    x, y = proj(lo, la)
    colegios.append(dict(x=float(x), y=float(y), m=int(r["MAT_TOTAL"] or 0), rural=r["RURAL_RBD"].strip() == "1",
                         comuna=int(r["COD_COM_RBD"]), dep=DEP.get(r["COD_DEPE2"].strip(), "Otro"),
                         name=r["NOM_RBD"].strip().title(), rbd=r["RBD"]))
SOURCES_USED.add("mineduc_directorio")
say(f"    {len(colegios)} colegios")

# =============================================================================================== 7b. camas, servicio de salud, natalidad
say("7b. camas (REM20), servicios de salud y natalidad")
GRUPOS_CAMA = [  # (clave, nombre, se reconoce por)
    ("uci_adulto", "UCI adultos", "Cuidados Intensivos Adultos"),
    ("uti_adulto", "UTI adultos", "Cuidados Intermedios Adultos"),
    ("uci_ped", "UCI pediátrica", "Cuidados Intensivos Pediátricos"),
    ("uti_ped", "UTI pediátrica", "Cuidados Intermedios Pediátricos"),
    ("neo_uci", "Neonatología intensiva", "Neonatología Cuidados Intensivos"),
    ("neo_uti", "Neonatología intermedia", "Neonatología Cuidados Intermedios"),
    ("neo_basica", "Neonatología básica", "Neonatología Cuidados Básicos"),
    ("obstetricia", "Obstetricia", "Obstetricia"),
    ("psiq_infantil", "Psiquiatría infanto-adolescente", "Infanto"),
    ("psiq_adulto", "Psiquiatría adultos", "Psiquiatría"),
    ("pediatria", "Pediatría (básica y media)", "Pediátrica"),
    ("adultos", "Medicina y cirugía adultos", "Adulto"),
    ("adultos", "Medicina y cirugía adultos", "Médico-Quirúrgico Cuidados"),
    ("sociosanitaria", "Sociosanitaria", "Sociosanitaria"),
    ("pensionado", "Pensionado", "Pensionado"),
]
CAMA_NOMBRE = {k: n for k, n, _ in GRUPOS_CAMA}
CAMA_KEYS = list(dict.fromkeys(k for k, _, _ in GRUPOS_CAMA))


def grupo_cama(area):
    for k, _, pat in GRUPOS_CAMA:
        if pat in area:
            return k
    return None


rem = defaultdict(lambda: defaultdict(list))   # código establecimiento → grupo → [camas promedio por mes]
rem_year = max(int(x["PERIODO"]) for x in csv.DictReader(open(os.path.join(RAW, "rem20.csv"), encoding="utf-8-sig"), delimiter=";"))
months = set()
for x in csv.DictReader(open(os.path.join(RAW, "rem20.csv"), encoding="utf-8-sig"), delimiter=";"):
    if int(x["PERIODO"]) != rem_year:
        continue
    g = grupo_cama(x["AREA_FUNCIONAL"])
    v = num(x["PROMEDIO_CAMAS_DISPONIBLE"])
    if g and v is not None:
        rem[x["CODIGO_ESTABLECIMIENTO"].strip()][(g, x["MES"])].append(v)
        months.add(int(x["MES"]))
camas_est = {}
for code, d in rem.items():
    tot = defaultdict(float)
    for (g, m), vs in d.items():
        tot[g] += sum(vs)
    nm = len({m for (_, m) in d})
    camas_est[code] = {g: round(v / max(nm, 1), 1) for g, v in tot.items()}
REM_VINTAGE = f"REM20 {rem_year}, promedio de enero a {['', 'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'][max(months)]}"
SOURCES_USED.add("deis_rem20")
code_comuna, servicio_com = {}, defaultdict(Counter)
for x in csv.DictReader(open(os.path.join(RAW, "salud.csv"), encoding="utf-8"), delimiter=";"):
    if not str(x["ComunaCodigo"]).strip().isdigit():
        continue
    code_comuna[x["EstablecimientoCodigo"].strip()] = int(x["ComunaCodigo"] or 0)
    if x["TipoPertenenciaEstabGlosa"].startswith("Perteneciente") and x["EstadoFuncionamiento"].lower().startswith("vigente"):
        servicio_com[int(x["ComunaCodigo"] or 0)][x["SeremiSaludGlosa_ServicioDeSaludGlosa"].strip()] += 1
camas_com = defaultdict(lambda: defaultdict(float))
for code, d in camas_est.items():
    c = code_comuna.get(code)
    if c:
        for g, v in d.items():
            camas_com[c][g] += v
say(f"   camas de {len(camas_est)} hospitales ({REM_VINTAGE})")
# Tasa bruta de natalidad 2024 (provisional) por región de residencia de la madre: INE, Estadísticas Vitales 2024, gráfico 2.
TBN = {15: 9.1, 1: 10.5, 2: 8.8, 3: 8.9, 4: 7.6, 5: 7.3, 13: 7.2, 6: 8.1, 7: 8.0, 16: 7.9, 8: 7.7, 9: 8.4, 14: 7.7, 10: 8.2, 11: 7.4, 12: 6.8}
TBN_PAIS, NAC_PAIS = 7.7, 154441
SOURCES_USED.add("ine_vitales")
# hijos nacidos vivos por mujer de 15+ (Censo 2024, tabulado D6)
hijos = {}
_nac = {int(x["E"]): int(x["H"]) for x in xl.read(os.path.join(RAW, "d6.xlsx"), 3) if x.get("G") == "Hijos e hijas nacidos vivos" and str(x.get("E", "")).isdigit()}
_muj = {int(x["E"]): int(x["G"]) for x in xl.read(os.path.join(RAW, "d6.xlsx"), 5) if str(x.get("E", "")).isdigit() and str(x.get("G", "")).isdigit()}
for c, n in _nac.items():
    if _muj.get(c):
        hijos[c] = (n, _muj[c])

# =============================================================================================== 8. población por hexágono
say("8. población por hexágono")
cell_pop = np.zeros(N)
mat_cell = np.zeros(N)
for c in colegios:
    i = grid.cell_at(c["x"], c["y"])
    if i >= 0:
        mat_cell[i] += c["m"]
for k, c in enumerate(comunas):
    pop = c["census"].get("pop") or 0
    cells = cells_of.get(k)
    if not cells:
        rings = proj_rings(c["rings"][:1])
        x = sum(p[0] for p in rings[0]) / len(rings[0]); y = sum(p[1] for p in rings[0]) / len(rings[0])
        i = nearest_land(x, y)
        if i >= 0:
            cell_pop[i] += pop
        continue
    # se reparte según lo construido (WorldCover) y la matrícula escolar, con un piso rural
    w = np.array([built_share[i] * 40 + mat_cell[i] / max(1.0, mat_cell[cells].sum()) * 8 + .02 for i in cells])
    cell_pop[cells] += pop * w / w.sum()
AREA = 1.5 * math.sqrt(3) * R_HEX ** 2


def comuna_area(k):
    return len(cells_of.get(k, [])) * AREA or None


# =============================================================================================== 9. distancias
say("9. distancias a servicios")
land_cells = np.array([i for i in range(N) if owner[i] >= 0])


def dist_to(points):
    pts = np.array(points, dtype=np.float64)
    out = [None] * N
    if not len(pts):
        return out
    for s in range(0, len(land_cells), 2000):
        ch = land_cells[s:s + 2000]
        d = np.sqrt(((CX[ch, None] - pts[None, :, 0]) ** 2 + (CY[ch, None] - pts[None, :, 1]) ** 2).min(axis=1))
        for i, v in zip(ch, d):
            out[i] = round(float(v), 1)
    return out


pts = lambda pred: [(s["x"], s["y"]) for s in salud if pred(s)]
D_HOSP = dist_to(pts(lambda s: s["t"] == "hospital"))
D_ALTA = dist_to(pts(lambda s: s["t"] == "hospital" and s["comp"] == "Alta Complejidad"))
D_URG = dist_to(pts(lambda s: s["t"] in ("urgencia", "hospital") or s["urg"]))
D_APS = dist_to(pts(lambda s: s["t"] in ("cesfam", "cecosf", "posta")))
D_COL = dist_to([(c["x"], c["y"]) for c in colegios])

# =============================================================================================== 10. ciudades
say("10. ciudades")
METROS = {
    "Gran Santiago": ("Santiago", [13101, 13102, 13103, 13104, 13105, 13106, 13107, 13108, 13109, 13110, 13111, 13112, 13113, 13114,
                                   13115, 13116, 13117, 13118, 13119, 13120, 13121, 13122, 13123, 13124, 13125, 13126, 13127, 13128,
                                   13129, 13130, 13131, 13132, 13201, 13401]),
    "Gran Valparaíso": ("Valparaíso", [5101, 5109, 5103, 5801, 5804]),
    "Gran Concepción": ("Concepción", [8101, 8110, 8112, 8108, 8103, 8107, 8111, 8102, 8106, 8105]),
    "La Serena–Coquimbo": ("La Serena", [4101, 4102]),
    "Antofagasta": ("Antofagasta", [2101]),
    "Temuco–Padre Las Casas": ("Temuco", [9101, 9112]),
    "Rancagua–Machalí": ("Rancagua", [6101, 6108]),
    "Iquique–Alto Hospicio": ("Iquique", [1101, 1107]),
    "Puerto Montt–Puerto Varas": ("Puerto Montt", [10101, 10109]),
    "Chillán–Chillán Viejo": ("Chillán", [16101, 16103]),
    "Talca–Maule": ("Talca", [7101, 7105]),
    "Quillota–La Calera": ("Quillota", [5501, 5502, 5506]),
    "Los Ángeles": ("Los Ángeles", [8301]),
}
CAPITALES = {"Arica", "Iquique", "Antofagasta", "Copiapó", "La Serena", "Valparaíso", "Santiago", "Rancagua", "Talca", "Chillán",
             "Concepción", "Temuco", "Valdivia", "Puerto Montt", "Coyhaique", "Punta Arenas"}
# Una ciudad por comuna (la idea es acercarse y ver cada comuna); la conurbación queda como dato.
conurb = {cod_to_k[c]: full for full, (_, cods) in METROS.items() for c in cods if c in cod_to_k}
groups = [(c["name"], c["name"], [k], False) for k, c in enumerate(comunas)]


def services(ks):
    cods = {comunas[k]["cod"] for k in ks}
    ss = [s for s in salud if s["comuna"] in cods]
    cc = [c for c in colegios if c["comuna"] in cods]
    t = Counter(s["t"] for s in ss)
    return dict(aps=t["cesfam"] + t["cecosf"] + t["posta"], hosp=t["hospital"], clin=t["clinica"], urg=t["urgencia"],
                col=len(cc), mat=sum(c["m"] for c in cc), t=t, ss=ss, cc=cc)


# --- economía: PIB regional (Banco Central) y comunal ESTIMADO (ver chile/economia.py) ---
import economia as _eco
_pop_cod = {c["cod"]: c["census"].get("pop") for c in comunas}
ECO_COM, ECO_REG, ECO_META = _eco.estimar(comunas, _pop_cod.get)
SOURCES_USED.add("bcch_pib_regional"); SOURCES_USED.add("sii_empresas")
say(f"   PIB {ECO_META['anio']} (Banco Central) repartido en comunas con SII {ECO_META['anio_sii']}; sin calce: {ECO_META['faltan']}")
GDP_VINTAGE = (f"PIB regional {ECO_META['anio']} (Banco Central, precios corrientes; {ECO_META['anio']} preliminar). "
               f"Por comuna: ESTIMADO con trabajadores por rubro del SII {ECO_META['anio_sii']}")


def _gdp(cods, regs):
    """Comunas y conurbaciones: suma de los estimados. Región entera o país: el dato del Banco Central."""
    rcs = sorted(regs)
    reg_entera = len(rcs) == 1 and set(cods) == {c["cod"] for c in comunas if c["rcod"] == rcs[0]}
    pais = len(rcs) > 1 and len(cods) == len(comunas)
    if reg_entera or pais:
        rr = [ECO_REG[r] for r in rcs if r in ECO_REG]
        gdp = round(sum(r["gdp"] for r in rr), 1)
        by = {a: round(sum(r["by"][a] for r in rr), 1) for a in _eco.NOMBRE_ACT}
        g = ECO_REG[rcs[0]]["growth"] if reg_entera else None
        est = []
    else:
        cc = [ECO_COM[c] for c in cods if c in ECO_COM]
        gdp = round(sum(c["gdp"] for c in cc), 1) if cc else None
        by = {a: round(sum(c["by"][a] for c in cc), 1) for a in _eco.NOMBRE_ACT} if cc else None
        g = None
        est = list(_eco.NOMBRE_ACT) if cc else []
    sii = [ECO_COM[c]["sii"] for c in cods if c in ECO_COM and ECO_COM[c]["sii"]]
    return dict(gdp=gdp, gdp_year=ECO_META["anio"], gdp_by_industry=by, gdp_undisclosed=None, gdp_estimated=est,
                gdp_scope="region" if reg_entera else "pais" if pais else "comuna",
                growth=g, growth_years=[ECO_META["y0"], ECO_META["anio"]] if g is not None else None,
                empresas={k: sum(x[k] for x in sii) for k in ("empresas", "ventas_uf", "trabajadores", "renta_uf")} if sii else None)


def econ(ks):
    pop = sum(comunas[k]["census"].get("pop") or 0 for k in ks)
    sv = services(ks)
    y = {"food": sv["aps"], "production": sv["hosp"] + sv["clin"], "gold": sv["urg"], "science": sv["col"], "culture": sv["mat"]}
    n65 = sum(comunas[k]["census"].get("n65") or 0 for k in ks); n014 = sum(comunas[k]["census"].get("n014") or 0 for k in ks)
    cods = [comunas[k]["cod"] for k in ks]
    n1564 = sum(comunas[k]["census"].get("n1564") or 0 for k in ks)
    camas = {g: round(sum(camas_com[c].get(g, 0) for c in cods), 1) for g in CAMA_KEYS}
    serv = Counter()
    for c in cods:
        serv.update(servicio_com.get(c, {}))
    regs = Counter(comunas[k]["rcod"] for k in ks)
    rc = regs.most_common(1)[0][0] if regs else None
    hn = sum(hijos.get(c, (0, 0))[0] for c in cods); hm = sum(hijos.get(c, (0, 0))[1] for c in cods)
    return dict(population=pop, employed=None, yields=y, jobs={},
                edades={"ninos": round(n014 / pop, 4) if pop else None, "adultos": round(n1564 / pop, 4) if pop else None,
                        "mayores": round(n65 / pop, 4) if pop else None},
                camas=camas, camas_total=round(sum(camas.values()), 1),
                camas_criticas_100k=round((camas["uci_adulto"] + camas["uti_adulto"]) / pop * 1e5, 1) if pop else None,
                servicios_salud=[n for n, _ in serv.most_common()],
                natalidad=TBN_PAIS if len(regs) > 1 else TBN.get(rc), natalidad_ambito="país" if len(regs) > 1 else "región",
                hijos_por_mujer=round(hn / hm, 2) if hm else None,
                median_income=None, median_rent=None, home_value=None, unemployment=None, rent_burden=None,
                **_gdp(cods, regs),
                salud={"hospitales": sv["hosp"], "clinicas": sv["clin"], "cesfam": sv["t"]["cesfam"], "cecosf": sv["t"]["cecosf"],
                       "postas": sv["t"]["posta"], "urgencias": sv["urg"], "cosam": sv["t"]["cosam"],
                       "hosp_100k": round(sv["hosp"] / pop * 1e5, 2) if pop else None,
                       "aps_10k": round(sv["aps"] / pop * 1e4, 2) if pop else None},
                educacion={"colegios": sv["col"], "matricula": sv["mat"],
                           "publicos": sum(1 for c in sv["cc"] if c["dep"] in ("Municipal", "SLEP"))},
                adultos_mayores=n65, ninos=n014,
                envejecimiento=round(n65 / n014 * 100, 1) if n014 else None), sv


def colegio_center(ks):
    cods = {comunas[k]["cod"] for k in ks}
    cc = [c for c in colegios if c["comuna"] in cods and not c["rural"]] or [c for c in colegios if c["comuna"] in cods]
    if not cc:
        return None
    w = sum(max(c["m"], 1) for c in cc)
    mx = sum(c["x"] * max(c["m"], 1) for c in cc) / w; my = sum(c["y"] * max(c["m"], 1) for c in cc) / w
    b = min(cc, key=lambda c: (c["x"] - mx) ** 2 + (c["y"] - my) ** 2)
    return b["x"], b["y"]


cities, used_cells = [], set()
groups.sort(key=lambda g: -sum(comunas[k]["census"].get("pop") or 0 for k in g[2]))
for short, full, ks, metro in groups:
    main = ks[0]
    pos = colegio_center([main]) or colegio_center(ks)
    if not pos:
        cs = cells_of.get(main)
        if not cs:
            continue
        pos = (CX[cs[0]], CY[cs[0]])
    cell = nearest_land(*pos)
    if cell < 0:
        continue
    if cell in used_cells:   # una ciudad por hexágono: el libre más cercano, de preferencia de la misma comuna
        own = [j for j in cells_of.get(main, []) if j not in used_cells]
        if own:
            cell = min(own, key=lambda j: (CX[j] - pos[0]) ** 2 + (CY[j] - pos[1]) ** 2)
        else:
            seen, front, cand = {cell}, [cell], []
            while front and not cand and len(seen) < 400:
                nxt = []
                for a in front:
                    for b in grid.neighbours(a):
                        if b not in seen:
                            seen.add(b); nxt.append(b)
                front = nxt
                cand = [j for j in front if owner[j] >= 0 and j not in used_cells]
            if not cand:
                continue
            cell = min(cand, key=lambda j: (CX[j] - pos[0]) ** 2 + (CY[j] - pos[1]) ** 2)
    used_cells.add(cell)
    e, sv = econ(ks)
    kset = set(ks)
    foot = sorted({i for k in ks for i in cells_of.get(k, [])
                   if sum(1 for q in county_samples[i] if q in kset) >= 4} | {cell})
    st_abbr = sorted({REG[comunas[k]["rcod"]][0] for k in ks})
    cid = comunas[main]["geoid"]
    cities.append(dict(id=cid, name=short, full=f"{short}, {REG[comunas[main]['rcod']][1]}" + (f" · {conurb[main]}" if main in conurb else ""),
                       states=st_abbr, metro=e["population"] >= 50000, capital=cid == "13101", conurbacion=conurb.get(main),
                       regional_capital=short in CAPITALES,
                       x=round(pos[0], 1), y=round(pos[1], 1), cell=cell, **e,
                       counties=sorted(comunas[k]["geoid"] for k in ks), pop_series=None, footprint=foot))
# rangos y pares
KEYS = ["population", "food", "production", "gold", "science", "culture"]


def val(c, k):
    return c["population"] if k == "population" else c["yields"].get(k)


for k in KEYS:
    order = sorted([c for c in cities if val(c, k) is not None], key=lambda c: (-val(c, k), -c["population"]))
    for r, c in enumerate(order, 1):
        c.setdefault("ranks", {})[k] = r
for c in cities:
    c["ranks"].update({"gdp": None, "gdp_per_capita": None, "growth": None})
_ord = sorted([c for c in cities if c.get("gdp")], key=lambda c: -c["gdp"])
for r, c in enumerate(_ord, 1):
    c["ranks"]["gdp"] = r
_ord = sorted([c for c in cities if c.get("gdp") and c["population"]], key=lambda c: -c["gdp"] / c["population"])
for r, c in enumerate(_ord, 1):
    c["ranks"]["gdp_per_capita"] = r
    p = max(c["population"], 1)
    c["peers"] = [o["id"] for o in sorted((o for o in cities if o is not c), key=lambda o: abs(math.log(max(o["population"], 1) / p)))[:5]]
city_of_county = {}
for c in cities:
    for g in c["counties"]:
        city_of_county[g] = c["id"]
say(f"   {len(cities)} ciudades ({sum(1 for c in cities if len(c['counties']) > 1)} conurbaciones)")

# =============================================================================================== 11. regiones
say("11. regiones")
states_out, world_states = [], []
for si, code in enumerate(ORDER):
    ab, short, full = REG[code]
    ks = [k for k, c in enumerate(comunas) if c["rcod"] == code]
    e, sv = econ(ks)
    cs = [i for i in range(N) if owner[i] == si]
    # etiqueta: a lo largo del eje principal de la región (Chile es angosto: casi siempre vertical)
    label = None
    if cs:
        px_, py_ = CX[cs], CY[cs]
        mx, my = px_.mean(), py_.mean()
        cov = np.cov(np.vstack([px_ - mx, py_ - my])) if len(cs) > 2 else np.eye(2)
        ev, evec = np.linalg.eigh(cov)
        vx, vy = evec[:, 1]
        ang = math.degrees(math.atan2(vy, vx))
        if ang > 90: ang -= 180
        if ang < -90: ang += 180
        length = 4 * math.sqrt(max(ev[1], 1))
        breadth = 4 * math.sqrt(max(ev[0], 1))
        size = max(14, min(70, length / max(len(short), 4) * 1.1, breadth * .55))
        if abs(ang) < 60 and length < 3 * breadth:
            ang = 0.0
        i0 = min(cs, key=lambda i: (CX[i] - mx) ** 2 + (CY[i] - my) ** 2)
        label = {"x": round(float(CX[i0]), 1), "y": round(float(CY[i0]), 1), "angle": round(ang, 1), "size": round(size, 1)}
    landc = [i for i in cs if cover[i] > 0]
    land = {k: round(sum(pct[k][i] for i in landc) / len(landc) / 100, 3) for k in PCT} if landc else None
    e["camas_faltan"] = [CAMA_NOMBRE[g] for g in CAMA_KEYS if g not in ("pensionado", "sociosanitaria") and not e["camas"][g]]
    states_out.append(dict(fips=f"{code:02d}", abbr=ab, name=short, full_name=full, **e, ranks={}, label=label, land=land, energy=None))
    world_states.append({"fips": f"{code:02d}", "abbr": ab, "name": short})
for k in KEYS[1:]:
    order = sorted(states_out, key=lambda s: (-(val(s, k) or 0), -s["population"]))
    for r, s in enumerate(order, 1):
        s["ranks"][k] = r

# =============================================================================================== 12. nación
nat, _ = econ(list(range(len(comunas))))
nat["natalidad"], nat["natalidad_ambito"], nat["nacimientos"] = TBN_PAIS, "país", NAC_PAIS
nation = {
    "vintage": f"Censo 2024 (INE) · DEIS-MINSAL 25-11-2026 · {REM_VINTAGE} · Mineduc 2026", "year": 2024, "gdp_vintage": GDP_VINTAGE,
    "camas_nombres": CAMA_NOMBRE, "camas_vintage": REM_VINTAGE,
    "natalidad_vintage": "INE, Estadísticas Vitales 2024 (cifras provisionales): nacidos vivos por mil habitantes, por región de residencia de la madre",
    "nation": nat,
    "yields": [
        {"key": "food", "icon": "h-cesfam", "emoji": "🏠", "label": "Atención primaria", "color": "#3f8fd8", "unit": "workers",
         "description": "CESFAM, CECOSF, consultorios y postas de salud rural vigentes (DEIS-MINSAL)."},
        {"key": "production", "icon": "h-hospital", "emoji": "🏥", "label": "Hospitales y clínicas", "color": "#e0504a", "unit": "workers",
         "description": "Hospitales públicos y clínicas privadas vigentes (DEIS-MINSAL). Los 'hospitales' privados del DEIS cuentan como clínicas."},
        {"key": "gold", "icon": "h-urgencia", "emoji": "🚑", "label": "Urgencias", "color": "#f08a24", "unit": "workers",
         "description": "SAPU, SAR y SUR: urgencias de atención primaria (DEIS-MINSAL). Las urgencias de hospital van aparte."},
        {"key": "science", "icon": "l-degrees", "emoji": "🎓", "label": "Colegios", "color": "#8a6ad8", "unit": "workers",
         "description": "Establecimientos educacionales en funcionamiento (Directorio Oficial Mineduc 2026)."},
        {"key": "culture", "icon": "people", "emoji": "🎒", "label": "Matrícula", "color": "#d8b04a", "unit": "workers",
         "description": "Estudiantes matriculados en esos colegios (Directorio Oficial Mineduc 2026)."},
    ],
    "industries": {},
    "gdp_industries": _eco.NOMBRE_ACT,
}

# =============================================================================================== 13. lentes
say("13. lentes")


def per_cell_from_comuna(vals):
    return [None if owner[i] < 0 or county[i] < 0 else vals[county[i]] for i in range(N)]


def domain(values, log=False):
    v = sorted(x for x in values if x is not None and (x > 0 or not log))
    if not v:
        return [0, 1]
    lo, hi = v[int(.02 * (len(v) - 1))], v[int(.98 * (len(v) - 1))]
    return [lo, hi if hi > lo else lo + 1]


RAMP_GOOD_LOW = ["#1a9850", "#91cf60", "#d9ef8b", "#fee08b", "#fc8d59", "#d73027"]   # verde = cerca
RAMP_SEQ = ["#1b1035", "#4b2377", "#9a3b8a", "#e0645e", "#f9b24a", "#fff3a8"]
RAMP_GOOD_HIGH = list(reversed(RAMP_GOOD_LOW))
dens = [None if owner[i] < 0 else round(float(cell_pop[i] / AREA), 2) for i in range(N)]
reg_pop = {si: s["population"] for si, s in enumerate(states_out)}
hosp_reg = Counter(owner[s["cell"]] for s in salud if s["t"] == "hospital" and s["cell"] >= 0)
camas_proxy = [None if owner[i] < 0 else round(hosp_reg[owner[i]] / reg_pop[owner[i]] * 1e5, 2) for i in range(N)]
aps10k = []
for k, c in enumerate(comunas):
    pop = c["census"].get("pop")
    sv = [s for s in salud if s["comuna"] == c["cod"] and s["t"] in ("cesfam", "cecosf", "posta")]
    aps10k.append(round(len(sv) / pop * 1e4, 2) if pop else None)
env = [c["census"].get("env") for c in comunas]
pib_hab = [round(ECO_COM[c["cod"]]["gdp"] / c["census"]["pop"], 2) if c["cod"] in ECO_COM and c["census"].get("pop") else None
           for c in comunas]
pct65 = [round(c["census"]["n65"] / c["census"]["pop"], 4) if c["census"].get("pop") else None for c in comunas]
pct014 = [round(c["census"]["n014"] / c["census"]["pop"], 4) if c["census"].get("pop") else None for c in comunas]
crit_by_reg = {}
for si, st_ in enumerate(states_out):
    crit_by_reg[si] = st_["camas_criticas_100k"]
crit_reg = [None if owner[i] < 0 else crit_by_reg[owner[i]] for i in range(N)]


def km_lens(id_, name, icon, emoji, vals, desc, src="deis_establecimientos", note=None):
    L = {"id": id_, "group": "salud", "name": name, "icon": icon, "emoji": emoji, "unit": "km", "format": "float", "scale": "log",
         "domain": [2, 120], "ramp": RAMP_GOOD_LOW, "higher_is": "bad", "source": src, "description": desc, "values": vals}
    if note:
        L["note"] = note
    return L


LINEA = "Distancia en línea recta desde el centro del hexágono; por camino suele ser bastante más, sobre todo en la cordillera y los fiordos."
lenses = {
    "vintage": "Censo 2024 · DEIS-MINSAL 25-11-2026 · Mineduc 2026",
    "groups": [{"id": "salud", "name": "Salud"}, {"id": "people", "name": "Población"}, {"id": "knowledge", "name": "Educación"},
               {"id": "land", "name": "Territorio"}, {"id": "prosperity", "name": "Prosperidad"}],
    "lenses": [
        {"id": "pib_hab", "group": "prosperity", "name": "PIB por habitante (estimado)", "icon": "y-gold", "emoji": "💰",
         "unit": "millones $ por hab.", "format": "float", "scale": "log", "domain": domain(pib_hab, True), "ramp": RAMP_SEQ,
         "higher_is": "good", "source": "bcch_pib_regional", "estimado": True,
         "description": "PIB de la comuna por habitante, en millones de pesos (ESTIMADO): el PIB de cada actividad de la región "
                        "(Banco Central) repartido entre sus comunas según sus trabajadores en ese rubro (SII).",
         "note": "El SII cuenta a los trabajadores en la comuna de la casa matriz: las comunas con muchas oficinas (Santiago, "
                 "Providencia, Las Condes) salen infladas. El total de cada región sí es el oficial.",
         "values": per_cell_from_comuna(pib_hab)},
        km_lens("d_hospital", "Distancia a un hospital", "h-hospital", "🏥", D_HOSP,
                "Kilómetros al hospital público más cercano (DEIS-MINSAL, vigentes).", note=LINEA),
        km_lens("d_alta", "Distancia a alta complejidad", "h-hospital", "🏥", D_ALTA,
                "Kilómetros al hospital de alta complejidad más cercano: los que tienen UCI y especialidades.", note=LINEA),
        km_lens("d_urgencia", "Distancia a una urgencia", "h-urgencia", "🚑", D_URG,
                "Kilómetros a la urgencia más cercana: SAPU, SAR, SUR, hospital o cualquier establecimiento con servicio de urgencia.", note=LINEA),
        km_lens("d_aps", "Distancia a atención primaria", "h-cesfam", "🏠", D_APS,
                "Kilómetros al CESFAM, CECOSF, consultorio o posta rural más cercano.", note=LINEA),
        {"id": "hosp_100k", "group": "salud", "name": "Hospitales por 100 mil hab.", "icon": "h-hospital", "emoji": "🏥",
         "unit": "por 100 mil", "format": "float", "scale": "linear", "domain": domain(camas_proxy), "ramp": RAMP_GOOD_HIGH,
         "higher_is": "good", "source": "deis_establecimientos",
         "description": "Hospitales públicos de la región por cada 100 mil habitantes (Censo 2024). Se mide por región porque un hospital atiende a varias comunas.",
         "note": "Cuenta hospitales, no camas ni especialidades: un hospital comunitario pesa igual que uno regional.",
         "values": camas_proxy},
        {"id": "aps_10k", "group": "salud", "name": "Atención primaria por 10 mil hab.", "icon": "h-cesfam", "emoji": "🏠",
         "unit": "por 10 mil", "format": "float", "scale": "log", "domain": domain(aps10k, True), "ramp": RAMP_GOOD_HIGH,
         "higher_is": "good", "source": "deis_establecimientos",
         "description": "CESFAM, CECOSF, consultorios y postas de la comuna por cada 10 mil habitantes.",
         "note": "En comunas rurales una posta para pocos habitantes sube mucho la tasa.",
         "values": per_cell_from_comuna(aps10k)},
        {"id": "density", "group": "people", "name": "Población", "icon": "l-people", "emoji": "👥", "unit": "hab. / km²",
         "format": "float", "scale": "log", "domain": domain(dens, True), "ramp": RAMP_SEQ, "higher_is": "neutral", "source": "ine_censo",
         "description": "Habitantes por km². La población de cada comuna (Censo 2024) se reparte entre sus hexágonos según la superficie construida (ESA WorldCover) y la matrícula escolar.",
         "values": dens},
        {"id": "age", "group": "people", "name": "Envejecimiento", "icon": "l-age", "emoji": "🧓", "unit": "mayores por 100 niños",
         "format": "float", "scale": "linear", "domain": domain(env), "ramp": RAMP_SEQ, "higher_is": "neutral", "source": "ine_censo",
         "description": "Índice de envejecimiento del Censo 2024: personas de 65 o más por cada 100 menores de 15, por comuna.",
         "values": per_cell_from_comuna(env)},
        km_lens("d_uci", "Distancia a una UCI de adultos", "h-hospital", "🫀",
                dist_to([(s["x"], s["y"]) for s in salud if s["t"] == "hospital" and camas_est.get(s["code"], {}).get("uci_adulto")]),
                "Kilómetros al hospital público más cercano con camas UCI de adultos (REM20).", note=LINEA),
        km_lens("d_neo", "Distancia a neonatología intensiva", "h-hospital", "👶",
                dist_to([(s["x"], s["y"]) for s in salud if s["t"] == "hospital" and camas_est.get(s["code"], {}).get("neo_uci")]),
                "Kilómetros al hospital público más cercano con camas de neonatología intensiva (REM20).", note=LINEA),
        {"id": "uci_100k", "group": "salud", "name": "Camas críticas por 100 mil hab.", "icon": "h-hospital", "emoji": "🛏️",
         "unit": "por 100 mil", "format": "float", "scale": "linear", "domain": domain(crit_reg), "ramp": RAMP_GOOD_HIGH, "higher_is": "good",
         "source": "deis_rem20", "description": "Camas UCI + UTI de adultos de los hospitales públicos de la región por cada 100 mil habitantes (REM20, promedio del año).",
         "note": "Solo hospitales públicos; las clínicas privadas no informan el REM20.", "values": crit_reg},
        {"id": "natalidad", "group": "people", "name": "Natalidad", "icon": "people", "emoji": "👶", "unit": "nacidos por mil hab.",
         "format": "float", "scale": "linear", "domain": [6.8, 10.5], "ramp": RAMP_SEQ, "higher_is": "neutral", "source": "ine_vitales",
         "description": "Tasa bruta de natalidad 2024 (provisional) de la región: nacidos vivos por cada mil habitantes.",
         "note": "Dato regional: todas las comunas de una región muestran el mismo valor.",
         "values": [None if owner[i] < 0 else TBN[ORDER[owner[i]]] for i in range(N)]},
        {"id": "mayores", "group": "people", "name": "Adultos mayores", "icon": "l-age", "emoji": "🧓", "unit": "% de la población",
         "format": "pct", "scale": "linear", "domain": domain(pct65), "ramp": RAMP_SEQ, "higher_is": "neutral", "source": "ine_censo",
         "description": "Personas de 65 años o más, como parte de la población de la comuna (Censo 2024).", "values": per_cell_from_comuna(pct65)},
        {"id": "ninos", "group": "people", "name": "Población infantil", "icon": "people", "emoji": "🧒", "unit": "% de la población",
         "format": "pct", "scale": "linear", "domain": domain(pct014), "ramp": RAMP_SEQ, "higher_is": "neutral", "source": "ine_censo",
         "description": "Menores de 15 años, como parte de la población de la comuna (Censo 2024).", "values": per_cell_from_comuna(pct014)},
        km_lens("d_colegio", "Distancia a un colegio", "l-degrees", "🎓", D_COL,
                "Kilómetros al colegio en funcionamiento más cercano (Mineduc 2026).", src="mineduc_directorio", note=LINEA) | {"group": "knowledge"},
        {"id": "forest", "group": "land", "name": "Bosque", "icon": "l-forest", "emoji": "🌲", "unit": "% del hexágono", "format": "pct",
         "scale": "linear", "domain": [0, 1], "ramp": ["#f3efd6", "#b9d48f", "#6fae5b", "#2f7a3f", "#14452a"], "higher_is": "neutral",
         "source": "worldcover", "description": "Parte del hexágono cubierta por árboles (ESA WorldCover 2021).",
         "values": [None if owner[i] < 0 else round(pct["forest"][i] / 100, 2) for i in range(N)]},
        {"id": "developed", "group": "land", "name": "Zona urbana", "icon": "l-developed", "emoji": "🏙️", "unit": "% del hexágono", "format": "pct",
         "scale": "linear", "domain": [0, .6], "ramp": ["#f3efd6", "#d9c3a0", "#b48a6a", "#7d5a4a", "#3d2a2a"], "higher_is": "neutral",
         "source": "worldcover", "description": "Parte del hexágono construida (ESA WorldCover 2021).",
         "values": [None if owner[i] < 0 else round(pct["developed"][i] / 100, 2) for i in range(N)]},
    ],
}
for L in lenses["lenses"]:
    L["name_es"] = L["name"]

# =============================================================================================== 14. recursos = salud
say("14. salud como recursos del mapa")
TYPES = [
    ("hospital", "Hospital público", "🏥", "h-hospital", "#d62828",
     "Hospitales públicos vigentes (DEIS-MINSAL). El tamaño crece con la complejidad: baja, media o alta."),
    ("clinica", "Clínica", "⚕️", "h-clinica", "#7b2cbf", "Clínicas privadas y hospitales privados (DEIS-MINSAL)."),
    ("urgencia", "Urgencia (SAPU, SAR, SUR)", "🚑", "h-urgencia", "#f77f00", "Urgencias de atención primaria (DEIS-MINSAL)."),
    ("cesfam", "CESFAM / consultorio", "🏠", "h-cesfam", "#1d6fd8", "Centros de salud familiar y consultorios urbanos y rurales (DEIS-MINSAL)."),
    ("cecosf", "CECOSF", "🏡", "h-cecosf", "#00a3a3", "Centros comunitarios de salud familiar, satélites de un CESFAM (DEIS-MINSAL)."),
    ("posta", "Posta de salud rural", "⛺", "h-posta", "#2b9348", "Postas de salud rural (DEIS-MINSAL)."),
    ("cosam", "COSAM (salud mental)", "🧠", "h-cosam", "#e0529c", "Centros comunitarios de salud mental (DEIS-MINSAL)."),
]
COMP = {"Alta Complejidad": 3, "Mediana Complejidad": 2, "Baja Complejidad": 1}
items = []
for s in salud:
    if s["cell"] < 0:
        continue
    st = REG[comunas[cod_to_k[s["comuna"]]]["rcod"]][0] if s["comuna"] in cod_to_k else world_states[owner[s["cell"]]]["abbr"]
    value = COMP.get(s["comp"]) if s["t"] == "hospital" else None
    detail = s["glosa"] + (f" · {s['comp'].lower()}" if s["t"] == "hospital" and s["comp"] in COMP else "")
    cm = camas_est.get(s.get("code", ""), {}) if s["t"] == "hospital" else {}
    if cm:
        crit = [f"{CAMA_NOMBRE[g]} {round(cm[g])}" for g in ("uci_adulto", "uti_adulto", "uci_ped", "neo_uci") if cm.get(g)]
        detail += f" · {round(sum(cm.values()))} camas" + (f" ({', '.join(crit)})" if crit else "")
    items.append({"type": s["t"], "name": s["name"], "value": value, "detail": detail, "camas": cm or None, "x": round(s["x"], 1), "y": round(s["y"], 1),
                  "cell": s["cell"], "state": st, "cbsa": city_of_county.get(f"{s['comuna']:05d}") or (city_of_county.get(comunas[county[s["cell"]]]["geoid"]) if county[s["cell"]] >= 0 else None),
                  "comuna": f"{s['comuna']:05d}" if s["comuna"] else None,   # la comuna que informa el DEIS (no la del hexágono)
                  "sistema": s["sistema"], "servicio": s["servicio"], "urgencia": s["urg"]})
summary_nat = {t[0]: {"count": sum(1 for it in items if it["type"] == t[0]), "value": sum(it["value"] or 0 for it in items if it["type"] == t[0]),
                      "unit": "complejidad" if t[0] == "hospital" else None} for t in TYPES}
summary_st = defaultdict(dict)
for it in items:
    d = summary_st[it["state"]].setdefault(it["type"], {"count": 0, "value": 0, "unit": "complejidad" if it["type"] == "hospital" else None})
    d["count"] += 1
    d["value"] += it["value"] or 0
resources = {
    "types": [{"id": a, "name": b, "category": "salud", "emoji": c, "icon": d, "color": e, "unit": "complejidad" if a == "hospital" else None,
               "description": f, "source": "deis_establecimientos"} for a, b, c, d, e, f in TYPES],
    "items": items,
    "summary": {"note": "Establecimientos vigentes del DEIS-MINSAL con coordenadas.", "national": summary_nat, "states": summary_st},
}

# =============================================================================================== 15. comunas (tabla)
say("15. tabla de comunas")
cols = ["geoid", "name", "state", "population", "land_km2", "density", "median_age_proxy", "ninos", "mayores", "hospitales",
        "clinicas", "cesfam", "postas", "urgencias", "aps_10k", "d_hospital", "d_urgencia", "colegios", "matricula", "forest",
        "developed", "cbsa", "cell"]
fields = [
    ("geoid", "Código", "text", "", "neutral", "bcn_comunas", "Código único territorial de la comuna."),
    ("name", "Comuna", "text", "", "neutral", "bcn_comunas", ""),
    ("state", "Región", "text", "", "neutral", "bcn_comunas", ""),
    ("population", "Población", "int", "hab.", "neutral", "ine_censo", "Población censada 2024."),
    ("land_km2", "Superficie en el mapa", "km2", "km²", "neutral", "bcn_comunas", "Suma de los hexágonos de la comuna (aproximada)."),
    ("density", "Densidad", "float", "hab./km²", "neutral", "ine_censo", "Población ÷ superficie en el mapa."),
    ("median_age_proxy", "Envejecimiento", "float", "mayores por 100 niños", "neutral", "ine_censo", "Personas de 65+ por cada 100 menores de 15."),
    ("ninos", "Niños (0-14)", "int", "hab.", "neutral", "ine_censo", ""),
    ("mayores", "Mayores (65+)", "int", "hab.", "neutral", "ine_censo", ""),
    ("hospitales", "Hospitales públicos", "int", "", "good", "deis_establecimientos", ""),
    ("clinicas", "Clínicas", "int", "", "good", "deis_establecimientos", ""),
    ("cesfam", "CESFAM y CECOSF", "int", "", "good", "deis_establecimientos", ""),
    ("postas", "Postas rurales", "int", "", "good", "deis_establecimientos", ""),
    ("urgencias", "Urgencias APS", "int", "", "good", "deis_establecimientos", "SAPU, SAR y SUR."),
    ("aps_10k", "APS por 10 mil hab.", "float", "por 10 mil", "good", "deis_establecimientos", ""),
    ("d_hospital", "Distancia media a hospital", "float", "km", "bad", "deis_establecimientos", "Promedio, ponderado por población, de la distancia en línea recta de cada hexágono de la comuna."),
    ("d_urgencia", "Distancia media a urgencia", "float", "km", "bad", "deis_establecimientos", "Igual, a la urgencia más cercana."),
    ("colegios", "Colegios", "int", "", "good", "mineduc_directorio", ""),
    ("matricula", "Matrícula", "int", "estudiantes", "neutral", "mineduc_directorio", ""),
    ("forest", "Bosque", "pct", "", "neutral", "worldcover", ""),
    ("developed", "Urbano", "pct", "", "neutral", "worldcover", ""),
    ("cbsa", "Ciudad", "text", "", "neutral", "ine_censo", ""),
    ("cell", "Hexágono", "int", "", "neutral", "bcn_comunas", ""),
]
rows = []
for k, c in enumerate(comunas):
    ce = c["census"]
    cs = cells_of.get(k, [])
    sv = services([k])
    pop = ce.get("pop")
    area = comuna_area(k)
    w = cell_pop[cs] if cs else None

    def wmean(D):
        if not cs or w.sum() <= 0:
            return None
        v = np.array([D[i] if D[i] is not None else np.nan for i in cs])
        ok = ~np.isnan(v)
        return round(float((v[ok] * w[ok]).sum() / w[ok].sum()), 1) if ok.any() and w[ok].sum() > 0 else None
    rep = cs[0] if cs else nearest_land(*proj_rings(c["rings"][:1])[0][0])
    rows.append([c["geoid"], c["name"], REG[c["rcod"]][0], pop, round(area, 1) if area else None,
                 round(pop / area, 1) if pop and area else None, ce.get("env"), ce.get("n014"), ce.get("n65"),
                 sv["hosp"], sv["clin"], sv["t"]["cesfam"] + sv["t"]["cecosf"], sv["t"]["posta"], sv["urg"],
                 round((sv["aps"]) / pop * 1e4, 2) if pop else None, wmean(D_HOSP), wmean(D_URG), sv["col"], sv["mat"],
                 round(sum(pct["forest"][i] for i in cs) / len(cs) / 100, 3) if cs else None,
                 round(sum(pct["developed"][i] for i in cs) / len(cs) / 100, 3) if cs else None,
                 city_of_county.get(c["geoid"]), rep if rep >= 0 else None])
counties_json = {"vintage": "Censo 2024", "fields": [{"key": a, "label": b, "format": f, "unit": u, "higher_is": h, "source": s, "description": d}
                                                    for a, b, f, u, h, s, d in fields], "columns": cols, "rows": rows}

# =============================================================================================== 16. infraestructura
say("16. rutas, ferrocarril, puertos y aeropuertos")


def raster_links(lines):
    links = {}
    for line, cls, name in lines:
        pts = proj_line(line)
        seq = []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            n = max(1, int(math.dist((x0, y0), (x1, y1)) / 1.5))
            for t in range(n):
                c = grid.cell_at(x0 + (x1 - x0) * t / n, y0 + (y1 - y0) * t / n)
                if c >= 0 and (not seq or seq[-1] != c):
                    seq.append(c)
        for a, b in zip(seq, seq[1:]):
            if b not in grid.neighbours(a):
                continue
            if owner[a] == FOREIGN or owner[b] == FOREIGN or (owner[a] < 0 and owner[b] < 0):
                continue
            if water[a] != LAND and water[b] != LAND:
                continue
            key = (min(a, b), max(a, b))
            if key not in links or cls < links[key][0]:
                links[key] = (cls, name)
    return links


road_lines = []
for f in ne("ne_10m_roads"):
    p = f["properties"]
    if p.get("type") == "Ferry Route":
        continue
    g = f["geometry"]
    lines = g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]
    cls = 0 if p.get("type") == "Major Highway" or p.get("expressway") == 1 else 1
    for ln in lines:
        if any(in_window(lo, la) for lo, la in ln[::3]):
            road_lines.append((ln, cls, (p.get("name") or None)))
rail_lines = []
for f in ne("ne_10m_railroads"):
    g = f["geometry"]
    lines = g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]
    for ln in lines:
        if any(in_window(lo, la) for lo, la in ln[::3]):
            rail_lines.append((ln, 0, None))
roads = raster_links(road_lines)
rail = raster_links(rail_lines)
rail = {k: v for k, v in rail.items() if owner[k[0]] >= 0 or owner[k[1]] >= 0}
ports, airports = [], []
for f in ne("ne_10m_ports"):
    lo, la = f["geometry"]["coordinates"]
    if not (in_window(lo, la) or islas.es_isla(lo, la)) or (lo < LON_MIN and not islas.es_isla(lo, la)):
        continue
    lo, la = islas.fwd(lo, la)
    x, y = proj(lo, la); x, y = float(x), float(y)
    c = nearest_land(x, y, 2)
    if c < 0 or owner[c] < 0:
        continue
    p = f["properties"]
    ports.append({"id": str(p.get("ne_id")), "name": p.get("name"), "type": "coastal", "rank": int(p.get("scalerank") or 9),
                  "tons": None, "domestic": None, "foreign": None, "imports": None, "exports": None, "year": None,
                  "x": round(x, 1), "y": round(y, 1), "cell": c, "county": comunas[county[c]]["geoid"] if county[c] >= 0 else None,
                  "cbsa": city_of_county.get(comunas[county[c]]["geoid"]) if county[c] >= 0 else None, "state": world_states[owner[c]]["abbr"]})
ports.sort(key=lambda p: p["rank"])
for k, p in enumerate(ports, 1):
    p["rank"] = k
HUB = {"major": "L", "mid": "M", "small": "S"}
for f in ne("ne_10m_airports"):
    lo, la = f["geometry"]["coordinates"]
    if not (in_window(lo, la) or islas.es_isla(lo, la)) or (lo < LON_MIN and not islas.es_isla(lo, la)):
        continue
    lo, la = islas.fwd(lo, la)
    x, y = proj(lo, la); x, y = float(x), float(y)
    c = nearest_land(x, y, 2)
    if c < 0 or owner[c] < 0:
        continue
    p = f["properties"]
    hub = HUB.get(str(p.get("type", "")).split(" ")[0].lower(), "S")
    if "military" in str(p.get("type", "")).lower():
        continue
    airports.append({"id": p.get("iata_code") or p.get("abbrev"), "name": p.get("name"), "city": p.get("name"), "hub": hub,
                     "enplanements": None, "enplanements_prev": None, "cargo_lbs": None, "year": None,
                     "x": round(x, 1), "y": round(y, 1), "cell": c, "county": comunas[county[c]]["geoid"] if county[c] >= 0 else None,
                     "cbsa": city_of_county.get(comunas[county[c]]["geoid"]) if county[c] >= 0 else None, "state": world_states[owner[c]]["abbr"]})
airports.sort(key=lambda a: "LMS".index(a["hub"]))
infrastructure = {
    "version": 1,
    "vintage": {"roads": "Natural Earth v5.1.2 (1:10m)", "rail": "Natural Earth v5.1.2 (1:10m)", "ports": "Natural Earth v5.1.2", "airports": "Natural Earth v5.1.2"},
    "sources": ["natural_earth"],
    "rules": {"roads": "Carreteras de Natural Earth 1:10m en Chile: autopistas y rutas principales (clase 0) y otras rutas (clase 1).",
              "rail": "Vías férreas de Natural Earth 1:10m.", "ports": "Puertos de Natural Earth 1:10m.",
              "airports": "Aeropuertos civiles de Natural Earth 1:10m (grandes, medianos y chicos)."},
    "road_classes": [{"id": "interstate", "name": "Ruta principal"}, {"id": "major", "name": "Ruta"}],
    "rail_tiers": [{"id": "main", "name": "Vía férrea"}],
    "hubs": {"L": "Aeropuerto principal", "M": "Aeropuerto mediano", "S": "Aeródromo", "N": "Aeródromo"},
    "roads": [[a, b, cls, name] for (a, b), (cls, name) in sorted(roads.items())],
    "rail": [[a, b, 0] for (a, b), _ in sorted(rail.items())],
    "ports": ports, "airports": airports,
}
say(f"   {len(roads)} tramos de ruta, {len(rail)} de vía férrea, {len(ports)} puertos, {len(airports)} aeropuertos")

# =============================================================================================== 17. fuentes
SOURCES = [
    ("bcch_pib_regional", "PIB regional por actividad económica", "Banco Central de Chile", "https://si3.bcentral.cl/siete",
     "Datos públicos del Banco Central", "PIB por región a precios corrientes y en volumen encadenado (referencia 2018), y por 13 actividades. 2024 y 2025 son preliminares.",
     ["PIB regional", "Crecimiento", "PIB comunal estimado"], "2025p", ["economia/bcch/"]),
    ("sii_empresas", "Estadísticas de empresas por comuna y rubro", "Servicio de Impuestos Internos (SII)",
     "https://www.sii.cl/sobre_el_sii/estadisticas_de_empresas.html", "Datos públicos del SII",
     "Número de empresas, ventas, trabajadores dependientes y renta por comuna y rubro, según la comuna de la casa matriz.",
     ["Empresas por comuna", "Reparto del PIB por comuna"], "2025", ["economia/sii/"]),
    ("deis_establecimientos", "Establecimientos de Salud", "DEIS · Ministerio de Salud", "https://datos.gob.cl/dataset/establecimientos-de-salud",
     "Datos abiertos del Estado de Chile", "Todos los establecimientos de salud del país, con tipo, dependencia, nivel de complejidad, servicio de urgencia y coordenadas. Corte del 25-11-2026; se usan solo los vigentes.",
     ["Hospitales, clínicas, CESFAM, postas y urgencias", "Distancias a servicios de salud"], "25-11-2026", ["salud.csv"]),
    ("mineduc_directorio", "Directorio Oficial de Establecimientos Educacionales 2026", "Ministerio de Educación",
     "https://datosabiertos.mineduc.cl/directorio-de-establecimientos-educacionales/", "Datos abiertos Mineduc",
     "Cada colegio con su RBD, dependencia, matrícula y coordenadas. Se usan los en funcionamiento.", ["Colegios y matrícula", "Ubicación de las ciudades"], "2026", ["colegios.csv"]),
    ("ine_censo", "Censo de Población y Vivienda 2024", "Instituto Nacional de Estadísticas (INE)", "https://censo2024.ine.gob.cl/",
     "Datos públicos del INE", "Población censada por comuna y tramo de edad (tabulado D2, índice de envejecimiento).", ["Población", "Envejecimiento"], "2024", ["censo_d2.xlsx"]),
    ("bcn_comunas", "Límites comunales", "Biblioteca del Congreso Nacional (vía Chile-GeoJSON)", "https://github.com/fcortes/Chile-GeoJSON",
     "Datos públicos de la BCN", "Polígonos de las 346 comunas; el mapa deja fuera Isla de Pascua, Juan Fernández y el Territorio Antártico, como el original dejó fuera Alaska y Hawái.",
     ["Regiones y comunas", "Tierra y agua"], "BCN", ["comunas.geojson"]),
    ("terrarium", "Relieve Terrarium", "Mapzen / AWS Open Data (SRTM, GMTED, ETOPO1)", "https://registry.opendata.aws/terrain-tiles/",
     "Varias licencias abiertas", "Altura del terreno y profundidad del mar (teselas z6, ~2 km). El relieve del hexágono sale de la media y el desvío.",
     ["Relieve", "Profundidad del mar", "Nieve por altura"], "2018", ["terrarium/"]),
    ("worldcover", "ESA WorldCover 2021 v200", "Agencia Espacial Europea", "https://esa-worldcover.org/",
     "CC BY 4.0", "Cobertura del suelo satelital a 10 m (aquí su vista reducida de ~600 m): árboles, matorral, pasto, cultivos, construido, suelo desnudo, nieve, humedales.",
     ["Cobertura del suelo", "Zonas urbanas", "Reparto de la población"], "2021", ["worldcover/"]),
    ("deis_rem20", "Indicadores del proceso de hospitalización (REM20)", "DEIS · Ministerio de Salud",
     "https://datos.gob.cl/dataset/indicadores-del-proceso-de-hospitalizacion", "Datos abiertos del Estado de Chile",
     "Camas disponibles por hospital público y por área funcional (UCI, UTI, neonatología, obstetricia, psiquiatría…), mes a mes. Se usa el promedio del último año.",
     ["Camas por tipo", "Servicios hospitalarios por región", "Distancia a UCI y neonatología"], REM_VINTAGE, ["rem20.csv"]),
    ("ine_vitales", "Estadísticas Vitales 2024 (cifras provisionales)", "Instituto Nacional de Estadísticas (INE)",
     "https://www.ine.gob.cl/estadisticas/sociales/demografia-y-vitales/nacimientos-matrimonios-y-defunciones", "Datos públicos del INE",
     "Tasa bruta de natalidad por región de residencia de la madre (gráfico 2 del informe). 154.441 nacimientos en 2024.", ["Natalidad"], "2024p", ["informe PDF"]),
    ("natural_earth", "Natural Earth", "Natural Earth", "https://www.naturalearthdata.com/", "Dominio público",
     "Países vecinos, lagos, ríos, rutas, vías férreas, puertos y aeropuertos (v5.1.2).", ["Países vecinos", "Lagos y ríos", "Rutas y ferrocarril", "Puertos y aeropuertos"], "v5.1.2", ["ne/"]),
]
sources = [{"id": a, "title": b, "publisher": c, "homepage": d, "license": e, "description": f, "used_for": g, "vintage": h, "files": fl}
           for a, b, c, d, e, f, g, h, fl in SOURCES]

# =============================================================================================== 18. escribir
say("18. escribir web/data")
COVER_T = [
    {"id": 0, "key": "none", "name": "Sin clase", "rule": "Agua o sin datos."},
    {"id": 1, "key": "forest_deciduous", "name": "Bosque de lenga", "color": "#4f7a35", "rule": "Árboles es la clase mayor, al sur de 47°S."},
    {"id": 2, "key": "forest_evergreen", "name": "Bosque siempreverde", "color": "#2f5a3a", "rule": "Árboles es la clase mayor, entre 36,5° y 47°S (selva valdiviana y bosque templado)."},
    {"id": 3, "key": "forest_mixed", "name": "Bosque esclerófilo", "color": "#43703f", "rule": "Árboles es la clase mayor, al norte de 36,5°S."},
    {"id": 4, "key": "scrub", "name": "Matorral y desierto", "color": "#c9b07a", "rule": "Matorral es la clase mayor, o suelo desnudo con algo de vegetación."},
    {"id": 5, "key": "grassland", "name": "Pastizal y estepa", "color": "#a9b35a", "rule": "Pasto o musgo es la clase mayor (fuera de la zona ganadera del sur)."},
    {"id": 6, "key": "pasture", "name": "Praderas y potreros", "color": "#8fb04e", "rule": "Pasto es la clase mayor entre 35,5° y 44,5°S."},
    {"id": 7, "key": "cropland", "name": "Cultivos", "color": "#c2b84e", "rule": "Cultivos es la clase mayor."},
    {"id": 8, "key": "wetland", "name": "Humedal", "color": "#4f8a6e", "rule": "Humedal o manglar es la clase mayor."},
    {"id": 9, "key": "urban", "name": "Urbano", "color": "#8a8378", "rule": "Lo construido es al menos el 22% del hexágono."},
    {"id": 10, "key": "barren", "name": "Desierto", "color": "#d8c49a", "rule": "Suelo desnudo es la clase mayor y casi sin vegetación (Atacama, salares)."},
    {"id": 11, "key": "ice", "name": "Hielo y nieve", "color": "#e8eef2", "rule": "Nieve o hielo es la clase mayor, o cumbres sobre la línea de nieves."},
]
# recuadros de las islas oceánicas (ext/islas los enmarca y rotula)
INSETS_OUT = []
for iid, nombre, (lo0, la0, lo1, la1), k, dist in islas.cajas_mapa():
    xa, ya = proj(lo0, la1); xb, yb = proj(lo1, la0)
    INSETS_OUT.append({"id": iid, "name": nombre, "x0": round(float(min(xa, xb)), 1), "y0": round(float(min(ya, yb)), 1),
                       "x1": round(float(max(xa, xb)), 1), "y1": round(float(max(ya, yb)), 1), "scale": k, "dist": dist})
world = {
    "version": 2, "grid": grid.to_dict(), "insets": INSETS_OUT if REGION is None else [], "width": round(width, 1), "height": round(height, 1), "margin": MARGIN,
    "projection": proj.to_dict(),
    "owner": owner, "county": county, "elev": elev, "elev_max": elev_max, "water": water, "relief": relief, "cover": cover, "pct": pct,
    "tables": {
        "water": [{"id": 0, "name": "Tierra"}, {"id": 1, "name": "Océano", "color": "#1b4266", "rule": "Mar de más de 200 m de profundidad, lejos de tierra."},
                  {"id": 2, "name": "Costa", "color": "#2d6d97", "rule": "Mar junto a tierra o de menos de 200 m."},
                  {"id": 3, "name": "Lago", "color": "#3a80b0", "rule": "Hexágono de agua con puntos en lagos de Natural Earth."}],
        "relief": [{"id": 0, "name": "Llano", "rule": "Desvío de la altura menor que 85 m."},
                   {"id": 1, "name": "Colinas", "rule": "Desvío de la altura de 85 m o más."},
                   {"id": 2, "name": "Montañas", "rule": "Desvío de 260 m o más, o sobre 2.300 m con desvío de 120 m."},
                   {"id": 3, "name": "Cumbres", "rule": "Sobre 2.700 m con desvío de 180 m o más (el altiplano llano no cuenta)."}],
        "cover": COVER_T,
        "notes": {"water": "Límites de la BCN y contornos de Natural Earth.", "relief": "Teselas Terrarium (~2 km).",
                  "cover": "ESA WorldCover 2021, vista de ~600 m."},
    },
    "states": world_states,
    "counties": [{"geoid": c["geoid"], "name": c["name"]} for c in comunas],
    "rivers": rivers,
}
jdump("world.json", world)
jdump("cities.json", cities)
jdump("states.json", states_out)
jdump("nation.json", nation)
jdump("lenses.json", lenses)
jdump("resources.json", resources)
jdump("counties.json", counties_json)
jdump("infrastructure.json", infrastructure)
jdump("sources.json", sources)
for old in ("citizens.json", "districts.json", "military.json", "trade.json", "disasters.json", "wonders.json"):
    p = os.path.join(WEB, old)
    if os.path.exists(p):
        os.remove(p)
say("listo")
