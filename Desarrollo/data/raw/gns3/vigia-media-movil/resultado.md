# Criterio de bucle por media móvil de 3 s en las etapas de reconexión: validación (27/11/2026)

El SPEC no se modificó.

- Arranque: `scripts/arranque_por_etapas.py` (`arranque/`, `arranque.log`), ya con el criterio nuevo. Ninguna etapa marca bucle; pico de 13,9 tramas/s.
- `verificar.py`: PASS al principio (`verificacion-inicial/`), antes del bucle (`verificacion-pre-bucle/`) y al final, con AA3 otra vez en OVS (`verificacion-final/`).
- Modelo detenido.

## Cambio

**Criterio nuevo** (`restauracion.py`, decisión del usuario del 27/11/2026): en cada etapa de `arranque_por_etapas.reconectar`, hay bucle si la **media móvil de 3 s** de las tramas/s de un mismo puerto supera **500**. Sustituye a «500 tramas/s durante 3 s seguidos» (26/11), que no detectaba el bucle real a pulsos (`../vigia-sostenido/resultado.md`).
- Constantes: `UMBRAL_BUCLE_ETAPA = 500` y `MEDIA_MOVIL_ETAPA_S = 3.0`.
- `Vigia(..., media_movil_s=...)`:
  - la media es exacta: diferencia de contadores rx sobre la ventana, (rx(t) − rx(t − 3 s)) / 3 s;
  - solo se evalúa con la ventana completa;
  - registra la media móvil máxima global y por puerto (`media_movil_max`, `media_movil_max_por_puerto`) y su serie (`Vigia.medias`).
- Siguen registrándose los tramos de muestras por encima de 500 (`tramos_sobre_umbral`), como información.

**Alcance:** las mismas etapas que antes: arranque, restauración de E3 y vuelta al estado base de E4a.
- No se ha cambiado el vigía de la fase de recuperación (R‑13: 200 tramas/s sobre la base).
- Tampoco el corte de seguridad del Vigilante, a 2 000 tramas/s.

**Prueba sintética** (contadores simulados):
- pico suelto de 490 tramas/s durante 0,5 s sobre 100 de fondo: no es bucle (media máxima de 165);
- 450 tramas/s continuas: no es bucle;
- 1 500 tramas/s continuas: **bucle** a los 3,0 s;
- pulsos de 2 s a 1 500 y 0,5 s a 0: **bucle** a los 3,0 s (media de 1 250).

## Validación 1: dos restauraciones de E4a, sin bucle (`E4a/P0-F-P-k1000/run-08` y `run-09`; k = 1:1000, fondo G/k)

Media móvil de 3 s máxima en cada etapa de la vuelta al estado base, con el pico de una sola muestra entre paréntesis:

| Etapa | run‑08 | run‑09 | ¿Bucle? |
|---|---|---|---|
| Po | 199,3 (201) | 199,3 (201) | no |
| AA1 | 199,2 (201) | 199,2 (201) | no |
| AA2 | **268,9** (**620**, AA2 eth2) | 234,7 (416) | no |
| AA3 | 199,4 (201) | 199,0 (201) | no |
| AB1 | 204,1 (213) | **254,0** (435) | no |
| **Máximo de la restauración** | **268,9 tramas/s** (AA2 eth2) | **254,0 tramas/s** (AA2 eth0) | **no** |

- **Ninguna etapa marca bucle.** La media móvil máxima es como mucho el 54 % del umbral.
- En run‑08 hubo una muestra suelta de 620 tramas/s (AA2 eth2, por el vaciado de las tablas MAC). Con un umbral por muestra habría marcado bucle; con la media de 3 s queda en 269.
- Vigilante: pico de 242 y 340 tramas/s; no saltó.
- Falla: T_out de 0/0 ms y 10/0 ms (H20→SRV1 / .1). CPU máx. de la falla 65 % y de la recuperación 59 %. Verificación de la recuperación: PASS.
- El vigía de la fase de recuperación (R‑13, sin cambiar) marca bucle en las dos: 514 y 510 tramas/s puntuales en AA2 eth2 sobre una base de 247–253. En E4a esa fase no se analiza (`recuperacion_analizada: false`).

## Validación 2: el bucle real controlado de AA3, detectado (`bucle-controlado/`, `scripts/prueba_bucle_controlado.py`)

Es el mismo montaje que el 26/11: k = 1:1000, eth0 y eth1 de AA3 fuera de OVS y unidos con un puente del núcleo sin STP que descarta los BPDU. La prueba corta el bucle en cuanto el vigía lo detecta.

| Medida | Valor |
|---|---|
| **Detección** | **+2,74 s** desde la inyección, en AA1 eth2: media de 3 s = 598,0 tramas/s (ventana de 3,01 s; última muestra de 1 136) |
| **Media móvil máxima** | **598,0 tramas/s** (AA1 eth2), en el instante de la detección. Después del corte decae: 591 → 565 → 436 → 256 → 67 → ~6 |
| Otros puertos en el bucle (media máx.) | AA2 eth0 597,0 · AA2 eth1 590,4 · AA1 eth1 585,7 · D1A‑SW eth6 464,6 · AA3 eth1 464,6 · D2A‑SW eth2 460,3 |
| Pico por muestra | 1 160 tramas/s (AA1 eth1, +2,24 s) |
| Serie de la media (máx. entre puertos) | +0,2 s: 95 · +1,2 s: 229 · +2,2 s: 415 · **+2,7 s: 598** |
| Base antes de la inyección | ~6 tramas/s (sin fondo) |

- **El criterio detecta el bucle real.**
- La media máxima (598) queda limitada porque el bucle se corta al detectarlo. El 26/11, sin corte, el mismo bucle llegó a una media de 1 406 tramas/s y a picos de 1 990.
- El 26/11 se había estimado la detección a +1,74 s con esos datos. Hoy la media tarda 2,7 s en pasar de 500 porque el bucle crece más despacio en los primeros 2 s (picos de 760–1 160 frente a ~2 000).

**Montaje deshecho:**
- en AA3 no queda `lb0` ni el qdisc `ingress` de eth0;
- eth0, eth1 y eth2 están en `br0` con `rstp_enable=true` (`configs/ovs/AA3.sh`, verificado);
- no hizo falta reconectar los enlaces de AA3;
- el conformado se retiró.

Con el modelo así, la verificación final da PASS.

## Margen del criterio

| Caso | Media móvil de 3 s máxima | Umbral |
|---|---|---|
| Restauraciones de E4a con fondo G/k (run‑08, run‑09) | 269 / 254 | 500 |
| Bucle real (27/11, cortado a la detección) | ≥ 598 | 500 |
| Bucle real (26/11, sin cortar) | 1 406 | 500 |
