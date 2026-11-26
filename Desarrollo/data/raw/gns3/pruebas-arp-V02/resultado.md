# ARP en E2c P0 F‑S (n = 3) y V‑02: anclaje y T_det (26/11/2026)

Son pruebas del script, no una campaña. El SPEC no se modificó.

Decisión del usuario (26/11/2026): el efecto del ARP en E2c P0 F‑S se registra como **hallazgo de GNS3**. El modelo no se cambia.

- Arranque: `scripts/arranque_por_etapas.py` (`arranque/`, `arranque.log`). Sin bucles; pico de 10,4 tramas/s.
- `verificar.py`: PASS antes (`verificacion-inicial/`) y al final (`verificacion-final/`).
- Temporizadores en P0 al final, sin discrepancias (`temporizadores-final/`).
- Al terminar, la depuración quedó desactivada y el log de los cuatro routers del bloque A y del núcleo volvió a `informational` (`depuracion-desactivada.txt`).
- Modelo detenido.
- Ejecuciones: `E2c/P0-F-S/run-02`, `run-03` y `run-04`, con `--monitor-arp` (`E2c-P0-F-S.log`). `run-01` es la del 26/11 por la mañana, sin monitor ni V‑02 (`../pruebas-FS-routers/`).

## Qué se añadió

**`scripts/monitor_arp.py` (`--monitor-arp`).** Dentro de D1A‑R, cada 0,5 s, se leen:
- `ip -s neigh show dev eth1`: estado del vecino 10.255.0.5 (C1);
- `ip nexthop show`;
- `ip route get 10.20.100.11 from 10.10.10.11 iif eth0.10`: el siguiente salto que el núcleo elige para la sonda H10→SRV1.

Se guardan todas las lecturas en `monitor-arp.json` y el resumen en `meta.json` → `monitor_arp`: cambios, fin del corte, fallo del vecino y cambio de camino, en ms respecto de t0_evidencia. La resolución es de 0,5 s (1,98 lecturas/s).

**`scripts/v02_anclaje.py` (V‑02, §10.2).** En los escenarios con la clave `v02` (E2c y E3) se activa en los routers vivos `debug ospf event`, `debug ospf nsm`, `debug ospf packet ls-update send` y `debug zebra rib`, con el log en `debugging` y la precisión en ms que ya fija `frr.conf`.
- **Ventana:** se activa justo antes de inyectar y se desactiva al final de los 60 s de falla. También se desactiva si la ejecución aborta.
- **Logs:** el log de la ventana queda en `frr/<router>.log`, en UTC.
- **Formatos:** se comprobaron antes con una interfaz *dummy* pasiva (`prueba-formato-debug-*.log`).
- **Anclaje:** primer LSU enviado tras t₀ por router e interfaz en el log (`listcount = N, [ethX:IP]dst`), frente al primer LSU con esa IP de origen en las capturas. Desfase = t_captura − t_log. Va en `meta.json` → `anclaje` y en `v02.json`.
- **Descomposición, por router:**
  - **T_det** = t(`NSM[…]: Full (InactivityTimer)` del vecino del otro lado) − t0_evidencia.
  - **T_spf** = t(siguiente `SPF Processing Time`) − t(detección).
  - **t_ruta:** primera línea de zebra del prefijo tras t₀.
  - **T_fib** solo cuando la ruta cambia tras la detección del propio router (§10.1). Si cambia antes, la provocó el LSU de otro router, y se registra como `ruta_por`.

  Todo va en `meta.json` → `v02` y en `v02.json`. El análisis de `run-02` se rehízo con los mismos datos al añadir `t_ruta` (`v02.reanalisis`).

## Resultados de E2c P0 F‑S (ms respecto de t0_evidencia)

| Run | T_out H10→SRV1 | Fin del corte | Vecino ARP de C1 en D1A‑R | Cambio de camino (monitor) | T_det OSPF D1A‑R / C1 | T_fib D1A‑R | Termina el corte |
|---|---|---|---|---|---|---|---|
| 01 (sin monitor) | 20 280 | +20 480 | — | +20 480 (captura) | ≈ +39 000 (primer LSU en la captura) | — | ARP (inferido) |
| **02** | **32 110** | +32 418 | REACHABLE durante toda la falla | +32 831 | **32 400** / 34 910 | 32 413 | **OSPF** (T_fib − fin = −5 ms) |
| **03** | **19 040** | +19 228 | DELAY +11 127 → PROBE +16 182 → FAILED (entre +19 217 y +19 723) | +19 217 | 32 633 / 32 695 | 32 646 | **ARP** (+11 ms respecto del cambio) |
| **04** | **4 540** | +4 599 | DELAY −3 476 → PROBE +1 584 → FAILED +4 617 | +4 617 | 32 589 / 32 643 | 32 602 | **ARP** (+18 ms) |

