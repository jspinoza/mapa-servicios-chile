"""FLUJOS: el "comercio" de usaciv para Chile, en web/data/trade.json (la capa de rutas del motor lo dibuja como arcos).

Uso:  python3 chile/flujos.py      (después de build.py)

Tres tipos de flujo, cada uno con su color:
  * personas: viajes diarios al trabajo entre comunas (Censo 2024, comuna donde vive → comuna donde trabaja), ambos
    sentidos sumados;
  * marítima: carga de cabotaje entre puertos chilenos (DIRECTEMAR, Boletín Estadístico Marítimo, datos 2025);
  * aérea: pasajeros y carga de vuelos nacionales de los últimos 12 meses (Junta de Aeronáutica Civil).
El grosor va relativo al mayor de su tipo (no se comparan personas con toneladas). Los arcos unen el centro de las comunas:
indican origen y destino, no el camino.
"""
import csv
import json
import os
import unicodedata
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FL = os.path.join(HERE, "raw", "flujos")
DATA = os.path.join(ROOT, "web", "data")


def norm(s):
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower().replace("\xa0", " ")
    return " ".join(s.replace("-", " ").replace("'", "").split())


# puerto o ciudad del aeropuerto → comuna (nombre como en cities.json)
PUERTO = {"lirquen": "Penco", "san vicente": "Talcahuano", "chacabuco": "Aysén", "patache": "Iquique", "chanaral patache": "Chañaral",
          "puerto natales": "Natales", "puerto williams": "Cabo de Hornos", "tierra del fuego": "Porvenir", "baker": "Tortel",
          "puerto aguirre": "Aysén", "aguirre": "Aysén", "melinka": "Guaitecas", "hornopiren": "Hualaihué", "rio negro hornopiren": "Hualaihué",
          "punta delgada": "San Gregorio", "lebu lebu": "Lebu", "maullin chonchi": "Chonchi", "panguipulli panguipulli": "Panguipulli",
          "lago general carrera lago general carrera": "Chile Chico", "cisnes": "Cisnes", "chaiten": "Chaitén", "achao": "Quinchao", "hanga roa": "Isla de Pascua",
          "hanga roa / isla de pascua": "Isla de Pascua", "juan fernandez": "Juan Fernández", "bahia fildes": "Antártica"}
AERO = {"santiago": "Pudahuel", "concepcion": "Talcahuano", "la serena": "La Serena", "balmaceda": "Coyhaique",
        "maria dolores/los angeles": "Los Ángeles", "chiten ad chaiten": "Chaitén", "tocopilla/ad barriles / chile": "Tocopilla",
        "bahia inutil": "Porvenir", "tierra del fuego": "Porvenir", "antartica chilena": "Antártica", "isla de pascua": "Isla de Pascua",
        "el salvador": "Diego de Almagro", "cerro sombrero": "Primavera", "pucon": "Pucón", "vina del mar": "Concón",
        "puerto natales": "Natales", "puerto williams": "Cabo de Hornos"}


