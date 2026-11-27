# E2c con la sonda que cruza la falla en ida y vuelta, manifiesto al interrumpir y al relanzar (27/11/2026)

El SPEC no se modificó y no se publicó ninguna release. OSPF en point-to-point (EL‑02).

- Arranque: `scripts/arranque_por_etapas.py` (`arranque/`, `arranque.log`). Sin bucles; pico de 11,9 tramas/s.
- `verificar.py`: PASS al principio (`verificacion-inicial/`) y al final (`verificacion-final/`).
- Modelo detenido.

## 1. Selección del par de E2c (opción a, decisión del usuario)

**Requisito:** en la comprobación previa, la ida Y la vuelta de la sonda deben cruzar D1A‑R↔C1:
- **ida:** `ip route get <servidor> from <host> iif eth0.<vlan>` en D1A‑R, con siguiente salto C1;
- **vuelta:** `ip route get <host> from <servidor>` en C1, con siguiente salto D1A‑R.

C1 tiene ECMP de vuelta hacia D1A y D2A, también en PT.

**Pares:** H10–H40 × SRV1, SRV2, en este orden: H10→SRV1, H10→SRV2, H20→SRV2, H30→SRV1, H30→SRV2, H40→SRV1, H40→SRV2.
- Se excluye H20→SRV1 porque es la sonda de referencia: tendría el mismo flujo y el mismo archivo de fping.

**Implementación** (`run_escenario.py`):

1. **`main()`**, con el modelo en P0 y antes del conformado (`buscar_par_con_rearranques`):
   - busca el primer par que cruce en los dos sentidos;
   - si no hay ninguno, rearranca el modelo con `arranque_por_etapas.py` (`<combinación>/rearranque-<fecha>/`), verifica y vuelve a buscar, como máximo 3 veces (`REARRANQUES_PAR_MAX`);
   - `<combinación>/seleccion-par.json` guarda el arranque (hora de inicio de los contenedores de los routers). Un arranque que ya agotó los 3 rearranques no se vuelve a rearrancar en la siguiente ejecución de la campaña.
2. **En cada ejecución** (paso 2b, ya con el perfil y el conformado aplicados), se vuelve a elegir el par sin rearrancar:
   - el primero con ida y vuelta;
   - si no hay, el primero cuya ida cruce, con **`vuelta_cruza = false`**;
   - si ninguna ida cruza, se aborta como antes.
3. **`meta.json`:**
   - `cruce_de_la_falla[]`: par elegido, `ida_cruza`, `vuelta_cruza`, caminos de ida y vuelta, pares probados y la búsqueda de `main()`, con sus rearranques;
   - **`caminos_sondas`:** ida y vuelta de todas las sondas hacia servidores, también la de referencia;
   - `vuelta_cruza` en el nivel superior.
4. **V‑02 y `--monitor-arp`** siguen al par elegido (antes estaban fijos para H10): el prefijo de la vuelta en C1 es la subred del host.
5. **Limpieza:** se paran las sondas de todos los hosts de los pares, y también del host elegido al cerrar.

**Pruebas:**
- **Con el modelo en marcha:** el primer par, H10→SRV1, cruza en los dos sentidos.
- **Matriz completa** (`matriz-pares.json`):

| Par | Ida | Vuelta | Ida / vuelta |
|---|---|---|---|
| H10→SRV1 | ✓ | ✓ | D1A‑R eth1 → C1 eth3 → D1B‑R / D1B‑R eth1 → C1 eth1 → D1A‑R |
| H10→SRV2 | ✗ | ✗ | por C2 en los dos sentidos |
| H20→SRV2 | ✓ | ✓ | |
| H30→SRV1 | ✓ | ✓ | |
| H30→SRV2 | ✓ | ✓ | |
| H40→SRV1 | ✗ | ✗ | por C2 en los dos sentidos |
| H40→SRV2 | ✓ | ✓ | |

- **Lógica de rearranques**, probada con simulaciones sin rearrancar el modelo de verdad:

| Situación simulada | Resultado |
|---|---|
| Cruza a la primera | 0 rearranques |
| Cruza tras 2 rearranques | 2 rearranques |
| No cruza nunca | 3 rearranques y `agotado` |
| Mismo arranque ya agotado | 0 rearranques, con nota |

  La prueba destapó un fallo: la carpeta de la combinación aún no existe en su primera ejecución. Está corregido (`os.makedirs`).

## 2. Manifiesto al interrumpir y al relanzar (`run_campana.py`)

Prueba con `campanas/prueba-manifiesto-ctrlc/` (E2c, n = 1), con Ctrl+C antes de inyectar:

| Hora | Suceso |
|---|---|
| 09:19:51 | Ctrl+C → **manifiesto regenerado** (09:19:58; 422 capturas) |
| 09:20:08 | Relanzada: ejecución anotada como INTERRUMPIDA (`run-15/INTERRUMPIDA.txt`) → **manifiesto regenerado** (09:20:14) → verificación PASS → la campaña sigue |
| 09:21:40 | Ctrl+C otra vez → **manifiesto regenerado** (09:21:47) |

- run‑15 y run‑16 se cortaron con el conformado aplicado y antes de inyectar, así que no tienen datos.
- Limpieza: conformado retirado.
- La piloto, al terminar, también lo regeneró (09:18:12): 15 capturas de la campaña, ninguna fuera y ninguna con SHA‑256 distinto.

## 3. Piloto de E2c (P0 F‑P, n = 3, k = 1:1000, fondo G/k) (`campanas/piloto-e2c-ida-vuelta/`)

En tmux, de 09:03:30 a 09:18:04 (874 s; 291–292 s por ejecución): **3 de 3 válidas, ninguna repetida y ningún rearranque.**

El par es el mismo en las tres: **H10→SRV1**, con ida y vuelta por D1A‑R↔C1 (`vuelta_cruza = true`).

| | run‑12 | run‑13 | run‑14 | run‑10 (27/11, ya con vuelta por C1→D1A‑R) |
|---|---|---|---|---|
| **T_out en la falla, H10→SRV1** | **20 ms** (2 sondas) | **20 ms** (2) | **10 ms** (1) | 40 ms (4) |
| Primera sonda perdida respecto de t0_evidencia | +3 ms | 0 ms | +4 ms | −16 ms |
| T_out en la recuperación, H10→SRV1 | 0 | 0 | 0 | 0 |
| H20→SRV1 / H20→.1 (falla y recuperación) | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| D1A‑R: detección por portadora / FIB | 6 / 17 ms | 1 / 12 ms | 4 / 15 ms | 6 / 17 ms |
| **C1: ruta cambiada (LSU de D1A‑R)** | **+29 ms** | **+24 ms** | **+24 ms** | +28 ms |
| C1: *dead* | 30,5 s | 30,8 s | 30,8 s | 33,6 s |
| RTT de la sonda en la falla: p50 / p95 / máx. | 3,5 / 11,2 / 20,9 ms | 3,3 / 10,1 / 28,5 ms | 4,3 / 21,0 / 27,8 ms | 4,4 / 14,4 / 25,2 ms |
| CPU máx. antes / falla / recuperación | 63 / 75 / 72 % | 61 / 75 / 75 % | 60 / 74 / 73 % | 59 / 75 / 74 % |
| Exceso máx. de R‑13 | 2,1 | 2,0 | 2,0 | 3,9 |

Mediana del T_out de H10→SRV1 en la piloto: **20 ms (10–20)**. Con run‑10, que tiene el mismo camino: **20 ms (10–40)**.

### El T_out cambia entre ejecuciones con el mismo camino

Es lo que pediste reportar. Lo esperado eran 30–40 ms en las tres; ha salido 20, 20 y 10 ms (y 40 en run‑10).

- **Mecanismo:** el mismo en todas. D1A‑R conmuta la ida en 12–17 ms. C1 sigue mandando la vuelta por el enlace caído hasta que le llega el LSU de D1A‑R (+24–29 ms). Se pierden las respuestas que pasan por C1 en esa ventana.
- **Por qué varía (análisis, sin experimento dedicado):** T_out = pérdidas × 10 ms. La ventana de ~25 ms se mide con sondas cada 10 ms, y cuántas respuestas caen dentro depende de dos cosas:
  - **la fase** del corte frente al ciclo de la sonda: en una ventana de 24–29 ms caben 2 o 3 respuestas;
  - **el RTT de cada sonda:** la respuesta pasa por C1 unos RTT/2 tras el envío, y el RTT varía entre 3 y 28 ms por la cola de 1 Mbit/s con el fondo G/k. Así se pierden respuestas de sondas enviadas antes del corte, como en run‑10 (primera pérdida a −16 ms, 4 sondas). Una respuesta retrasada también puede pasar por C1 después del cambio de ruta y salvarse, como en run‑14 (p95 de 21 ms, solo 1 pérdida).
- **Lo que sí es estable:** la convergencia que mide V‑02. El cambio de ruta en C1 va de 24 a 29 ms y la conmutación de D1A‑R de 12 a 17 ms.

**Propuesta para decidir (no aplicada):**
- en E2c, informar como métrica principal el tiempo de cambio de ruta en C1 de V‑02 (24–29 ms) junto al T_out;
- o aceptar que el T_out de E2c tiene una resolución de ±10 ms por el periodo de la sonda y una dispersión adicional por el RTT con fondo; en ese caso, n = 3 no basta para estimar su mediana.
