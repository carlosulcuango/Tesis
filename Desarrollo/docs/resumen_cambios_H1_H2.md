# Resumen para la firma de H1 y H2: cambios desde el 30/11/2026

Estudiante: Carlos Alexander Ulcuango Cancino · Tutor: Ing. Franklin Marcelo Tandalla Quimbita, MSc. · 19/12/2026

## Qué cambió

| Tema | Antes (30/11) | Ahora | Evidencia |
|---|---|---|---|
| **1. Criterio de E0** (requiere aprobación) | E0 debía reproducir el RTT₅₀ y la variación del retardo (J) del campus con un error ≤ 10 % | E0 debe sostener la carga de fondo sin pérdida. El RTT₅₀ y el J del modelo se informan junto a los del campus, como límite de la emulación | SPEC §8.2; `campanas/control-2026-12-17/` |
| **2. Costes del 15/12** | Métrica OSPF entre bloques: 30 en GNS3 y 3 en Packet Tracer | Métrica 12 en los dos modelos y en los dos sentidos | SPEC §8.3; `correspondencia.md`, ítem 5 |
| **3. Sonda de Packet Tracer** | Intervalo mínimo sin comprobar | PDU periódico de 10 ms, igual que en GNS3, con una ventana previa de 200 ms sin pérdidas antes de cada falla | SPEC §10.3; `V-03/sonda-10ms-2026-12-19/` |

## Por qué

1. **E0.** El modelo da un RTT₅₀ de 5,27 ms y un J de 0,53 a 3,48 ms (n = 3); el campus, 0,28–0,34 ms y 0,035–0,040 ms. Los filtros de GNS3 solo pueden sumar retardo, así que el criterio anterior no se puede cumplir. La comparación entre GNS3 y Packet Tracer se basa en tiempos de corte. En las tres ejecuciones la carga se sostuvo sin pérdida.
2. **Costes.** Los dos modelos calculan ahora las rutas con los mismos costes. Las repeticiones de control (12 de 12 válidas) dan los mismos tiempos de corte que el piloto, con diferencias de 0 a 30 ms: E2b 10 ms, E2c 10 ms y E3 4 210 ms. E4a no se repitió.
3. **Sonda.** Con el ARP resuelto no se pierde ninguna de 99 sondas. Con el modelo recién abierto, los routers descartan 11 de 31 en los primeros 150 ms porque no tienen el ARP del siguiente salto. La ventana previa evita confundir esa pérdida con el corte.

## Qué se solicita

| Aprobación | Documento | Decisión | Fecha |
|---|---|---|---|
| 1. Nuevo criterio de E0 | `paquete_decisiones_H1.md`, sección 2 | ☐ Sí ☐ No | ____ |
| 2. H1: 11 decisiones del SPEC v1.0 | `paquete_decisiones_H1.md`, sección 1 | ☐ Sí ☐ No | ____ |
| 3. H2: matriz de correspondencia (7 ítems equivalentes y 1 divergencia documentada) | `correspondencia.md` | ☐ Sí ☐ No | ____ |
| 4. Iniciar la campaña con la versión 2 de los datos del Tema 1, sin esperar a los definitivos (26/12), y repetirla solo si cambia la carga de fondo | SPEC §8.1 y §9.4 | ☐ Sí ☐ No | ____ |

Con las cuatro aprobaciones empieza la campaña.

**Aprobación a distancia.** Por el periodo de vacaciones, puede darse con una respuesta escrita, por ejemplo: «Apruebo los puntos 1, 2, 3 y 4». La fecha de esa respuesta se registra en H1 y en H2; la firma se recoge después.

Observaciones: ______________________________________________

Firma del tutor: ____________________________