def main():
    cities = json.load(open(os.path.join(DATA, "cities.json"), encoding="utf-8"))
    by_id = {int(c["id"]): c for c in cities}
    by_name = {norm(c["name"]): c for c in cities}

    def ciudad(nombre, alias):
        k = norm(nombre)
        if k in alias:
            if alias[k] is None:
                return None
            k = norm(alias[k])
        return by_name.get(k)

    zonas = {}

    def zona(c):
        zonas[c["id"]] = {"id": c["id"], "name": c["name"], "short": c["name"], "anchor": {"cell": c["cell"]}}
        return c["id"]

    rutas = []
    # --- personas: viajes al trabajo entre comunas -------------------------------------------------------------------
    par = defaultdict(int)
    with open(os.path.join(FL, "censo2024", "od_trabajo_comuna_censo2024.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            if r["tipo"] != "otra_comuna":
                continue
            a, b = int(r["comuna_origen"]), int(r["comuna_destino"])
            if a == b or a not in by_id or b not in by_id:
                continue
            par[tuple(sorted((a, b)))] += int(r["personas"])
    orden = sorted(par.items(), key=lambda kv: -kv[1])
    elegidos = dict(orden[:45])
    por_region = defaultdict(list)
    for (a, b), n in orden:
        ra = a // 1000
        if ra != 13 and ra == b // 1000 and len(por_region[ra]) < 4:
            por_region[ra].append(((a, b), n))
    for lst in por_region.values():
        elegidos.update(dict(lst))
    pmax = max(elegidos.values())
    for (a, b), n in elegidos.items():
        ca, cb = by_id[a], by_id[b]
        rutas.append({"a": zona(ca), "b": zona(cb), "kind": "personas", "personas": n, "value_musd": round(n / pmax * 1000, 2),
                      "tons_k": None, "top_mode": "commute", "modes": {"commute": 1}, "path": [ca["cell"], cb["cell"]]})
    # --- carga marítima de cabotaje ------------------------------------------------------------------------------------
    mar = defaultdict(lambda: [0.0, 0.0, 0.0])
    sin = set()
    with open(os.path.join(FL, "carga", "directemar_cabotaje_od_puertos_2025.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            ca, cb = ciudad(r["puerto_origen"], PUERTO), ciudad(r["puerto_destino"], PUERTO)
            if not ca or not cb:
                sin.update(x for x, c in ((r["puerto_origen"], ca), (r["puerto_destino"], cb)) if not c)
                continue
            if ca["id"] == cb["id"]:
                continue
            k = tuple(sorted((ca["id"], cb["id"])))
            mar[k][0] += float(r["ton_total"] or 0)
            mar[k][1] += float(r["ton_general"] or 0)
            mar[k][2] += float(r["ton_granel"] or 0) + float(r["ton_liquido"] or 0)
    top = sorted(mar.items(), key=lambda kv: -kv[1][0])[:25]
    tmax = top[0][1][0] if top else 1
    for (a, b), (t, gen, gra) in top:
        ca, cb = by_id[int(a)], by_id[int(b)]
        rutas.append({"a": zona(ca), "b": zona(cb), "kind": "maritima", "toneladas": round(t), "value_musd": round(t / tmax * 1000, 2),
                      "tons_k": round(t / 1e3, 1), "top_mode": "water", "modes": {"water": 1},
                      "top_commodity": "general" if gen >= gra else "granel", "path": [ca["cell"], cb["cell"]]})
    # --- aérea: vuelos nacionales, últimos 12 meses ------------------------------------------------------------------
    filas = list(csv.DictReader(open(os.path.join(FL, "carga", "jac_trafico_aereo_mensual.csv"), encoding="utf-8"), delimiter=";"))
    fin = max(int(r["Año"]) * 12 + int(r["Mes"]) - 1 for r in filas)
    aire = defaultdict(lambda: [0.0, 0.0])
    for r in filas:
        if r["NAC"] != "NACIONAL" or int(r["Año"]) * 12 + int(r["Mes"]) - 1 <= fin - 12:
            continue
        ca, cb = ciudad(r["ORIG_1_N"], AERO), ciudad(r["DEST_1_N"], AERO)
        if not ca or not cb or ca["id"] == cb["id"]:
            if not ca or not cb:
                sin.update(x for x, c in ((r["ORIG_1_N"], ca), (r["DEST_1_N"], cb)) if not c)
            continue
        k = tuple(sorted((ca["id"], cb["id"])))
        aire[k][0] += float((r["PASAJEROS"] or "0").replace(",", "."))
        aire[k][1] += float((r["CARGA (Ton)"] or "0").replace(",", "."))
    top = sorted(aire.items(), key=lambda kv: -kv[1][0])[:20]
    amax = top[0][1][0] if top else 1
    for (a, b), (pax, ton) in top:
        ca, cb = by_id[int(a)], by_id[int(b)]
        rutas.append({"a": zona(ca), "b": zona(cb), "kind": "aerea", "pasajeros": round(pax), "toneladas": round(ton),
                      "value_musd": round(pax / amax * 1000, 2), "tons_k": round(ton / 1e3, 2), "top_mode": "air", "modes": {"air": 1},
                      "path": [ca["cell"], cb["cell"]]})
    for k in ("personas", "maritima", "aerea"):
        for i, r in enumerate(sorted((r for r in rutas if r["kind"] == k), key=lambda r: -r["value_musd"]), 1):
            r["rank"] = i
    anio_fin, mes_fin = divmod(fin, 12)
    out = {
        "version": 1, "year": 2024,
        "vintage": f"Censo 2024 (INE) · DIRECTEMAR 2025 · JAC hasta {mes_fin + 1:02d}-{anio_fin}",
        "rule": "Personas: viajes diarios al trabajo entre comunas, ambos sentidos (Censo 2024). Marítima: toneladas de cabotaje entre "
                "puertos (DIRECTEMAR 2025). Aérea: pasajeros de vuelos nacionales de los últimos 12 meses (JAC). El grosor es relativo "
                "al mayor de cada tipo.",
        "path_note": "Los arcos unen el centro de las comunas: indican origen y destino, no el camino.",
        "modes": [{"id": "commute", "name": "Viajes al trabajo"}, {"id": "water", "name": "Carga marítima"}, {"id": "air", "name": "Vuelos nacionales"}],
        "commodities": {"general": "Carga general", "granel": "Graneles y líquidos"},
        "zones": list(zonas.values()), "routes": rutas,
    }
    with open(os.path.join(DATA, "trade.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"flujos: {sum(r['kind'] == 'personas' for r in rutas)} de personas, {sum(r['kind'] == 'maritima' for r in rutas)} marítimas, "
          f"{sum(r['kind'] == 'aerea' for r in rutas)} aéreas · sin calce: {sorted(sin)}")


if __name__ == "__main__":
    main()
