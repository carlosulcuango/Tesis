# V‑03 — Soporte de Cisco Packet Tracer 9.0.1 (24/11/2026)

Verificación de §5.5: «Máscaras /31, `lacp rate fast`, temporizadores HSRP 1 s / 3 s, ausencia o presencia de VRRP, ECMP en OSPF. Además, resolución de la columna *Time (sec)* del *Event List* e intervalo mínimo del ping continuo». Decide D‑03, D‑09, §4.4 y §10.3. **No se modificó el SPEC.**

## Entorno

- Cisco Packet Tracer 9.0.1 en la computadora de ejecución (Ubuntu 26.04). SHA‑256 del `.deb` en `gns3/imagenes.md`.
- Control por MCP `packet-tracer` 0.12.0 (Mats2208/MCP-Packet-Tracer, commit `bd3bc03`). Los comandos se escriben en la CLI real de cada equipo y las salidas son literales.
- Topología mínima (`V-03-topologia-minima.pkt`), con los modelos del modelo PT:
  - C1, C2 (núcleo) y D1, D2 (distribución): **WS‑C3650‑24PS**, IOS‑XE 16.3.2 (Denali, CAT3K_CAA‑UNIVERSALK9‑M).
  - A1 (acceso): **WS‑C2960‑24TT**, IOS 12.2(25)FX (C2960‑LANBASE‑M).
  - PC1: PC‑PT.
  - Enlaces: malla C↔D enrutada, C1–C2, Po1 LACP D1–D2 (Gi1/0/3–4), A1 con doble uplink a D1 y D2, PC1 en A1 (VLAN 10).

## Antecedente

El 21/11/2026 el usuario comprobó a mano en PT 9.0.1, en otra computadora: /31 rechazado («Bad mask /31»), sin VRRP, sin `lacp rate fast`; LACP activo, HSRPv2 y ECMP en OSPF sí funcionan. Esta ejecución lo repite con evidencia guardada y añade las pruebas de temporizadores.

## Resultados

| Prueba | Archivo | Resultado | Coincide con el 21/11 |
|---|---|---|---|
| T1 · /31 en puerto enrutado (`no switchport`) | `01-mascara-31.txt` | **Rechazado**: `Bad mask /31 for address 10.255.0.0` (y `.1` en C2). La interfaz queda `unassigned` | Sí |
| T2 · OSPFv2 área 0 y ECMP | `02-ospf-ecmp.txt` | **Funciona**: adyacencias FULL; D1 instala 2 caminos de igual coste hacia 10.0.0.12/32 (vía C1 y vía C2, métrica 3); `Maximum path: 4`. Tipo de red por defecto **BROADCAST** (DR/BDR). P0 = Hello 10 / Dead 40 | Sí |
| T3 · OSPF hello/dead **1/4** (P1) | `03-ospf-timers-1-4.txt` | **Aceptado y en vigor**: `Hello 1, Dead 4, Wait 4`; adyacencia FULL con dead time de 3 s | Nuevo |
| T4 · LACP y `lacp rate fast` | `04-lacp.txt` | LACP activo **funciona** (`Po1(SU) LACP Gig1/0/3(P) Gig1/0/4(P)`). `lacp rate fast` **no existe**: `% Invalid input`; ningún subcomando `lacp` de interfaz (`lacp ?` → `% Unrecognized command`); `show lacp …` tampoco existe | Sí |
| T5a · VRRP | `05-fhrp-vrrp-hsrp.txt` | **No existe**: `vrrp 10 ip …` → `% Invalid input`; `vrrp ?` → `% Unrecognized command` | Sí |
| T5b · HSRPv2 con `standby 10 timers 1 3` (P1) | `05-fhrp-vrrp-hsrp.txt` | **Funciona, aceptado y en vigor**: `Hello time 1 sec, hold time 3 sec` en D1 (Active, 110, preempt) y en D2 (Standby, 100). MAC virtual v2 `0000.0C9F.F00A`. PC1 hace ping a la IP virtual (4/4) | HSRPv2: sí; temporizadores: nuevo |
| T6 · Persistencia de `standby … timers` | `06-hsrp-timers-persistencia.txt` | **Hallazgo H‑PT‑02:** se aplica, pero no se escribe en el `running-config`, así que **se pierde al guardar y reabrir el `.pkt`** (vuelve a 3/10). Los temporizadores OSPF sí se conservan | Nuevo |
| Resolución temporal del Event List | `event-list/` | Valor interno `getStartSimTime()` **entero en ms**; menor diferencia entre eventos **1 ms**. La unidad se infiere de los periodos conocidos (OSPF 10 000 / 1 000, DTP 30 000, CDP 60 000). **Pendiente a mano:** cómo lo muestra la columna *Time(sec)* | — |
| Periodos en el Event List | `event-list/01-…`, `02-…` | HSRP 1/3: hellos cada **851–1 000 ms**. OSPF C1–D1 (P1): **1 000–1 004 ms**; D1–C2 (P0): **10 000–10 004 ms**. **LACPDU cada 1 000–1 004 ms** en los 4 miembros de Po1 | — |
| Ping continuo | `03-ping-opciones.txt`, `event-list/03-…` | `ping [-n count \| -v TOS \| -t ] target`, **sin opción de intervalo**. `ping -t`: Echo Request cada **1 007–1 011 ms** (la sonda sale ≈1 003 ms después de la respuesta; RTT 5–6 ms); una sonda vencida tarda ≈6 s | — |
| PDU complejo periódico (0,01 / 0,1 / 1 s) | — | **Pendiente a mano:** no hay método documentado para automatizarlo | — |

