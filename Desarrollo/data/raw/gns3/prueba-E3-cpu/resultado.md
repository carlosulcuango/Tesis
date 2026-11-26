# E3 P0 F‑P, n = 1: validación de la CPU por fases y de `recuperacion_valida` (25/11/2026)

Prueba única, `E3/P0-F-P/run-03`, con `run_escenario.py` del commit 1000e19. El campus se arrancó por etapas (`arranque.log`, sin bucles). No se modificó el SPEC.

| Campo | Valor |
|---|---|
| Cruce de la falla (H20) | Sí: D1A‑R está en el camino L3, y el puerto raíz de AA2 (`eth0`) va hacia D1A‑SW |
| `t0_orden` / `t0_evidencia` / `latencia_orden_ms` | 20:25:52,846 / 20:25:52,926 / 80 |
| `stop`: D1A‑R / D1A‑SW | 326 / 5931 ms |
| Corte de la falla, SRV1 / .1 | **4220 / 4200 ms** |
| Corte de la recuperación, SRV1 / .1 (tramo más largo; total de sondas) | 1980 ms (198) / 30 ms (3) |
| RTT máximo durante la falla, SRV1 / .1 | 19,3 / 9,06 ms (se cuentan como recibidas gracias a `-t 1000`) |
| **CPU máxima por fase:** antes / falla / recuperación | **48 / 63 / 84 %** (11 / 64 / 187 muestras) |
| `recuperacion_valida` | **true**: 84 % no supera el 85 % y no hubo bucle |
| Vigía / Vigilante | Sin bucle; pico de 227,4 tramas/s |
| Restauración | 59,3 s; verificación PASS a la primera (67,8 s) |

- **Registro por fases.** `vmstat -t` da una muestra por segundo con su hora. Ninguna muestra de la ejecución pasa del 85 %. Las ejecuciones anteriores de E3 llegaron al 88 % y al 90 %, sin datos por fase; esta vez la recuperación se quedó en el 84 %.
- **La rama «CPU» no se activó en una ejecución real**, porque la CPU no pasó del 85 %. Para comprobarla se recalculó la CPU con los mismos datos y la misma función (`rama-cpu.txt`). El cálculo coincide con `meta.json`, y con un umbral de prueba del 80 % da `recuperacion_valida = false`, motivo `["CPU"]`. El umbral real sigue en el 85 %.
- **Corte de la falla:** 4,2 s, dentro del rango de las ejecuciones anteriores (3,7 y 5,1 s), que dependía del momento de la última BPDU.
- **Corte de 1,98 s en la recuperación hacia SRV1.** Tiene la misma duración que el de E2b (un *hello* de RSTP entre los dos TC). Encaja con el mismo mecanismo: vuelve la raíz de D1A‑SW y D2A‑SW conserva una entrada MAC antigua de H20. Es una hipótesis, no comprobada en E3.
