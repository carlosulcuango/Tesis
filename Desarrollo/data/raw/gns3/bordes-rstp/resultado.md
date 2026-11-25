# Validación de los bordes RSTP en OVS (25/11/2026)

Decisión del usuario (25/11/2026), a partir de `data/raw/gns3/rafaga-aa1/`:
- `rstp-port-auto-edge=false` en todos los puertos **entre switches** (bonds y troncales);
- `rstp-port-admin-edge=true` en el troncal interno **Dx‑SW → Dx‑R**;
- los puertos de host sin cambios (`admin-edge=true`).

Implementado en `scripts/modelo.py` (`RSTP_AUTO_EDGE_ENTRE_SWITCHES`) y `scripts/generar_configs.py`. `scripts/arranque_por_etapas.py` lo verifica en cada OVS y aborta si falta. No se modificó el SPEC.

## 1. Arranque completo por etapas, con capturas en AA1 y AA2 (`arranque/`)

- Sin incidencias y sin reintentos de router.
- Vigilante: **252 muestras, pico de 11,0 tramas/s**, ninguna muestra por encima de 50. Antes del cambio, los picos al conectar el acceso fueron 228, 263, 1200 y 2374 tramas/s.
- Capturas de la conexión de AA1 (3 uplinks y Po D1A–D2A) y AA2 (2 uplinks y Po): **máx. 15 copias de una misma trama** (LACPDU y BPDU periódicas) y **≤ 7 tramas por 100 ms**. Sin bucle.

## 2. Reconexión repetida de cada acceso, 3 veces por switch (`repeticiones/`, `scripts/rafaga_acceso.py`)

En cada repetición se suspenden sus uplinks 15 s, se capturan los uplinks y el Po del bloque, y se reactivan cada 3 s en el orden del arranque.

| Switch | Rep. | Pico (muestreo 0,5 s) | Máx. copias de una trama | ¿Bucle? |
|---|---|---|---|---|
| AA1 | 1 | **863,4** tramas/s | **283** (IPv6 de hosts) | **sí, < 1 s** |
| AA1 | 2 | 28,4 | 19 | no |
| AA1 | 3 | **688,3** | **286** (anuncios VRRP) | **sí, < 1 s** |
| AA2 | 1–3 | 9,0 · 9,0 · 12,3 | 16 | no |
| AA3 | 1–3 | 12,0 · 9,0 · 9,1 | 17 | no |
| AB1 | 1–3 | 4,5 · 4,5 · 4,5 | 16 | no |

**`verificar.py` después de las 12 repeticiones: RF‑02, RF‑04, RF‑05, RF‑06 y RF‑07 en PASS** (`verificacion.json`).

### Por qué AA1 aún hace bucle (`diagnostico-aa1.txt`)

AA1 se siguió segundo a segundo mientras estaba aislado, con los 3 uplinks suspendidos a la vez:

| t | Estado de AA1 |
|---|---|
| ≈ 4,7 s | Caduca la información RSTP de `po1`, que pasa a Designated Discarding. `eth2`, con información aún válida, pasa **de Alternate a Root Forwarding** (transición rápida a raíz). |
| ≈ 5,8 s | Caduca la de `eth2`: AA1 se declara raíz y `eth2` queda en **Designated Forwarding**, sin volver a Discarding. |
| 7,0 → 9,3 s | `po1`, sin recibir *agreement*, pasa de Discarding a Learning y a **Forwarding**, en ~2 s por etapa. |

Con el enlace suspendido, cada puerto conserva la portadora pero no recibe nada. RSTP termina dejando los dos extremos en Forwarding aunque no haya *auto-edge*. Al restaurar, reenvían hasta el primer intercambio de BPDU, y si en ese instante circula difusión o multicast (VRRP, IPv6) se forma un bucle de menos de 1 s. En AA2, AA3 y AB1 también se observaron puertos en Designated Forwarding antes de reactivar, pero en estas 9 repeticiones no coincidió difusión con esa ventana.

Después de cada restauración, LACP se renegocia: al terminar, los cuatro bonds del bloque A tienen 2/2 miembros con su socio.

## 3. Banco: suspensión y restauración como las F‑S de E2 (`banco/`, `scripts/rafaga_banco.py fs`)

Configuración nueva (`auto-edge=false` en `bond0` y `eth3`). Flujo de §12.2: 10 s de base, **suspensión de 60 s** y restauración con 20 s de observación; `fping` H1→H2 cada 100 ms y ARP de difusión de fondo.

| Rep. | Falla F‑S | SW2 durante la falla | Bucle al restaurar | Mayor hueco de `fping` |
|---|---|---|---|---|
| 1 | bond entero (como un uplink, E2b) | `eth3` Root Forwarding; `bond0` Designated Forwarding | no (14,7 tramas/s, 69 copias) | 5,30 s |
| 2 | bond entero | igual | no (13,2; 72) | 4,70 s |
| 3 | bond entero | igual | **sí: 1156,5 tramas/s, 2045 copias** a +1,2 s; huecos de 0,4 y 0,3 s | 4,10 s |
| 4 | un miembro (E2a) | `bond0` Root; `eth3` Alternate | no (14,8; 87) | 2,40 s |
| 5 | enlace alternativo | `eth3` Designated Forwarding | no apreciable (57,0; 144) | 0,10 s |

## Conclusión

1. **El cambio elimina el bucle del arranque** (pico de 11 tramas/s) y el que causaba el *auto-edge*. RF‑02 a RF‑07 siguen en PASS.
2. **Queda un bucle transitorio residual al restaurar un enlace suspendido** que forma parte de un camino redundante: 2 de 3 en AA1 y 1 de 3 con el bond en el banco. Dura menos de 1 s, pero contamina el tráfico. No se debe a la configuración, sino a que **en GNS3 suspender un enlace no quita la portadora** (V‑01, DV‑07): para RSTP el enlace está «mudo», y los dos extremos acaban en Forwarding.
3. **Afecta a los escenarios con inyección F‑S** (*suspend link*, D‑13) en la **fase de restauración** de E2b/E2c y a la reconexión de enlaces en el arranque. No afecta a E2a (un miembro del bond) ni a fallas por portadora (F‑P).

## Opciones para decidir (no aplicadas)

- **(a) Restaurar con un evento de portadora:** al terminar la falla F‑S, hacer `ip link set <if> down` / `up` en los dos extremos del enlace antes o después de reactivarlo, para que RSTP vea la subida del enlace y arranque en Discarding. Esto cambia solo el método de restauración y hay que probarlo.
- **(b) Mantener la restauración por *unsuspend*** y registrar el bucle transitorio como límite del entorno (causa b), marcando o descartando la fase de recuperación afectada.
- **(c) En el arranque**, aplicar el mismo evento de portadora al reconectar cada acceso.
