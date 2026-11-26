# D‑06: bfifo, conformado completo, T‑fondo repartido y confirmación de k en E2b, E2c y E3 (26/11/2026)

Decisiones del usuario (26/11/2026):
1. Cola `bfifo` de 100 ms en bytes.
2. Conformar también C1–C2 y los Po entre distribuciones a 10 Mbit/s.
3. T‑fondo repartido, con el total como mucho al 30 % del enlace más cargado.
4. Investigar las 123 pérdidas en bajada.
5. Confirmar k en E2b, E2c y E3.

El SPEC no se modificó.

- Arranque: `scripts/arranque_por_etapas.py` (`arranque/`, `arranque.log`). Sin bucles; pico de 10,0 tramas/s.
- `verificar.py`: PASS antes (`verificacion-inicial/`) y al final (`verificacion-final/`).
- Al terminar no quedaba HTB en ninguno de los 38 extremos.
- Modelo detenido.

## 1 y 2. Conformado completo (`scripts/conformado.py`)

**Cola `bfifo`:** límite = C · 100 ms / 8. Lectura de vuelta, todo correcto (`conformado-aplicar.json`):

| Nivel | Extremos | C | `bfifo` |
|---|---|---|---|
| Acceso‑distribución (uplinks AAx/AB1 ↔ Dx‑SW) | 14 | 1 Mbit/s | 12 500 B |
| Acceso‑distribución, bond AA1 po1 ↔ D1A‑SW po2 | 2 | 2 Mbit/s | 25 000 B |
| Distribución‑núcleo (Dx‑R ↔ C1/C2) | 16 | 10 Mbit/s | 125 000 B |
| **Núcleo‑núcleo** (C1 eth0 ↔ C2 eth0) | 2 | 10 Mbit/s | 125 000 B |
| **Distribución‑distribución** (Po D1x‑SW po1 ↔ D2x‑SW po1, el Po entero) | 4 | 10 Mbit/s | 125 000 B |

- Son 38 extremos: los dos sentidos de cada enlace.
- **Mecanismo:** en OVS, cola `linux-htb` de una clase con la `bfifo` como hoja 1:1; en FRR, `tc` HTB 1:10 con la `bfifo`.
- **E3:** al rearrancar D1A‑R y D1A‑SW se pierde su conformado. `restaurar_nodos` lo vuelve a aplicar a esos nodos antes de reconectar sus enlaces. En `E3/P0-F-P-k1000/run-01` se reaplicó correctamente en los dos (`restauracion.detalle.conformado_reaplicado`).

**SUPUESTO (decisión del usuario, 26/11/2026):** quedan sin conformar el **troncal interno Dx‑SW–Dx‑R**, que es el interior de un mismo nodo de distribución, y los **puertos de host**.

## 3. T‑fondo (`run_escenario.py --fondo`)

- **Regla:** el total es el 30 % del enlace más cargado por el fondo. Todos los flujos van al bloque B, así que es la bajada a AB1: 1 Gbit/s / k = 1 Mbit/s. **Total: 0,3 Mbit/s.**
- **Reparto:** a partes iguales entre H10, H20, H30 y H40, **0,075 Mbit/s cada uno**, hacia **SRV2** (puertos 5300–5303). SRV1 queda para las sondas y para la carga de E1a.
- **Forma:** iperf3 TCP pausado (`-l 1448 --fq-rate`) con `--json-stream`.
- `--fondo-mbps X` fija el total a mano. `meta.json` → `fondo` lo registra por host y en total.
- **PROVISIONAL:** se reemplazará por G_mod = G/k por host cuando lleguen los datos del Tema 1 (§8.1, §8.2.2, D‑10, D‑12).
- **Medido:** goodput de 0,0751 Mbit/s por host (0,3004 en total) en las tres ejecuciones. Retransmisiones: 0 en E2b y E2c; 56 en E3, por los flujos que cortó la falla.

## 4. Las 123 pérdidas fuera de la cola en bajada (D1A‑SW→AA2): no se reproducen

`scripts/investiga_bajada.py`:
- Conformado completo y UDP de iperf3 `-R` a 1,2 Mbit/s desde D1A‑R hasta H20.
- Instantánea de contadores en cada salto, antes y después: `tc -s`, `ip -s -s link`, `ovs-ofctl dump-ports` y `/proc/net/snmp` Udp en D1A‑R, D1A‑SW, AA2 y H20.

| Intento | Cola de D1A‑SW eth5 | Duración | Perdidos (iperf3) | Descartes en la cola | Pérdidas en otros saltos |
|---|---|---|---|---|---|
| `bajada/` | `bfifo` 12 500 B | 20 s | 392 de 2 073 | 395 | 0 |
| `bajada-pfifo-1/` | `pfifo` 8 (la de la prueba original) | 20 s | 385 de 2 073 | 410 | 0 |
| `bajada-pfifo-2/` | `pfifo` 8 | 20 s | 385 de 2 073 | 408 | 0 |
| `bajada-pfifo-30s/` | `pfifo` 8 | 30 s (como la original) | 585 de 3 109 | 575 | 0 |

