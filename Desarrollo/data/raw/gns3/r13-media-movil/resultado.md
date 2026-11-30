# R‑13 con media móvil de 3 s en la recuperación (30/11/2026)

**Decisión del usuario (30/11/2026):** el vigía de la fase de recuperación (R‑13) pasa a usar la **media móvil de 3 s**, la misma del criterio por etapas. El umbral sigue siendo el mismo: **200 tramas/s sobre la base** de cada puerto. Antes se aplicaba a cada muestra de 0,5 s.

El SPEC no se modificó.

**Modelo:**
- arranque: `scripts/arranque_por_etapas.py` (`arranque/`, `arranque.log`). Sin bucles; pico de 12 tramas/s;
- `verificar.py`: PASS al principio (`verificacion-inicial/`) y después del bucle (`verificacion-tras-bucle/`).

## Cambio

**`restauracion.py`:**
- nueva constante `MEDIA_MOVIL_RECUPERACION_S = 3.0`;
- `Vigia` registra también `exceso_media_movil_max`: el mayor exceso de la media móvil sobre la base, con puerto, instante y fracción del umbral.

**`run_escenario.py`, paso 9:** `Vigia(leer, base=base_rest, media_movil_s=MEDIA_MOVIL_RECUPERACION_S)`.
- La base no cambia: es el máximo por puerto de la base previa y de los últimos 10 s de la falla.
- Se siguen registrando, como información, el pico por muestra, `exceso_max` y los tramos por encima de 200.

**`resumen_campana.py`:** si la ejecución tiene media móvil, muestra el exceso máximo de la media.

**Sin cambios:**
- el vigía de etapa: 500 tramas/s en media de 3 s, sin base;
- el corte del Vigilante, a 2 000 tramas/s;
- el vigía de la ventana de E0 y E1a, que sigue por muestra.

**Prueba sintética** (contadores simulados, base de 12):

| Caso | Resultado |
|---|---|
| Pico de 0,5 s a 247 tramas/s | No es bucle. Exceso máximo de la media: 39,2 (por muestra: 235) |
| 412 tramas/s sostenidas | **Bucle.** Exceso de la media: 400 |

## a) Reproceso sin conexión de E3 P1 F‑P de la piloto‑matriz

Script: `scripts/r13_reproceso.py` (nuevo). Salida: `reproceso-E3-P1.json` y `.txt`. Ejecuciones: `E3/P1-F-P-k1000/run-01` (la no válida, que se repitió), `run-02` y `run-03`.

**Método.** En la ventana de la recuperación, desde `t_restauracion_ms` hasta el final de la captura, se cuentan las tramas de cada captura de un puerto de switch vigilado. Se usa una rejilla de 0,5 s, como el vigía:
- tasa por muestra: criterio anterior;
- media de 3 s: criterio nuevo;
- base de `meta.json`, igual que en línea.

**Sentido de las tramas.** Las capturas recogen los dos sentidos y el vigía cuenta solo rx.
- Se quitan las tramas con MAC de origen aprendida en un puerto del lado propio del switch, sacado de la tabla MAC de `estado-pre`: en AA2, H20; en D2A‑SW, D2A‑R.
- También se quitan las tramas dirigidas a la MAC virtual VRRP (host → maestro D1A‑R, que salen hacia D1A‑SW).
- Lo que queda es la entrada más las tramas de control propias: una cota superior del rx.
- `AA2-eth0-entrada` ya es solo de entrada.

**Validación del método.** La tasa por muestra reprocesada en D2A‑SW eth1 reproduce la que midió el vigía en línea:

| | Reproceso por muestra | Vigía en línea (`exceso_max`) |
|---|---|---|
| run‑01 | 232,0 a +30,5 s | 234,8 a +30,5 s |
| run‑02 | 162,0 | 161,5 |
| run‑03 | 164,0 | 161,4 |

**Resultado:**

