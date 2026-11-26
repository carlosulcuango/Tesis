# D‑06: conformado de k = 1:1000, vigía optimizado y validación con E0 y E1a (26/11/2026)

Decisiones del usuario (26/11/2026):
- k = 1:1000 provisional.
- Cola dimensionada en tiempo, ~100 ms.
- Criterio de máximo estable aceptado.
- Optimizar el vigía sin cambiar el modelo.
- Probar `linux-htb` de OVS.
- Validar k con E0 y E1a.

El SPEC no se modificó.

- Arranque: `scripts/arranque_por_etapas.py` (`validacion-arranque/`, `validacion-arranque.log`). Sin bucles; pico de 10,8 tramas/s.
- `verificar.py`: PASS antes (`validacion-verificacion-inicial/`) y al final (`validacion-verificacion-final/`).
- Al terminar no quedaba HTB en ninguno de los 32 extremos.
- Modelo detenido.

## 1. Cola dimensionada en tiempo

**Límite** = round(C · 100 ms / (8 · 1514 B)), en tramas Ethernet completas:

| Nivel (k = 1:1000) | C | Límite | Cola llena |
|---|---|---|---|
| Acceso‑distribución | 1 Mbit/s | **8 paquetes** | 97 ms |
| Acceso‑distribución, bond de 2 miembros (AA1 ↔ D1A‑SW) | 2 Mbit/s | **17 paquetes** | 103 ms |
| Distribución‑núcleo | 10 Mbit/s | **83 paquetes** | 100,5 ms |

**Justificación:**
1. §8.2 no escala las magnitudes temporales. Una cola fija en paquetes multiplica su retardo máximo por k al bajar la tasa: los 100 paquetes de la primera prueba eran 12 ms a 100 Mbit/s, pero serían 1,2 s a 1 Mbit/s. Dimensionarla en tiempo mantiene el mismo retardo máximo de cola en todos los niveles y para cualquier k.
2. 100 ms es el orden de la regla clásica búfer = RTT × C, con RTT ≈ 100 ms (Villamizar y Song, 1994), y el de los búferes habituales de conmutadores y routers expresados en tiempo.
3. Se toma la trama de 1 514 B como peor caso. La `pfifo` cuenta paquetes, así que con paquetes pequeños mezclados (sondas ICMP de 98 B) el tiempo de la cola llena es menor que 100 ms; en E1a, el RTT bajo carga fue de ~40 ms (§5). Una `bfifo` de 12 500 B y 125 000 B daría los 100 ms exactos con cualquier mezcla. Queda como alternativa, pendiente de decisión.

**Implementación:** `scripts/conformado.py` (`aplicar`/`leer`/`retirar`).
- **Extremos:** los 32 extremos de los dos niveles, en la salida de cada extremo (los dos sentidos).
  - En OVS: cola `linux-htb` de una clase y `pfifo` explícita como hoja de la clase de la cola 0 (1:1).
  - En FRR: `tc` HTB 1:10 con `pfifo`.
- **Lectura de vuelta:** se comprueba la tasa, el límite y que la `pfifo` sea la hoja de la clase.
- **Ráfaga:** OVS 1 564 B; tc 1 600 B.
- **ELECCIÓN pendiente:** sin conformar C1–C2, los Po de distribución, el troncal interno Dx‑SW–Dx‑R y los puertos de host.
- **En `run_escenario.py`:** `--k 1000` aplica el conformado antes de las ejecuciones y lo retira al terminar. `meta.json` → `conformado` guarda los enlaces y los contadores antes y después de cada ejecución.

## 2. Vigía de bucles

- **Antes:** un `docker exec` por OVS y ronda (8 por ronda).
- **Ahora:** `arranque_por_etapas.Vigilante.rx` lee `/proc/<pid>/net/dev` del contenedor desde la computadora. Es una lectura de archivo por OVS y ronda.
  - El PID se resuelve una vez y se vuelve a resolver si cambia el *starttime* del proceso, es decir, si el nodo se rearranca.
  - Da los mismos 64 contadores eth* con los mismos valores.
  - El método anterior se conserva como `rx_docker`.
  - Lo usan el arranque, el vigía de las ejecuciones y las reconexiones.

Medición (`vigia/`, `scripts/medir_vigia.py`; 60 s por variante, modelo en reposo):

