"""Baja teselas de relieve Terrarium (AWS Open Data) para una caja lon/lat a chile/raw/<carpeta>.

Uso:  python3 chile/fetch_terrarium.py <z> <lon0> <lat0> <lon1> <lat1> <carpeta>
  p. ej. la grilla fina de una región:   python3 chile/fetch_terrarium.py 10 -72 -33.5 -70 -32 terrarium_z10
         el Territorio Antártico:         python3 chile/fetch_terrarium.py 6 -90 -85 -53 -60 terrarium_antartica
"""
import math, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor

z, lo0, la0, lo1, la1, carpeta = int(sys.argv[1]), *map(float, sys.argv[2:6]), sys.argv[6]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "raw", carpeta)
os.makedirs(OUT, exist_ok=True)


def tx(lon):
    return int((lon + 180) / 360 * 2 ** z)


def ty(lat):
    lat = max(-85.05, min(85.05, lat))
    r = math.radians(lat)
    return int((1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * 2 ** z)


def get(xy):
    x, y = xy
    p = os.path.join(OUT, f"{z}_{x}_{y}.png")
    if os.path.exists(p):
        return 0
    u = f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
    for _ in range(3):
        try:
            data = urllib.request.urlopen(u, timeout=30).read()
            open(p, "wb").write(data)
            return 1
        except Exception:
            pass
    return -1


jobs = [(x, y) for x in range(tx(lo0), tx(lo1) + 1) for y in range(ty(la1), ty(la0) + 1)]
with ThreadPoolExecutor(12) as ex:
    r = list(ex.map(get, jobs))
print(f"{carpeta}: {len(jobs)} teselas, {r.count(1)} nuevas, {r.count(-1)} con error")