## Observaciones que no son de soporte, pero importan

1. **Hallazgo de PT H‑PT‑01: `shutdown` de la SVI del HSRP Active no da un failover limpio** (un ensayo, **por repetir**). Con Vlan10 de D1 en `administratively down`, D2 pasó a Active, pero **D1 siguió mostrándose Active** (`show standby brief`). PC1 no recibía respuesta al ping a la IP virtual (0/8), aunque sí llegaba más allá de la puerta de enlace: `tracert 10.0.0.1` tenía como primer salto 10.255.0.6, una interfaz de **D1**. Por decisión del usuario se registra como **hallazgo de Packet Tracer**, no como método de inyección para E3.
2. En PT no existen `show running-config interface …`, `show mac address-table dynamic vlan …` ni los filtros `| include` sobre `show ip ospf interface` y `show ip protocols`. Hay que tenerlo en cuenta en los checklists de `docs/escenarios/Exx.md` («Procedimiento PT»).
3. Tras `pt_fast_forward`, la consola de un equipo puede volver al modo usuario (`D2>`). Los procedimientos deben empezar con `enable`.
4. El 3650 de PT no informa del periodo de LACPDU por CLI, pero en el Event List las LACPDU salen **cada ≈1 s** sin configurar nada (`event-list/01-analisis-pasivo.txt`).
5. **H‑PT‑02:** los temporizadores HSRP no sobreviven a guardar y reabrir el `.pkt`. Los procedimientos PT de P1 deben volver a aplicarlos tras abrir el archivo y comprobarlos con `show standby`.
6. En el Event List leído no aparecieron eventos **STP ni ARP**. Probablemente el filtro activo los excluye; no se pudo leer el filtro por automatización.

## Decisiones del usuario (24/11/2026; todavía no están en el SPEC)

| Tema | Decisión | Estado |
|---|---|---|
| D‑09 | /30 en ambos modelos, en 10.255.0.0/24: el enlace n del orden de §4.3 usa 10.255.0.4n/30, con .1 en el primer equipo | Aplicada en `scripts/modelo.py` y `configs/`; falta aplicarla a los nodos GNS3 |
| D‑03 | HSRPv2 en Packet Tracer, con temporizadores 1/3 en P1 | Confirmada |
| LACP rápido | Sin decidir hasta medir la separación entre LACPDU en el *Event List* (guía manual, paso 4) | Pendiente |
| Inyección para E3 en PT | **Propuesta:** apagar el dispositivo (*power off*), no `shutdown` de la SVI (H‑PT‑01) | Propuesta (ver abajo) |

### Propuesta: inyección de E3 en Packet Tracer = apagar el nodo de distribución

- **Antecedente, según el usuario** (21/11/2026, otra computadora, sin evidencia guardada en este repositorio): al apagar D1A completo en el campus de referencia de PT, el failover fue limpio. D2A pasó a Active en las VLAN 10–40 y a raíz RSTP (prioridad 8202) y el ping volvió al 100 %. Al encender D1A, este recuperó el rol por preempt, con un corte transitorio durante la recuperación.
- **Coherencia con GNS3:** E3 detiene a la vez `Dx-SW` y `Dx-R` (§5.2, DV‑06). Apagar el switch multicapa en PT es el equivalente funcional.
- **A tener en cuenta (sin resolver):**
  - En GNS3, detener un nodo **no** hace caer la portadora en el vecino (V‑01): los vecinos solo lo detectan por temporizadores. En PT, apagar un equipo probablemente sí la hace caer (DV‑07). La diferencia en T_det se atribuiría a la causa (b), limitación del entorno.
  - El corte transitorio al volver D1A por preempt es justo lo que mide E3r.
- **Para confirmarlo aquí:** repetir en esta computadora el ensayo de apagado con evidencia guardada (en la topología mínima o en el campus de referencia de PT), y repetir también H‑PT‑01.

### Herramienta usada para esta evidencia

Las salidas son las de la CLI real de IOS, igual que si se escribieran a mano. Se obtuvieron mediante automatización con el motor de scripts (*Script Modules*) de Packet Tracer. **El tutor aprobó su uso el 24/11/2026** (según el usuario) para construir, configurar y verificar el modelo PT, sin D‑14. Si se usa para ejecutar escenarios o mediciones, el procedimiento se describe en `docs/escenarios/` como automatización mediante *Script Modules*, y los tiempos siguen saliendo del *Event List* (§10.3).

## Implicaciones (estado al 24/11/2026)

- **D‑09:** decidido (/30 en ambos modelos, ver arriba). `configs/` del modelo GNS3 ya está regenerado; falta aplicarlo a los nodos.
- **D‑03 / DV‑02:** decidido para PT (HSRPv2, 1/3 en P1). En GNS3 sigue pendiente DP‑01 (FHRP con FRR). Si en GNS3 se usara VRRPv3, la comparación sería funcional y no del mismo protocolo, como ya prevé DV‑02.
- **§4.4 «LACP rate fast (1 s)»:** en PT no se puede configurar, pero el periodo observado de las LACPDU es **≈1 s** (1 000–1 004 ms), el mismo que `lacp-time=fast` en OVS. Decisión pendiente del usuario (ver propuesta en el chat del 24/11/2026).
- **OSPF P1 (1/4):** posible en ambos entornos.
- **EL‑02 (tipo de red OSPF):** PT usa BROADCAST por defecto, igual que el modelo GNS3 actual, lo que favorece la equivalencia.
