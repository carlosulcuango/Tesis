# Piloto del resto de la matriz en modo campaña (30/11/2026)

**Objetivo:** confirmar que todas las combinaciones de la matriz §9.4 que aún no se habían probado con `run_campana.py` corren solas y dan ejecuciones válidas antes de las campañas largas.

**Combinaciones** (n = 2 de cada una):
- E2b, E2c y E3 en P1 F‑P;
- E2b y E2c en P0 F‑S;
- E4a en P0 F‑P, con la vuelta al estado base por etapas.

**Condiciones:** las mismas que la campaña real: k = 1:1000 y fondo G/k (`--fondo-g`), sin filtros de retardo.

**Archivos:**
- campaña: `scripts/campanas/piloto-matriz.txt`;
- resumen: `scripts/resumen_campana.py` → `resumen.json`;
- salida de cada ejecución: `salida-*.log`.

El SPEC no se modificó y no se publicó ninguna release.

**Modelo:**
- arranque con `scripts/arranque_por_etapas.py` (`arranque-previo/`, `arranque-previo.log`), de 09:16 a 09:22. Ninguna etapa marcó bucle; pico de 14,0 tramas/s;
- `verificar.py`: PASS antes (`verificacion-inicial/`) y al final (`verificacion-final/`);
- modelo detenido al terminar.

## Métricas de E2c en `resumen_campana.py` (decisión del usuario, 30/11/2026)

- **Métrica principal:** el T_out de la sonda de cruce, comparable con PT. Se toma del par elegido en `cruce_de_la_falla`, así que la mediana por combinación no se parte si el par cambia entre ejecuciones.
- **Métrica complementaria:** el cambio de ruta en C1 de V‑02 (`v02.por_router.C1.t_ruta_ms`, desde t0_evidencia) y su causa. Se muestran también la detección y la FIB de D1A‑R.
- Se muestran por ejecución y, en `resumen.json` → `combinaciones.<clave>.v02_e2c_ms`, con mediana y rango.
- La resolución de ±10 ms ya está declarada.

## Ejecución

- Sesión tmux `campana`, de **09:26:22 a 10:44:48: 4 706 s (1 h 18 min 26 s)**.
- La suma de las ejecuciones es igual al total: no hay tiempo muerto entre ellas.
- Al terminar, `run_campana.py` regeneró el manifiesto: 491 capturas (1 907,3 MB). Las **69 capturas** de la campaña están dentro, ninguna falta y ninguna tiene un SHA‑256 distinto.

| Combinación | Duración por ejecución | Válidas | Repetidas |
|---|---|---|---|
| E2b P1 F‑P | 376–377 s | 2/2 | 0 |
| E2c P1 F‑P | 379–380 s | 2/2 | 0 |
| E3 P1 F‑P | 436–439 s | 2/2 | **1** (run‑01 no válida, repetida con run‑02) |
| E2b P0 F‑S | 290–291 s | 2/2 | 0 |
| E2c P0 F‑S | 293–294 s | 2/2 | 0 |
| E4a P0 F‑P | 357 s | 2/2 | 0 |
| **Total** | | **12/12** (13 ejecuciones) | **1** |

**P1 añade unos 89 s por ejecución frente a P0:**
- E2b: 377 s frente a 288 s;
- E2c: 380 s frente a 291 s;
- E3: 437 s frente a 348 s.

Ese tiempo va en aplicar el perfil y volver a P0 en los seis routers, fuera de la ventana de `meta.json`.

**Selección del par de E2c:**
- **H10→SRV1** en las 4 ejecuciones, con ida y vuelta por D1A‑R↔C1 (`vuelta_cruza = true`);
- no hizo falta ningún rearranque (`seleccion-par.json` de `E2c/P1-F-P-k1000` y `E2c/P0-F-S-k1000`).

## T_out (ms, falla / recuperación)

| Ejecución | H20→SRV1 | H20→.1 | Sonda de cruce (E2c) |
|---|---|---|---|
| E2b P1 F‑P run‑01 / 02 | 10 / 1 990 · 10 / 1 990 | 10 / 20 · 0 / 10 | |
| E2c P1 F‑P run‑01 / 02 | 0 / 0 · 0 / 0 | 0 / 0 · 0 / 0 | H10→SRV1: **30** / 0 · **20** / 0 |
| E3 P1 F‑P run‑01 (no válida) | 4 600 / 1 990 | 4 580 / 0 | |
| E3 P1 F‑P run‑02 / 03 | 3 500 / 1 980 · 3 550 / 1 970 | 3 500 / 10 · 3 550 / 610 | |
| E2b P0 F‑S run‑01 / 02 | 5 040 / 2 000 · 4 060 / 1 980 | 5 040 / 10 · 4 050 / 0 | |
| E2c P0 F‑S run‑01 / 02 | 0 / 0 · 0 / 0 | 0 / 0 · 0 / 0 | H10→SRV1: **30 960** / 0 · **30 270** / 0 |
| E4a P0 F‑P run‑10 / 11 | 0 / 56 290 · 10 / 56 530 | 0 / 30 850 · 0 / 30 050 | |