| Variante | Rondas/s reales | CPU media / máx. | Ahorro frente al anterior |
|---|---|---|---|
| Sin vigía | — | 3,8 / 10 % | — |
| `docker exec`, 0,5 s (anterior) | **1,07** (cada ronda tardaba ~0,43 s) | **19,4 / 27 %** | — |
| `docker exec`, 1 s | 0,70 | 13,7 / 20 % | 5,7 puntos |
| **`/proc`, 0,5 s (nuevo)** | **1,98** | **3,7 / 10 %** | **15,7 puntos** |
| `/proc`, 1 s | 1,00 | 3,4 / 5 % | 16,0 puntos |

- Se mantiene el periodo de 0,5 s, que ahora sí se cumple, con un coste nulo.
- En las ejecuciones, la fase previa bajó de un 45–59 % de media (25–26/11) a un 34–35 % (E0 y E1a, abajo).

## 3. Conformado `linux-htb` de OVS entre switches (`conformado-ovs/`, `scripts/prueba_conformado_ovs.py`)

Conformado k = 1:1000 completo; iperf3 30 s:

| Cola (salida) | Prueba | Recibido | En tramas Ethernet | Pérdida | Descartes en la pfifo | CPU máx. |
|---|---|---|---|---|---|---|
| AA2 eth0 → D1A‑SW (1 Mbit/s) | UDP a 1,2 Mbit/s | 0,9695 Mbit/s | **0,998 Mbit/s** | 18,95 % (589) | 594 | 11 % |
| | TCP | 0,934 Mbit/s | 0,977 Mbit/s | 60 retransmisiones | 118 | 20 % |
| D1A‑SW eth5 → AA2 (1 Mbit/s, iperf3 ‑R) | UDP a 1,2 Mbit/s | 0,922 Mbit/s | 0,949 Mbit/s | 22,87 % (711) | 588 | 22 % |
| | TCP | 0,944 Mbit/s | 0,987 Mbit/s | 81 retransmisiones | 200 | 12 % |
| AA1 po1 → D1A‑SW (bond, 2 Mbit/s) | UDP a 2,4 Mbit/s | 1,939 Mbit/s | **1,995 Mbit/s** | 18,95 % (1 178) | **1 178** | 19 % |
| | TCP | 1,884 Mbit/s | 1,970 Mbit/s | 40 retransmisiones | 74 | 18 % |

**Limita a la tasa fijada.** Funciona con `datapath_type=netdev`: OVS envía por la interfaz del núcleo y pasa por su qdisc. En subida, los descartes de la pfifo explican la pérdida UDP (bond: 1 178 = 1 178).

**Pendiente:** en bajada (D1A‑SW eth5, UDP con origen en D1A‑R) hay 123 pérdidas fuera de la pfifo y el recibido baja a 0,949 Mbit/s. No se investigó; E1a usa el sentido de subida.

## 4. E0 con k = 1:1000 (`E0/P0-base-k1000/`)

Toda la instrumentación (2 `fping` a 100 paq/s, 2 capturas, vigía, verificación) y fondo T‑fondo = 30 % de 1 Mbit/s = **0,3 Mbit/s** TCP de H20 a SRV1.

**run‑01: no válida.** `iperf3 -b` escribe bloques de 128 KB, que salían en ráfagas hacia la cola de 8 paquetes de AA2 eth0: 1 418 descartes, 314 retransmisiones y 473 / 311 sondas perdidas. El fondo pasó a ir pausado (`-l 1448 --fq-rate`).

**run‑02:**

| Medida | Valor |
|---|---|
| CPU antes / ventana (media; máx.) | 34,8 % (36) / 35,3 % (56) |
| Sondas perdidas en 60 s | 0 y 0 |
| Descartes en las colas | 0 |
| RTT H20→SRV1 (mediana; p95; máx.) | **4,85; 5,86; 12,2 ms** (sin conformado, E0 25/11: 5,07–5,14; p95 7,3–7,4) |
| RTT H20→.1 (mediana; p95) | 2,24; 2,81 ms (sin conformado: 1,49–2,11) |
| Fondo TCP | **0,300 Mbit/s**, 0 retransmisiones, cwnd 14 480 B, RTT TCP 4,9 ms |

