#!/bin/bash
# Grillas finas de todas las regiones (después del mapa nacional). Radio del hexágono y zoom del relieve según el tamaño:
# 0,5 km (z10) las chicas, 0,75 km (z9) las medianas y 1,2 km (z9) las grandes del norte y la Patagonia.
cd "$(dirname "$0")/.."
# Corren de a 4 a la vez; el registro de cada una queda en /tmp/build_<región>.log
una() {
  CHILE_REGION=$1 CHILE_R=$2 CHILE_Z=$3 .venv/bin/python chile/build.py > /tmp/build_$1.log 2>&1 \
    && echo "región $1 lista" || { echo "FALLÓ región $1"; tail -5 /tmp/build_$1.log; }
}
export -f una
xargs -P 4 -L 1 bash -c 'una "$@"' _ <<LISTA
13 0.5 10
5 0.5 10
6 0.5 10
16 0.5 10
8 0.5 10
14 0.5 10
15 0.5 10
1 0.75 9
4 0.75 9
7 0.75 9
9 0.75 9
10 0.75 9
2 1.2 9
3 1.2 9
11 1.2 9
12 1.2 9
LISTA
echo FIN
