# Prueba de `run_escenario.py` ampliado: E0, E2c y E3 con P0 y F‑P, n = 1 (25/11/2026)

Son **pruebas de la herramienta, no campañas**. El campus se arrancó por etapas (`arranque.log`, sin bucles) y no se modificó el SPEC.

## Qué se implementó

| Escenario | Inyección | Restauración | `t0_evidencia` (captura solo de entrada, `tcpdump -Q in`) |
|---|---|---|---|
| **E0** | Sin falla; ventana de 60 s tras los 10 s de espera | — (al final se ejecuta `verificar.py` una vez) | — |
| **E2c** | `ip link set eth1 down` en D1A‑R (P2P hacia C1) | `ip link set eth1 up` | C1 `eth1` |
| **E3** | `stop` de D1A‑R y D1A‑SW desde la API de GNS3, en paralelo | Arranque por etapas de D1A (ver abajo) | AA2 `eth0` |

- **E3, restauración:** se suspenden los 6 enlaces de D1A‑SW con otros switches. Después se arrancan y configuran D1A‑R y D1A‑SW, se verifica D1A‑SW aislado y se reconectan los enlaces con evento de portadora: primero el Po y luego AA1, AA2 y AA3. Todo el proceso corre con el Vigilante, que corta a 2000 tramas/s. Es el mismo procedimiento que `arranque_por_etapas.py`.
- **Cambios comunes:**
  - `t0_evidencia` sale ahora de una captura **solo de entrada** en el extremo no inyectado, así que no depende de una lista de MAC. Cumple la definición de §10.1: «la última trama que atraviesa el enlace desde el lado de la falla, tomada de la captura del otro extremo».
  - Se registran el RTT de la sonda (mediana, p95, p99, máximo) y `fib_multipath_hash_policy` de los routers.
  - El estado previo y el posterior incluyen el camino ECMP real de la sonda (`ip route get … from <origen> iif …`).
  - Los nodos detenidos se anotan como tales.
  - E0 se guarda en `E0/P0-base/`.
- **Vigía de bucles:** en la restauración usa como base, en cada puerto, el máximo entre el tráfico de antes de la falla y el de los últimos 10 s de la falla (ver E3).

## E0: pérdidas sueltas sin falla (`E0/P0-base/run-01`)

| Destino | Sondas en 60 s | Perdidas | Tramos (por tamaño) | Mayor tramo | RTT mediana / p99 / máx. |
|---|---|---|---|---|---|
| SRV1 (10.20.100.11) | 5948 | **49 (0,82 %)** | 42 (37 de 1, 3 de 2, 2 de 3) | 30 ms | 5,07 / 8,65 / 9,97 ms |
| Gateway virtual (10.10.20.1) | 5948 | **1 (0,02 %)** | 1 de 1 | 10 ms | 2,11 / 4,73 / 8,07 ms |

Verificación final: PASS. CPU máxima: 62 %. Sin bucles.

**Causa de las pérdidas sueltas: un artefacto de la sonda, no pérdidas de red** (`E0/localizacion-perdidas/resultado.txt`):
- En una prueba aparte de 30 s se capturó en cuatro puntos (D1A‑SW `eth5`, AA2 `eth0`, AA2 `eth2` y H20 `eth0`). **Las respuestas de las 4 sondas «perdidas» llegan a la interfaz de H20**, pero con un RTT de 11–18 ms (lo normal son 5–6 ms).
- Según la ayuda de fping 5.5, con `-l` el tiempo de espera por defecto **es el periodo `-p`** (10 ms): «*default: 500 ms, except with -l/-c/-C, where it's the -p period*». Toda respuesta que tarde más de 10 ms cuenta como perdida. Por eso el RTT máximo registrado es 9,97 ms.
- Con `-t 500`, en otra prueba de 30 s, fping recibió las 2979 respuestas; 3 tenían más de 10 ms (máximo 23,1 ms).
- Hacia SRV1 el RTT es de unos 5 ms y la cola supera 10 ms con más frecuencia que hacia la .1 (unos 2 ms). De ahí la diferencia, 49 frente a 1.

## E2c (`E2c/P0-F-P/run-01`)

- T_out de la falla: SRV1 20 ms (2 sondas a +39 ms de `t0_orden`); .1, 0. Recuperación: SRV1 30 ms, .1 10 ms. Orden de 65 ms. Verde: PASS. CPU máxima: 63 %.
- **La sonda no cruza el enlace que falla** (`caminos.txt`):
  - La ida H20→SRV1 va por D1A‑R→**C2** y la vuelta por C2→**D2A‑R**. Por D1A↔C1 no pasa ninguna sonda en ningún sentido.
  - Por eso no hay `t0_evidencia`: la última trama de D1A‑R en C1 `eth1` es un hello OSPF de 7 s antes. `latencia_orden_ms` queda en null.
  - Las 2 sondas perdidas a +39 ms son, probablemente, un efecto de que D1A‑R reinstale la ruta ECMP (quita un siguiente salto). Es una hipótesis.