- **El RTT base no aumenta con k.** HTB es una cubeta de fichas: con `burst` ≥ 1 trama y la cola vacía, el paquete sale sin esperar. **No se emula el tiempo de serialización** a 1 Mbit/s (12 ms por trama de 1 500 B), solo la cola bajo carga. Esto corrige la previsión del reporte anterior. Es relevante para H3: el RTT₅₀ del modelo no depende de k y debe reproducirse con los filtros de retardo de §8.2.4.
- Las dos muestras con la CPU alta (100 %) caían fuera de las fases: eran la lectura inicial de contadores, 64 `docker exec`. Ya se hace antes de arrancar `vmstat`.

## 5. E1a con k = 1:1000 (`E1a/P0-carga-k1000/run-01`)

Escenario nuevo en `run_escenario.py`:
- **Carga:** durante la ventana de 60 s, UDP al 120 % de la capacidad conformada de AA2 eth0 (1,2 Mbit/s) más 2 flujos TCP, de H20 a SRV1 (puertos 5201–5203, `--json-stream`).
- **Camino:** comprobado antes de la carga: el puerto raíz de AA2 es eth0, hacia D1A‑SW eth5.
- **Vigía:** umbral subido a 563 tramas/s para no confundir la carga con un bucle. El pico fue de 384 tramas/s en el puerto de H20 y no hubo bucle.

| Medida | Valor |
|---|---|
| CPU antes / carga (media; máx.) | 34,3 % (37) / **39,1 % (79)**: por debajo del 85 % |
| UDP | ofrecido 1,200 Mbit/s, **recibido 0,820 Mbit/s, pérdida 31,45 %** (1 955 de 6 216), jitter 5,0 ms |
| TCP 1 / TCP 2: goodput | **0,0517 / 0,0174 Mbit/s** |
| TCP 1 / TCP 2: retransmisiones | 206 / 222 |
| TCP 1 / TCP 2: cwnd media (mín.–máx.) | 1 955 B (1 448–5 792) / 1 786 B (1 448–2 896) |
| TCP 1 / TCP 2: RTT TCP medio | 51,5 / 43,1 ms |
| **Descartes en la cola** AA2 eth0 | **6 527** de 29 070 + 6 527 paquetes; ninguna otra cola descartó |
| **RTT bajo carga** H20→SRV1 (mediana; p95; máx.) | antes 5,19; 6,0; 7,9 ms → carga **42,6; 56,3; 91,5 ms** |
| RTT bajo carga H20→.1 | antes 2,42 → carga 38,9 ms (p95 51,9) |
| Sondas perdidas en la carga | 2 039 (32,5 %) hacia SRV1 y 2 298 (36,6 %) hacia la .1 |

**Se cumple la hipótesis de E1a (§9.2):**
- Hay descartes en la cola de salida del uplink.
- El RTT crece unos 37 ms, del orden de la cola llena de paquetes mixtos.
- El TCP se queda con 1–4 segmentos de cwnd y ~7 % del enlace.

La suma de UDP recibido, TCP y sondas (~0,13 Mbit/s) llena el enlace de 1 Mbit/s.

## Conclusión sobre k

**Con k = 1:1000 y el vigía nuevo, E0 y E1a quedan por debajo del 85 % de CPU** en todas sus fases:
- E0: máx. 56 %.
- E1a: máx. 79 %, con 6 puntos de margen.

k = 1:1000 queda validado para E0 y E1a. Pendiente: confirmarlo en los escenarios de falla (E2/E3) con el conformado, que tienen además más capturas y la depuración de FRR.

## Pendiente o a decidir

- **Tipo de cola:** `pfifo` en paquetes, el límite equivalente propuesto, o `bfifo` en bytes, que da 100 ms exactos con cualquier mezcla de tamaños.
- **Enlaces sin conformar** (ELECCIÓN): C1–C2, Po de distribución, troncal interno Dx‑SW–Dx‑R y puertos de host.
- **Pérdidas en bajada:** las 123 pérdidas fuera de la pfifo en el sentido D1A‑SW → AA2.
- **RTT de E0:** no depende de k. RTT₅₀ y J deben salir de los filtros de enlace de §8.2.4.
- **T‑fondo:** con un flujo por host al 30 % y los 4 hosts hacia SRV1, el enlace de bajada D1B‑SW→AB1, de 1 Mbit/s, recibiría 1,2 Mbit/s y se saturaría en E0. Por eso aquí solo se usó el fondo de H20. Hay que decidir cómo se reparte T‑fondo en el bloque B.
