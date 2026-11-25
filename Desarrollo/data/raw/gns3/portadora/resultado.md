# Restauración F‑S con evento de portadora y marca de bucle en meta.json (25/11/2026)

Decisión del usuario (25/11/2026) sobre el bucle residual de `data/raw/gns3/bordes-rstp/`:
- **(a)** restaurar las fallas F‑S con un evento de portadora;
- **(c)** hacer lo mismo al reconectar el acceso en `arranque_por_etapas.py`;
- **(b)** como seguridad, si se detecta un bucle al restaurar, marcar la ejecución en `meta.json` y no usar su fase de recuperación.

No se modificó el SPEC.

## Implementación

- `scripts/restauracion.py`:
  - **`restaurar_con_portadora`** agrupa los enlaces por puerto RSTP (los miembros de un bond van juntos), baja las interfaces de los dos extremos (**todos** los miembros del bond, porque si queda uno activo el bond conserva la portadora), espera 1 s, reactiva los enlaces y vuelve a subirlas;
  - **`Vigia`** mide tramas/s por puerto cada 0,5 s durante la ventana de restauración;
  - **`marcar_meta`** escribe en `meta.json` `bucle_en_restauracion` y `fase_recuperacion_valida`.
- Umbral de bucle: **200 tramas/s por puerto**. El nivel normal es ≤ 15 en el campus y ≤ 20 en el banco; los bucles residuales medidos iban de 688 a 24755. El corte de seguridad del vigilante, a 2000, sigue aparte.
- `analysis/meta_filtro.py`: `fase_recuperacion_valida(meta)` y la lista de ejecuciones excluidas.
- `scripts/arranque_por_etapas.py`: los Po de distribución (etapa 2) y los uplinks de cada acceso (etapa 3) se reconectan con `restaurar_con_portadora`, por grupos, cada 3 s, con `Vigia` en cada ventana.
- `scripts/rafaga_acceso.py --portadora` y `scripts/rafaga_banco.py fs --portadora` usan lo mismo y escriben un `meta.json` por repetición.
- La regla está documentada en `docs/escenarios/README.md`.

## Pruebas

### Campus: arranque completo y 3 reconexiones de AA1 (`campus.log`, `arranque/`, `campus-aa1/`)

| Prueba | Resultado |
|---|---|
| Arranque por etapas (capturas en AA1 y AA2) | Po y AA1, AA2, AA3 y AB1 reconectados **sin bucle**: pico de cada ventana de 8,1 a 8,7 tramas/s. Pico global del vigilante: 10,5 |
| AA1 rep. 1 | pico 10,5 tramas/s; máx. 19 copias de una trama; `meta.json`: fase válida |
| AA1 rep. 2 | pico 10,5; máx. 20 copias; fase válida. **Antes de reactivar, `po1` y `eth2` estaban en Designated Forwarding**: la situación que antes daba bucle |
| AA1 rep. 3 | pico 9,1; máx. 20 copias; fase válida. Mismo estado previo que en la rep. 2 |
| `verificar.py` (al final) | **RF‑02, RF‑04, RF‑05, RF‑06 y RF‑07 en PASS** (`verificacion.json`) |

Antes del evento de portadora, AA1 tuvo bucle en 2 de 3 reconexiones (283–286 copias y 688–863 tramas/s).

### Banco: 5 restauraciones F‑S del bond entero (`banco/banco-fs-portadora.json`, `banco/fs-portadora/rep*/meta.json`)

Flujo de E2 (§12.2): 10 s de base, suspensión de 60 s de los dos miembros del bond y restauración con evento de portadora, con `fping` H1→H2 cada 100 ms y ARP de difusión de fondo.

| Rep. | Durante la falla (SW2) | Pico en la ventana de restauración | Máx. copias | Bucle | Huecos de `fping` (los 2 mayores) | Después |
|---|---|---|---|---|---|---|
| 1 | `eth3` Root Forwarding | 12,9 tramas/s | 70 | no | 4,30 · 1,30 s | `bond0` Root · `eth3` Alternate |
| 2 | igual | 14,5 | 80 | no | 4,30 · 1,80 s | igual |
| 3 | igual | 13,2 | 84 | no | 6,00 · 1,60 s | igual |
| 4 | igual | 14,7 | 81 | no | 4,10 · 0,50 s | igual |
| 5 | igual | 14,8 | 82 | no | 5,40 · 2,00 s | igual |

