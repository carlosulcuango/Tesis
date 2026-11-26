# V‑02 con detección por portadora, captura nueva en E3 y E4a (P0, F‑P, n = 1, k = 1:1000) (26/11/2026)

Son pruebas del script, no una campaña. El SPEC no se modificó.

- Arranque: `scripts/arranque_por_etapas.py` (`arranque/`, `arranque.log`). Sin bucles; pico de 10,0 tramas/s.
- `verificar.py`: PASS antes (`verificacion-inicial/`) y al final (`verificacion-final/`).
- La prioridad RSTP de D2A‑SW quedó en 8192 (`prioridad-final.txt`), con D1A‑SW como raíz (RF‑04).
- Modelo detenido.
- Las dos ejecuciones llevan conformado completo (38 extremos, `bfifo` de 100 ms) y T‑fondo de 0,3 Mbit/s repartido entre H10, H20, H30 y H40 hacia SRV2.

## 1. V‑02

**Detección por portadora.** `v02_anclaje.py` reconoce también `NSM[…]: Full (KillNbr)`, que es la interfaz que pierde la portadora, además de `InactivityTimer`, que es el *dead*. Cada router registra `causa_det`.

Releído `E2c/P0-F-P-k1000/run-01` con los mismos logs (`v02.reanalisis`):

| Router | T_det | Causa | T_spf | T_fib / t_ruta |
|---|---|---|---|---|
| D1A‑R | **9 ms** | portadora (KillNbr) | 6 ms | T_fib 21 ms |
| C1 | 34 492 ms | *dead* (InactivityTimer) | 4 ms | ruta cambiada a +35 ms por el LSU de D1A‑R |

**Captura nueva en E3.** Se añadió C2 eth2, hacia D2A‑R, que está vivo. En `E3/P0-F-P-k1000/run-02` el anclaje sale **5,9 ms** (2 pares, 5,5–6,3 ms). Antes no había pares.

`E3/P0-F-P-k1000/run-02`:
- T_out: 5 610 ms en la falla (ejecuciones anteriores: 3 680–5 060) y 1 990 ms en la recuperación.
- CPU máx.: 52 / 60 / 72 %.
- C1 y C2 detectan por *dead* a 39 550 ms; la ruta de C1 cambia a 39 566 ms.
- El conformado se reaplicó a D1A‑R y D1A‑SW tras rearrancarlos.

## 2. E4a: desalineación raíz/FHRP (`E4a/P0-F-P-k1000/run-01`)

**Implementación** (`run_escenario.py`, tipo «raíz»):
- **Inyección:** `ovs-vsctl set bridge br0 other_config:rstp-priority=0` en D2A‑SW. ELECCIÓN: prioridad 0; D1A‑SW tiene 4096. VRRP no se toca.
- **Restauración:** vuelve la prioridad de `modelo.py`, 8192.
- **Comprobación previa:** la sonda va por el uplink preferido, AA2 eth0 → D1A‑SW.
- **Instantáneas** en cada frontera de fase: contadores del Po (bond po1, desde `/proc`, sin `docker exec`), puertos raíz, raíz de cada switch y en qué puerto aprende cada switch la MAC virtual de VRRP 20 y la de H20. Van a `meta.json` → `instantaneas` y `e4a`.

### Camino subóptimo durante la falla

| | Antes (raíz D1A‑SW) | Con la raíz en D2A‑SW |
|---|---|---|
| Puerto raíz AA1 / AA2 / AA3 | po1 / eth0 / eth0 (hacia D1A‑SW) | **eth2 / eth1 / eth1** (hacia D2A‑SW) |
| D2A‑SW: MAC de H20 / MAC virtual | po1 / po1 | **eth4 (AA2) / po1** |
| D1A‑SW: MAC de H20 / MAC virtual | eth5 (AA2) / eth0 (D1A‑R) | **po1** / eth0 (D1A‑R) |
| Maestro VRRP | D1A‑R | D1A‑R (sin cambios) |

**Camino durante la falla:** H20 → AA2 eth1 → **D2A‑SW** → **Po D2A‑SW→D1A‑SW** → D1A‑SW eth0 → **D1A‑R** (la MAC virtual), tal como pide §9.2.

### Carga en el Po entre distribuciones (capacidad conformada de 10 Mbit/s)

