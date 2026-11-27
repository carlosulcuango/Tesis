# Criterio de bucle sostenido en las etapas de reconexión: validación (26/11/2026)

El SPEC no se modificó. No se añadió ningún filtro de retardo y no se calibró J, por decisión del usuario.

- Arranque: `scripts/arranque_por_etapas.py` (`arranque/`). Se lanzó antes del cambio de criterio; sin tráfico no hubo picos.
- `verificar.py`: PASS antes (`verificacion-inicial/`) y al final (`verificacion-final/`).
- Modelo detenido.

## Cambio

**Criterio nuevo** (`restauracion.py`, decisión del usuario): en cada etapa de `arranque_por_etapas.reconectar`, hay bucle solo si un mismo puerto supera **500 tramas/s de forma sostenida durante 3 s seguidos**.
- Constantes: `UMBRAL_BUCLE_ETAPA = 500` y `SOSTENIDO_ETAPA_S = 3.0`.
- `Vigia(..., sostenido_s=...)` registra los tramos por encima del umbral (puerto, inicio, duración y pico).

**Alcance:** se aplica a las etapas de reconexión del arranque, de la restauración de E3 y de la vuelta al estado base de E4a.
- No se ha cambiado el vigía de la fase de recuperación de cada ejecución. Sigue con R‑13 / EL‑14: 200 tramas/s sobre la base. Cambiarlo afectaría a lo que dice el SPEC.
- Tampoco el corte de seguridad del Vigilante, a 2 000 tramas/s instantáneas.

**Prueba sintética** con contadores simulados:
- 400 tramas/s continuas: no es bucle.
- 600 tramas/s durante 2 s: no es bucle.
- 600 tramas/s durante 4 s: **bucle**, marcado a los 3,0 s.

## Validación 1: dos restauraciones de E4a, sin bucle (`E4a/P0-F-P-k1000/run-06` y `run-07`; k = 1:1000, fondo G/k)

| Etapa | run‑06, pico (tramas/s) | run‑07, pico | Tramos > 500 | ¿Bucle? |
|---|---|---|---|---|
| Po | 201 | 201 | ninguno | no |
| AA1 | 201 | 199 | ninguno | no |
| AA2 | **490** | 201 | ninguno | no |
| AA3 | 201 | 201 | ninguno | no |
| AB1 | **445** | 211 | ninguno | no |

- **Ninguna etapa marca bucle** (antes, con el umbral absoluto de 200, todas lo hacían).
- La inundación por el vaciado de las tablas MAC queda por debajo de 500 tramas/s y decae sola.
- Vigilante: pico de 375 y 216 tramas/s; no saltó.
- El vigía de la fase de recuperación (criterio R‑13 de 200, sin cambiar) sí marca bucle en run‑06: 581 tramas/s puntuales en AA2 eth2. En E4a esa fase no se analiza.

## Validación 2: un bucle real controlado (`bucle-controlado/`, `scripts/prueba_bucle_controlado.py`)

Con el conformado k = 1:1000, eth0 y eth1 de AA3 se sacan de OVS y se unen con un puente del núcleo sin STP, que **descarta los BPDU** a la entrada (`tc flower`), como un conmutador no gestionado. Se cierra el anillo D1A‑SW → AA3 → D2A‑SW → Po → D1A‑SW. Se corta a los 10 s y AA3 se reconfigura con `configs/ovs/AA3.sh`.

**Intentos previos, sin bucle:**
- Desactivar RSTP en el OVS de AA3: el OVS (`netdev`) **deja de reenviar del todo**, y los contadores tx no se mueven.
- Puente del núcleo sin filtro de BPDU: reenvía los BPDU y el RSTP de D1A‑SW y D2A‑SW bloquea el anillo (pico de 522 tramas/s durante 0,5 s).

**Resultado del tercer intento:** bucle real en 8 puertos a la vez (D1A‑SW eth6, D2A‑SW eth1, AA1 eth0/eth2, AA2 eth0/eth1, AA3 eth1, …).
- **Pico de 1 990 tramas/s** (AA1 eth2, a +6,3 s).
- Por encima de 500 tramas/s desde +0,7 s hasta el corte a +10,2 s, pero **a pulsos**: 1,5–2,5 s por encima y una muestra de 0,5 s a ~0, cada 2–2,5 s (a +3,75, +4,75, +6,76 y +9,77 s).
- El tramo continuo más largo por puerto es de **2,51 s**.
- Probable causa: la cola de 100 ms descarta las copias, la circulación se extingue y la reaviva la siguiente difusión (VRRP cada 1 s por VLAN, ARP).

**El criterio «500 tramas/s durante 3 s seguidos» NO detecta este bucle real.** La prueba no cumple lo pedido («sí debe detectarlo»).

**Alternativa evaluada con los mismos datos, a decidir:** la media móvil de 3 s por encima de 500 tramas/s.
- En el bucle real, el máximo por muestra supera 500 de media desde +1,74 s y llega a 1 406.
- En las restauraciones de E4a, los picos son puntuales (≤ 490 en una muestra), así que su media de 3 s queda muy por debajo de 500.

Otra opción es admitir huecos de una muestra dentro de los 3 s.

## Parametrización E0 (sin cambios, decisión del usuario)

- J sin calibrar hasta confirmar con el Tema 1 cómo la calcularon.
- RTT₅₀ base ≈ 4,7 ms como limitación del modelo, pendiente de que el tutor lo apruebe.
- No se ha añadido ningún filtro de retardo y no se ha editado §8.1.

## Decisión del usuario (27/11/2026)

El criterio pasa a la media móvil de 3 s > 500 tramas/s por puerto. Validación: `../vigia-media-movil/resultado.md`.
