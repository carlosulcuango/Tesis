# Piloto de las combinaciones que faltaban en modo campaña (30/11/2026)

**Combinaciones:** E2b P1 F‑S, E2c P1 F‑S, E0 y E1a, con n = 1.

**Condiciones:** las de la campaña real: k = 1:1000 y fondo G/k, sin filtros de retardo.

**Archivos:** campaña en `scripts/campanas/piloto-resto.txt`; resumen en `resumen.json` (`scripts/resumen_campana.py`).

**Novedad:** es la primera campaña con R‑13 por media móvil de 3 s (`../../r13-media-movil/`).

**Modelo:**
- arrancado por etapas para la validación de R‑13 (`../../r13-media-movil/arranque/`);
- `verificar.py`: PASS antes de lanzar y en cada ejecución.

El SPEC no se modificó.

## Resultado

En tmux, de 13:05:50 a 13:26:05: **1 215 s, 4 de 4 válidas, ninguna repetida** y sin fallos de la automatización. Al terminar, el manifiesto se regeneró: 540 capturas (2 072,5 MB), con las 14 de la campaña dentro y el SHA‑256 correcto.

| Combinación | Duración real | Estimada antes | T_out en la falla (ms) | T_out en la recuperación (ms) | CPU máx. antes / falla o ventana / recup. | R‑13 |
|---|---|---|---|---|---|---|
| E2b P1 F‑S | **379 s** | 380 s | H20→SRV1 4 770 · H20→.1 4 760 | 2 000 · 10 | 56 / 65 / 63 % | No salta; exceso máx. de la media 94,6 (AA1 eth2) |
| E2c P1 F‑S | **382 s** | 383 s | **H10→SRV1 (cruce) 3 360** · H20: 0 / 0 | 0 | 59 / 71 / 69 % | No salta; exceso de la media 0,0 |
| E0 P0 | **226 s** | 226 s | Sin falla: ventana de 60 s | — | 54 / 42 (ventana) | — (vigía de ventana por muestra: exceso máx. de 2,0) |
| E1a P0 | **228 s** | 228 s | Sin falla: carga de 60 s | — | 39 / 60 (carga) | — (vigía de carga: exceso máx. de 169,4 en AA2 eth2, umbral de E1a ampliado) |

**E2c P1 F‑S:**
- par H10→SRV1, con ida y vuelta por la falla;
- V‑02: D1A‑R detecta por *dead* a +3 365 ms, con la FIB a +3 379, y C1 cambia la ruta con el LSU de D1A‑R a +3 383 ms;
- **evento de fin de corte (DV‑10): OSPF *dead*** a +3,383 s, con la primera respuesta a +3,393 s. Con P1 (*dead* de 4 s), OSPF termina el corte antes de que C1 llegue a sondear el ARP.

**E2b P1 F‑S:** 4,8 s de corte, en línea con P0 F‑S (4,1–5,0 s). En E2b, el corte depende de RSTP, que es igual en P0 y P1.

## Matriz completa: estimación corregida

Todas las combinaciones están medidas ya en modo campaña.

**Duración por ejecución (s):**

| Escenario | P0 F‑P | P1 F‑P | P0 F‑S | P1 F‑S |
|---|---|---|---|---|
| E2b | 288 | 376,5 | 290,5 | **379** |
| E2c | 291 | 379,5 | 293,5 | **382** |
| E3 | 348 | 437 | — | — |
| E4a | 357 | — | — | — |
| E0 | **226** | — | — | — |
| E1a | **228** | — | — | — |

**Repeticiones:** 1 de 17 ejecuciones de campaña, la de E3 P1 run‑01 del 30/11. Con R‑13 por media móvil esa ejecución habría pasado, así que en las pilotos medidas quedan 0 de 17.

| Matriz | Ejecuciones | Sin repeticiones | Con 1 repetición cada 17 |
|---|---|---|---|
| §9.4 obligatoria (E0, E1a y E4a n = 5; E2b, E2c y E3 n = 10) | 115 | 38 705 s ≈ **10,8 h** | ≈ **11,4 h** |
| Todas las combinaciones con n = 10 | 130 | 42 760 s ≈ **11,9 h** | ≈ **12,6 h** |

**Hay que sumar:**
- un arranque por etapas al empezar cada campaña: unos 6 min, más la verificación;
- en E2c, hasta 3 rearranques por combinación si ningún par cruza en los dos sentidos. En las 10 ejecuciones de E2c de las pilotos no hizo falta ninguno.

La estimación anterior era de 11,6 h para la obligatoria y 12,8 h con n = 10, con un 7,7 % de repeticiones. Las duraciones de las combinaciones nuevas coinciden con las estimadas (±1 s). El cambio sale solo del menor número de repeticiones.
