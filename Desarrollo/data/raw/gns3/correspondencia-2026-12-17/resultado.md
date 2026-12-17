# Matriz de correspondencia (SPEC §7, hito H2): relectura de la columna GNS3 (17/12/2026)

**Motivo:** quinta revisión del tutor (16/12/2026, observación C2). La lectura del 30/11 (`../correspondencia/`, que se conserva) es anterior a los costes OSPF explícitos y a `auto-cost reference-bandwidth 1000`, y su ítem 5 todavía dice «métrica 30».

**Commit probado:** `0468930` (HEAD al medir). No hay cambios en `configs/` ni en `scripts/` respecto de **`889e398`** (15/12/2026: ref‑bw 1000, `ip ospf cost 1` en los /30 y `ip ospf cost 10` en las eth0.X).

`docs/correspondencia.md` y el SPEC no se modificaron.

**Cómo se obtuvo:**
- arranque: `scripts/arranque_por_etapas.py` (`arranque/`, `arranque.log`). OSPF Full 18/18 en la etapa 1, sin bucles. Mayor pico de las ventanas de acceso: 13,9 tramas/s; vigilante: pico de 16,0 tramas/s, no disparado;
- `verificar.py`: RF‑02, RF‑04, RF‑05, RF‑06 y RF‑07 PASS, código de salida 0 (`verificacion-inicial/`, `verificacion-inicial.log`);
- estado: `scripts/correspondencia_gns3.py`, sin modificar. Hay una carpeta por ítem con la salida en bruto de cada nodo y un `resumen.json`;
- ítem 5, sentido B → A: el script solo lee 10.20.100.0/24. Se guardó aparte, en `5-fib/<Dx-R>_show-ip-route_<prefijo>.txt`, la salida literal de `vtysh -c "show ip route <prefijo>"` de los cuatro Dx‑R hacia 10.20.100.0/24 y 10.10.10.0/24;
- perfil P0, OSPF *point-to-point* (EL‑02), sin conformado ni fondo.

**Comparación con el 30/11:**
- `resumen.json` es idéntico en los 8 ítems; el resumen no guarda la métrica.
- En la salida en bruto solo cambian:
  - la métrica OSPF del ítem 5;
  - contadores y tiempos: *uptime* y *dead time* de OSPF, anuncios VRRP enviados y recibidos, RTT de ping y de traceroute, «Last update» de las rutas;
  - el orden en que `ovs-appctl rstp/show` lista los puertos de D1A‑SW y D2A‑SW: mismos puertos, roles, estados y costes.

| Ítem | GNS3 (17/12/2026) | ¿Cambió respecto del 30/11? |
|---|---|---|
| 1. Raíz RSTP por VLAN | **Bloque A: D1A‑SW** (prioridad 4096, `f2:ef:36:93:03:42`). **Bloque B: D1B‑SW** (4096, `ae:2d:51:b0:38:45`). D2x‑SW: 8192. Accesos: 32768. Una sola instancia para todas las VLAN (`1-2-rstp/`) | **No** |
| 2. Puertos alternate/backup en cada acceso | **AA1:** po1 Root (coste 3) · eth2 **Alternate** (4) · eth3, eth4 Designated. **AA2:** eth0 Root · eth1 **Alternate** · eth2 Designated. **AA3:** eth0 Root · eth1 **Alternate** · eth2 Designated. **AB1:** eth0 Root · eth1 **Alternate** · eth2, eth3 Designated. Ningún puerto Backup (`1-2-rstp/`) | **No** |
| 3. Miembros activos por Port‑Channel | 6 bonds 802.3ad, `lacp_rate fast`, todos los miembros en el agregador activo: D1A‑SW po1 (eth1, eth2) y po2 (eth3, eth4); D2A‑SW po1; D1B‑SW po1; D2B‑SW po1; AA1 po1 (eth0, eth1) (`3-bonds/`) | **No** |
| 4. Vecinos OSPF y estado | **18 adyacencias, todas `Full/-`**. C1 y C2: 5 vecinos cada uno; cada Dx‑R: C1 (eth1) y C2 (eth2) (`4-ospf/`) | **No** (solo *uptime* y *dead time*) |
| 5. Entradas de FIB entre bloques | **A → B:** D1A‑R → 10.20.100.0/24, **métrica 12**, ECMP por 10.255.0.5 (C1, eth1) y 10.255.0.21 (C2, eth2). D2A‑R → 10.20.100.0/24, **métrica 12**, ECMP por 10.255.0.9 (C1, eth1) y 10.255.0.25 (C2, eth2). **B → A:** D1B‑R → 10.10.10.0/24, **métrica 12**, ECMP por 10.255.0.13 (C1, eth1) y 10.255.0.29 (C2, eth2). D2B‑R → 10.10.10.0/24, **métrica 12**, ECMP por 10.255.0.17 (C1, eth1) y 10.255.0.33 (C2, eth2). D1B‑R y D2B‑R tienen 10.20.100.0/24 como red conectada (`5-fib/`) | **Sí: la métrica OSPF pasa de 30 a 12** (1 + 1 + 10, antes 10 + 10 + 10) hacia 10.20.100.0/24. Siguientes saltos y ECMP sin cambios. El sentido B → A no se leyó el 30/11 |
| 6. Maestro/respaldo FHRP por VLAN | **VLAN 10, 20, 30 y 40:** maestro D1A‑R (110), respaldo D2A‑R (100). **VLAN 100:** maestro D1B‑R (110), respaldo D2B‑R (100). VRRPv3, anuncio 1 000 ms, *preempt* (`6-vrrp/`) | **No** (solo contadores de anuncios) |
| 7. Matriz de alcanzabilidad | **8/8 con 0 % de pérdida:** H10, H20, H30 y H40 → SRV1 y SRV2; 5 pings tras uno de calentamiento (`7-ping/`). RF‑02 de `verificar.py`: PASS | **No** (RTT medios de 5,8–8,5 ms, frente a 5,6–8,3 ms) |
| 8. Traceroute host→servidor (camino) | **H20 → SRV1:** 10.10.20.1 (VIP; D1A‑R) → 10.255.0.25 (**C2**) → 10.255.0.34 (**D2B‑R**) → 10.20.100.11 (`8-traceroute/`) | **No** (mismo camino; solo cambian los tiempos) |

**Métrica del ítem 5 en las dos direcciones** (`show ip route`, campo `metric`):

| Router | Prefijo | Métrica | Siguientes saltos |
|---|---|---|---|
| D1A‑R | 10.20.100.0/24 | **12** | 10.255.0.5 (eth1), 10.255.0.21 (eth2) |
| D2A‑R | 10.20.100.0/24 | **12** | 10.255.0.9 (eth1), 10.255.0.25 (eth2) |
| D1B‑R | 10.10.10.0/24 | **12** | 10.255.0.13 (eth1), 10.255.0.29 (eth2) |
| D2B‑R | 10.10.10.0/24 | **12** | 10.255.0.17 (eth1), 10.255.0.33 (eth2) |

La métrica es simétrica: el /30 hacia el núcleo (1), el /30 del núcleo al Dx‑R del otro bloque (1) y la interfaz de VLAN de destino (10).

En la tabla del kernel (`ip route show`), la ruta lleva `metric 20`. Esa es la prioridad con que FRR instala sus rutas en Linux, no el coste OSPF, y no cambió.

Al terminar, el modelo y el servidor GNS3 se detuvieron. No se lanzó ninguna campaña.
