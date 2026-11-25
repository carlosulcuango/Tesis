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

Con el evento de portadora aparece un **segundo corte de 0,5 a 2,0 s**: el segundo hueco de `fping`. Sin el evento era de ~0,1 s (`data/raw/gns3/bordes-rstp/banco/banco-fs.json`). Lo más probable es que ocurra en la restauración, porque al bajar y subir el bond se renegocian LACP y RSTP y el puerto raíz vuelve de `eth3` a `bond0`, como al reconectar un cable. No se registró cuándo ocurre cada hueco. Afecta a la medición de la **fase de recuperación** de E2 en GNS3, que pasa a incluir una renegociación como la de un enlace físico.

El mayor hueco (4,1–6,0 s) es la detección de la falla F‑S, que no tiene pérdida de portadora y solo se detecta por la caducidad de LACP o RSTP. No se mide aquí.
