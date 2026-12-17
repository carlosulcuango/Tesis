# Repeticiones de control con el modelo del 15/12 y el goodput de la versión 2 del Tema 1 (17/12/2026)

**Motivo:** quinta revisión del tutor, punto 3. **No es la campaña definitiva.**

**Condiciones:**
- modelo del 15/12/2026 (`889e398`: ref‑bw 1000, costes OSPF 1 en los /30 y 10 en eth0.X); repositorio en `3222544`;
- fondo G/k de la versión 2 del Tema 1: `FONDO_G` = 0,108 Mbit/s de bajada y 0,075 de subida por host (antes 0,13 y 0,09);
- k = 1:1000, sin filtros de retardo.

**Archivos:**
- campaña: `scripts/campanas/control-2026-12-17.txt` (E0 P0, E2b P0 F‑P, E2c P0 F‑P y E3 P0 F‑P; n = 3);
- resumen: `resumen.json` (`scripts/resumen_campana.py`).

El SPEC, `docs/` y el capítulo no se modificaron.

**Modelo:**
- arranque: `scripts/arranque_por_etapas.py` (`arranque-previo/`, `arranque-previo.log`). OSPF Full 18/18, sin bucles; vigilante: pico de 11,0 tramas/s, no disparado;
- `verificar.py`: PASS (código 0) antes (`verificacion-inicial/`) y después de la campaña (`verificacion-final/`);
- al terminar, el modelo y el servidor GNS3 se detuvieron.

## Ejecución

En tmux, de **08:37:56 a 09:35:40**: **3 464 s (57,7 min), 12 de 12 válidas, 0 no válidas, 0 interrumpidas, 0 repetidas.**

Manifiesto regenerado a las 09:35:56: 597 capturas (2 454,1 MB). Las 57 capturas de la campaña están dentro, con el SHA‑256 correcto.

| Hora de fin (`campana.log`) | Ejecución | Duración | Válida | CPU máx. |
|---|---|---|---|---|
| 08:41:42 | E0/P0-base-k1000/run-06 | 226 s | Sí | 63 % |
| 08:45:28 | E0/P0-base-k1000/run-07 | 226 s | Sí | 64 % |
| 08:49:15 | E0/P0-base-k1000/run-08 | 227 s | Sí | 65 % |
| 08:54:03 | E2b/P0-F-P-k1000/run-08 | 288 s | Sí | 65 % |
| 08:58:51 | E2b/P0-F-P-k1000/run-09 | 288 s | Sí | 64 % |
| 09:03:40 | E2b/P0-F-P-k1000/run-10 | 289 s | Sí | 65 % |
| 09:08:31 | E2c/P0-F-P-k1000/run-17 | 291 s | Sí | 77 % |
| 09:13:23 | E2c/P0-F-P-k1000/run-18 | 292 s | Sí | 76 % |
| 09:18:14 | E2c/P0-F-P-k1000/run-19 | 291 s | Sí | 73 % |
| 09:24:03 | E3/P0-F-P-k1000/run-06 | 349 s | Sí | 73 % |
| 09:29:51 | E3/P0-F-P-k1000/run-07 | 348 s | Sí | 71 % |
| 09:35:40 | E3/P0-F-P-k1000/run-08 | 349 s | Sí | 72 % |

**Por combinación:**

| Combinación | Válidas / no válidas | Duración (mediana, rango) | CPU máx. |
|---|---|---|---|
| E0 P0 | 3 / 0 | 226 s (226–227) | 65 % |
| E2b P0 F‑P | 3 / 0 | 288 s (288–289) | 65 % |
| E2c P0 F‑P | 3 / 0 | 291 s (291–292) | 77 % |
| E3 P0 F‑P | 3 / 0 | 349 s (348–349) | 73 % |

La CPU no pasó del 85 % en ninguna ejecución.

## Tiempos de convergencia (T_out, ms)

**Comparación pedida:** en las pilotos del 30/11 (`piloto-matriz` y `piloto-resto`) solo hay la misma combinación para E0 (`piloto-resto`, run‑05), que no tiene falla. E2b, E2c y E3 en P0 F‑P no se ejecutaron en esas dos campañas, así que **no hay comparación del 30/11 para ellas**.

**Referencia adicional:** la piloto del 27/11 (`campanas/piloto/`) sí tiene E2b, E2c y E3 en P0 F‑P con n = 3. Sus condiciones eran distintas: costes OSPF anteriores al 15/12 y fondo G/k de la versión 1 (0,13/0,09). Sus valores van en la última columna.

### E2b P0 F‑P (sonda H20)

| Ejecución | H20→SRV1, falla | H20→SRV1, recuperación | H20→.1, falla | H20→.1, recuperación |
|---|---|---|---|---|
| run‑08 | 10 | 1 990 | 10 | 0 |
| run‑09 | 20 | 1 990 | 20 | 0 |
| run‑10 | 10 | 1 990 | 10 | 0 |
| **Mediana (rango)** | **10 (10–20)** | **1 990 (1 990–1 990)** | **10 (10–20)** | **0 (0–0)** |
| Piloto del 27/11 (otras condiciones) | 10 (10–10) | 1 980 (1 980–2 000) | 0 (0–10) | 0 (0–10) |

