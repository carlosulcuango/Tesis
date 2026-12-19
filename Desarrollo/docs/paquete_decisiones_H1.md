# Paquete de decisiones para el hito H1 (congelamiento del SPEC v1.0)

Atiende la observación C1 de la tercera revisión del tutor (27/11/2026). Reúne las decisiones de §13 del SPEC que siguen abiertas, con su evidencia, para que el tutor las apruebe con fecha. Al aprobarlas, el SPEC pasa de v0.4 a v1.0 y se ejecuta la campaña completa con esos parámetros.

Las rutas de evidencia son relativas a `Desarrollo/`.

## 1. Decisiones que requieren aprobación

| ID | Qué se propone | Por qué | Evidencia | Aprobación |
|---|---|---|---|---|
| **D‑14** | **FRRouting sustituye a VyOS** en el núcleo y en la función L3 de la distribución; todos los nodos de GNS3 en contenedores Docker | La computadora de ejecución tiene 8 GB de RAM. Seis nodos VyOS necesitarían ≈ 6 GB; los 20 contenedores ocupan ≈ 278 MiB. FRRouting es el motor de enrutamiento que VyOS integra, así que OSPF corre con el mismo software. Sustituye una herramienta nombrada en la propuesta, por eso requiere aprobación expresa (SPEC §5.1) | `data/raw/gns3/V-04/`; SPEC §5.2–§5.4 | ☐ Aprobada · fecha: ____ |
| D‑02 | OSPFv2 en área única 0 | Es abierto y existe de forma equivalente en GNS3 y en PT | 18 adyacencias FULL y ECMP en GNS3 (`data/raw/gns3/D-09-30/`); OSPF y ECMP comprobados en PT | ☐ · fecha: ____ |
| D‑04 | RSTP con la misma raíz para todas las VLAN | OVS solo ofrece RSTP de instancia única; fijando la misma raíz y prioridades en PT el árbol resulta idéntico (DV‑01) | Raíz en D1x y puertos alternativos en el acceso (`data/raw/gns3/D-15/`) | ☐ · fecha: ____ |
| D‑05 | Solo IPv4 en la línea base | IPv6 queda como extensión opcional (OSPFv3); no cambia los mecanismos de convergencia estudiados | — | ☐ · fecha: ____ |
| D‑06 | Escala de capacidad **k = 1:1000**, cola `bfifo` de 100 ms | Con k = 1:100 la CPU superó el 85 % en E1a y el modelo perdía paquetes. Con 1:1000 la piloto no pasó del 77 % | `data/raw/gns3/D-06/`; piloto en `data/raw/gns3/campanas/piloto/` | ☐ · fecha: ____ |
| D‑08 | Tolerancia de la clase «Coincidente»: máx(20 %, 200 ms) | Cubre la resolución de cada instrumento (±10 ms en GNS3; 1 ms más el intervalo de sonda en PT) y la dispersión observada en la piloto | SPEC §10.3 y §11.1 | ☐ · fecha: ____ |
| D‑10 | Datos del Tema 1 como **provisionales**: su versión 2 (hasta el 16/12/2026), con goodput de 108,1/74,7 Mbit/s y RTT₅₀ de 0,28–0,34 ms. Se reemplazan por los definitivos con el mismo procedimiento | El tutor pidió declararlos provisionales (A1). El Tema 1 propone entregar los definitivos el 26/12/2026 | SPEC §8.1 | ☐ · fecha: ____ |
| D‑11 | Todas las mediciones en la computadora institucional de §5.4, con GNS3 nativo | Es la única computadora con disponibilidad continua; la CPU con tráfico quedó por debajo del 85 % en la piloto | `data/raw/gns3/V-04/`; piloto | ☐ · fecha: ____ |
| D‑12 | El goodput G se usa como carga ofrecida por host (G/k) y no para dimensionar enlaces | G se midió hacia internet desde un solo punto; no describe la capacidad de los enlaces internos | SPEC §8.2 y §9.3 | ☐ · fecha: ____ |
| D‑13 | Formas de inyección en GNS3: F‑P = interfaz o puerto *down*; F‑S = *suspend link*; ninguna baja la portadora en el extremo remoto | Determinado por medición en V‑01, no supuesto. Restauración de F‑S con evento de portadora validada | `data/raw/gns3/V-01/`, `data/raw/gns3/portadora/` | ☐ · fecha: ____ |
| D‑16 | Cuatro objetivos específicos (construcción y parametrización agrupadas en OE2) | Ya acordado con el tutor; falta registrar la fecha real | Capítulo I | ☐ · fecha: ____ |

## 2. Decisiones nuevas tomadas durante la implementación

Se informan para que queden aprobadas junto con el SPEC v1.0.

