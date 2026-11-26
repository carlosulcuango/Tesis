# E4a con vuelta al estado base por etapas, rearranque automático de la campaña y RTT₅₀/J base del modelo (26/11/2026)

El SPEC no se modificó.

**Aviso sobre los datos del Tema 1.** El usuario indicó que ya estaban en §8.1, pero el remoto sigue mostrando `⟨TBD⟩` en §8.1 (`git pull`: «actualizada»). Se usaron los valores de su mensaje: RTT₅₀ = 3,1 ms, J = 2,8 ms y G/k ≈ 0,13 Mbit/s de bajada y 0,09 de subida por host.

- Arranque: `scripts/arranque_por_etapas.py` (`arranque/`, `arranque.log`). Sin bucles; pico de 11,0 tramas/s.
- `verificar.py`: PASS antes (`verificacion-inicial/`) y al final (`verificacion-final/`).
- Modelo detenido.

## 1. E4a: la recuperación no se analiza y la vuelta al estado base es por etapas (`E4a/P0-F-P-k1000/run-04` y `run-05`)

Decisión del usuario:
- El conteo a infinito queda como hallazgo, con sus BPDU: `../E4a-pruebas/resultado.md`, `bpdu-restauracion.txt` y `../E4a-opcion-b/resultado.md`.
- `meta.json` registra `recuperacion_analizada: false` con el motivo «conteo a infinito RSTP en OVS».
- `run_campana.py` no tiene en cuenta `recuperacion_valida` cuando la recuperación no se analiza.

**Vuelta al estado base** (`restaurar_l2_por_etapas`):
1. Los 17 enlaces entre switches se suspenden.
2. Prioridades base: D1A‑SW 4096 y D2A‑SW 8192, leídas de vuelta.
3. Reconexión con evento de portadora (`arranque_por_etapas.reconectar`): primero los Po, después AA1, AA2, AA3 y AB1. El Vigilante (corte a 2 000 tramas/s) está en marcha.

Dura ~66 s.

| | run‑04 | run‑05 |
|---|---|---|
| Comprobación previa | PASS; raíz en D1A‑SW; la sonda cruza el uplink AA2 eth0 | **PASS; empieza limpia tras run‑04**: raíz en D1A‑SW, temporizadores sin discrepancias, camino comprobado |
| Corte al mover la raíz (H20→SRV1 / .1) | 0 / 0 ms | 0 / 10 ms |
| Verificación final | PASS | PASS |
| CPU máx. antes / falla / recuperación | 55 / 68 / 59 % | 52 / 67 / 64 % |
| Vigilante durante la reconexión | pico de 360 tramas/s, no salta | pico de 293 tramas/s, no salta |

**El corte de la recuperación (~55 s) es la propia reconexión por etapas** y no se analiza.

**Pendiente: falso positivo de bucle.** El vigía de la ejecución y el de cada etapa de `reconectar` (umbral absoluto de 200 tramas/s) marcan «bucle». Con el fondo G/k activo, el vaciado de las tablas MAC al reconectar inunda el tráfico de fondo: 343–416 tramas/s en AA1 eth2 a +57 s. Es inundación, no un bucle: los bucles medidos en R‑13 iban de 688 a 24 755 tramas/s y el corte de seguridad no saltó. Hay que ajustar el umbral de las etapas con tráfico (base medida o umbral más alto) antes de las campañas.

## 2. Rearranque automático en `run_campana.py`

Al relanzar una campaña con ejecuciones previas:
1. `verificar.py`.
2. Si falla: `arranque_por_etapas.py` en `<estado>/arranque-<fecha>/` y otra vez `verificar.py`.
3. Si sigue fallando: la campaña se detiene (`detenida` en `estado.json` y `campana.log`). Los rearranques quedan en `estado.json` → `rearranques`.

**Prueba** (`campanas/prueba-e2c/campana.log`): D1A‑R detenido a mano, como tras cortar una E3, y relanzada la campaña `prueba-e2c`.
- Verificación al relanzar: **FAIL** (RF‑06, RF‑02 y RF‑07).
- Rearranque por etapas: 5 minutos, código 0.
- Verificación tras el rearranque: **PASS**. La campaña continúa (no tenía ejecuciones pendientes) y termina.

## 3. RTT₅₀ y J base del modelo (`E0/P0-base-k1000/run-03` y `run-04`)