| Ejecución | En línea (por muestra) | Reproceso por muestra | **Media móvil de 3 s** | Exceso máx. de la media (puerto) |
|---|---|---|---|---|
| run‑01 | BUCLE | BUCLE | **PASS** | 150,0 (D2A‑SW eth1, +36,0 s) |
| run‑02 | PASS | PASS | **PASS** | 143,0 (D2A‑SW eth1) |
| run‑03 | PASS | PASS | **PASS** | 150,3 (D2A‑SW eth1) |

Los demás puertos con captura (AA2 eth0, AA2 eth1 y D2A‑SW eth2) quedan, con la media, entre −30 y +13 sobre su base.

**Las tres dan PASS con el criterio nuevo.** La run‑01 ya no se habría repetido.
- El margen es de unas 50 tramas/s (75 % del umbral). Es el tráfico de los hosts por el Po mientras los accesos aún cuelgan de D2A‑SW, al reconectar D1A‑SW.
- Las capturas solo cubren 4 de los puertos vigilados. El vigía en línea había señalado D2A‑SW eth1 como el puerto de mayor exceso en las tres, y ese puerto sí tiene captura.

## b) Bucle real controlado en AA3

`scripts/prueba_bucle_controlado.py --r13` (opción nueva).
- **Base:** máximo por puerto en los 10 s previos, como `run_escenario.py`.
- **Criterio:** media de 3 s > base + 200.
- **Montaje:** el mismo que el 27/11:
  - k = 1:1000;
  - eth0 y eth1 de AA3 fuera de OVS, unidas con un puente del núcleo sin STP y con las BPDU descartadas a la entrada;
  - el bucle se corta en cuanto el vigía lo detecta.
- **Sin fondo:** la base está entre 2 y 10 tramas/s.

| | Intento 1 (`bucle-controlado-intento1/`) | **Intento 2** (`bucle-controlado/`) |
|---|---|---|
| ¿Se formó el bucle? | **No** en 10 s: máximo de 19,9 tramas/s, con un patrón de ~8 tramas/s (anuncios VRRP) | **Sí**: 566 → 1 421 tramas/s por muestra desde +0,02 s |
| Detección | No había nada que detectar | **+1,03 s** desde la inyección, en AA1 eth2: media de 3 s = 433,1 sobre una base de 9,9 (ventana de 3,02 s; última muestra de 1 421) |
| Exceso máximo de la media | — | 470,3 (2,35 veces el umbral) a +3,04 s; después del corte decae: 288 → 51 → 1 |
| Corte | Por tiempo máximo (10 s) | Por el vigía, a +1,16 s |

**Primer intento.** El montaje quedó bien hecho: puente creado y BPDU descartadas. Aun así, las tramas no crecieron.
- En un diagnóstico manual posterior sin conformado (`diagnostico-bucle.txt`), el bucle sí se formó: unas 16 000 tramas/s en eth0 y eth1 de AA3, con D1A‑SW eth6 y D2A‑SW eth5 en Designated/Forwarding y 4 BPDU descartadas.
- El segundo intento, con conformado, también lo formó.
- La causa del primer fallo no está aclarada. Parece que el anillo necesita una trama de difusión que lo arranque mientras está cerrado, y con poco tráfico puede no aparecer en 10 s.
- Esto no afecta al vigía, que solo puede detectar un bucle que exista.

**Montaje deshecho:**
- AA3 vuelve a OVS con `configs/ovs/AA3.sh` (verificado);
- conformado retirado;
- `verificar.py`: PASS (`verificacion-tras-bucle/`).

## Margen del criterio nuevo

| Caso | Exceso máximo de la media de 3 s sobre la base | Umbral |
|---|---|---|
| Recuperaciones de E3 P1 con fondo G/k (run‑01 a 03, reproceso) | 143–150 | 200 |
| Bucle real controlado (cortado a +1,16 s) | ≥ 470 | 200 |
| Bucle real del 26/11 (sin cortar; media sin base) | 1 406 | 200 |
