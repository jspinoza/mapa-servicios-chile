"""Silueta del resto del mundo (Natural Earth 50 m) bajo el mapa: países vecinos y el continente, fuera de la grilla.

Uso:  .venv/bin/python chile/mundo.py      (después de build.py)   → web/data/mundo.json

Se recorta a una ventana amplia (Pacífico sur y Sudamérica) y se proyecta con la misma cónica de Albers del mapa. Chile no
va (lo dibuja la grilla) ni la Antártida real (va en su recuadro, bajo el cabo de Hornos).
"""
import json
import os
import sys

from shapely.geometry import box, shape

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from simular_rm import proj  # noqa: E402

DATA = os.path.join(ROOT, "web", "data")
VENTANA = box(-180, -62, 0, 40)
FUERA = {"CHL", "ATA"}


def main():
    pr = json.load(open(os.path.join(DATA, "world.json"), encoding="utf-8"))["projection"]
    gj = json.load(open(os.path.join(HERE, "raw", "ne", "ne_50m_admin_0_countries.geojson"), encoding="utf-8"))
    paises = []
    for f in gj["features"]:
        p = f["properties"]
        if p.get("ADM0_A3") in FUERA:
            continue
        g = shape(f["geometry"]).intersection(VENTANA)
        if g.is_empty:
            continue
        g = g.simplify(0.02)
        anillos = []
        for poly in getattr(g, "geoms", [g]):
            if poly.geom_type != "Polygon":
                continue
            pts = []
            for lo, la in poly.exterior.coords:
                x, y = proj(lo, la, pr)
                pts += [round(x, 1), round(y, 1)]
            if len(pts) >= 6:
                anillos.append(pts)
        if anillos:
            paises.append({"id": p.get("ADM0_A3"), "name": p.get("NAME_ES") or p.get("NAME"), "rings": anillos})
    out = os.path.join(DATA, "mundo.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"source": "Natural Earth 1:50m (dominio público)", "countries": paises}, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"mundo.json: {len(paises)} países, {os.path.getsize(out) / 1e6:.2f} MB")


if __name__ == "__main__":
    main()


# ------------------------------------------------------------------------------------------- relieve apagado (raster)
def relieve():
    """web/data/mundo_relieve.png: el relieve de Sudamérica fuera de Chile, con el tono «apagado» de los países vecinos
    del mapa (world.js: desaturado 60 %, oscurecido 30 % y mezclado con gris azulado), en km del mapa a 4 km por píxel.
    Terrarium z5 (chile/raw/terrarium_mundo); la tierra la decide la silueta de Natural Earth."""
    import glob
    import math
    import imagecodecs
    import numpy as np
    import shapely
    from simular_rm import RE, NN, CC, RHO0, LON0

    pr = json.load(open(os.path.join(DATA, "world.json"), encoding="utf-8"))["projection"]
    KM = 6.0
    x0, y0, x1, y1 = -6000.0, -6000.0, 9000.0, 14000.0   # mucho más que la pantalla más alejada
    W, H = int((x1 - x0) / KM), int((y1 - y0) / KM)
    xs = x0 + (np.arange(W) + .5) * KM
    ys = y0 + (np.arange(H) + .5) * KM
    X, Y = np.meshgrid(xs, ys)
    # inversa de la cónica de Albers del mapa
    AX = X + pr["min_x"] - pr["margin"]
    AY = pr["max_y"] + pr["margin"] - Y
    dy = RHO0 - AY
    rho = np.hypot(AX, dy)
    th = np.arctan2(AX, dy)
    th = th - np.copysign(np.pi, np.where(th != 0, th, 1.0))
    s = (CC - (rho * NN / RE) ** 2) / (2 * NN)
    fuera_cono = np.abs(s) > 1   # más allá del polo de la cónica: no hay lugar real
    s = np.clip(s, -1, 1)
    LON = np.degrees(np.radians(LON0) + th / NN)
    LAT = np.degrees(np.arcsin(s))

    # recuadro antártico: sus píxeles muestran la Antártida real con la misma proyección polar del recuadro (islas.ANT),
    # así el sector chileno (hexágonos) queda como una cuña de un continente que sigue a los lados, no como una isla
    import islas
    A = islas.ANT
    # todo el disco polar (hasta 60° S) a tamaño real en el plano del mapa, alrededor del sector chileno: el continente entero
    px, py = A["polo_xy"]
    dentro = (np.hypot(AX - px, AY - py) <= 30 * islas.KM_GRADO * A["k"]) & (AY < -2300)
    LON[dentro], LAT[dentro] = islas.polar_inv(AX[dentro], AY[dentro])

    # elevación desde las teselas z5
    Z = 5
    elev = np.full(X.shape, np.nan)
    tx = (LON + 180) / 360 * 2 ** Z
    lr = np.radians(np.clip(LAT, -85, 85))
    ty = (1 - np.log(np.tan(lr) + 1 / np.cos(lr)) / np.pi) / 2 * 2 ** Z
    # primero z4 (todo el hemisferio) y encima z5 (Sudamérica y el Pacífico sur)
    for path in sorted(glob.glob(os.path.join(HERE, "raw", "terrarium_mundo", "*.png")), key=lambda p: os.path.basename(p)[0]):
        z, a, b = (int(v) for v in os.path.basename(path)[:-4].split("_"))
        k = 2 ** (Z - z)
        m = (np.floor(tx / k) == a) & (np.floor(ty / k) == b)
        if not m.any():
            continue
        img = imagecodecs.png_decode(open(path, "rb").read()).astype(float)
        e = img[..., 0] * 256 + img[..., 1] + img[..., 2] / 256 - 32768
        px = np.clip(((tx[m] / k - a) * 256).astype(int), 0, 255)
        py = np.clip(((ty[m] / k - b) * 256).astype(int), 0, 255)
        elev[m] = e[py, px]
    sin_dato = np.isnan(elev) | (np.abs(LON) > 180)   # sin teselas (otro hemisferio) o fuera del abanico del cono
    elev = np.nan_to_num(elev, nan=0.0)

    # tierra: países de la silueta (sin Chile ni la Antártida)
    gj = json.load(open(os.path.join(HERE, "raw", "ne", "ne_50m_admin_0_countries.geojson"), encoding="utf-8"))
    geoms = [shape(f["geometry"]) for f in gj["features"] if f["properties"].get("ADM0_A3") not in FUERA]
    tierra = shapely.union_all([g for g in geoms if g.intersects(VENTANA)]).intersection(VENTANA)
    shapely.prepare(tierra)
    land = shapely.contains_xy(tierra, LON, LAT) & ~dentro
    # la Antártida (con sus barreras de hielo) solo dentro del recuadro
    from shapely.ops import unary_union
    hielo = [shape(h["geometry"]).buffer(0) for h in json.load(open(os.path.join(HERE, "raw", "ne", "ne_10m_antarctic_ice_shelves.geojson"), encoding="utf-8"))["features"]]
    ata = unary_union([shape(f["geometry"]).buffer(0) for f in gj["features"] if f["properties"].get("ADM0_A3") == "ATA"] + hielo)
    shapely.prepare(ata)
    antartida = dentro & shapely.contains_xy(ata, LON, LAT)
    land = land | antartida

    # color de base por altura (tierras bajas verdes, mesetas pardas, cordillera gris, nieve), luego sombreado
    def lerp(a, b, t):
        return a + (b - a) * np.clip(t, 0, 1)[..., None]
    c = np.array([104, 128, 78], float) * np.ones(X.shape + (3,))
    c = lerp(c, np.array([150, 136, 98], float), (elev - 150) / 700)
    c = lerp(c, np.array([150, 140, 125], float), (elev - 1200) / 1600)
    c = lerp(c, np.array([226, 228, 232], float), (elev - 4300) / 900)
    # hielo: blanco grisáceo que se aclara con la altura
    c = np.where(antartida[..., None], lerp(np.array([196, 202, 210], float) * np.ones(X.shape + (3,)), np.array([238, 240, 244], float), elev / 2500), c)
    gy, gx = np.gradient(elev, KM * 1000)
    hs = np.clip(.75 + 1.6 * (-gx * .7 + gy * .7) / np.sqrt(1 + gx ** 2 + gy ** 2), .35, 1.35)
    c = c * hs[..., None]
    # el mismo «apagado» de world.js para la tierra extranjera
    gris = c.mean(axis=2, keepdims=True)
    c = c + (gris - c) * .6
    c = c * 1.22   # mismo brillo medido que la tierra extranjera dentro de la grilla
    c = c * .75 + np.array([70, 82, 96]) * .25
    # el mar con los mismos colores de la grilla (world.js terrainRGB): costa (< 200 m o junto a tierra) y océano que
    # se oscurece con la profundidad hasta #0d2a47
    cerca = land.copy()
    for _ in range(1):   # ~un hexágono de 5 km
        cerca = cerca | np.roll(cerca, 1, 0) | np.roll(cerca, -1, 0) | np.roll(cerca, 1, 1) | np.roll(cerca, -1, 1)
    costa = np.array([0x2d, 0x6d, 0x97], float)
    oceano, hondo = np.array([0x1b, 0x42, 0x66], float), np.array([0x0d, 0x2a, 0x47], float)
    f = np.clip(-elev / 4000, 0, 1)[..., None]
    mar = oceano + (hondo - oceano) * f
    sh = np.clip((elev + 100) / 1500, -.08, .06)[..., None]
    costa_c = np.where(sh < 0, costa * (1 + sh), costa + (255 - costa) * sh)
    es_costa = (cerca | ((elev > -200) & ~dentro))[..., None]   # en el disco antártico, solo la orilla del hielo
    mar = mar + np.array([-1, 1, 5], float)   # el agua de la grilla lleva textura encima: medido, queda así de azul
    mar = np.where(es_costa, costa_c, mar)
    # al sur de los 60° S, océano profundo parejo: la Antártida va en su recuadro, no en su lugar real
    sur = (np.clip((-58.5 - LAT) / 1.5, 0, 1) * (~dentro | ~cerca))[..., None]
    mar = mar + (oceano + (hondo - oceano) * .85 + np.array([-1, 1, 5]) - mar) * sur
    c = np.where(land[..., None], c, mar)
    hondo_sur = oceano + (hondo - oceano) * .85 + np.array([-1, 1, 5])
    fuera_ventana = (LAT > 39.5) | (LON > -0.5)   # ahí la silueta de tierra se corta: sin costa celeste
    c = np.where(((fuera_cono | sin_dato | fuera_ventana) & ~dentro & ~land)[..., None], hondo_sur, c)
    rgba = np.zeros(X.shape + (4,), np.uint8)
    rgba[..., :3] = np.clip(c, 0, 255).astype(np.uint8)
    rgba[..., 3] = 255
    out = os.path.join(DATA, "mundo_relieve.png")
    open(out, "wb").write(imagecodecs.png_encode(rgba, level=9))
    meta = json.load(open(os.path.join(DATA, "mundo.json"), encoding="utf-8"))
    meta["relieve"] = {"src": "mundo_relieve.png", "x0": x0, "y0": y0, "x1": x0 + W * KM, "y1": y0 + H * KM}
    json.dump(meta, open(os.path.join(DATA, "mundo.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"mundo_relieve.png: {W}×{H} px, {os.path.getsize(out) / 1e6:.2f} MB")


if __name__ == "__main__":
    relieve()
