"""Baja ESA WorldCover 2021 (v200) para Chile, en su vista reducida de ~320 m (nivel 5 del COG), a chile/raw/worldcover."""
import os, sys, fsspec, tifffile, numpy as np
from concurrent.futures import ThreadPoolExecutor
OUT = os.path.join(os.path.dirname(__file__), "raw", "worldcover")
def name(lat, lon):
    return f"{'S' if lat < 0 else 'N'}{abs(lat):02d}{'W' if lon < 0 else 'E'}{abs(lon):03d}"
def get(lat, lon):
    n = name(lat, lon); p = os.path.join(OUT, n + ".npz")
    if os.path.exists(p): return n, "cache"
    u = f"https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{n}_Map.tif"
    try:
        with fsspec.open(u, "rb", block_size=2**20) as f:
            a = tifffile.TiffFile(f).series[0].levels[5].asarray()
    except FileNotFoundError:
        return n, "no existe"
    except Exception as e:
        return n, "error " + type(e).__name__
    np.savez_compressed(p, a=a); return n, "ok"
# esquina SO de cada recuadro de 3°: lat -57..-18, lon -78..-60
jobs = [(lat, lon) for lat in range(-57, -15, 3) for lon in range(-78, -59, 3)]
with ThreadPoolExecutor(6) as ex:
    for n, st in ex.map(lambda j: get(*j), jobs):
        print(n, st, flush=True)
