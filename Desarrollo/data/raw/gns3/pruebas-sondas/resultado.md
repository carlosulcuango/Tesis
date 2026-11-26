# Sondas por escenario, `fping -t 1000` y validez de la recuperación por CPU (25/11/2026)

Aplica las decisiones del usuario sobre `pruebas-E0-E2c-E3/resultado.md`. No se modificó el SPEC.

## Cambios en `run_escenario.py`

1. **`fping -l -p 10 -t 1000 -D`.**
   - El corte se sigue contando por sondas sin respuesta.
   - Las respuestas tardías quedan como RTT: `rtt_antes_de_la_falla`, `rtt_falla` y, en E0, `rtt_ventana`.
2. **Sondas por escenario.** H20 (hacia SRV1 y hacia la .1) es la referencia en todos los escenarios. Además, cada escenario usa el host cuyo flujo atraviesa el elemento que falla:
   - E2b y E3: el propio H20;
   - E2c: **H10→SRV1**.

   Antes de cada ejecución, `comprobar_cruce` recorre el camino router a router en los dos sentidos con `ip route get <dst> from <src> iif <ifc>`. En capa 2 comprueba además el puerto raíz del switch de acceso del host. Lo guarda en `meta.json` (`cruce_de_la_falla`) y **aborta** si el camino no cruza la falla.
   - Los registros se llaman `fping-<host>-<destino>.log` y las claves de `t_out_preliminar`, `<host>→<destino>`.
3. **CPU por fase.**
   - `vmstat -n -t 1` registra la hora de cada muestra, y `meta.json` da la CPU de las fases antes, falla y recuperación (en E0, la ventana).
   - `recuperacion_valida` es false si hay bucle (vigía) o si la CPU de la recuperación supera el 85 %. En ese segundo caso, `recuperacion_no_valida_motivos` incluye «CPU».
   - La CPU de la fase de falla se acepta y solo se registra. La restauración no se cambió.

## Comprobación del cruce (`comprobacion-cruce.txt`)

| Escenario | Sonda | Resultado |
|---|---|---|
| E2b | H20 | Cruza: el puerto raíz de AA2 (`eth0`) va hacia D1A‑SW `eth5`, el enlace que falla |
| E2c | H10→SRV1 | Cruza: ida D1A‑R(`eth1`) → C1 → D1B‑R; vuelta D1B‑R → C1 → D2A‑R |
| E3 | H20 | Cruza: D1A‑R está en el camino L3, y el puerto raíz de AA2 va hacia D1A‑SW |
| Control negativo | H20 en E2c | **No cruza** (ida D1A‑R → C2; vuelta → C2 → D2A‑R): se habría abortado |

## E0 con `-t 1000` (`E0/P0-base/run-02`)

| Destino | Sondas en 60 s | Perdidas | RTT mediana / p99 / máx. | Respuestas de toda la ejecución con RTT > 10 ms |
|---|---|---|---|---|
| SRV1 | 5951 | **0** | 5,14 / 9,32 / 28,3 ms | 41 de 14 048 |
| .1 | 5950 | **0** | 1,49 / 4,41 / 17,6 ms | 2 de 14 048 |

**Las pérdidas sueltas desaparecen** (run‑01, sin `-t`: 49 y 1). Las respuestas de más de 10 ms siguen existiendo, pero ahora se cuentan como RTT. CPU de la ventana: máximo 61 %. Verificación: PASS.

## E2c con H10 (`E2c/P0-F-P/run-02`)

- `t0_evidencia` = 20:09:43,821; `latencia_orden_ms` = 54. Ahora sí hay tráfico por D1A↔C1.
- **H10→SRV1: corte de 0 ms y 0 sondas perdidas.**
  - La última sonda de H10 sale por C1 a −9,5 ms de `t0_evidencia` (hay una más a +0,5 ms).
  - La siguiente, a **+10,8 ms**, ya sale por **C2** (`caminos.txt`).
  - D1A‑R pierde la portadora en `eth1` y retira ese siguiente salto del ECMP antes de la siguiente sonda.
  - La vuelta (C1 → D2A‑R) no cruza el enlace.
  - Encaja con la hipótesis de §9.2 («T_L3 dominado por la detección»): en F‑P la detección local es inmediata. Faltan T_det, T_spf y T_fib con los logs de FRR.
- H20 (referencia): 0 ms; no cruza.
- CPU: antes 63 %, falla 76 %, recuperación 76 %. `recuperacion_valida` = true. Verde: PASS.
- La `run-01` de E2c (sin sonda H10 ni `-t`) se conserva como prueba anterior.
