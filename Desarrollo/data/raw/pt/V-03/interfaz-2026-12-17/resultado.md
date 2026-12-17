# V‑03: comprobaciones en la interfaz de Packet Tracer (17/12/2026)

Packet Tracer 9.0.1 en Linux, modelo `pt/campus_tesis_PT.pkt` (versión del commit 889e398), modo simulación con *Constant Delay* activado. Las comprobaciones se hicieron en la interfaz gráfica (capturas de su ventana) y en el *Script Engine*. El `.pkt` no se guardó.

## Resultados

| Comprobación | Resultado | Evidencia |
|---|---|---|
| Decimales de la columna *Time (sec)* del *Event List* | **3 decimales** (p. ej. 0.002, 0.003 … 0.010): resolución de 1 ms. Coincide con el tiempo interno del *Script Engine* (`getStartSimTime`), en milisegundos enteros | `event-list-time-sec.png` |
| Retardo por salto en simulación | Con *Constant Delay*, cada salto entre equipos suma 1 ms (`getTime` de las tramas) | — |
| Precisión de *PDU Information* | **No muestra tiempo.** Las pestañas *OSI Model* e *Inbound/Outbound PDU Details* muestran solo cabeceras y decisiones por capa. El tiempo de un evento solo se lee en el *Event List* | `pdu-information-osi.png`, `pdu-information-inbound.png` |
| Intervalo mínimo del PDU complejo periódico | **0,001 s.** Se aceptaron 0,1 s y 0,001 s. Con 0,0001 s y con 0, PT rechaza el valor: «The minimum value for the interval is 0.001 and the maximum is 1000000 seconds» | `pdu-periodico-0.001.png`, `intervalo-minimo-error.png` |

## Repetición y periodo real de la sonda (17/12/2026, segunda sesión)

Se repitió todo con el `.pkt` restaurado del commit 889e398 (la primera sesión guardó por error el archivo con los PDU de prueba; se descartó esa versión).

| Comprobación | Primera sesión | Repetición |
|---|---|---|
| *Time (sec)* | 3 decimales | **3 decimales** (0.298, 0.321…) (`repeticion-event-list.png`) |
| *PDU Information* | Sin tiempo en *OSI Model* e *Inbound* | **Sin tiempo** en las tres pestañas, también *Outbound PDU Details* (`repeticion-pdu-information-3-pestanas.png`) |
| Intervalo mínimo | 0,001 s aceptado; 0,0001 s y 0 rechazados | **0,001 s aceptado; 0,0005 s rechazado** con el mismo mensaje (`repeticion-pdu-periodico-0.001.png`, `repeticion-intervalo-0.0005-error.png`) |

**Periodo real con intervalo de 10 ms** (PDU complejo periódico H10 → 10.20.100.11, `pdu-periodico-0.01.png`). Instantes de envío de las solicitudes ICMP leídos del *Event List* por el *Script Engine* (`getStartSimTime`, ms): 132036, 132045, 132055, 132065, 132075, 132085, 132095, 132105, 132115, 132125, 132135. Tras la primera (retenida 1 ms por la resolución ARP), **el periodo es exactamente 10 ms** en las 10 sondas siguientes. Llegaron respuestas a H10 en 132080, 132097, 132127 y 132137 ms; en esta ventana corta no se analiza la pérdida inicial, atribuible a la resolución ARP en los saltos intermedios. La simulación avanzó por la interfaz (botón *Capture/Forward*, 100 pasos) sin bloquearse.

## Observación

Con el intervalo de 1 ms la simulación se bloqueó en la primera sesión al avanzar 150 pasos por el *Script Engine*; no se volvió a probar. **Para la sonda de Packet Tracer se propone 10 ms**, igual que `fping -p 10` en GNS3: PT lo acepta, lo cumple exactamente y no satura la simulación.