Las ~80 copias son el nivel normal del banco: las peticiones ARP idénticas del generador más las BPDU. Antes del evento de portadora, 1 de 3 restauraciones del bond tuvo bucle (2045 copias, 1156,5 tramas/s).

**Resultado: 0 bucles** en 5 de 5 restauraciones del banco, en 3 de 3 reconexiones de AA1 y en las 5 reconexiones del arranque. `analysis/meta_filtro.py` no excluye ninguna ejecución.

## Efecto a tener en cuenta

Con el evento de portadora aparece un **segundo corte de 0,5 a 2,0 s**: el segundo hueco de `fping`. Sin el evento era de ~0,1 s (`data/raw/gns3/bordes-rstp/banco/banco-fs.json`). En esta primera serie no se registró cuándo ocurre cada hueco, y se supuso que se debía a la renegociación de LACP y RSTP al bajar y subir el bond. **Esa hipótesis se comprobó después y no se confirmó en lo que respecta a LACP:** el corte **no coincide con la renegociación de LACP**, que termina entre 0,9 y 1,1 s antes, sino con el **retorno del puerto raíz de RSTP de `eth3` a `bond0`** (ver la sección «¿El segundo corte coincide con la renegociación?»). Afecta a la medición de la **fase de recuperación** de E2 en GNS3, que incluye ese retorno al camino preferido, como al reconectar un enlace físico.

El mayor hueco (4,1–6,0 s) es la detección de la falla F‑S, que no tiene pérdida de portadora y solo se detecta por la caducidad de LACP o RSTP. No se mide aquí.

## ¿El segundo corte coincide con la renegociación? (3 repeticiones con eventos, 25/11/2026)

`scripts/rafaga_banco.py fs-eventos 3`: igual que antes (bond entero suspendido 60 s y restaurado con evento de portadora), registrando además con marca de tiempo (reloj de la computadora, el mismo de la captura y de `fping -D`) cada cambio en `/proc/net/bonding/bond0` (portadora del bond, miembros, agregador, socio LACP) y en el rol y estado RSTP de `bond0` y `eth3`. Cada switch se consulta cada 0,1 s. Evidencia: `banco/banco-fs-eventos.json`, `eventos-cronologia.txt`, `banco/eventos/rep*/meta.json` y `banco/capturas/eventos_*.pcap`.

| Rep. | Interfaces abajo / arriba | `bond0` Disabled | LACP renegociado (2/2 y socio) | **Puerto raíz de SW2 vuelve a `bond0`** | **Segundo corte de `fping`** | Bucle |
|---|---|---|---|---|---|---|
| 1 | +60,12 / +61,86 s | +60,44 s | +62,27 s (SW1) · +62,49 s (SW2) | **+63,35 s** | **+63,26 s, 1,50 s** | no |
| 2 | +60,14 / +61,88 s | +60,34–60,44 s | +63,27 s · +63,38 s | **+63,70 s** | **+63,55 s, 1,10 s** | no |
| 3 | +60,13 / +61,88 s | +60,41 s | +62,35 s · +62,57 s | **+63,43 s** | **+64,16 s, 0,50 s** | no |

t = 0 es la suspensión del bond. El primer corte (3,6–4,3 s desde t = 0) es la detección de la falla F‑S.

**Conclusión.** El segundo corte **no** lo provoca la renegociación de LACP: termina entre 0,9 y 1,1 s antes del corte, y mientras dura `bond0` está en Designated Discarding y el tráfico sigue por `eth3`. Tampoco lo provoca bajar las interfaces, porque `bond0` queda Disabled sin pérdidas. **Coincide con el cambio del puerto raíz de RSTP** de `eth3` a `bond0`, que es el retorno al camino de menor coste: empieza entre 0,1 s antes y 0,7 s después de ese cambio, con una resolución de unos 0,1 s, y dura de 0,5 a 1,5 s. Encaja con entradas MAC antiguas que apuntan al camino de `eth3` hasta que el cambio de topología se propaga y se vuelven a aprender. Es una inferencia: no se registraron las tablas MAC.

Sin el evento de portadora, ese retorno era casi inmediato (~0,1 s), porque `bond0` ya estaba en Forwarding, aunque con riesgo de bucle. Con el evento, `bond0` pasa por Discarding y negociación RSTP, como un enlace físico que se reconecta. Para E2 en GNS3, la fase de recuperación incluye este retorno al camino preferido, con un corte de 0,5–1,5 s.
