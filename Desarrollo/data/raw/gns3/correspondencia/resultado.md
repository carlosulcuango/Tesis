# Matriz de correspondencia (SPEC §7, hito H2): columna GNS3 (30/11/2026)

Al empezar, `docs/correspondencia.md` no estaba en el repositorio. Llegó con el `git pull` del commit `ba48deb` (lado PT) durante el push de esta tarea, y la columna GNS3 y el veredicto ya se pasaron a ese documento. **Resultado:** 7 ítems «Equivalente» y 1 «Divergencia documentada»: el ítem 8, camino host → servidor, por el miembro ECMP elegido. Abajo están los mismos datos, con el detalle de cada salida.

**Cómo se obtuvo:**
- arranque: `scripts/arranque_por_etapas.py` (`arranque/`, `arranque.log`). Sin bucles; pico de 10 tramas/s;
- `verificar.py`: PASS (`verificacion-inicial/`);
- estado: `scripts/correspondencia_gns3.py` (nuevo). Hay una carpeta por ítem con la salida en bruto de cada nodo y un `resumen.json`;
- perfil P0, OSPF *point-to-point* (EL‑02), sin conformado ni fondo.

| Ítem | GNS3 (30/11/2026) | PT | ¿Equivalente? (ver `docs/correspondencia.md`) | Observación |
|---|---|---|---|---|
| Raíz RSTP por VLAN | **Bloque A: D1A‑SW** (prioridad 4096, `f2:ef:36:93:03:42`). **Bloque B: D1B‑SW** (4096, `ae:2d:51:b0:38:45`). D2x‑SW: 8192. Accesos: 32768. Una sola instancia para todas las VLAN (`1-2-rstp/`) | | | OVS: instancia única · PT: por VLAN (DV‑01) |
| Puertos alternate/backup en cada acceso | **AA1:** po1 Root (coste 3) · eth2 **Alternate** (4) · eth3, eth4 Designated (hosts). **AA2:** eth0 Root · eth1 **Alternate** · eth2 Designated. **AA3:** eth0 Root · eth1 **Alternate** · eth2 Designated. **AB1:** eth0 Root · eth1 **Alternate** · eth2, eth3 Designated. Ningún puerto Backup (`1-2-rstp/`) | | | Costes fijados por D‑15: agregado 3, enlace 4 |
| Miembros activos por Port‑Channel | 6 bonds 802.3ad, `lacp_rate fast`, **todos los miembros en el agregador activo:** D1A‑SW po1 (eth1, eth2) y po2 (eth3, eth4, hacia AA1); D2A‑SW po1 (eth1, eth2); D1B‑SW po1 (eth1, eth2); D2B‑SW po1 (eth1, eth2); AA1 po1 (eth0, eth1) (`3-bonds/`) | | | Bonding del núcleo como puerto de OVS (D‑15) |
| Vecinos OSPF y estado | **18 adyacencias, todas `Full/-`** (*point-to-point*, sin DR/BDR). C1: C2, D1A‑R, D2A‑R, D1B‑R, D2B‑R. C2: C1 y los mismos 4 Dx‑R. Cada Dx‑R: C1 (eth1) y C2 (eth2) (`4-ospf/`) | | | EL‑02: *point-to-point* en los 9 /30, como en PT |
| Entradas de FIB hacia 10.20.100.0/24 desde cada Dx | **D1A‑R:** ECMP con 2 caminos, por C1 (10.255.0.5, eth1) y por C2 (10.255.0.21, eth2). **D2A‑R:** ECMP con 2 caminos, por C1 (10.255.0.9) y por C2 (10.255.0.25). **D1B‑R y D2B‑R:** red conectada (eth0.100; la `vrrp4-100` del respaldo, `linkdown`) (`5-fib/`) | | | ECMP |
| Maestro/respaldo FHRP por VLAN | **VLAN 10, 20, 30 y 40:** maestro D1A‑R (prioridad 110), respaldo D2A‑R (100). **VLAN 100:** maestro D1B‑R (110), respaldo D2B‑R (100). VRRPv3, anuncio 1 000 ms, *preempt* (`6-vrrp/`) | | | VRRP vs. HSRP (DV‑02) |
| Matriz de alcanzabilidad | **8/8 con 0 % de pérdida:** H10, H20, H30 y H40 → SRV1 (10.20.100.11) y SRV2 (10.20.100.12); 5 pings tras uno de calentamiento (`7-ping/`). RF‑02 de `verificar.py` también da PASS: puertas de enlace y servidores | | | |
| Traceroute host→servidor (camino) | **H20 → SRV1:** 10.10.20.1 (VIP; responde D1A‑R, maestro) → 10.255.0.25 (**C2**) → 10.255.0.34 (**D2B‑R**) → 10.20.100.11 (`8-traceroute/`) | | | ECMP: el núcleo elegido depende del *hash* |

**Cómo leer el traceroute.** Linux responde el ICMP *time exceeded* con la dirección de la interfaz de salida hacia el origen, no con la de entrada:
- 10.255.0.25 es C2 eth2 (enlace C2–D2A‑R): la vuelta de C2 hacia 10.10.20.0/24 sale por D2A‑R;
- 10.255.0.34 es D2B‑R eth2 (enlace D2B‑R–C2).

El camino de ida es D1A‑R → C2 → D2B‑R → SRV1. Coincide con lo medido para la sonda de referencia H20→SRV1, que va por C2 (`run_escenario.py`, E2c). Al comparar con PT hay que tener en cuenta esta convención y el reparto ECMP, que en GNS3 depende del orden de arranque (hallazgo del 26/11).