### E2c P0 F‑P (sonda de cruce H10→SRV1; la vuelta también cruza la falla)

| Ejecución | T_out de la sonda de cruce, falla (principal) | T_out, recuperación | C1 cambia la ruta (V‑02) | D1A‑R detección / FIB (V‑02) | H20 (no cruza): falla / recuperación |
|---|---|---|---|---|---|
| run‑17 | 20 | 0 | 19 | 1 / 11 | 0 / 0 |
| run‑18 | 10 | 0 | 22 | 4 / 14 | 0 / 0 |
| run‑19 | 10 | 0 | 21 | 3 / 14 | 0 / 0 |
| **Mediana (rango)** | **10 (10–20)** | **0 (0–0)** | **21 (19–22)** | **3 (1–4) / 14 (11–14)** | 0 / 0 |
| Piloto del 27/11 (otras condiciones) | 0 (0–0); ese día no se comprobaba si la sonda cruzaba la falla (`t_out_cruce_falla_ms` vacío) | 0 (0–0) | 28 (23–33) | 1 (1–9) / 12 (12–19) | 0 / 0 |

### E3 P0 F‑P (sonda H20)

| Ejecución | H20→SRV1, falla | H20→SRV1, recuperación | H20→.1, falla | H20→.1, recuperación |
|---|---|---|---|---|
| run‑06 | 4 610 | 1 970 | 4 600 | 10 |
| run‑07 | 4 150 | 2 030 | 4 140 | 120 |
| run‑08 | 4 210 | 1 990 | 4 180 | 20 |
| **Mediana (rango)** | **4 210 (4 150–4 610)** | **1 990 (1 970–2 030)** | **4 180 (4 140–4 600)** | **20 (10–120)** |
| Piloto del 27/11 (otras condiciones) | 4 240 (3 570–5 210) | 2 020 (1 990–2 020) | 4 220 (3 550–5 210) | 10 (10–20) |

**Vigía de la recuperación (R‑13, media de 3 s):** no saltó en ninguna ejecución. Exceso máximo de la media:
- E2b: 94,6 / 94,6 / 96,3;
- E2c: 0,0 en las tres;
- E3: 132,1 / 141,4 / 136,6;

frente a un umbral de 200.

## E0: RTT, J, pérdida y carga de fondo

Sonda fping H20, 100 pps, en la ventana de 60 s (unas 5 957 respuestas por destino). J se da con los tres estimadores que guarda `meta.json`. Pérdida: `ventana_base.tasa_perdida_%`.

| Ejecución | RTT₅₀ H20→SRV1 (ms) | J IPDV (media de \|ΔRTT\|) | J RFC 3550 | Desv. típica | Pérdida H20→SRV1 / H20→.1 | RTT₅₀ H20→.1 (ms) | Fondo: goodput total (objetivo) | Retransmisiones |
|---|---|---|---|---|---|---|---|---|
| run‑06 | 5,91 | 3,484 | 3,476 | 4,498 | 0 % / 0 % | 1,72 | 0,7318 (0,732) Mbit/s | 0 |
| run‑07 | 5,205 | 1,492 | 1,490 | 1,997 | 0 % / 0 % | 1,71 | 0,7318 (0,732) Mbit/s | 0 |
| run‑08 | 5,27 | 0,533 | 0,532 | 0,666 | 0 % / 0 % | 1,70 | 0,7324 (0,732) Mbit/s | 0 |
| **Mediana (rango)** | **5,27 (5,205–5,91)** | **1,492 (0,533–3,484)** | **1,490 (0,532–3,476)** | **1,997 (0,666–4,498)** | **0 %** | **1,71 (1,70–1,72)** | — | 0 |
| `piloto-resto` run‑05 (30/11; fondo v1, 0,88 Mbit/s) | 4,85 | 2,705 | 2,699 | 3,543 | 0 % / 0 % | 1,34 | 0,88 (0,88) Mbit/s | 0 |

**Carga de fondo:** se sostuvo **sin pérdida** en las tres ejecuciones. Cada host logró 0,075–0,0751 Mbit/s de subida y 0,1081 de bajada, frente a un objetivo de 0,075 y 0,108, con 0 retransmisiones TCP. La pérdida de la sonda fue del 0 % hacia SRV1 y hacia la puerta de enlace.

**Variabilidad entre ejecuciones:**
- J varía mucho de una ejecución a otra: de 0,53 a 3,48 ms con IPDV.
- RTT₅₀ también varía (5,2–5,9 ms), aunque mucho menos.
- Con n = 3 no se puede atribuir la causa con los archivos de esta campaña.

## Avisos

- **Vigilante, bucles y rearranques:** ninguno.
  - Los logs de las 12 ejecuciones no tienen avisos, errores, bucles ni rearranques.
  - `bucle_en_restauracion` = false en todas.
  - En E2c todas las ejecuciones fueron el intento 1, sin rearranques del modelo.
- **Vigía de la ventana de E0** (por muestra): exceso máximo de 4,0 / 6,0 / 2,0 tramas/s.
