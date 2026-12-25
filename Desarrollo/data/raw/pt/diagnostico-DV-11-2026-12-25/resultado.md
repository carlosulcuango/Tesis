# Diagnóstico de los cortes de unos 31 s en Packet Tracer (DV‑11), 25/12/2026

Responde a la observación C1 de la octava revisión (22/12/2026): aislar la causa de los cortes de 31,1 a 31,6 s del ensayo del 19/12 (`../ensayo-2026-12-19/`) antes de la campaña de Packet Tracer.

**Método.** Copias de `pt/campus_tesis_PT.pkt` (el original no se modificó) en Packet Tracer 9.0.1, en modo realtime. Se leyó el estado STP del puerto de H20 (AA2 Fa0/1, VLAN 20) con `show spanning-tree` antes y después de cada evento. Las salidas están en `salidas-cli.txt`. Los segundos son aproximados: se cuentan con el reloj de la computadora, y el de Packet Tracer avanzaba a unos 0,8 veces el real.

## Resultados

| Comprobación pedida | Resultado |
|---|---|
| Modo de STP en todos los switches | Los ocho están en **rapid‑pvst**: no hay interoperación con PVST clásico. Sin UplinkFast ni BackboneFast |
| Tipo del puerto de acceso | `show spanning-tree interface Fa0/1 detail` dice «The port is in the portfast mode», pero el tipo es **«P2p»** y no «P2p Edge», como mostraría IOS real |
| Configuración del puerto | La estándar de Cisco para un host: `switchport mode access`, `switchport access vlan 20`, `spanning-tree portfast` y `spanning-tree bpduguard enable` |
| E2b, E3 y E4a | En los tres, tras cambiar el puerto raíz de AA2, Fa0/1 pasa a **Desg BLK** y después a **Desg LRN** (aprendizaje), las fases de un puerto sin PortFast con *forward delay* de 15 s, y vuelve a FWD pasados unos 30 s. En E2b, además, el *Event List* del 19/12 registró el descarte en AA2 con el motivo «FastEthernet0/1 is blocked by STP» |
| ¿PortFast funciona? | Sí, al subir el **propio** enlace del host: tras `shutdown`/`no shutdown` de Fa0/1, el puerto pasa directamente a FWD. No, cuando cambia el **uplink** |
| Otras configuraciones válidas del puerto | Ninguna lo evita de forma constante: sin BPDU Guard se bloqueó (1 de 1); con `spanning-tree portfast default` se bloqueó 2 de 3 veces; con `spanning-tree bpdufilter enable`, 1 de 3 |

## Conclusión

La causa está aislada. Cada vez que cambia el puerto raíz del switch de acceso (al volver el uplink en E2b, por el cambio de raíz al apagar D1A en E3 y por el desplazamiento de la raíz en E4a), Packet Tracer bloquea el puerto del host, aunque esté configurado como PortFast, y lo hace pasar por *listening* y *learning*. En RSTP, la sincronización tras una propuesta excluye los puertos de borde (IEEE 802.1D‑2004, cláusula 17); aquí no los excluye. Como el host no envía BPDU que acuerden la transición, el puerto espera 2 × 15 s, lo que coincide con los cortes de unos 31 s.

No es un error de configuración: el modo es rapid‑pvst en todos los switches, el puerto está configurado como en IOS real y tres variantes válidas no lo evitan de forma constante. Se trata, por tanto, de una **limitación de la implementación de RSTP de Packet Tracer**. Se declara como divergencia del simulador (DV‑11) y como límite de PT en la comparación, y no cambia la matriz H2, que describe el estado estable.

**Límites del diagnóstico.**
- El motivo del descarte en el *Event List* solo se leyó en E2b; en E3 y E4a la evidencia es el estado del puerto en `show spanning-tree`, que es el que el *Event List* cita como causa.
- Las variantes se probaron de 1 a 3 veces cada una. El bloqueo es intermitente con B y C, así que una prueba aislada sin bloqueo no basta para descartarlo.
- La duración exacta de cada corte se mide en la campaña, en modo simulación.

## Consecuencia para la campaña

Se mantiene la configuración del modelo (la estándar de IOS) y se miden los cortes tal como ocurren. En cada ejecución de E2b, E3 y E4a se registra el estado de Fa0/1 y el motivo de los descartes del *Event List*, de modo que la diferencia con GNS3 se atribuya a esta limitación y no a la convergencia de RSTP en sí.