- En ningún intento hay descartes ni errores en D1A‑R (`fq_codel` de eth0, interfaces), en los puertos OVS (rx/tx drop), en las interfaces de D1A‑SW y AA2, ni en la recepción de H20 (`RcvbufErrors` = 0).
- Toda la pérdida la explica la cola conformada, con ±10–25 paquetes de diferencia. La cola descarta también tramas que no son de iperf3, y la cuenta de iperf3 incluye los paquetes del final.
- El exceso de 123 de `conformado-ovs/` no se reproduce. Ocurrió justo después de las dos pruebas de subida y no hay contadores de aquella vez.
- **Conclusión:** transitorio no reproducible en 4 intentos; se cierra con unos 5 minutos de los 20 de presupuesto. Las ejecuciones con `--k` registran los descartes de cada cola (`conformado.descartes_en_la_ejecucion`), así que una pérdida fuera de las colas se detectaría como diferencia entre las sondas perdidas y los descartes.

## 5. Confirmación de k: E2b, E2c y E3 (P0, F‑P, n = 1, conformado completo y T‑fondo)

**Condiciones distintas de la referencia.** Las ejecuciones de referencia (25–26/11) se hicieron sin conformado, sin fondo y con el vigía antiguo. Las de ahora, con conformado completo (38 extremos), T‑fondo de 0,3 Mbit/s y el vigía nuevo. En E2c y E3, además, con la depuración de FRR (V‑02).

**CPU por fase** (media / máx., %):

| Escenario | Antes | Falla | Recuperación | Referencia sin conformado (antes / falla / recuperación, máx.) |
|---|---|---|---|---|
| E2b k1000 | 36,5 / 39 | 36,1 / 59 | 36,8 / 60 | P0 run‑01/02: máx. global 59–60 (sin fases); P1 run‑02: 51 / 66 / 64 |
| E2c k1000 | 44,6 / 67 | 42,5 / **79** | 42,1 / 72 | P0 run‑02: 63 / 76 / 76 |
| E3 k1000 | 36,8 / 54 | 33,6 / 60 | 36,7 / 73 | P0 run‑03: 48 / 63 / 84; run‑01/02: máx. global 88–90 |

**Todas las fases quedan por debajo del 85 %**, con el conformado, el fondo y toda la instrumentación. El máximo es del 79 %, en la falla de E2c, que lleva tres sondas y la depuración de FRR. Las tres recuperaciones son válidas, sin bucles ni discrepancias de temporizadores.

**Tiempos** (T_out en ms):

| Escenario | Sonda | Falla k1000 | Recuperación k1000 | Sin conformado (falla / recuperación) |
|---|---|---|---|---|
| E2b | H20→SRV1 | **10** | **1 980** | 10 / 1 990 (run‑01 y 02) |
| | H20→.1 | 0 | 10 | 0–10 / 0–10 |
| E2c | H10→SRV1 (cruza la falla) | **0** | **0** | 0 / 0 (run‑02) |
| | H20→SRV1 y →.1 | 0 | 0 | 0 / 0 |
| E3 | H20→SRV1 | **3 970** | **2 010** | 3 680 / 5 060 / 4 220 y 990 / 980 / 1 980 (run‑01/02/03) |
| | H20→.1 | 3 970 | 310 | 3 670–5 040 / 30–50 |

**Los tiempos no cambian con el conformado:**
- E2b repite el corte de 10 ms y el de 1,99 s en la recuperación.
- E2c sigue en 0 ms.
- E3 queda dentro del rango anterior.
- Ninguna cola descartó paquetes en las tres ejecuciones: el fondo (0,3 Mbit/s) y las sondas no llenan ningún enlace.

El RTT de la sonda antes de la falla fue de 4,5–6,2 ms hacia SRV1 y de 1,6–1,9 ms hacia la .1.

**V‑02:**
- **E2c F‑P:**
  - C1 detecta por *dead* a 34 492 ms, pero su ruta cambia a +35 ms por el LSU de D1A‑R.
  - D1A‑R detecta la caída por la portadora local, al instante, y V‑02 no lo registra: solo reconoce `InactivityTimer` (pendiente).
  - Anclaje: 4,84 ms (7 pares).
- **E3:**
  - C1 detecta a 31 774 ms (T_fib 31 789) y C2, a 34 106 ms.
  - Sin anclaje: en las capturas de E3 no aparece ningún LSU de un router vivo. C1 eth1 va hacia D1A‑R, que está detenido.
- La latencia de la orden fue de 49–50 ms (F‑P) y de 177 ms (*stop* de E3).

## Pendiente

- **V‑02 en F‑P:** reconocer la detección por portadora (caída de interfaz en el log de `ospfd`/`zebra`).
- **Anclaje en E3:** añadir una captura en una interfaz de C1 o C2 hacia un router vivo.
- **T‑fondo:** reemplazar por G/k por host con los datos del Tema 1.
