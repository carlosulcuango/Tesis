# Prueba del borrador de `scripts/run_escenario.py`: E2b, P0, F‑P, n = 2 (25/11/2026)

**Borrador**, no es una campaña: solo se prueba que el flujo de §12.2, el `meta.json` y los tiempos (en ms) salgan bien. No se lanzaron campañas largas. No se modificó el SPEC.

## Qué implementa el borrador

- **Flujo §12.2:**
  1. Estado base.
  2. `verificar.py`; si falla, se aborta.
  3. Capturas uBridge (uplink AA2↔D1A, alternativo AA2↔D2A y los dos miembros del Po D1A–D2A) y T‑sonda: **un `fping -l -p 10 -D` por destino** desde H20 hacia SRV1 y hacia la .1 de la VLAN 20.
  4. Tráfico de fondo.
  5. 10 s de espera, en los que se mide la base de tráfico por puerto para el vigía.
  6. Inyección y t₀.
  7. 60 s de falla.
  8. Estado posterior.
  9. Restauración, con vigía de bucle y espera mínima de 60 s hasta que `verificar.py` dé verde.
  10. Cierre de capturas y `meta.json`.
- **Solo E2b, solo P0, F‑P y F‑S.** Los demás escenarios y P1 se rechazan con un mensaje («aún no implementado»).
- **ELECCIÓN:** en E2b la falla se inyecta en el extremo del acceso (`ovs-ofctl mod-port br0 eth0 down` en AA2). En F‑P, la restauración es `mod-port … up`; en F‑S, `restauracion.py`.
- **Tráfico de fondo T‑fondo:** se activa con `--fondo-mbps X`. **No se usó**, porque el 30 % de la capacidad escalada depende de D‑06 y D‑10, pendientes; `meta.json` lo registra así.
- **Anclaje (V‑02):** `desfase_ms: null`, con nota.

## Primera prueba (`borrador-v1/`, no válida)

Reveló cuatro defectos, ya corregidos (`borrador-v1/LEEME.txt`):
1. T_out como «mayor hueco»: recogía variaciones de retardo ajenas a la falla.
2. Un solo `fping` con dos destinos daba 50 sondas/s por destino.
3. Falso positivo de bucle: el umbral absoluto de 200 tramas/s quedaba por debajo del tráfico de la sonda. Las capturas no muestran ningún bucle.
4. «Restauración a verde» incluía la duración de `verificar.py`.

## Segunda y tercera prueba: fallo de uBridge (`fallo-ubridge-run01/`)

En **2 de las 3 paradas de captura** largas (unos 200 s, con la sonda a 2 × 100 sondas/s), el proceso **uBridge** del nodo que escribía las capturas (D1A‑SW) murió con `general protection fault … in libc.so.6` (15:32:14 y 15:51:34). Por las horas, ocurrió **durante `stop_capture`**. Después, `gns3server` queda en un bucle y la API no responde, así que hay que matarlo junto con los uBridge, parar los contenedores y volver a arrancar.

Las capturas cortas y de poco tráfico de las pruebas anteriores nunca fallaron. Es una inferencia por coincidencia de tiempos: no está aislado. `run_escenario.py` ahora comprueba antes de cerrar que siguen vivos todos los uBridge; en el segundo fallo pasó esa comprobación, porque el fallo ocurrió dentro de la propia parada.

## Tercera prueba, con capturas uBridge: `prueba3-ubridge/run-01`

Antes estaba en `P0-F-P/run-01`. El `meta.json` se corrigió con los criterios actuales; el cálculo antiguo queda en `t_out_preliminar_v1_OBSOLETO`.

`meta.json`: t₀ = 15:43:54,064 (1795639434064 ms). Orden de inyección de 56 ms. Restauración a +61 084 ms.

| Medida | SRV1 (10.20.100.11) | Gateway virtual (10.10.20.1) |
|---|---|---|
| Sondas/s | 98,1 | 99,2 |
| **T_out de la falla** (primer tramo tras t₀) | **20 ms** (2 sondas) a +40 ms | **20 ms** (2 sondas) a +42 ms |
| T_out de la recuperación (tramo más largo hasta el verde) | **1990 ms** (199 sondas) a +955 ms de la restauración; 209 sondas perdidas en total | 10 ms; 2 sondas en total |
| Pérdidas sueltas de fondo en los 60 s de falla | 14 sondas, en tramos de 1–3 | 7 sondas |

- **E2b, hipótesis (§9.2):** «T_L2 sub‑segundo con detección por portadora». El corte de 20 ms es coherente con la detección local en AA2 y el paso inmediato del puerto alternativo a raíz. T_L2 propiamente dicho (desde las capturas) no se calculó todavía.
- **Recuperación:** corte de 2 s solo en el camino a SRV1; el camino a la .1 no se corta. Hipótesis sin comprobar: las respuestas de SRV1 entran en el bloque A también por D2A‑R (ECMP del núcleo) y D2A‑SW aún tiene la MAC de H20 apuntando al antiguo puerto raíz de AA2 (`eth1`), que vuelve a Alternate. Hace falta mirar `estado-post` y la recuperación con las tablas MAC.
- **Vigía:** base medida de ~200–207 tramas/s por puerto (la sonda); pico de 202,6 al restaurar. Sin bucle; fase de recuperación válida.
- **Verificación de recuperación:** PASS, empezando 60,3 s después de restaurar (duración 67,7 s).
- **CPU:** media de 39,6 %, máximo de 61 %; no supera el 85 % de R‑04.
- `commit` 236910b3 con `arbol_modificado: true`, porque el borrador aún no estaba en un commit.

