"""web/data/pesos.json: tamaño (bytes, sin comprimir) de los archivos del arranque, para la barra de carga."""
import json, os

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "data")
NOMBRES = ["world", "cities", "nation", "resources"]   # las lentes van por partes (chile/partir.py)
pesos = {n: os.path.getsize(os.path.join(DATA, n + ".json")) for n in NOMBRES if os.path.exists(os.path.join(DATA, n + ".json"))}
json.dump(pesos, open(os.path.join(DATA, "pesos.json"), "w"))
print("pesos.json:", {k: f"{v / 1e6:.1f} MB" for k, v in pesos.items()})