**Mediana (rango) de las ejecuciones válidas, en la falla:**

| Combinación | Sonda principal | Falla | Recuperación |
|---|---|---|---|
| E2b P1 F‑P | H20→SRV1 | 10 (10–10) | 1 990 (1 990–1 990) |
| E2c P1 F‑P | H10→SRV1 (cruce) | **25 (20–30)** | 0 (0–0) |
| E3 P1 F‑P | H20→SRV1 | 3 525 (3 500–3 550) | 1 975 (1 970–1 980) |
| E2b P0 F‑S | H20→SRV1 | 4 550 (4 060–5 040) | 1 990 (1 980–2 000) |
| E2c P0 F‑S | H10→SRV1 (cruce) | **30 615 (30 270–30 960)** | 0 (0–0) |
| E4a P0 F‑P | H20→SRV1 | 5 (0–10) | no se analiza (56 290–56 530) |

En las cuatro ejecuciones de E2c, las sondas de H20 dan 0 en la falla y en la recuperación.

**V‑02 en E2c** (métrica complementaria, ms desde t0_evidencia):

| | Cambio de ruta en C1 (causa) | D1A‑R: detección / FIB |
|---|---|---|
| P1 F‑P run‑01 | 24 (LSU de D1A‑R) | 2 (portadora) / 13 |
| P1 F‑P run‑02 | 24 (LSU de D1A‑R) | 3 (portadora) / 13 |
| P0 F‑S run‑01 | 37 330 (*dead* propio) | 37 312 (*dead*) / 37 324 |
| P0 F‑S run‑02 | 30 552 (LSU de D1A‑R) | 30 532 (*dead*) / 30 545 |

- **E2c P1 F‑P se comporta igual que P0 F‑P:**
  - D1A‑R detecta la falla por portadora y C1 cambia la ruta con el LSU de D1A‑R a +24 ms;
  - el T_out es de 20–30 ms, frente a 10–20 ms en P0, con la resolución de ±10 ms;
  - P1 no acorta el cambio de ruta, porque C1 no espera al *dead*.
- **En E2c P0 F‑S, la métrica de V‑02 no explica el T_out.**
  - En run‑01, la sonda vuelve a +31,25 s, pero OSPF no cambia la ruta hasta +37,3 s, en los dos routers. El anclaje de V‑02 está bien: desfase de 2,7 ms y logs a +37,3 s.
  - El corte termina antes por el fallo del vecino ARP de C1 en D1A‑R. Es el **hallazgo de GNS3 ya registrado el 26/11** (`../../pruebas-arp-V02/resultado.md`): en F‑S, el corte acaba con lo primero que ocurra, el fallo del ARP o el *dead*.
  - En run‑02, los dos coinciden (+30,3 s y +30,5 s).
  - En aquella prueba, el T_out de F‑S fue de 4,5 a 32 s; aquí, 30,3 y 31,0 s.
  - `net.ipv4.fib_multipath_use_neigh` vale 0 en D1A‑R y C1 (comprobado), igual que el 26/11.
  - En F‑S, el cambio de ruta de V‑02 hay que leerlo junto con el fallo del ARP: `--monitor-arp`, que es solo de diagnóstico y no está en la campaña.

## CPU máxima por fase (%)

| Combinación | Antes | Falla | Recuperación |
|---|---|---|---|
| E2b P1 F‑P | 38–39 | 66–67 | 63 |
| E2c P1 F‑P | 61–65 | 73–**76** | 71–72 |
| E3 P1 F‑P | 55–56 | 60 | 66–68 |
| E2b P0 F‑S | 54–55 | 62–63 | 60–61 |
| E2c P0 F‑S | 60–61 | 72 | 67 |
| E4a P0 F‑P | 48 | 65 | 56–57 |

Todas quedan por debajo del 85 % de R‑04. El máximo es 76 %, en la falla de E2c P1 F‑P run‑02.