## Cuarta prueba: capturas con `captura_ns.py`, `P0-F-P/run-01` y `run-02`

- **Capturas:** tcpdump en el espacio de red del nodo, con el reloj del sistema (`scripts/captura_ns.py`). No se usa uBridge para capturar. El reloj está validado frente a `fping -D` con un desfase < 1 ms (`../captura-reloj/resultado.md`).
- **Procesos:**
  - Al empezar y al terminar, la sonda y iperf3 se paran **dentro** del contenedor.
  - Los procesos auxiliares se cierran aunque la ejecución aborte.
  - Al terminar no quedó ningún fping, vmstat ni auxiliar de captura.
  - No hubo ningún fallo de uBridge en el núcleo.
- **Criterio de T_out:**
  - En la falla, el primer tramo de sondas perdidas tras t₀.
  - En la recuperación, el tramo **más largo** entre la restauración y el verde (fin de la verificación que da PASS), más el total de sondas perdidas en esa ventana.

| | run‑01 | run‑02 |
|---|---|---|
| t0_orden | 16:32:34,373 | 16:37:07,145 |
| t0_evidencia (última trama desde AA2 por el uplink) y latencia de la orden | 16:32:34,421 · 48 ms | 16:37:07,192 · 47 ms |
| T_out de la falla, SRV1 / .1 | 10 ms a +44 ms / 0 ms | 10 ms a +42 ms / 10 ms a +48 ms |
| Pérdidas en los 60 s de falla, SRV1 / .1 | 1 / 0 | 1 / 1 |
| Tramas de H20 en el uplink durante la falla | 0 | 0 |
| T_out de la recuperación, SRV1 | **1990 ms** (199 sondas) a +671 ms | **1990 ms** (199 sondas) a +1013 ms |
| Total de sondas perdidas en la recuperación, SRV1 / .1 (ventana de ~128 s) | 209 / 0 | 210 / 1 |
| Verificación de recuperación | PASS (empieza a +61,0 s y dura 67,7 s) | PASS (empieza a +60,2 s y dura 67,6 s) |
| CPU, media / máx. | 39,4 % / 59 % | 38,9 % / 60 % |
| Fase de recuperación válida (vigía) | sí | sí |

- **t₀ (decisión del usuario, 25/11/2026):**
  - `meta.json` registra `t0_orden` (cuando se envía la orden) y `t0_evidencia` (la última trama desde el lado inyectado por el enlace que falla, en la captura del extremo no inyectado).
  - La diferencia se guarda como `latencia_orden_ms`: 46–53 ms en las cuatro ejecuciones.
  - El T_out se sigue midiendo con las sondas perdidas; la descomposición de tiempos usa `t0_evidencia`.
  - Las ejecuciones anteriores se actualizaron con los mismos campos: `t0_ms` y `t0` pasaron a llamarse `t0_orden_ms` y `t0_orden`.
- **Corte de la recuperación de 1,99 s hacia SRV1:** se repite en las cuatro ejecuciones (199 sondas). Empieza con el retorno del puerto raíz de AA2. Dura hasta el segundo TC de RSTP, 2 s después (*hello*): hasta entonces D2A‑SW mantiene a H20 en el puerto hacia AA2 `eth1`, ya Alternate, y por ahí entran las respuestas de SRV1 que llegan por D2A‑R (`corte-recuperacion/resultado.md`).
- **Pérdidas sueltas:**
  - En la ventana de falla casi desaparecen: solo queda el propio tramo de la falla, frente a 14 sondas sueltas con las capturas uBridge.
  - En la ventana de recuperación siguen apareciendo de 7 a 9 pérdidas sueltas de 1–2 sondas hacia SRV1, que incluyen la duración de `verificar.py`.
  - Indicio, no comprobado, de que parte de las pérdidas de fondo se debían a la captura uBridge.
- **Árbol modificado:** el `commit` del `meta.json` es 652c3b71 con `arbol_modificado: true`, porque `run_escenario.py` y `captura_ns.py` aún no estaban en un commit.

## Pendiente

1. ~~Estabilidad de uBridge~~: las campañas capturan con `captura_ns.py`. El fallo no se reprodujo de forma aislada (`../ubridge-aislado/resultado.md`).
2. ~~Criterio de T_out por fase~~ y ~~origen de t₀~~: decididos por el usuario y aplicados.
3. T_L2 y T_FHRP a partir de las capturas, todavía sin calcular. Usarán `t0_evidencia`.
4. ~~Causa del corte de 1,99 s~~: explicada (`corte-recuperacion/resultado.md`). Queda sin comprobar por qué el primer TC no deja borrada la entrada de H20 en D2A‑SW (posible carrera).
5. P1, F‑S en el escenario completo, el resto de escenarios y T‑fondo (D‑06/D‑10).
6. §10.2 dice que las capturas se hacen «desde el servidor GNS3»; ahora se hacen en el espacio de red del nodo. Es una divergencia para el SPEC, que no se ha modificado.
