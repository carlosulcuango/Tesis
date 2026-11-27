# Campaña piloto con `run_campana.py` en tmux (27/11/2026)

Mismas condiciones que la campaña real:
- E2b, E2c y E3, con P0 y F‑P; n = 3 de cada uno;
- k = 1:1000 (conformado completo, `bfifo` de 100 ms) y fondo G/k del Tema 1 (`--fondo-g`);
- sin filtros de retardo.

Archivo de la campaña: `scripts/campanas/piloto.txt`. Resumen: `scripts/resumen_campana.py` (nuevo) → `resumen.json`.

El SPEC no se modificó y no se publicó ninguna release.

- Arranque: `scripts/arranque_por_etapas.py` (`arranque-previo/`, `arranque-previo.log`). Sin bucles; pico de 15,9 tramas/s.
- `verificar.py`: PASS antes (`verificacion-inicial/`) y al final (`verificacion-final/`).
- Modelo detenido.

## Lanzamiento en tmux y prueba de detach/reanudación

tmux 3.6 ya está instalado.
- **07:24:43:** `tmux new -d -s campana 'python3 scripts/run_campana.py scripts/campanas/piloto.txt'`.
- **07:29:** se conecta un cliente real a la sesión, con una pseudoterminal (`script -c "tmux attach -t campana"`).
- **07:44:13**, a mitad de campaña, con 4 de 9 hechas y E2c 2/3 en curso:
  - `tmux detach-client`: la sesión se queda con 0 clientes;
  - se cierra también el proceso de la terminal del cliente;
  - `run_campana.py` sigue vivo.
- **Sin cliente** terminan E2c 2/3 (07:48:46) y E2c 3/3 (07:53:35), las dos válidas.
- **07:53:46:** se reanuda con `tmux attach -t campana` (`tmux-cliente-reanudado.typescript`). El panel muestra las líneas de las dos ejecuciones hechas sin cliente, y la campaña sigue con E3.
- **08:10:59:** campaña terminada (`campana.log`): 9 ejecuciones, 9 válidas, 0 no válidas y 0 interrumpidas. Después se cerró la sesión tmux.

**La campaña sigue sola tras el detach.**

## Resultados

**Duración total: 46 min 16 s** (2 776 s). No hay tiempo muerto entre ejecuciones: la suma de las ejecuciones es igual al total.

| Combinación | Duración por ejecución | Válidas | Repetidas |
|---|---|---|---|
| E2b P0 F‑P | 287–288 s (≈ 4 min 48 s) | 3/3 | 0 |
| E2c P0 F‑P | 289–290 s (≈ 4 min 50 s) | 3/3 | 0 |
| E3 P0 F‑P | 347–349 s (≈ 5 min 48 s) | 3/3 | 0 |
| **Total** | | **9/9** | **0** |

Estimación para la campaña real, con el mismo ritmo: unas 12,5 ejecuciones por hora en E2b y E2c, y 10,3 en E3, sin contar los rearranques.

### T_out por ejecución (ms; falla / recuperación)

| Ejecución | H20→SRV1 (10.20.100.11) | H20→.1 (10.10.20.1) | Sonda de cruce |
|---|---|---|---|
| E2b run‑05 | 10 / 1 980 | 0 / 0 | |
| E2b run‑06 | 10 / 2 000 | 0 / 0 | |
| E2b run‑07 | 10 / 1 980 | 10 / 10 | |
| E2c run‑07 | 0 / 0 | 0 / 0 | H10→SRV1: 0 / 0 |
| E2c run‑08 | 0 / 0 | 0 / 0 | H10→SRV1: 0 / 0 |
| E2c run‑09 | 0 / 0 | 0 / 0 | H10→SRV1: 0 / 0 |
| E3 run‑03 | 4 240 / 1 990 | 4 220 / 10 | |
| E3 run‑04 | 5 210 / 2 020 | 5 210 / 20 | |
| E3 run‑05 | 3 570 / 2 020 | 3 550 / 10 | |

**Mediana y rango** (ms):

