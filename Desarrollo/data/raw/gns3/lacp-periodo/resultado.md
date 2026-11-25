# Periodo real de las LACPDU en GNS3 (DV‑08, 25/11/2026)

DV‑08 registra como límite de equivalencia que en PT no se puede configurar `lacp rate fast` y que «se observan LACPDU cada 1 s en ambos entornos». En V‑03 se midió PT (1000–1004 ms en el *Event List*), pero en GNS3 solo estaba configurado (`lacp_rate fast`), sin medir. Esta prueba lo mide.

## Método

- Campus arrancado con `scripts/arranque_por_etapas.py` (`arranque/`): sin bucles, pico de 10,7 tramas/s.
- Captura de **60,1 s** (uBridge, API de GNS3), desde las 15:14:44 (−05:00), en dos enlaces:
  - **miembro del bond AA1↔D1A:** D1A‑SW `eth3` ↔ AA1 `eth0` (`po2` / `po1`);
  - **miembro del Po entre distribuciones:** D1A‑SW `eth1` ↔ D2A‑SW `eth1` (`po1` / `po1`).
- `analysis/lacp_periodo.py`: toma las LACPDU (ethertype 0x8809, subtipo 1), las separa por sentido (MAC de origen) y calcula el intervalo entre consecutivas y los bits de estado del actor y del socio (802.1AX: bit 0 *Activity*, bit 1 *Timeout*, bit 3 *Synchronization*).
- Estado de los bonds al terminar: `bonding_*.txt` (`/proc/net/bonding`).

## Resultado (`analisis.json`)

| Enlace | Sentido (origen) | LACPDU en 60 s | Intervalo medio | Mín. | Máx. | Timeout corto (actor / socio) | Activo · Sincronizado |
|---|---|---|---|---|---|---|---|
| AA1↔D1A | D1A‑SW `eth3` (02:42:44:df:73:03) | 58 | **1040,0 ms** | 1038,0 | 1041,9 | sí / sí | sí · sí |
| AA1↔D1A | AA1 `eth0` (02:42:c0:d8:25:00) | 58 | **1040,0 ms** | 1039,0 | 1041,0 | sí / sí | sí · sí |
| D1A↔D2A | D1A‑SW `eth1` (02:42:44:df:73:01) | 57 | **1040,0 ms** | 1039,0 | 1041,0 | sí / sí | sí · sí |
| D1A↔D2A | D2A‑SW `eth1` (02:42:a9:08:78:01) | 58 | **1040,0 ms** | 1038,9 | 1041,1 | sí / sí | sí · sí |

`/proc/net/bonding`: `LACP rate: fast` y `LACP active: on` en AA1 `po1`, D1A‑SW `po1` y `po2`, y D2A‑SW `po1`.

## Conclusión

- **La tasa rápida de LACP está activa en los dos extremos de los dos enlaces.** Cada LACPDU lleva a 1 el bit *Timeout* del actor y del socio, así que cada extremo pide al otro el periodo rápido y lo recibe.
- **El periodo real en GNS3 es de 1040 ms** (1038–1042 ms), estable y simétrico. En PT se midió 1000–1004 ms (V‑03). Los dos corresponden al periodo rápido de 1 s de 802.1AX. La diferencia de ~40 ms es propia de la implementación del *bonding* de Linux, que ejecuta su máquina de estados LACP en pasos de unos 100 ms; no se ha estudiado más. Es irrelevante frente a la resolución de los escenarios.
- Queda confirmada con medición en GNS3 la afirmación de DV‑08, «LACPDU cada 1 s en ambos entornos». La precisión de 1040 ms frente a 1000–1004 ms se puede llevar al SPEC si se quiere. **No se modificó el SPEC.**
