# Mapa de Servicios de Chile · ChileCiv

**Creado por Jorge Espinoza** · hecho con **Kira Code** · adaptado de [usaciv](https://karpathy.ai/usaciv/) de Andrej Karpathy (MIT).

**Abrir el mapa: https://jspinoza.github.io/mapa-servicios-chile/**

Todo el mapa está montado con datos reales y abiertos del Estado de Chile y fuentes geográficas públicas (ver *Fuentes* más abajo).
![Santiago en el mapa: comunas en hexágonos con sus servicios y la ficha de Providencia](docs/images/chile-providencia.jpg)

## De qué se trata
Un visualizador (no un juego) que dibuja el **Chile real** como un mapa de estrategia por turnos. El terreno sale de
elevación y cobertura de suelo; cada comuna es una ciudad con su población, servicios y datos sociales; los hospitales,
cuarteles, colegios, centrales y faenas mineras están en su dirección real. Sirve para mirar el país de un vistazo y
comparar comunas y regiones por rubro: salud, seguridad, educación, economía, población, riesgos y territorio.

| Región Metropolitana con el rubro Seguridad | Lente de pobreza por comuna (SAE 2024) |
|---|---|
| ![Región Metropolitana con cuarteles y ficha regional](docs/images/chile-seguridad.jpg) | ![Chile coloreado por pobreza](docs/images/chile-pobreza.jpg) |

![Chile completo con sus islas y el Territorio Chileno Antártico a tamaño real](docs/images/chile-hero.jpg)

## Qué datos puedes ver (ejemplos reales)
Cada comuna y cada región tiene su ficha con números oficiales, comparados con el promedio de Chile:

| Rubro | Qué muestra | Ejemplo |
|---|---|---|
| **Salud** | Hospitales públicos, clínicas, urgencias (SAPU, SAR, SUR), CESFAM, CECOSF, postas, COSAM; **camas** por hospital y camas críticas (UCI + UTI) | Región Metropolitana: **8.267 camas públicas**, 16,6 camas críticas por 100 mil hab. (Chile 15,9), 40 hospitales públicos y 84 clínicas |
| **Seguridad** | Cuarteles de Carabineros, PDI, compañías de Bomberos y unidades de Defensa, en su dirección | Cada cuartel como ícono en el mapa; al tocar la fila de la ficha, esos lugares laten |
| **Educación** | Colegios y matrícula (Mineduc 2026), escolaridad | Providencia: 83 colegios y 29,6 mil estudiantes |
| **Prosperidad** | PIB por habitante (ESTIMADO), desocupación, empresas, en qué trabaja la gente; centrales, faenas mineras y embalses | Providencia: desocupación 4,2 % (Chile 8,7 %), 92.190 empresas con casa matriz |
| **Población y bienestar** | Habitantes del Censo 2024, edades, natalidad, pobreza por ingresos y multidimensional, hogares del RSH, arriendo | Providencia: 143.974 habitantes, pobreza por ingresos 1,2 % (Chile 17,5 %) |
| **Riesgos** | Incendios forestales (CONAF), remociones en masa (SERNAGEOMIN), zonas de inundación por tsunami (SHOA) | Comunas con su exposición marcada |
| **Vida diaria y flujos** | Viajes al trabajo entre comunas, cabotaje entre puertos, vuelos nacionales, tránsito en carreteras | Líneas de flujo sobre el mapa |
| **Territorio y fe** | Monumentos nacionales, parques (SNASPE), Patrimonio UNESCO, religión | Maravillas dibujadas en el mapa |

Además hay **lentes** que pintan todo Chile según un indicador (pobreza, distancia a un hospital, PIB por habitante…),
con su escala y su fuente.

## Cómo se hizo
- **Motor y arte:** el de [usaciv](https://karpathy.ai/usaciv/) (Andrej Karpathy, MIT): sitio estático con módulos ES y
  Canvas 2D, sin frameworks ni build.
- **Adaptación a Chile (Jorge Espinoza, con Kira Code):** proyección y grilla de hexágonos propias para un país largo
  y angosto (5 km nacional y 0,5–1,2 km por región), islas en recuadros, la Antártica chilena en proyección polar, interfaz
  en español organizada por rubros, fichas por comuna y una tubería en Python (`chile/`) que baja, limpia y cruza los
  datos oficiales.
- **Carga liviana:** los datos se separan en archivos por lente y por región y se piden a medida que se necesitan.

El README original de usaciv quedó en `docs/README-usaciv.md`.


Chile real dibujado como un mapa de Civilization, organizado por rubros (salud, seguridad, educación, prosperidad, población,
vida diaria, fe, riesgos y territorio) y con detalle por comuna. Usa el motor original de **usaciv** de Andrej Karpathy
(MIT, `LICENSE`) sin cambios en el arte; lo que cambia son los datos y la interfaz.

## Abrir
```bash
python3 chile/servir.py          # http://127.0.0.1:8970  (servidor local sin caché)
```
Enlaces útiles: `#city=13123` (Providencia), `#state=13` (RM), `#rubro=seguridad`, `#lens=pobreza`, `#solo=hospital`.

## Qué tiene
- Hexágonos de 5 km sobre todo Chile y, al acercarse, la grilla fina de la región que se mira (las 16 regiones), con límites
  comunales: hexágonos de 0,5 km en las regiones chicas, 0,75 km en las medianas y 1,2 km en Antofagasta, Atacama, Aysén y
  Magallanes. `web/data/detalle/index.json` dice qué región hay en cada parte del mapa.
- 16 regiones y 345 comunas. Rapa Nui, Salas y Gómez, Juan Fernández y las Desventuradas van en recuadros punteados frente
  a su latitud, agrandadas (`chile/islas.py`). El Territorio Chileno Antártico (53° a 90° O) va a TAMAÑO REAL bajo el cabo
  de Hornos, en proyección polar dibujada directo en km del plano (la cónica no llega tan al sur), con la Antártida de
  Natural Earth, sus barreras de hielo y relieve Terrarium; el resto del continente lo pinta el fondo del mundo.
  La pantalla de carga muestra los MB recibidos (`data/pesos.json`, de `chile/pesos.py`, que se corre al final).
- Fuera del mapa sigue el resto del mundo (Sudamérica y el Pacífico, Natural Earth y relieve Terrarium) con el mismo tono
  apagado de los países vecinos, sus fronteras y nombres (`web/js/ext/mundo`).
- Menú **Rubro ▾** en el dock: enfoca lentes, íconos y ficha en un rubro. Menús **Región ▾ / Comuna ▾** arriba.
- Íconos en su dirección real: salud (DEIS), seguridad (Carabineros, PDI, Bomberos, Defensa), colegios (Mineduc, con el
  rubro Educación), centrales eléctricas, faenas mineras activas y embalses (CNE, SERNAGEOMIN y DGA, con Prosperidad),
  conteos de tránsito de Vialidad (con Vida diaria) y patrimonio (monumentos nacionales, con Territorio). Clic en una fila de la ficha (salud, camas, seguridad): esos lugares laten en el mapa.
- Ficha de comuna con datos reales: PIB por habitante (ESTIMADO), pobreza, desocupación, rama de actividad, escolaridad,
  internet, vivienda, isapre, religión, riesgos (incendios, tsunami, remociones) y unidades de seguridad.
- Capa **Flujos: personas y carga** (menú Mapa): viajes al trabajo entre comunas, cabotaje entre puertos y vuelos nacionales.
- Maravillas dibujadas: Patrimonio Mundial UNESCO, parques nacionales y lugares emblemáticos de Santiago. Grandes recursos
  dibujados: centrales de 250 MW o más y la gran minería (categoría A de SERNAGEOMIN con 20+ instalaciones activas).
- Vista de comuna (City View) con los habitantes contados del Censo 2024.

### Sellos
- Sin sello: dato oficial.
- **ESTIMADO** (ámbar): calculado a partir de datos reales. Hoy: el PIB por comuna (PIB regional del Banco Central repartido
  según los trabajadores por rubro del SII; las comunas con muchas casas matrices salen infladas).
- Ya no queda nada SIMULADO. `chile/simular_rm.py` se conserva solo como biblioteca y no se corre.

## Regenerar los datos (en este orden)
```bash
python3 -m venv .venv && .venv/bin/pip install numpy tifffile imagecodecs fsspec aiohttp requests openpyxl
.venv/bin/python chile/fetch_worldcover.py                    # una vez
.venv/bin/python chile/build.py                               # nacional → web/data/ (≈ 13 min)
python3 chile/fetch_terrarium.py …                            # relieve de la grilla fina (ver el script; una vez)
chile/grillas.sh                                              # grillas finas de las 16 regiones → web/data/detalle/<cod>/
.venv/bin/python chile/detalle_index.py                       # detalle/index.json
.venv/bin/python chile/datos_reales.py   # datos por comuna (Censo, SAE, RSH, isapre, SIEDU, CONAF…)
.venv/bin/python chile/seguridad.py      # Carabineros, PDI, Bomberos, Defensa → resources.json
.venv/bin/python chile/maravillas.py     # maravillas.json + monumentos nacionales → resources.json
.venv/bin/python chile/recursos.py       # centrales, faenas, embalses, tránsito → resources.json + recursos.json
.venv/bin/python chile/colegios.py       # colegios → resources.json
python3 chile/flujos.py                  # trade.json (personas, marítima, aérea)
.venv/bin/python chile/partir.py        # lentes por partes: data/lentes/index.json + un archivo por lente (solo Chile)
.venv/bin/python chile/pesos.py         # tamaños para la barra de carga
.venv/bin/python chile/mundo.py          # resto del mundo: mundo.json + mundo_relieve.png (Terrarium z5 en raw/terrarium_mundo)
```
`chile/economia.py` (PIB regional y comunal estimado) lo usa `build.py`.

## Fuentes de los datos
Todo sale de **datos abiertos oficiales**, descargados directamente desde cada institución (sin claves ni datos
privados). Cada carpeta de `chile/raw/` trae un `NOTAS.md` con el archivo exacto usado, su fecha y cómo se procesó.
Lo que es un cálculo propio va marcado en el mapa con el sello **ESTIMADO**; todo lo demás es el dato oficial tal cual.

| Tema | Institución | Conjunto de datos | Fecha | Enlace |
|---|---|---|---|---|
| Población | INE | Censo de Población y Vivienda 2024 (tabulados y base por manzana; comuna de trabajo) | 2024 | [censo2024.ine.gob.cl](https://censo2024.ine.gob.cl/resultados/) |
| Natalidad | INE | Estadísticas vitales | — | [ine.gob.cl](https://www.ine.gob.cl/estadisticas/sociales/demografia-y-vitales) |
| Salud | DEIS – MINSAL | Establecimientos de salud | 25-11-2026 | [deis.minsal.cl](https://deis.minsal.cl/) |
| Camas | DEIS – MINSAL | REM 20: camas y ocupación por hospital | ene–oct 2026 | [deis.minsal.cl](https://deis.minsal.cl/) |
| Previsión de salud | Superintendencia de Salud y FONASA | Beneficiarios por comuna | 2024 | [superdesalud.gob.cl](https://www.superdesalud.gob.cl/) |
| Educación | Mineduc | Directorio de establecimientos y matrícula | 2026 | [datosabiertos.mineduc.cl](https://datosabiertos.mineduc.cl/) |
| Pobreza | Ministerio de Desarrollo Social | Estimaciones comunales de pobreza (SAE, Casen 2024) | 2024 | [datos MDSF](https://bid-ckan.ministeriodesarrollosocial.gob.cl/) |
| Vulnerabilidad | Ministerio de Desarrollo Social | Registro Social de Hogares (tramo 40 %) | oct 2026 | [datos MDSF](https://bid-ckan.ministeriodesarrollosocial.gob.cl/) |
| Arriendo | Ministerio de Desarrollo Social | Encuesta Casen | 2017 | [observatorio.ministeriodesarrollosocial.gob.cl](https://observatorio.ministeriodesarrollosocial.gob.cl/) |
| Tiempos de viaje | INE | SIEDU (indicadores urbanos) | — | [ine.gob.cl](https://www.ine.gob.cl/) |
| PIB regional | Banco Central | Cuentas nacionales regionales por actividad | — | [si3.bcentral.cl](https://si3.bcentral.cl/Siete/) |
| Empresas | SII | Empresas por comuna y rubro | — | [sii.cl](https://www.sii.cl/sobre_el_sii/estadisticas_de_empresas.html) |
| Carabineros y Bomberos | SENAPRED (Datos para Resiliencia) | Cuarteles de Carabineros y compañías de Bomberos | — | [datospararesiliencia.cl](https://datospararesiliencia.cl/) |
| PDI | PDI | Unidades policiales (capa anterior a 2018) | <2018 | — |
| Defensa | OpenStreetMap | Unidades militares (no hay listado oficial abierto) | — | [openstreetmap.org](https://www.openstreetmap.org/) |
| Incendios | CONAF | Ocurrencia y daño por comuna 1985–2024 | 2024 | [conaf.cl](https://www.conaf.cl/incendios-forestales/) |
| Remociones en masa | SERNAGEOMIN | Catastro de remociones en masa 1762–2021 | 2021 | [sernageomin.cl](https://www.sernageomin.cl/) |
| Tsunami | SHOA | Cartas de inundación por tsunami (CITSU) | — | [shoa.cl](https://www.shoa.cl/) |
| Energía | CNE | Centrales de generación eléctrica | jun 2024 | [energiaabierta.cl](https://energiaabierta.cl/) |
| Minería | SERNAGEOMIN | Catastro de instalaciones mineras | abr 2025 | [sernageomin.cl](https://www.sernageomin.cl/) |
| Agua | DGA | Embalses de Chile | — | [dga.mop.gob.cl](https://dga.mop.gob.cl/) |
| Tránsito | MOP – Vialidad | Plan Nacional de Censos de Tránsito | 2024–2025 | [vialidad.mop.gob.cl](https://vialidad.mop.gob.cl/) |
| Carga marítima | DIRECTEMAR | Cabotaje entre puertos | 2025 | [directemar.cl](https://www.directemar.cl/) |
| Vuelos | JAC | Tráfico aéreo nacional | — | [datos.gob.cl](https://datos.gob.cl/) |
| Patrimonio | CMN, CONAF, UNESCO | Monumentos nacionales, SNASPE, Patrimonio Mundial | — | [monumentos.gob.cl](https://www.monumentos.gob.cl/) · [whc.unesco.org](https://whc.unesco.org/es/statesparties/cl) |
| Límites | BCN | División político-administrativa | — | [bcn.cl](https://www.bcn.cl/siit/mapas_vectoriales) |
| Terreno | ESA · Mapzen/AWS · Natural Earth | WorldCover (cobertura de suelo), Terrarium (relieve), Natural Earth (costas y países) | — | [esa-worldcover.org](https://esa-worldcover.org/) · [naturalearthdata.com](https://www.naturalearthdata.com/) |

**Estimado:** el PIB por comuna reparte el PIB regional del Banco Central según los trabajadores por rubro del SII
(las comunas con muchas casas matrices salen infladas).

## Sin dato abierto (buscado el 30-11-2026)
- Camas de clínicas privadas: ni DEIS, ni la Superintendencia ni Clínicas de Chile las publican por establecimiento.
- Ingreso del hogar en pesos por comuna: se usa el RSH (hogares en el tramo 40% más vulnerable) y la pobreza SAE.
- Toneladas de carga por carretera: solo hay vehículos al día (TMDA) de Vialidad, sin porcentaje de camiones.
- Tiempo de viaje: solo las grandes ciudades (SIEDU). Arriendo: Casen 2017, solo comunas con 30+ hogares en la muestra.

## Pendiente
- Tarea mensual de actualización de las fuentes.
- La versión anterior, hecha desde cero, está en `_v1_chileciv/`.
