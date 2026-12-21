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
| E3 P1 | Apagado de D1A, con HSRP 1/3 y OSPF 1/4 en vigor (verificados con `show standby` y `show ip ospf neighbor`) | Interrumpido por el estudiante antes de terminar. Sin resultado | — |
| E1a | — | No ensayado | — |

GNS3, para referencia (repeticiones de control del 17/12 y piloto del 26/11, SPEC §9.4): E2b recuperación 1 990 ms, E3 falla 4 210 ms, E4a 0–10 ms.

## Hallazgos

1. **Puerto de host bloqueado por RSTP aunque tiene PortFast (E2b, recuperación).** En una primera pasada se registraron pérdidas desde unos 307 ms después del `no shutdown`. En el *Event List*, AA2 descarta con el motivo «FastEthernet0/1 is blocked by STP. The device drops the frame», y `show spanning-tree` mostraba Fa0/1 como `Desg BLK`. `show spanning-tree interface FastEthernet0/1 portfast` muestra PortFast **habilitado en la VLAN 20**, y la configuración incluye `spanning-tree portfast` y `bpduguard`. En la segunda pasada no hubo pérdidas en los primeros 1 262 ms, y el inicio del corte no se registró por el límite del búfer (hallazgo 3).
2. **Cortes de unos 31 s en E2b (recuperación), E3 y E4a.** Los tres duran entre 31,1 y 31,6 s, frente a milisegundos o pocos segundos en GNS3. La causa solo se comprobó en E2b (hallazgo 1). Hipótesis por confirmar: el mismo bloqueo del puerto de acceso durante dos veces el *forward delay* (2 × 15 s). En la campaña se debe leer el motivo del descarte en cada uno.
3. **Límite del búfer del *Event List*: 3 000 eventos.** Al llegar a 3 000 la simulación deja de avanzar, sin aviso visible desde el Script Engine. Con «Auto Clear Event List» y el botón de avance del panel, la lista se vacía, pero **el reloj salta de 4,6 a 9,9 s** sin registrar ese intervalo (5 vaciados observados). Para que el búfer dure más: activar «Buffer Filtered Events Only» y dejar solo el filtro ICMP. Así, durante un corte cada sonda ocupa 2 eventos (unos 15 s simulados por búfer) y, con servicio, unos 17–20.
4. **Los ajustes de la simulación no se guardan.** «Buffer Full Action», «Buffer Filtered Events Only», el filtro ICMP y la animación vuelven a sus valores al abrir otra sesión de Packet Tracer. Hay que aplicarlos en cada apertura, igual que los temporizadores HSRP (DV‑09).

## Consecuencias para la campaña

- Un corte de unos 31 s no cabe en un búfer (≈ 15 s con el filtro ICMP), así que el inicio y el fin del corte se miden, pero puede haber un tramo ciego en medio. El tramo ciego no afecta a T_out mientras caiga dentro del corte, con sondas perdidas antes y después; se anota en cada ejecución.
- Duración: con servicio, cada segundo simulado tarda de 25 a 40 s reales; durante un corte, unos 5 s. La fase de medición de un corte de 31 s tardó unos 4 min, y la de una falla sin pérdidas, de 12 a 39 s. **No se midió la ejecución completa** (abrir la copia, converger, verificar y aplicar los ajustes); se mide al iniciar la campaña.