| Tema | Qué se decidió | Por qué | Evidencia |
|---|---|---|---|
| OSPF punto a punto (EL‑02) | `ip ospf network point-to-point` en los 9 enlaces /30, en GNS3 y en PT | En PT, OSPF en modo broadcast se queda en WAITING y no converge; con punto a punto los dos modelos son iguales y no hay elección de DR | `data/raw/gns3/ospf-p2p/` |
| RTT y J base del modelo (revisado el 17/12/2026) | No se añade retardo ni *jitter*; el RTT₅₀ (≈ 4,7 ms) y el J (1,9–2,2 ms) propios del modelo se declaran como límite de la emulación. El criterio de E0 queda en sostener el goodput sin pérdida | Acordado con el Tema 1: el campus se representa hacia dos DNS internos, con RTT₅₀ de 0,28–0,34 ms y J de 0,035–0,040 ms. El modelo los supera unas 15 y 50 veces, y los filtros de GNS3 solo pueden sumar. Los 3,1 ms usados antes eran del segmento del sistema académico | `data/raw/gns3/parametrizacion/` |
| Métricas de E2c | T_out como métrica principal y el cambio de ruta en C1 (registro de FRRouting) como complementaria; sonda cuya ida y vuelta cruzan la falla | El corte de E2c dura 10–20 ms, cerca de la resolución de la sonda (±10 ms) | `data/raw/gns3/e2c-ida-vuelta/` |
| Detector de bucles | Media móvil de 3 s por encima de 500 tramas/s por puerto | No da falsos positivos con el tráfico de fondo y detecta un bucle real a los 2,7 s | `data/raw/gns3/vigia-media-movil/` |
| E4a | Recuperación no analizada; vuelta al estado base por etapas | RSTP de Open vSwitch entra en conteo a infinito al restaurar la prioridad original | `data/raw/gns3/E4a-opcion-b/` |
| Velocidades y costes (15/12/2026) | `auto-cost reference-bandwidth 1000` en los dos modelos; en GNS3, coste OSPF explícito (1 en los P2P, 10 en las interfaces de VLAN); en PT, `speed 100` en el acceso y costes RSTP 4 (enlace) y 3 (agregado), iguales a GNS3 | FRRouting toma las interfaces de los contenedores como 10 Mbit/s y PT usaba 1 Gbit/s en el acceso, así que los costes y las métricas no coincidían. Ahora la métrica entre bloques es 12 en los dos modelos | `data/raw/gns3/costes-ospf/`; SPEC §8.3 |

## 3. Pendientes técnicos antes de la campaña completa

Estado al 17/12/2026, tras la quinta revisión del tutor (16/12/2026).

| Pendiente | Estado | Evidencia |
|---|---|---|
| D‑07: instalar tshark, pandas y matplotlib en la computadora de ejecución | **Hecho (30/11/2026).** tshark 4.6.4, pandas 2.3.3, matplotlib 3.10.7 y NumPy 2.3.5, instalados con apt | `gns3/imagenes.md` |
| V‑01: repetir con capturas tras D‑15 | **Superada (30/11/2026).** En 25 combinaciones de enlace y forma de inyección, el extremo remoto no pierde la portadora | `data/raw/gns3/V-01/` |
| V‑04: medir la CPU con tráfico | **Superada salvo la RAM (30/11/2026).** CPU con iperf3: máx. 69 % en E0 y E1a y 77 % en la piloto. La RAM (6,9 GiB) se declara como límite | `data/raw/gns3/V-04/` |
| A2: repetir la prueba de aislamiento filtrando solo las MAC del modelo y borrar la captura original | **Hecho.** La captura original se borró el 24/11/2026 (se conservan su SHA‑256 y los conteos). La captura filtrada del 30/11/2026, durante E0, dio 0 tramas con MAC del modelo en la tarjeta física | `data/raw/gns3/V-04/resultado.md` |
| V‑03: tres comprobaciones en la interfaz de Packet Tracer (decimales de la columna *Time (sec)*, precisión de *PDU Information* e intervalo mínimo del PDU complejo periódico) | **Hecho (17/12/2026).** *Time (sec)* con 3 decimales (1 ms); *PDU Information* no muestra tiempo; intervalo mínimo del PDU periódico de 0,001 s. Con 10 ms el periodo real es exactamente 10 ms: se propone como sonda de PT, igual que en GNS3. Comprobado en línea base el 19/12/2026: sin pérdidas con el ARP resuelto; antes de cada falla se exige una ventana previa de 200 ms sin pérdidas | `data/raw/pt/V-03/interfaz-2026-12-17/`, `data/raw/pt/V-03/sonda-10ms-2026-12-19/` |
| H2: matriz de correspondencia GNS3 ↔ PT (`docs/correspondencia.md`) | **Lista para firmar (17/12/2026).** Releída con el modelo del 15/12/2026 en GNS3 y en PT; ítems 2, 3 y 5 corregidos (métrica 12 en los dos modelos y en los dos sentidos). Los 8 ítems quedan en «Equivalente», salvo el 8 en «Divergencia documentada» | `docs/correspondencia.md`, `data/raw/gns3/correspondencia-2026-12-17/`, `data/raw/pt/correspondencia-2026-12-17/` |

## Firma

Aprobado por: Ing. Franklin Marcelo Tandalla Quimbita, MSc. · Fecha: ____________