## Fallos de la automatización

**No hubo ninguno.**
- Ninguna ejecución abortó.
- Ninguna `verificar.py` falló, ni antes de inyectar ni en la recuperación.
- No hubo errores ni trazas de Python en las salidas.
- No hubo rearranques.
- Los temporizadores de P1 se leyeron de vuelta y coincidieron en todas, también en E3. Allí el D1A‑R rearrancado recibe P1 en cuanto vtysh responde.

**La única repetición fue por el vigía R‑13: E3 P1 F‑P run‑01, recuperación no válida por «bucle».**
- **Datos:** una sola muestra de 0,5 s con **246,8 tramas/s en D2A‑SW eth1** (miembro del Po hacia D1A‑SW), sobre una base de 12. El exceso fue 234,8, el 117 % del umbral de 200.
  - No hay más muestras por encima: el tramo es de 0,5 s.
  - La CPU de la recuperación fue del 68 %.
  - `verificar.py` dio PASS en la recuperación.
- **Interpretación:** coincide con la reconexión de D1A‑SW por etapas (vaciado de las tablas MAC y reenvío por inundación por el Po). **No hay indicios de un bucle real.**
- El mismo puerto llegó a un exceso de 161,5 y 161,4 en run‑02 y run‑03: el 81 % del umbral. En E3 P0 (piloto del 27/11), el exceso máximo había sido de 22 en AA2 eth1.
- **E4a:** R‑13 salta en las dos (AA1 eth2, exceso de 231 y 203), igual que el 27/11. Como allí la recuperación no se analiza (`recuperacion_analizada = false`), la ejecución es válida.

**Propuesta (no aplicada):** que R‑13 use también una media móvil corta en vez de la muestra de 0,5 s, por ejemplo la de 3 s del criterio por etapas, con el umbral de 200 sobre la base.
- El pico de run‑01 da una media de 3 s de unas 50 tramas/s sobre la base. Es una estimación: 234,8 × 0,5 / 3 ≈ 39, más la base.
- El bucle real controlado del 27/11 llegó a una media de 598 a los 2,7 s.
- Si se cambia, hay que volver a validar con el bucle controlado de AA3.
- Sin el cambio, con el margen medido (81–117 % del umbral en E3 P1), cabe esperar repeticiones en E3 P1. Cada una cuesta unos 437 s.

## Estimación de la matriz completa

Con las duraciones medidas en modo campaña.

**Duración por ejecución usada (s):**
- E2b: P0 F‑P 288 · P1 F‑P 376,5 · P0 F‑S 290,5;
- E2c: P0 F‑P 291 · P1 F‑P 379,5 · P0 F‑S 293,5;
- E3: P0 F‑P 348 · P1 F‑P 437;
- E4a: P0 F‑P 357.

**Estimaciones (no medidas en modo campaña):**
- **P1 F‑S** de E2b y E2c: P0 F‑S + 89 s, unos 380 y 383 s;
- **E0 y E1a:** unos 226 y 228 s. Es la duración de `meta.json` del 26/11, más ~6 s de la campaña.

| Matriz | Ejecuciones | Sin repeticiones | Con un 7,7 % de repeticiones (1/13 en esta piloto) |
|---|---|---|---|
| §9.4 obligatoria (E0, E1a y E4a n = 5; E2b, E2c y E3 n = 10) | 115 | 38 705 s ≈ **10,8 h** | ≈ **11,6 h** |
| Todas las combinaciones con n = 10 | 130 | 42 760 s ≈ **11,9 h** | ≈ **12,8 h** |

**Hay que sumar:**
- un arranque por etapas al empezar cada campaña: unos 6 min, más la verificación;
- en E2c, si ningún par cruza en los dos sentidos, hasta 3 rearranques por combinación, de unos 6–7 min cada uno.
  - En las 9 ejecuciones de E2c del 27/11 y del 30/11, no hizo falta ninguno.

**Pendiente de probar en modo campaña:** E2b y E2c **P1 F‑S**, y E0 y E1a. No estaban en el encargo.

## A decidir (no aplicado)

1. **R‑13 en la recuperación de E3:** media móvil corta o umbral por muestra, según la propuesta anterior.
2. **E2c F‑S:** cómo se informa el T_out cuando el corte lo termina el ARP y no OSPF, que es el hallazgo del 26/11. Para comparar con PT hay que tenerlo en cuenta, porque en PT no hay suspend link y E2c se hace solo con F‑P.
