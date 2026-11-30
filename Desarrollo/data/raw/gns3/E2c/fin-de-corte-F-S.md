# E2c F‑S: evento de fin de corte por ejecución (DV‑10), 30/11/2026

**Decisión del usuario (30/11/2026):** T_out sigue siendo la métrica principal. Además, por ejecución, se informa el evento que terminó el corte de la sonda de cruce, con su instante desde la falla (t0_evidencia):
- el fallo de la resolución ARP del vecino al otro lado del enlace suspendido;
- o el cambio de ruta de OSPF tras el *dead*.

**Implementación:** `scripts/resumen_campana.py`, función `fin_de_corte_e2c`.
- Sale en el resumen de cualquier campaña con E2c F‑S.
- Para ejecuciones sueltas: `python3 scripts/resumen_campana.py --e2c-fs [--json salida] <run-dir> …`.
- Salida para las ejecuciones existentes: `fin-de-corte-F-S.json` y `fin-de-corte-F-S.txt`.

**Instantes que se comparan:**
- **Fin del corte:** recepción de la primera respuesta de la sonda de cruce tras el mayor hueco de secuencia del log de fping (`-D`).
- **OSPF:** cambio de ruta de V‑02 (`v02.por_router.<r>.t_ruta_ms`) en D1A‑R y C1. Si la vuelta también cruza la falla, se toma el mayor de los dos, porque las dos direcciones tienen que volver.
- **ARP de C1 (vuelta):** desde la captura de C1 eth1, el lado de C1 del enlace. Con *suspend link*, lo que C1 envía se sigue capturando.
  - Se toma la primera ráfaga, tras la falla, de al menos 3 sondas `who-has 10.255.0.6 tell 10.255.0.5` sin respuesta.
  - El vecino falla 1 s después de la última sonda: `retrans_time` de 1 000 ms, medido el 26/11.
- **ARP de D1A‑R (ida):** solo hay dato si la ejecución tuvo `--monitor-arp` (26/11), con 0,5 s de resolución. No hay captura del lado de D1A‑R.

**Evento:** el candidato más cercano al fin del corte.

## Resultado

| Ejecución | T_out (ms) | 1.ª respuesta | Evento de fin de corte | Instante | Otros instantes |
|---|---|---|---|---|---|
| P0‑F‑S run‑01 (26/11) | 20 280 | — | no determinado: sin V‑02 y sin sondas ARP de C1 antes del fin; falta el ARP de D1A‑R | — | El 26/11 se infirió ARP |
| P0‑F‑S run‑02 (26/11) | 32 110 | +32,418 s | **OSPF *dead*** | +32,420 s | ARP de D1A‑R: REACHABLE durante toda la falla |
| P0‑F‑S run‑03 (26/11) | 19 040 | +19,228 s | **ARP de D1A‑R (ida)**, cambio de camino | +19,217 s | OSPF +32,654 s |
| P0‑F‑S run‑04 (26/11) | 4 540 | +4,599 s | **ARP de D1A‑R (ida)** | +4,617 s | OSPF +32,609 s |
| P0‑F‑S‑k1000 run‑01 (piloto‑matriz) | 30 960 | +31,251 s | **ARP de C1 (vuelta)** | +31,218 s (sondas a +28,170, +29,194 y +30,218 s) | OSPF +37,330 s |
| P0‑F‑S‑k1000 run‑02 (piloto‑matriz) | 30 270 | +30,557 s | **OSPF *dead*** | +30,552 s | ARP de C1 +35,385 s |
| P1‑F‑S run‑01 (26/11) | 2 990 | — | no determinado (sin V‑02) | — | Con P1, el *dead* es de 4 s |
| P1‑F‑S run‑02 (26/11) | 3 850 | — | no determinado (sin V‑02) | — | ídem |

**Cuando se determina, el evento queda a 2–33 ms de la primera respuesta.** En las ejecuciones con ARP, OSPF llega 6–28 s más tarde.

**Ejecuciones nuevas.** Las de la campaña llevan V‑02 y la captura de C1 eth1, así que el evento queda determinado siempre que:
- el fin lo marque OSPF;
- o lo marque el ARP de C1.

Si el corte lo termina antes el ARP de D1A‑R (ida), no hay medida de ese evento. En ese caso, ningún candidato queda cerca de la primera respuesta, y el evento se marca como «no determinado (ningún evento medido a ±200 ms del fin; probable ARP de D1A‑R)» en vez de atribuirlo al más cercano (`E2C_TOLERANCIA_MS`). Para medirlo, la ejecución tendría que llevar `--monitor-arp` o una captura en D1A‑R eth1.
