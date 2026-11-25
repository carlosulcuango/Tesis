# V‑03 — Event List leído por automatización (24/11/2026)

Herramienta: MCP `packet-tracer` 0.12.0 (Mats2208/MCP-Packet-Tracer, commit `bd3bc03`), que actúa a través del motor de scripts (*Script Modules*) de Packet Tracer 9.0.1. Topología: `../V-03-topologia-minima.pkt`. GNS3 detenido durante toda la prueba (servidor parado, 0 contenedores).

## Cómo se obtuvo

1. `pt_open_project(V-03-topologia-minima.pkt)` → 7 equipos y 10 enlaces. Dos `pt_fast_forward` en tiempo real hasta tener OSPF FULL, HSRP Active/Standby y `Po1(SU)`.
2. `pt_simulation_mode(on=True)` y 20 × `pt_simulation_step(forward, 100)`: de sim_time 102 232 a 200 359.
3. Lectura del Event List con `pt_send_raw`, usando **solo** los métodos que emplea el propio `pt_read_packet_trace` del MCP (`src/packet_tracer_mcp/infrastructure/generator/simulation_js.py`), cada uno dentro de `try/catch`. Hizo falta porque `pt_read_packet_trace` devuelve como máximo los primeros 200 eventos y aquí había 2 157. Código literal:

```js
try {
  var s = ipc.simulation();
  var n = s.getFrameInstanceCount();
  var out = [];
  for (var i = 0; i < n; i++) {
    try {
      var f = s.getFrameInstanceAt(i);
      if (!f) continue;
      var prev = f.getPreviousDevice();
      if (prev) continue;                      // solo eventos de origen (el equipo que emite)
      var d = f.getDevice();
      var op = null;
      try { if (f.getOutPortCount() > 0) { var o = f.getOutPort(0); op = o ? o.getName() : null; } } catch (e2) {}
      out.push([i, f.getStartSimTime(), d ? d.getName() : "", op, f.getUserTrafficType(), String(f.getDestinationString()), !!f.isFrameSent()]);
    } catch (e1) {}
  }
  reportResult(JSON.stringify({total: n, now: s.getCurrentSimTime(), origin: out}));
} catch (e) { reportResult("ERROR:" + e); }
```

   Tipos de tráfico (`getUserTrafficType`), según la tabla del MCP: 0 ICMP, 5 ARP, 6 CDP, 11 STP, 12 OSPF, 13 DTP, 21 LACP, 37 HSRP.
4. HSRP con 1/3: se volvió a aplicar `standby 10 timers 1 3` en D1 y D2 (ver `../06-hsrp-timers-persistencia.txt`). Luego 5 × `pt_simulation_step(forward, 100)` y la misma lectura desde el índice 2157, filtrando el tipo 37.
5. `ping -t`: en simulación, `ipc.network().getDevice("PC1").getCommandLine().enterCommand("ping -t 10.0.0.1")`, que es asíncrono según la skill. Después 3 × `pt_simulation_step(forward, 100)`, corte con `cl.enterChar(3, 0)` (Ctrl+C, documentado) y lectura de los ICMP en PC1 desde el índice 370. Un intento anterior con `pt_host_command` en simulación no sirvió: bloquea hasta su timeout sin que avance la simulación, y solo envió 1 Echo Request.
6. Análisis: `analysis/v03_event_list.py` (biblioteca estándar).

## Archivos

| Archivo | Contenido |
|---|---|
| `01-origen-pasivo.json` | 808 eventos de origen (de 2 157) entre sim_time 102 529 y 200 359. SHA‑256 `0d509bab64676a3d68711b1355700881cc0e7c24ac43f9bb85d1fab1c2caf928` |
| `01-analisis-pasivo.txt` | Intervalos por tipo, equipo y puerto |
| `02-hsrp-1-3.json`, `02-analisis-hsrp-1-3.txt` | Hellos HSRP con `timers 1 3` en vigor |
| `03-ping-t.json`, `03-analisis-ping-t.txt` | Echo Request y respuestas de `ping -t` desde PC1, con la salida de consola |

## Límites de esta lectura

- `getStartSimTime()` devuelve un **entero**. La unidad se infiere de los intervalos de protocolos de periodo conocido: OSPF P0 ≈ 10 000, OSPF P1 ≈ 1 000, DTP ≈ 30 000, CDP ≈ 60 000. Por tanto son **milisegundos**. No se leyó cómo **muestra** la interfaz la columna *Time(sec)*: la captura de la ventana del MCP solo funciona en Windows.
- No hay método documentado para leer ni cambiar los **filtros** del Event List. En los 98 s no apareció **ningún evento STP ni ARP**, aunque los 3650 y el 2960 envían BPDU y PC1 resolvió ARP. Lo más probable es que el filtro activo excluya STP y ARP; no está comprobado.
- No hay método documentado para el **PDU complejo periódico**, así que esa prueba no se hizo por automatización.