| Combinación | Sonda | Falla: mediana (mín.–máx.) | Recuperación: mediana (mín.–máx.) |
|---|---|---|---|
| E2b | H20→SRV1 | 10 (10–10) | 1 980 (1 980–2 000) |
| E2b | H20→.1 | 0 (0–10) | 0 (0–10) |
| E2c | H10→SRV1 (cruza D1A‑R↔C1) | 0 (0–0) | 0 (0–0) |
| E2c | H20→SRV1 / H20→.1 | 0 (0–0) | 0 (0–0) |
| E3 | H20→SRV1 | 4 240 (3 570–5 210) | 2 020 (1 990–2 020) |
| E3 | H20→.1 | 4 220 (3 550–5 210) | 10 (10–20) |

Los valores coinciden con las pruebas anteriores con k = 1:1000:
- E2b: corte de recuperación de ~2 s por RSTP al reconectar;
- E2c: D1A‑R detecta la falla por portadora y el ECMP la absorbe;
- E3: 3,7–5,6 s en la falla.

### CPU máxima por fase (%)

| Combinación | Antes | Falla | Recuperación |
|---|---|---|---|
| E2b | 39–57 | 67–68 | 59–61 |
| E2c | 61–65 | **74–77** | 74–75 |
| E3 | 56–60 | 60–61 | 71–73 |

Todas quedan por debajo del 85 % de R‑04. El máximo es 77 %, en la falla de E2c run‑08: 8 puntos de margen.

### Vigía R‑13 de la recuperación (200 tramas/s sobre la base)

**No saltó en ninguna de las 9.** Todas tienen `recuperacion_valida = true`.

La base de cada puerto es el máximo de la base previa y de los últimos 10 s de la falla. El pico es la muestra más alta que registró el vigía:

| Ejecución | Pico (puerto, tramas/s) | Base de ese puerto | Exceso |
|---|---|---|---|
| E2b run‑05 / 06 / 07 | AA1 eth2: 129,6 / 127,6 / 137,4 | 12 / 8 / 12 | **118 / 120 / 125** |
| E2c run‑07 / 08 / 09 | AB1 eth0 281,1 · AB1 eth0 283,1 · AA3 eth0 29,9 | 281 / 279 / 28 | 0 / 4 / 2 |
| E3 run‑03 / 04 / 05 | AA2 eth1: 251,2 / 242,9 / 234,4 | 229 / 228 / 234 | 22 / 15 / 0 |

- El fondo G/k no lo hace saltar: la base absorbe el tráfico de fondo (≈ 230–280 tramas/s en los puertos más cargados).
- El margen más justo está en E2b: un exceso de ~125 tramas/s, el 62 % del umbral, en AA1 eth2 al reconectar el uplink de AA2. Es el vaciado de las tablas MAC tras la reconexión.
- No hace falta proponer ningún ajuste, y no se ha cambiado nada.
- **Limitación del registro:** `meta.json` guarda la muestra pico y el primer exceso, pero no el exceso máximo sobre la base. Que no saltara garantiza que fue ≤ 200; el exceso de la tabla es el de la muestra pico.

### Manifiesto de capturas

`run_campana.py` no genera el manifiesto. Se regeneró a mano con `python3 -I scripts/manifiesto_capturas.py`, como indica su documentación.

- **Las 51 capturas de la piloto están bien:**
  - 5 por ejecución en E2b y E2c, y 7 en E3;
  - cada una está en `meta.json`, existe en `capturas/` y está en `data/raw/manifiesto_capturas.sha256`;
  - su SHA‑256 coincide (`resumen_campana.py`, y `sha256sum -c` de esas 51 líneas: OK).
- El manifiesto pasa de 343 a 402 capturas (1 231,8 MB): +59 líneas y ninguna modificada.
- Además de las 51, entran 8 capturas de `E4a/P0-F-P-k1000/run-08` y `run-09`, del 27/11, que no se habían añadido al manifiesto en el commit anterior.

## A considerar para la campaña real (no aplicado)

- **Manifiesto al final de la campaña:** que `run_campana.py` ejecute `manifiesto_capturas.py` al terminar, o que se incluya en el procedimiento de cierre. Así no se queda ninguna captura fuera, como pasó con E4a run‑08/09.
- **Exceso máximo del vigía R‑13:** registrarlo en `meta.json`, para conocer el margen real frente al umbral de 200.
