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

## Ejecución válida: `P0-F-P/run-01` (tercera prueba)

`meta.json`: t₀ = 15:43:54,064 (1795639434064 ms). Orden de inyección de 56 ms. Restauración a +61 084 ms.

| Medida | SRV1 (10.20.100.11) | Gateway virtual (10.10.20.1) |
|---|---|---|
| Sondas/s | 98,1 | 99,2 |
| **T_out de la falla** (primer tramo tras t₀, `t_out_recalculado.json`) | **20 ms** (2 sondas) a +40 ms | **20 ms** (2 sondas) a +42 ms |
| Corte de la recuperación (mayor tramo) | **1990 ms** (199 sondas) a +955 ms de la restauración | 10 ms |
| Pérdidas sueltas de fondo en los 60 s de falla | 14 sondas, en tramos de 1–3 | 7 sondas |

- **E2b, hipótesis (§9.2):** «T_L2 sub‑segundo con detección por portadora». El corte de 20 ms es coherente con la detección local en AA2 y el paso inmediato del puerto alternativo a raíz. T_L2 propiamente dicho (desde las capturas) no se calculó todavía.
- **Recuperación:** corte de 2 s solo en el camino a SRV1; el camino a la .1 no se corta. Hipótesis sin comprobar: las respuestas de SRV1 entran en el bloque A también por D2A‑R (ECMP del núcleo) y D2A‑SW aún tiene la MAC de H20 apuntando al antiguo puerto raíz de AA2 (`eth1`), que vuelve a Alternate. Hace falta mirar `estado-post` y la recuperación con las tablas MAC.
- **Vigía:** base medida de ~200–207 tramas/s por puerto (la sonda); pico de 202,6 al restaurar. Sin bucle; fase de recuperación válida.
- **Verificación de recuperación:** PASS, empezando 60,3 s después de restaurar (duración 67,7 s).
- **CPU:** media de 39,6 %, máximo de 61 %; no supera el 85 % de R‑04.
- `commit` 236910b3 con `arbol_modificado: true`, porque el borrador aún no estaba en un commit.

## Pendiente

1. **Estabilidad de uBridge con capturas largas**, bloqueante para las campañas: decidir entre investigarlo (reproducirlo de forma aislada), capturas más cortas o rotativas, o capturar con `tcpdump` dentro de los contenedores (§5.1 ya lo incluye; difiere de §10.2, que dice «desde el servidor GNS3»).
2. **Criterio de T_out por fase:** el primer tramo de pérdidas sirve en la falla, pero en la recuperación el corte importante no es el primero. Falta definirlo en el análisis, por ejemplo como el primer tramo por encima de las pérdidas sueltas de fondo, y explicar esas pérdidas sueltas (¿CPU de `fping` o de uBridge?).
3. T_L2, T_FHRP y la validación de t₀ con la primera evidencia en la captura (§10.1), todavía no calculados.
4. P1, F‑S en el escenario completo, el resto de escenarios y T‑fondo (D‑06/D‑10).
