# Fallo de uBridge al parar capturas largas: prueba aislada (25/11/2026)

**uBridge 1.0.1** (`ubridge -v`). GNS3 2.2.61. Campus arrancado con `arranque_por_etapas.py` (`arranque.log`, sin bucles).

**Fallos anteriores** (`journalctl -k`; `dmesg` necesita privilegios, «Operación no permitida»):

    15:32:14 kernel: traps: ubridge[1147750] general protection fault ip:7e3b41e8c0eb sp:7e3b37fe69d0 error:0 in libc.so.6[8c0eb,...]
    15:51:34 kernel: traps: ubridge[1347510] general protection fault ip:76d58128c0eb sp:76d5767e39d0 error:0 in libc.so.6[8c0eb,...]

En los dos fallos, la dirección dentro de libc es la misma: desplazamiento 0x8c0eb.

**Prueba** (`prueba.txt`): H20 → SRV1 y H20 → 10.10.20.1, con `fping -l -p 10 -D` a 100 sondas/s por destino.
- **A:** una captura de 200 s en D1A‑SW5 ↔ AA2‑0 y `stop_capture`.
- **B:** tres capturas simultáneas de 200 s en el uBridge de D1A‑SW: el uplink y los dos miembros del Po.

| Intento | stop_capture | uBridge vivos después | Fallos en el núcleo |
|---|---|---|---|
| A | OK (0,01 s) | 20 / 20 | ninguno |
| B | OK (0,01–0,02 s cada una) | 20 / 20 | ninguno |

**No se reprodujo.** La diferencia con las ejecuciones que fallaron es que en ellas, durante la captura, se bajó durante 60 s la interfaz del otro extremo del enlace capturado (AA2 `eth0`, falla F‑P), se volvió a subir y se ejecutó `verificar.py`. Es una hipótesis **no comprobada**: no se dedicó más tiempo, por el límite de 20 minutos.

**Decisión aplicada:** las campañas capturan con `captura_ns.py` y no con uBridge (`../captura-reloj/resultado.md`). Las capturas pcap de A y B quedaron en la carpeta del proyecto GNS3 (unos 21 MB), fuera de `data/raw`. Su contenido no se analiza.
