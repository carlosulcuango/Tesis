# V‑03: respuestas de la sonda de Packet Tracer a 10 ms en línea base (19/12/2026)

**Motivo:** sexta revisión del tutor (18/12/2026), observación A1. El 17/12 constaban 11 solicitudes y solo 4 respuestas.

**Condiciones:** Packet Tracer 9.0.1, copia de `pt/campus_tesis_PT.pkt` (el original no se abrió), modo simulación con *Constant Delay*, sin fallas. Sonda: PDU complejo periódico de 10 ms, H10 → SRV1 (10.20.100.11). Instantes leídos del *Event List* con el *Script Engine* (`getStartSimTime`), en ms desde el primer envío.

## Resultado

| Prueba | Estado previo | Ventana | Solicitudes | Respuestas | En camino al terminar | Perdidas |
|---|---|---|---|---|---|---|
| 1. ARP resuelto | 30 pings previos en tiempo real; los 10 últimos, con respuesta | 1 000 ms | 101 | 99 | 2 | **0** |
| 2. ARP borrado | `arp -d` en H10 y SRV1 y `clear arp-cache` en los seis routers | 200 ms | 21 | 19 | 2 | **0** |
| 3. Arranque en frío | `.pkt` recién abierto, rutas OSPF instaladas en los dos sentidos y sin ningún tráfico previo | 320 ms | 33 | 20 | 2 | **11** |

- En la prueba 1 cada respuesta llega **12 ms** después de su solicitud, sin excepción.
- En la prueba 2 solo se retrasa la primera respuesta (20 ms). `clear arp-cache` no deja fríos a los routers: vuelven a pedir enseguida las entradas que tenían (salen como *Incomplete* justo después). Por eso hizo falta la prueba 3.
- En la prueba 3 los 11 descartes ocurren entre los 5 y los 149 ms. **Todas las sondas enviadas desde los 150 ms con tiempo de volver reciben respuesta.**

## Causa

La pérdida es **real dentro del simulador**, no un error de lectura del *Event List*. Los 11 descartes tienen el mismo motivo en el registro de decisiones de la trama:

> The next-hop IP address is not in the ARP table. The ARP process tries to send an ARP request for that IP address and drops this packet.

Cada router descarta el primer paquete hacia cada siguiente salto que no tiene resuelto. ECMP reparte las sondas entre varios caminos, así que los descartes se repiten en cada tramo: D1A (2), C1 (3), C2 (3), D1B (1), D2B (1) y D2A (1). Los hosts no descartan: retienen el paquete hasta resolver.

La sesión del 17/12 no guardó el motivo de cada descarte, así que no se puede demostrar que su causa fuera la misma; el patrón (respuestas salteadas al principio) es el de la prueba 3.

## Consecuencia para la campaña (propuesta)

1. El intervalo de 10 ms es válido: con el ARP resuelto la línea base no pierde sondas.
2. Antes de inyectar cada falla se lanza la sonda y se exige una ventana previa **sin pérdidas de al menos 200 ms** (20 sondas). Si hay alguna pérdida, se prolonga hasta cumplirla.
3. Tras la falla, un camino que no se haya usado antes puede sumar descartes por ARP. Forman parte del corte, pero se anotan aparte, leyendo el motivo del descarte.

Alcance: solo se probó H10 → SRV1. La ventana previa comprueba el resto de pares en cada ejecución.

## Archivos

- `arp-resuelto.csv`, `arp-borrado.csv`, `arranque-en-frio.csv`: solicitudes, respuestas y descartes por ARP.
- `arp-resuelto-event-list.png`, `arranque-en-frio-event-list.png`: estado de Packet Tracer al terminar las pruebas 1 y 3.