**Condiciones:**
- H20→SRV1, sin filtros de retardo de GNS3.
- k = 1:1000 con conformado completo (38 extremos, `bfifo` de 100 ms).
- Toda la instrumentación: sondas, capturas, vigía y verificación.
- **Fondo G/k del Tema 1** (`--fondo-g`, nuevo): por cada host de usuario (H10, H20, H30, H40), 0,09 Mbit/s de subida hacia SRV2 y 0,13 Mbit/s de bajada desde SRV2 (`iperf3 -R`), TCP pausado.

**Estimadores de J.** §8.1 no fija cómo se calcula, así que se calculan cuatro (`run_escenario.rtt`):
- variación entre sondas consecutivas (IPDV), media de |RTT_i − RTT_{i−1}|;
- J suavizado de RFC 3550;
- desviación típica;
- p95 − p50.

| H20→SRV1 | run‑03 | run‑04 | Objetivo | Error |
|---|---|---|---|---|
| **RTT₅₀** | **4,67 ms** | **4,75 ms** | 3,1 ms (2,79–3,41) | **+51 % / +53 %** |
| RTT p95 / mín. / máx. | 11,5 / 3,02 / 23,2 ms | 10,8 / 2,94 / 19,3 ms | | |
| **J (IPDV)** | **1,86 ms** | **2,17 ms** | 2,8 ms (2,52–3,08) | **−34 % / −23 %** |
| J (RFC 3550) | 1,85 ms | 2,16 ms | | |
| Desviación típica | 2,52 ms | 2,29 ms | | |
| p95 − p50 | 6,83 ms | 6,05 ms | | |
| H20→.1 (puerta de enlace), RTT₅₀ / J (IPDV) | 1,37 / 0,26 ms | 1,42 / 0,23 ms | | |
| Fondo por host, subida / bajada | 0,0901 / 0,1299 Mbit/s, sin pérdida ni retransmisiones | igual | 0,09 / 0,13 | ✓ |
| Sondas perdidas / descartes en colas | 0 / 0 | 0 / 0 | sin pérdida | ✓ |
| CPU máx. antes / ventana | 38 / 64 % | 48 / 55 % | ≤ 85 % | ✓ |

**Conclusiones:**
- **El modelo ya supera el RTT₅₀ objetivo sin añadir retardo.** Su RTT intrínseco es de ~4,7 ms. Sin conformado y sin fondo era de 5,1 ms (E0 del 25/11), así que no lo causa k. La causa es la emulación: 8 enlaces con uBridge y 4 OVS `netdev` en espacio de usuario, más 3 routers. Hasta la puerta de enlace, 3 enlaces y 2 OVS, ya son 1,4 ms.
- **Los filtros de retardo de §8.2.4 solo pueden subir el RTT**, así que el criterio de §8.2.5 (RTT₅₀ ±10 %) **no se puede cumplir** con el modelo actual.
- **J queda por debajo del objetivo** con el estimador IPDV, que es el más habitual. Buena parte de la J actual viene de la cola: con el fondo G/k, una sonda que llega detrás de una trama de 1 514 B espera hasta 12 ms a 1 Mbit/s (p95 de 11 ms, frente a 5,9 ms con 0,3 Mbit/s de fondo solo de subida). **G/k se sostiene sin pérdida**, así que esa parte del criterio se cumple.

## Propuesta para el criterio de E0 (§8.2, punto 5), a decidir

1. **J:** reproducirla con el filtro de *jitter* de GNS3 en el enlace núcleo→bloque B, en una calibración de 2–3 iteraciones, hasta J(IPDV) ≈ 2,8 ms ±10 %. Antes hay que confirmar con el Tema 1 el estimador de J que usaron, porque los cuatro dan entre 1,9 y 6,8 ms.
2. **RTT₅₀:** no se puede bajar añadiendo retardo. Opciones:
   - (a) **Recomendada:** declararlo como limitación del modelo (retardo intrínseco de la emulación ≈ 4,7 ms) y reformular el criterio como «RTT₅₀ ≤ RTT₅₀ objetivo + RTT intrínseco medido en E0 sin filtros», sin añadir retardo. La comparación GNS3↔PT se haría sobre los tiempos de convergencia, que no dependen de esta base.
   - (b) Probar a reducir la latencia intrínseca pasando OVS al *datapath* del núcleo (cambio de D‑15, ya descartado), si se quiere cumplir el criterio tal como está.
   - (c) Medir el RTT objetivo en un tramo más corto. No es equivalente a lo que midió el Tema 1, así que no lo recomiendo.
3. **SPEC §8.1:** actualizar en el remoto, porque sigue en `⟨TBD⟩`, y añadir la definición de J.
