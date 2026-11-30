# Matriz de correspondencia funcional GNS3 ↔ Packet Tracer (hito H2)

Atiende la observación C2 de la tercera revisión del tutor (27/11/2026) y el SPEC §7. Cada ítem compara el estado de los dos modelos en la línea base (perfil P0, sin fallas). El criterio de salida es que todos los ítems queden en «Equivalente» o en «Divergencia documentada», con su causa.

- **Packet Tracer:** `pt/campus_tesis_PT.pkt`, Cisco Packet Tracer 9.0.1. Estado leído el 30/11/2026.
- **GNS3:** proyecto del laboratorio, GNS3 2.2.61 con FRRouting 10.7.1 y Open vSwitch 2.17. Estado leído el 30/11/2026 con `verificar.py` (PASS) y `scripts/correspondencia_gns3.py`; salida en `data/raw/gns3/correspondencia/`.

## Matriz

| # | Ítem | GNS3 | Packet Tracer | ¿Equivalente? | Observación |
|---|---|---|---|---|---|
| 1 | Raíz RSTP por VLAN | Bloque A: D1A‑SW raíz (prioridad 4096); D2A‑SW 8192; accesos 32768. Bloque B: D1B‑SW raíz (4096); D2B‑SW 8192. Una sola instancia para todas las VLAN | Bloque A: D1A raíz de las VLAN 10, 20, 30, 40 y 99 (prioridad 4096); D2A secundaria (8192). Bloque B: D1B raíz de las VLAN 99 y 100; D2B secundaria | Equivalente | DV‑01: OVS ejecuta una sola instancia RSTP y PT una por VLAN. Con la misma raíz y prioridades en todas las VLAN el árbol resultante es el mismo |
| 2 | Puertos alternativos en cada acceso | AA1: po1 raíz (coste 3), eth2 hacia D2A‑SW alternativo (coste 4). AA2, AA3 y AB1: eth0 raíz (coste 4), eth1 alternativo (coste 4). Ningún puerto *backup* | AA1: Po2 raíz (coste 3), Fa0/24 hacia D2A alternativo. AA2, AA3 y AB1: Gi0/1 raíz (coste 4), Gi0/2 alternativo | Equivalente | En PT el uplink AA1→D2A es FastEthernet y PT ignora el coste 4 configurado (queda en 19). No cambia los roles: sigue siendo alternativo. Límite de equivalencia En GNS3 el agregado de AA1 se llama po1 (en PT, Po2); no cambia nada. |
| 3 | Miembros activos por Port‑Channel | D1A‑SW po1 (hacia D2A‑SW) 2/2 y po2 (hacia AA1) 2/2; D2A‑SW po1 2/2; D1B‑SW po1 (hacia D2B‑SW) 2/2; D2B‑SW po1 2/2; AA1 po1 2/2. *Bonding* 802.3ad con `lacp_rate fast`, todos los miembros en el agregador activo | D1A Po1 (hacia D2A) 2/2 y Po2 (hacia AA1) 2/2; D2A Po1 2/2; D1B Po1 (hacia D2B) 2/2; D2B Po1 2/2; AA1 Po2 2/2. Todos en LACP, estado SU | Equivalente | DV‑08: PT no permite configurar la tasa LACP; se observan LACPDU cada 1 s, igual que la tasa rápida de GNS3 La fila de PT no menciona D2B Po1, el otro extremo de D1B Po1. |
| 4 | Vecinos OSPF y estado | 18 vecinos `Full/-` en los 9 enlaces /30, punto a punto, sin DR/BDR (las 18 interfaces de tipo POINTOPOINT). Router‑id en las loopbacks 10.0.0.x | 18 vecinos FULL en los 9 enlaces /30, tipo punto a punto, sin DR/BDR. Router‑id en las loopbacks 10.0.0.x | Equivalente | Ambos modelos usan `ip ospf network point-to-point` (EL‑02) |
| 5 | FIB hacia 10.20.100.0/24 desde cada Dx | D1A‑R y D2A‑R: 2 caminos de igual coste (métrica 30) por C1 y por C2. D1B‑R y D2B‑R tienen la red conectada; hacia 10.10.10.0/24 tienen 2 caminos por C1 y C2 (RF‑06) | D1A y D2A: 2 caminos de igual coste (métrica 3) por C1 y por C2. D1B y D2B hacia 10.10.20.0/24: 2 caminos por C1 y C2 | Equivalente | ECMP en ambos. El reparto por flujo puede diferir entre entornos; se fija el par de sonda (E2c) La métrica difiere en escala (GNS3: coste 10 por enlace; PT: 1), pero los dos caminos son de igual coste en ambos. En GNS3 se leyó el ECMP de D1B‑R y D2B‑R hacia 10.10.10.0/24, no hacia 10.10.20.0/24. |
| 6 | Activo/respaldo FHRP por VLAN | VRRPv3: D1A‑R maestro en las VLAN 10, 20, 30 y 40 (prioridad 110, preempt), D2A‑R respaldo (100). D1B‑R maestro en la VLAN 100, D2B‑R respaldo. Anuncio de 1 s | HSRPv2: D1A activo en las VLAN 10, 20, 30 y 40 (prioridad 110, preempt), D2A en espera (100). D1B activo en la VLAN 100, D2B en espera | Equivalente | DV‑02: VRRPv3 en GNS3 y HSRPv2 en PT (PT no implementa VRRP). Misma IP virtual .1 y mismos roles |
| 7 | Matriz de alcanzabilidad | H10, H20, H30 y H40 llegan a SRV1 y SRV2: 8/8 pares con 0 % de pérdida (5 pings tras uno de calentamiento) | H10, H20, H30 y H40 llegan a SRV1 y SRV2 (ping, 27/11 y 30/11/2026) | Equivalente | En PT el primer ping de cada par puede perderse por ARP |
| 8 | Camino host → servidor | H20 → 10.10.20.1 (IP virtual; responde D1A‑R, maestro) → 10.255.0.25 (C2) → 10.255.0.34 (D2B‑R) → SRV1 | H20 → 10.10.20.2 (D1A, puerta de enlace activa) → 10.255.0.5 (C1) → D1B → SRV1 | Divergencia documentada | El salto por C1 o C2 depende de ECMP **Causa:** en GNS3 el flujo H20→SRV1 sale de D1A‑R por C2 y entra al bloque B por D2B‑R; en PT, por C1 y D1B. Los dos son miembros del mismo ECMP: el *hash* por flujo de Linux y el de PT eligen miembros distintos, y en GNS3 la elección depende además del orden de arranque. Además, Linux responde el ICMP *time exceeded* con la IP de la interfaz de salida hacia el origen (10.255.0.25 es C2 eth2) y la VIP responde en el primer salto (10.10.20.1, PT: 10.10.20.2). |

## Divergencias referenciadas

DV‑01 a DV‑09 del SPEC §7.1. Las que afectan a esta matriz son DV‑01 (ítem 1), DV‑02 (ítem 6) y DV‑08 (ítem 3). DV‑03 a DV‑07 y DV‑09 afectan a la medición y a la inyección de fallas, no al estado de la línea base.

## Firma

Revisado y aprobado por: Ing. Franklin Marcelo Tandalla Quimbita, MSc. · Fecha: ____________
