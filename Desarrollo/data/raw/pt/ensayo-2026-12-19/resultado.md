# Ensayo de los escenarios en Packet Tracer (19/12/2026)

**Ensayo, no campaña.** Una sola pasada por escenario, con temporizadores P0 salvo que se indique otra cosa, para comprobar el procedimiento del SPEC §10.3 y medir cuánto tarda cada ejecución. Los valores no entran en `resultados.csv`.

- Modelo: copia de `pt/campus_tesis_PT.pkt` (el original no se modificó), Packet Tracer 9.0.1, computadora del estudiante.
- Sonda: PDU complejo periódico ICMP cada 10 ms hacia SRV1 (10.20.100.11), desde H20 (AA2) o desde H10 (AA1, E2c).
- Lectura de tiempos: *Event List* leído desde el Script Engine en modo simulación, con *Constant Delay*.
- Antes de cada falla: ventana previa de al menos 200 ms sin pérdidas (SPEC §10.3). Se cumplió en todas las pasadas: la única sonda sin respuesta era la última, que seguía en tránsito al cerrar la ventana.
- Las capturas de pantalla del ensayo se perdieron al limpiarse la carpeta temporal. Las cifras de este archivo se tomaron de las lecturas del *Event List* durante el ensayo.

## Resultados

| Escenario | Falla inyectada | Resultado | Tiempo real de la fase de medición |
|---|---|---|---|
| E0 | Ninguna (1 s) | 99/100 respuestas, 0 pérdidas (la sonda 100 en tránsito) | 28 s |
| E2b P0, falla | `shutdown` de AA2 Gi0/1 | 0 pérdidas en los 300 ms siguientes. Hueco máximo entre respuestas: 12 ms. AA2 pasa a Gi0/2 como puerto raíz. En una primera pasada, 0 pérdidas en 200 ms | 12 s |
| E2b P0, recuperación | `no shutdown` de AA2 Gi0/1 | El servicio vuelve **31,6 s** después del `no shutdown` | ≈ 4 min |
| E2c P0, falla | `shutdown` de D1A Gi1/0/1 (hacia C1); sonda H10 | 0 pérdidas en 1 s. Antes de la falla, D1A repartía las sondas paquete a paquete entre C1 y C2 (15/15); después, todas van por C2 | 39 s |
| E3 P0, falla | Apagado de D1A | El servicio vuelve **31,5 s** después del apagado | ≈ 4 min |
| E4a P0 | D2A con prioridad 0 en las VLAN 10, 20, 30, 40, 99 y 999 | HSRP sigue activo en D1A y la raíz pasa a D2A. AA2 usa Gi0/2 como raíz y Gi0/1 queda alternativo. El camino posterior es H20 → AA2 → D2A → D1A (subóptimo, el esperado). Corte de **31,1 s** (última respuesta a 0,752 s; la siguiente, a 31,864 s) | ≈ 4 min |
| E3 P1 (19/12) | Apagado de D1A, con HSRP 1/3 y OSPF 1/4 en vigor | Interrumpido por el estudiante antes de terminar. Sin resultado | — |
| E3 P1 (25/12) | Apagado de D1A, con HSRP 1/3 y OSPF 1/4 en vigor en los seis equipos de capa 3 (verificados: «Hello time 1 sec, hold time 3 sec» y *dead* de 3 s en `show ip ospf neighbor`) | Ventana previa 29/30 (la 30 en tránsito). El servicio vuelve **31,4 s** después del apagado, igual que con P0 (31,5 s). Descartes en AA2 de 1,4 a 31,4 s (2 301): el bloqueo de DV‑11 domina el corte y los temporizadores de P1 no lo acortan. Tramo ciego por vaciado del búfer: de 10,4 a 17,4 s | 4 min 36 s |
| E1a (25/12) | Sonda a SRV1 cada 10 ms y PDU complejo ICMP de 1 472 B cada 1 ms de H20 a SRV2 (≈ 11,8 Mbit/s; Packet Tracer acepta 1 ms como intervalo mínimo probado) | **El búfer de 3 000 eventos se llena en 155 ms simulados**, porque la saturación también es ICMP y el filtro no la separa de la sonda; después, un tramo ciego de 3,2 s. En esos 155 ms: 17 sondas enviadas, 9 respuestas, RTT de 3 a 47 ms (mediana 28 ms, frente a 12 ms sin carga en E0). De la saturación: 303 envíos registrados, 0 recepciones en SRV2 y 408 descartes. Con una ventana tan corta, estas cifras no permiten concluir sobre colas ni descartes | 2 min 30 s |

