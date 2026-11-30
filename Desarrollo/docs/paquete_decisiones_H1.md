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
| D‑10 | Datos del Tema 1 como **provisionales** (piloto del 24–27/11/2026), reemplazados por los definitivos con el mismo procedimiento cuando el Tema 1 los entregue | El tutor pidió declararlos provisionales (A1). La fecha de entrega de los definitivos se acuerda con el Tema 1 | SPEC §8.1 | ☐ · fecha: ____ |
| D‑11 | Todas las mediciones en la computadora institucional de §5.4, con GNS3 nativo | Es la única computadora con disponibilidad continua; la CPU con tráfico quedó por debajo del 85 % en la piloto | `data/raw/gns3/V-04/`; piloto | ☐ · fecha: ____ |
| D‑12 | El goodput G se usa como carga ofrecida por host (G/k) y no para dimensionar enlaces | G se midió hacia internet desde un solo punto; no describe la capacidad de los enlaces internos | SPEC §8.2 y §9.3 | ☐ · fecha: ____ |
| D‑13 | Formas de inyección en GNS3: F‑P = interfaz o puerto *down*; F‑S = *suspend link*; ninguna baja la portadora en el extremo remoto | Determinado por medición en V‑01, no supuesto. Restauración de F‑S con evento de portadora validada | `data/raw/gns3/V-01/`, `data/raw/gns3/portadora/` | ☐ · fecha: ____ |
| D‑16 | Cuatro objetivos específicos (construcción y parametrización agrupadas en OE2) | Ya acordado con el tutor; falta registrar la fecha real | Capítulo I | ☐ · fecha: ____ |

## 2. Decisiones nuevas tomadas durante la implementación

Se informan para que queden aprobadas junto con el SPEC v1.0.

| Tema | Qué se decidió | Por qué | Evidencia |
|---|---|---|---|
| OSPF punto a punto (EL‑02) | `ip ospf network point-to-point` en los 9 enlaces /30, en GNS3 y en PT | En PT, OSPF en modo broadcast se queda en WAITING y no converge; con punto a punto los dos modelos son iguales y no hay elección de DR | `data/raw/gns3/ospf-p2p/` |
| RTT base del modelo | No se añade retardo; el RTT propio del modelo (≈ 4,7 ms) se declara como límite de la emulación. El criterio de E0 queda en la variación del retardo y el goodput | Los filtros de GNS3 solo suman retardo y el modelo ya supera los 3,1 ms de mediana del Tema 1. El Tema 1 reporta 4,9–5,0 ms de media hacia el mismo segmento: falta acordar qué medida representa el campus | `data/raw/gns3/parametrizacion/` |
| Métricas de E2c | T_out como métrica principal y el cambio de ruta en C1 (registro de FRRouting) como complementaria; sonda cuya ida y vuelta cruzan la falla | El corte de E2c dura 10–20 ms, cerca de la resolución de la sonda (±10 ms) | `data/raw/gns3/e2c-ida-vuelta/` |
| Detector de bucles | Media móvil de 3 s por encima de 500 tramas/s por puerto | No da falsos positivos con el tráfico de fondo y detecta un bucle real a los 2,7 s | `data/raw/gns3/vigia-media-movil/` |
| E4a | Recuperación no analizada; vuelta al estado base por etapas | RSTP de Open vSwitch entra en conteo a infinito al restaurar la prioridad original | `data/raw/gns3/E4a-opcion-b/` |

## 3. Pendientes técnicos antes de la campaña completa

- D‑07: instalar tshark, pandas y matplotlib en la computadora de ejecución.
- V‑01, V‑03 y V‑04: cerrar las comprobaciones que figuran como parciales.
- A2: repetir la prueba de aislamiento filtrando solo las MAC del modelo y borrar la captura original.
- H2: matriz de correspondencia GNS3 ↔ PT (`docs/correspondencia.md`) firmada.

## Firma

Aprobado por: Ing. Franklin Marcelo Tandalla Quimbita, MSc. · Fecha: ____________