- El hash ECMP por defecto es de capa 3 (`fib_multipath_hash_policy` = 0), así que cada par origen‑destino toma siempre el mismo camino. Con el origen real (`caminos-por-host.txt`):
  - **H10→SRV1 y H30→SRV1 sí salen por D1A↔C1**;
  - H20→SRV1 y H40→SRV1 salen por C2.
- El `ip route get 10.20.100.11` sin `from` del estado previo indicaba C1 porque usaba la dirección del router como origen. Ya está corregido.

## E3 (`E3/P0-F-P/run-01` y `run-02`)

| | run‑01 | run‑02 |
|---|---|---|
| `latencia_orden_ms` (última trama de D1A en AA2 `eth0`) | 470 | 293 |
| Duración del `stop`: D1A‑R / D1A‑SW | 767 / 5971 ms | 556 / 5840 ms |
| T_out de la falla, SRV1 / .1 | **3680 / 3670 ms** | **5060 / 5040 ms** |
| 1.er anuncio VRRP de D2A‑R (MAC virtual) por AA2 `eth1` | +2799 ms | +2697 ms |
| Alternativo de AA2 a raíz (1.ª trama de H20 y 1.er TC por `eth1`) | +3724 / +3714 ms | +5115 / +5105 ms |
| Fin del corte | +3676 ms | +5044 ms |
| T_out de la recuperación, SRV1 / .1 (tramo más largo) | 990 / 50 ms | 980 / 40 ms |
| Restauración (arranque por etapas) | 61,2 s | 59,9 s |
| CPU máxima | **88 %** | **90 %** |
| Fase de recuperación válida | no (falso positivo, ver abajo) | sí |

Tiempos en ms desde `t0_evidencia`, tomados de `tiempos-aproximados.txt` (aproximaciones con las capturas del lado de AA2, no el T_L2/T_FHRP definitivo).

- **El corte lo marca la capa 2.**
  - D2A‑R ya es maestro VRRP a +2,7–2,8 s.
  - El corte termina cuando el puerto alternativo de AA2 pasa a raíz, a +3,7 s y +5,1 s.
  - AA2 no pierde la portadora al detenerse D1A‑SW, así que solo lo detecta cuando caduca la información de las BPDU, unos 3 hellos de 2 s. La variación entre ejecuciones sería la fase de la última BPDU respecto a t₀. Es una hipótesis.
  - Es coherente con T_total = máx(T_L2, T_FHRP, …) de §9.2.
- **`t0_evidencia`** es el último anuncio VRRP de D1A‑R que llega a AA2. El `stop` de D1A‑SW tarda unos 6 s en volver, pero desde t0_evidencia no entra ninguna trama más por AA2 `eth0`.
- **Falso positivo del vigía en run‑01:**
  - D2A‑SW `eth4` tenía una base de 0 tramas/s antes de la falla. Con D1A caído, la sonda pasa por ahí a unas 200 tramas/s, con un pico de 244.
  - El umbral de 200 sobre la base saltó al empezar la restauración. El corte de seguridad no pasó de 226,6 tramas/s; un bucle real daría miles.
  - La marca se dejó como se registró, con `nota_vigia` en `meta.json`.
  - Desde run‑02 la base incluye los últimos 10 s de la falla, y la fase sale válida.
- **CPU de 88–90 %**, por encima del 85 % de R‑04, durante la restauración (arrancar y configurar D1A con la sonda en marcha). En la falla y en las demás pruebas no pasa del 63 %.
- **Recuperación:** 973 sondas sueltas perdidas hacia SRV1 en run‑01, en la ventana de unos 189 s con la CPU alta. Encaja con el artefacto del tiempo de espera de fping.

## Decisiones para el usuario (no se tocó el SPEC)

1. **Tiempo de espera de fping (§9.3).** Con `fping -l -p 10` sin `-t`, una respuesta que tarda más de 10 ms cuenta como perdida. Eso infla las «pérdidas sueltas» y, bajo carga, también los cortes.
   - Propuesta: `-t` explícito (por ejemplo 1000 ms). El T_out seguiría saliendo de las secuencias perdidas, y las respuestas tardías se medirían como RTT.
2. **Sonda de E2c.** §9.3 pide una sonda desde un host por VLAN; la implementación actual solo usa H20, que no cruza D1A↔C1.
   - Propuesta: implementar la sonda por VLAN (H10, H20, H30, H40 hacia SRV1 y hacia su gateway) o, como mínimo, añadir H10 o H30 en E2c.
   - Hay que vigilar la CPU: serían 8 procesos fping a 100 sondas/s.
3. **CPU durante la restauración de E3 (R‑04).** Decidir si se acepta, porque no afecta a la fase medida de la falla, o si la restauración se hace más lenta (más espera entre etapas).