GNS3, para referencia (repeticiones de control del 17/12 y piloto del 26/11, SPEC §9.4): E2b recuperación 1 990 ms, E3 falla 4 210 ms, E4a 0–10 ms.

## Hallazgos

1. **Puerto de host bloqueado por RSTP aunque tiene PortFast (E2b, recuperación).** En una primera pasada se registraron pérdidas desde unos 307 ms después del `no shutdown`. En el *Event List*, AA2 descarta con el motivo «FastEthernet0/1 is blocked by STP. The device drops the frame», y `show spanning-tree` mostraba Fa0/1 como `Desg BLK`. `show spanning-tree interface FastEthernet0/1 portfast` muestra PortFast **habilitado en la VLAN 20**, y la configuración incluye `spanning-tree portfast` y `bpduguard`. En la segunda pasada no hubo pérdidas en los primeros 1 262 ms, y el inicio del corte no se registró por el límite del búfer (hallazgo 3).
2. **Cortes de unos 31 s en E2b (recuperación), E3 y E4a.** Los tres duran entre 31,1 y 31,6 s, frente a milisegundos o pocos segundos en GNS3. La causa solo se comprobó en E2b (hallazgo 1). Hipótesis por confirmar: el mismo bloqueo del puerto de acceso durante dos veces el *forward delay* (2 × 15 s). En la campaña se debe leer el motivo del descarte en cada uno. **Actualización del 25/12/2026:** la causa se aisló en `../diagnostico-DV-11-2026-12-25/`; el mismo bloqueo aparece en E3 y E4a.
3. **Límite del búfer del *Event List*: 3 000 eventos.** Al llegar a 3 000 la simulación deja de avanzar, sin aviso visible desde el Script Engine. Con «Auto Clear Event List» y el botón de avance del panel, la lista se vacía, pero **el reloj salta de 4,6 a 9,9 s** sin registrar ese intervalo (5 vaciados observados). Para que el búfer dure más: activar «Buffer Filtered Events Only» y dejar solo el filtro ICMP. Así, durante un corte cada sonda ocupa 2 eventos (unos 15 s simulados por búfer) y, con servicio, unos 17–20.
4. **Los ajustes de la simulación no se guardan.** «Buffer Full Action», «Buffer Filtered Events Only», el filtro ICMP y la animación vuelven a sus valores al abrir otra sesión de Packet Tracer. Hay que aplicarlos en cada apertura, igual que los temporizadores HSRP (DV‑09).

