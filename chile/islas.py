"""Islas oceánicas en recuadros (como Alaska y Hawái en los mapas de EE. UU.).

Rapa Nui, Salas y Gómez, Juan Fernández y las Desventuradas están a cientos o miles de km de la costa: cada grupo se
traslada a un punto del mar frente a su latitud y se agranda (`escala`) para que se vea en la grilla. Todo lo que tiene
coordenadas reales (límites, relieve, cobertura, establecimientos, monumentos…) pasa por `fwd` antes de proyectarse.
"""
import math

import numpy as np

# id, nombre, caja real (lon0, lat0, lon1, lat1), centro real, centro en el mapa, escala, distancia real a la costa
INSETS = [
    ("rapanui", "Rapa Nui (Isla de Pascua)", (-109.50, -27.25, -109.18, -27.00), (-109.35, -27.12), (-74.40, -29.20), 3.0, "3.700 km al oeste"),
    ("salasygomez", "Salas y Gómez", (-105.50, -26.55, -105.25, -26.40), (-105.36, -26.47), (-73.20, -28.05), 8.0, "3.300 km al oeste"),
    ("desventuradas", "Islas Desventuradas", (-80.20, -26.42, -79.80, -26.22), (-80.00, -26.32), (-72.90, -26.35), 4.0, "900 km al oeste"),
    ("robinson", "Robinson Crusoe y Santa Clara", (-79.10, -33.82, -78.70, -33.55), (-78.87, -33.66), (-73.55, -33.75), 3.0, "670 km al oeste"),
    ("selkirk", "Alejandro Selkirk", (-80.90, -33.82, -80.68, -33.70), (-80.78, -33.76), (-74.75, -34.35), 3.0, "850 km al oeste"),
]


# Territorio Chileno Antártico (53° a 90° O, al sur de los 60° S): proyección azimutal equidistante centrada en el polo,
# con el meridiano 71,5° O hacia arriba (la península apunta al cabo de Hornos), reducida (k) y puesta bajo el cabo de Hornos.
ANT = dict(id="antartica", nombre="Territorio Chileno Antártico", lon0=-90.0, lon1=-53.0, lat_max=-60.0, meridiano=-71.5,
           polo=(-69.0, -64.2), k=0.25, dist="desde 1.000 km al sur")
KM_GRADO = 111.2


def es_antartica(lon, lat):
    return (np.asarray(lat) <= ANT["lat_max"]) & (np.asarray(lon) >= ANT["lon0"]) & (np.asarray(lon) <= ANT["lon1"])


def _polar(lon, lat):
    r = (90 + np.asarray(lat, dtype=float)) * KM_GRADO          # km desde el polo sur
    d = np.radians(np.asarray(lon, dtype=float) - ANT["meridiano"])
    x, y = r * np.sin(d) * ANT["k"], r * np.cos(d) * ANT["k"]  # km en el mapa (este a la derecha, hacia Chile arriba)
    dla = ANT["polo"][1] + y / KM_GRADO
    dlo = ANT["polo"][0] + x / (KM_GRADO * np.cos(np.radians(dla)))
    return dlo, dla


def _dentro(lon, lat, caja):
    lo0, la0, lo1, la1 = caja
    return (lon >= lo0) & (lon <= lo1) & (lat >= la0) & (lat <= la1)


def fwd(lon, lat):
    """Coordenadas reales → coordenadas en el mapa (igual si no están en una isla). Acepta números o arrays numpy."""
    escalar = np.isscalar(lon)
    lon = np.array(lon, dtype=float, copy=True); lat = np.array(lat, dtype=float, copy=True)
    for _, _, caja, (clo, cla), (dlo, dla), k, _ in INSETS:
        m = _dentro(lon, lat, caja)
        if np.any(m):
            f = math.cos(math.radians(cla)) / math.cos(math.radians(dla))
            lon[m], lat[m] = dlo + (lon[m] - clo) * k * f, dla + (lat[m] - cla) * k
    m = es_antartica(lon, lat)
    if np.any(m):
        lon[m], lat[m] = _polar(lon[m], lat[m])
    return (float(lon), float(lat)) if escalar else (lon, lat)


def es_isla(lon, lat):
    return any(bool(_dentro(lon, lat, caja)) for _, _, caja, *_ in INSETS) or bool(es_antartica(lon, lat))


def cajas_mapa():
    """Caja de cada recuadro en coordenadas del mapa (lon, lat), con un margen."""
    out = []
    for iid, nombre, caja, c, d, k, dist in INSETS:
        lo0, la0 = _a(caja[0], caja[1], c, d, k)
        lo1, la1 = _a(caja[2], caja[3], c, d, k)
        m = 0.12
        out.append((iid, nombre, (min(lo0, lo1) - m, min(la0, la1) - m, max(lo0, lo1) + m, max(la0, la1) + m), k, dist))
    # Antártica: la caja del abanico (borde de los 60° S y el polo)
    lo = np.r_[np.linspace(ANT["lon0"], ANT["lon1"], 60), ANT["meridiano"]]
    la = np.r_[np.full(60, ANT["lat_max"]), -90.0]
    x, y = _polar(lo, la)
    m = 0.15
    out.append((ANT["id"], ANT["nombre"], (float(x.min()) - m, float(y.min()) - m, float(x.max()) + m, float(y.max()) + m),
                ANT["k"], ANT["dist"]))
    return out


def _a(lon, lat, c, d, k):
    f = math.cos(math.radians(c[1])) / math.cos(math.radians(d[1]))
    return d[0] + (lon - c[0]) * k * f, d[1] + (lat - c[1]) * k


def en_recuadro(lon, lat):
    """Máscara: muestras REALES que caen dentro de un recuadro del mapa (el mar real de ahí se reemplaza por la isla)."""
    lon = np.asarray(lon); lat = np.asarray(lat)
    m = np.zeros(lon.shape, dtype=bool)
    for _, _, caja, *_ in cajas_mapa():
        m |= _dentro(lon, lat, caja)
    return m


def proj_muestras(proj, lon, lat):
    """Proyecta muestras de un ráster: las de las islas van a su recuadro; las del mar real bajo un recuadro, fuera."""
    lon = np.asarray(lon, dtype=float); lat = np.asarray(lat, dtype=float)
    isla = es_antartica(lon, lat).copy() if lon.shape else np.zeros(lon.shape, dtype=bool)
    for _, _, caja, *_ in INSETS:
        isla |= _dentro(lon, lat, caja)
    tapado = en_recuadro(lon, lat) & ~isla
    flon, flat = fwd(lon, lat)
    X, Y = proj(flon, flat)
    X = np.where(tapado, -1e9, X)
    return X, Y


def en_antartica_mapa(lon, lat):
    """¿Este punto del mapa (lon, lat ya trasladados) cae en el recuadro de la Antártica?"""
    lo0, la0, lo1, la1 = cajas_mapa()[-1][2]
    return lo0 <= lon <= lo1 and la0 <= lat <= la1