| Fase | D2A‑SW → D1A‑SW | D1A‑SW → D2A‑SW |
|---|---|---|
| Antes (10 s) | 0,099 Mbit/s (130 paq/s) | 0,004 Mbit/s (7 paq/s) |
| **Falla** (61 s) | **0,474 Mbit/s (226 paq/s)**, ×4,8 | **0,084 Mbit/s (104 paq/s)**, ×21 |
| Recuperación (60 s) | 0,141 Mbit/s (137 paq/s) | 0,046 Mbit/s (97 paq/s) |

- Con la raíz en D2A‑SW, todo el tráfico de subida de los tres accesos hacia la puerta de enlace cruza el Po: fondo, sondas y control.
- Antes ya lo cruzaba la vuelta que entra por D2A‑R (ECMP del núcleo).
- Con k = 1:1000 la carga es pequeña (4,7 % de 10 Mbit/s), porque el fondo es de 0,3 Mbit/s.

### Corte transitorio

| Momento | H20→SRV1 | H20→.1 |
|---|---|---|
| **Al mover la raíz a D2A‑SW** | **0 ms** | **10 ms** (1 sonda) |
| **Al devolverla a D1A‑SW** (restauración) | tramo más largo de **26 430 ms**, desde +17,7 s; 3 265 sondas perdidas | 770 ms; 405 sondas |

**CPU** (media / máx.): antes 38 / 52 %, falla 36 / 64 %, **recuperación 38 / 87 %**. La recuperación queda **no válida** por bucle y por CPU (EL‑14, R‑04).

### Hallazgo: conteo a infinito de RSTP al devolver la raíz

Al subir la prioridad de D2A‑SW de 0 a 8192, D2A‑SW anuncia ya a +0,6 s su nuevo ID de raíz (8192). Pero la información de la raíz antigua (0/fc:e8:4d) sigue circulando entre AA1, AA2, AA3 y D1A‑SW, y su coste crece en cada vuelta: 7, 11, 14, 19, 23, 29, 33, … 73. Así hasta +16,7 s, cuando caduca y D1A‑SW (4096) queda como raíz. Lo muestran los BPDU de las capturas (`bpdu-restauracion.txt`).

- **Bucle transitorio:** mientras tanto, hay puertos en Forwarding con información obsoleta.
  - Primer exceso del vigía: 614 tramas/s en AA2 eth0, a +7,5 s.
  - Pico: 1 979 tramas/s en AA1 eth2, a +16 s, justo por debajo del corte de seguridad de 2 000.
  - En el uplink de AA2: 1 522–1 652 tramas/s entre +11 y +16 s.
  - Las colas de AA1 eth2 y D1A‑SW eth6 descartaron 108 y 106 paquetes.
- **El corte de 26,4 s** empieza al terminar el bucle (+17,7 s) y solo afecta a SRV1. Hipótesis, sin verificar: entradas MAC mal aprendidas durante el bucle, o inundación, hasta que se reaprenden. AA2 eth0 pasa de ~120 a ~300 tramas/s estables entre +18 y +39 s.
- **Causa:** es el conteo a infinito conocido de 802.1w cuando la raíz empeora su prioridad: la información antigua solo desaparece por *Max Age* o por número de saltos. No es un fallo del script.
- **Comparación con PT:** se espera divergencia o coincidencia según cómo restaure PT. Queda por clasificar.

## Pendiente o a decidir

- **Restaurar E4a sin bucle**, por ejemplo:
  - (a) quitar la prioridad de D2A‑SW con evento de portadora en sus enlaces entre switches, como en R‑13;
  - (b) subir primero la prioridad de D1A‑SW por encima de la de D2A‑SW, de modo que la nueva raíz sea mejor que la antigua y no haya información obsoleta mejor que la vigente, y después devolver D2A‑SW;
  - (c) aceptar el bucle como hallazgo y dejar la recuperación marcada como no válida.
- **E4a, n = 1:** repetir para confirmar el conteo a infinito y el corte de 26 s.
- **Corte de 26,4 s tras el bucle:** comprobarlo con las tablas MAC (`--monitor-l2`).

## Decisión del usuario (26/11/2026)

- La ejecución `E4a/P0-F-P-k1000/run-01` (inyección con D2A‑SW a 0 y restauración en un solo paso) **queda como hallazgo documentado y no se repite**:
  - conteo a infinito de RSTP al empeorar la prioridad de la raíz;
  - bucle transitorio;
  - corte de 26,4 s;
  - BPDU en `bpdu-restauracion.txt`.
- La restauración pasa a la **opción b**: ver `../E4a-opcion-b/resultado.md`.