5. **E1a no se puede medir con el procedimiento actual (25/12).** Con la saturación como PDU ICMP, el filtro de DV‑12 no la separa de la sonda y cada búfer dura unos 155 ms simulados. Además, un PDU a 1 ms equivale a ≈ 11,8 Mbit/s, y el 120 % del uplink de 100 Mbit/s requeriría unos 10. Pruebas del mismo día para cambiar el procedimiento:
   - En el formulario de PDU complejo, la aplicación **OTHER** genera **UDP** con puertos de origen y destino configurables; el filtro ICMP la oculta.
   - Con UDP al puerto 5001 de SRV2, el búfer volvió a llenarse en 148 ms: SRV2 responde a cada datagrama con un **ICMP Port Unreachable** (destino 0.0.0.0, 2 820 eventos), que sí pasa el filtro.
   - Con UDP al puerto 514 (syslog), en 6 s simulados no apareció ningún mensaje ICMP de error.
   - El botón «Show All/None» alterna: la primera vez dejó todos los filtros activos. Para quedarse solo con ICMP hay que desactivar cada tipo con `setFilter(tipo, false)` y comprobarlo en el panel.
   - Las sondas creadas por script (`addSimplePdu`) tienen destino vacío y no marcan un ritmo de 10 ms: con el resto de eventos filtrados, el reloj salta unos 6 s entre sondas. `startPing` con intervalo de 10 ms dejó Packet Tracer bloqueado más de 15 min.
   - Corrida con ese procedimiento (25/12, con el filtro verificado en el panel: solo ICMP): Packet Tracer quedó al 100 % de CPU más de 20 min sin completar 1 s simulado, y se cerró sin resultado. El bloqueo de `startPing` ocurrió en la misma copia con UDP al 514, así que la causa probable es la saturación UDP oculta por el filtro, no `startPing` (hipótesis, sin aislar).
   - Diagnóstico del congelamiento (25/12), con una sola instancia comprobada en cada prueba y cierre forzado al minuto de cuelgue. Packet Tracer congelado no atiende la señal normal de cierre (`kill`): hay que usar `kill -9`. Por eso, dos pruebas intermedias, en las que siguió viva la instancia anterior, se descartaron.

     | UDP de H20 a SRV2 (1 472 B) | Filtro | Resultado |
     |---|---|---|
     | cada 10 ms, puerto 514 | solo ICMP | 300 ms simulados sin problema (≈ 1 ms real por paso) |
     | cada 2 ms, puerto 514 | solo ICMP | se congela entre 100 y 400 ms |
     | cada 1 ms, puerto 514 | solo ICMP | se congela entre 73 y 373 ms (tres corridas; el punto varía) |
     | cada 1 ms, puerto 514 | todos visibles | se congela antes de 100 ms |
     | cada 1 ms, puerto 514, syslog de SRV2 apagado | solo ICMP | se congela antes de 100 ms |
     | cada 1 ms, puerto 5001 | solo ICMP | se congela antes de 100 ms |

     Hasta el congelamiento, cada paso tarda 1–3 ms reales; luego el hilo principal queda al 100 % sin volver (más de 20 min en la primera corrida). El syslog de SRV2 seguía con 0 entradas. La causa no es el filtro, el puerto ni el servicio syslog: aparece al aumentar la cadencia del UDP. Desde fuera del programa no se puede ver dónde se queda (el sistema impide engancharse al proceso sin permisos de administrador). La corrida del 25/12 con UDP al 5001 que no se congeló llegó a 148 ms antes de que el vaciado del búfer saltara el reloj, así que probablemente no alcanzó el punto de congelamiento (hipótesis).
   - Pilas de llamadas del congelamiento (25/12, con permiso temporal de depuración concedido por el estudiante; `pilas-congelamiento-E1a.txt`). Con el panel de simulación visible, 5 de 6 muestras están en `CSimulationPanel::populateEventList()`: la interfaz redibuja la lista de eventos (ajuste del ancho de columnas y objetos de animación por trama) y no alcanza el ritmo de los eventos. Con el panel oculto (`getSimulationPanel().setVisible(false)`), las 3 muestras ya están en el motor de simulación (copia de cabeceras Ethernet/IP de cada trama, que genera una MAC aleatoria por copia, y conmutación en los switches), y 200 ms simulados tampoco terminaron en 1 min. Conclusión: con UDP a 1–2 ms, el costo por trama del motor de Packet Tracer y el de su interfaz superan la capacidad de un hilo; no es falta de memoria ni de CPU del equipo.
   - Procedimiento probado sin éxito: PDU complejo ICMP de H20 a SRV1 cada 10 ms (sonda) + PDU complejo OTHER/UDP de 1 472 B cada 1 ms de H20 al puerto 514 de SRV2 + filtro solo ICMP, verificado en el panel.

## Consecuencias para la campaña

- Un corte de unos 31 s no cabe en un búfer (≈ 15 s con el filtro ICMP), así que el inicio y el fin del corte se miden, pero puede haber un tramo ciego en medio. El tramo ciego no afecta a T_out mientras caiga dentro del corte, con sondas perdidas antes y después; se anota en cada ejecución.
- Duración: con servicio, cada segundo simulado tarda de 25 a 40 s reales; durante un corte, unos 5 s. La fase de medición de un corte de 31 s tardó unos 4 min, y la de una falla sin pérdidas, de 12 a 39 s. **No se midió la ejecución completa** (abrir la copia, converger, verificar y aplicar los ajustes); se mide al iniciar la campaña.