**Rango con n = 3 (run‑02 a 04): de 4 540 a 32 110 ms.** Con run‑01, n = 4: 4 540 / 19 040 / 20 280 / 32 110 ms.

- Las sondas de H20 no pierden nada en ninguna ejecución, y la recuperación no corta.
- CPU máxima en la falla: 73–77 %, con la depuración activa. En la recuperación: 71–73 %.
- Todas las recuperaciones son válidas y sin bucles.

**Confirmación.** El fin del corte coincide con el fallo del ARP cuando el ARP falla antes del *dead*:
- En **run‑03 y run‑04**, el núcleo de D1A‑R pasa a elegir eth2 (C2) en la misma lectura en que el vecino 10.255.0.5 sale de PROBE hacia FAILED. La diferencia con el fin del corte es de 11 y 18 ms, por debajo de la resolución de 0,5 s del monitor. La detección OSPF llega más de 13 s después.
- En **run‑02**, el vecino seguía REACHABLE, porque se había confirmado a −5,6 s y su *reachable time* es aleatorio, de 15 a 45 s. Ahí el corte lo termina OSPF: la ruta nueva de D1A‑R entra a +32 413 ms y el corte acaba a +32 418 ms.

La cadena del ARP cuadra con los parámetros leídos en D1A‑R (`../pruebas-FS-routers/D1A-R-nexthop-y-vecinos.txt`). En run‑04: STALE → DELAY (5 s) → PROBE → 3 sondas de 1 s → FAILED, de +1 584 a +4 617 ms. Mientras tanto, el grupo de nexthops (`id 64 group 62/63`) no cambia en `ip nexthop show`: el núcleo descarta el miembro al elegir camino, no lo quita del grupo. **El T_out de P0 F‑S en enlaces entre routers es, por tanto, el mínimo entre el fallo del ARP (aleatorio) y el *dead* de OSPF.**

## V‑02

**Anclaje** (desfase t_captura − t_log del primer LSU tras t₀; 7 pares por ejecución):

| Run | Mediana | Mín. | Máx. |
|---|---|---|---|
| 02 | 3,58 | 2,87 | 3,75 |
| 03 | 2,94 | 2,70 | 4,28 |
| 04 | 3,30 | 0,79 | 3,85 |

- La captura siempre va por detrás del log, unos 3 ms. Los contenedores comparten el reloj de la computadora, así que no es un desfase de relojes. Es lo que tarda `ospfd` desde que registra la cola de envío (`listcount`) hasta que el paquete sale (el envío es otro evento), más el truncado del log al ms.
- Es menor que la resolución de 10 ms de la sonda, así que se considera despreciable. Se registra por ejecución en `meta.json` → `anclaje.desfase_ms` y no se aplica.

**T_det** (detección OSPF, aparte de T_out):
- D1A‑R detecta primero en las tres ejecuciones: 32 400, 32 633 y 32 589 ms.
- C1 detecta entre 54 y 2 510 ms después. Su ruta hacia 10.10.10.0/24 cambia antes de su propia detección, por el LSU de D1A‑R (`ruta_por`).
- T_spf es de 2–3 ms en D1A‑R (3–9 ms en C1), y T_fib = T_det + 13 ms en D1A‑R.
- Los tres T_det caen en 32,4–32,6 s, dentro de la ventana de 30–40 s del *dead*. Que coincidan tanto se debe probablemente a que la cadencia de las ejecuciones encaja con la fase del hello de 10 s; no se buscó la causa.

## Pendiente

- Repetir V‑02 en E3 (C1 y C2 frente a D1A‑R detenido): está implementado y sin probar.
- `analysis/` debe tomar T_det, T_spf y T_fib de `meta.json` → `v02` para `resultados.csv`.
