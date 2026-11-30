# Matriz de correspondencia funcional GNS3 ↔ Packet Tracer (hito H2)

Atiende la observación C2 de la tercera revisión del tutor (27/11/2026) y el SPEC §7. Cada ítem compara el estado de los dos modelos en la línea base (perfil P0, sin fallas). El criterio de salida es que todos los ítems queden en «Equivalente» o en «Divergencia documentada», con su causa.

- **Packet Tracer:** `pt/campus_tesis_PT.pkt`, Cisco Packet Tracer 9.0.1. Estado leído el 30/11/2026.
- **GNS3:** proyecto del laboratorio, GNS3 2.2.61 con FRRouting 10.7.1 y Open vSwitch 2.17. Estado leído el ⟨fecha⟩ con `verificar.py` (PASS); salida en `data/raw/gns3/correspondencia/`.

## Matriz

| # | Ítem | GNS3 | Packet Tracer | ¿Equivalente? | Observación |
|---|---|---|---|---|---|
| 1 | Raíz RSTP por VLAN | ⟨laboratorio⟩ | Bloque A: D1A raíz de las VLAN 10, 20, 30, 40 y 99 (prioridad 4096); D2A secundaria (8192). Bloque B: D1B raíz de las VLAN 99 y 100; D2B secundaria | ⟨⟩ | DV‑01: OVS ejecuta una sola instancia RSTP y PT una por VLAN. Con la misma raíz y prioridades en todas las VLAN el árbol resultante es el mismo |
| 2 | Puertos alternativos en cada acceso | ⟨laboratorio⟩ | AA1: Po2 raíz (coste 3), Fa0/24 hacia D2A alternativo. AA2, AA3 y AB1: Gi0/1 raíz (coste 4), Gi0/2 alternativo | ⟨⟩ | En PT el uplink AA1→D2A es FastEthernet y PT ignora el coste 4 configurado (queda en 19). No cambia los roles: sigue siendo alternativo. Límite de equivalencia |
| 3 | Miembros activos por Port‑Channel | ⟨laboratorio⟩ | D1A Po1 (hacia D2A) 2/2 y Po2 (hacia AA1) 2/2; D2A Po1 2/2; D1B Po1 (hacia D2B) 2/2; AA1 Po2 2/2. Todos en LACP, estado SU | ⟨⟩ | DV‑08: PT no permite configurar la tasa LACP; se observan LACPDU cada 1 s, igual que la tasa rápida de GNS3 |
| 4 | Vecinos OSPF y estado | ⟨laboratorio⟩ | 18 vecinos FULL en los 9 enlaces /30, tipo punto a punto, sin DR/BDR. Router‑id en las loopbacks 10.0.0.x | ⟨⟩ | Ambos modelos usan `ip ospf network point-to-point` (EL‑02) |
| 5 | FIB hacia 10.20.100.0/24 desde cada Dx | ⟨laboratorio⟩ | D1A y D2A: 2 caminos de igual coste (métrica 3) por C1 y por C2. D1B y D2B hacia 10.10.20.0/24: 2 caminos por C1 y C2 | ⟨⟩ | ECMP en ambos. El reparto por flujo puede diferir entre entornos; se fija el par de sonda (E2c) |
| 6 | Activo/respaldo FHRP por VLAN | ⟨laboratorio⟩ | HSRPv2: D1A activo en las VLAN 10, 20, 30 y 40 (prioridad 110, preempt), D2A en espera (100). D1B activo en la VLAN 100, D2B en espera | ⟨⟩ | DV‑02: VRRPv3 en GNS3 y HSRPv2 en PT (PT no implementa VRRP). Misma IP virtual .1 y mismos roles |
| 7 | Matriz de alcanzabilidad | ⟨laboratorio⟩ | H10, H20, H30 y H40 llegan a SRV1 y SRV2 (ping, 27/11 y 30/11/2026) | ⟨⟩ | En PT el primer ping de cada par puede perderse por ARP |
| 8 | Camino host → servidor | ⟨laboratorio⟩ | H20 → 10.10.20.2 (D1A, puerta de enlace activa) → 10.255.0.5 (C1) → D1B → SRV1 | ⟨⟩ | El salto por C1 o C2 depende de ECMP |

## Divergencias referenciadas

DV‑01 a DV‑09 del SPEC §7.1. Las que afectan a esta matriz son DV‑01 (ítem 1), DV‑02 (ítem 6) y DV‑08 (ítem 3). DV‑03 a DV‑07 y DV‑09 afectan a la medición y a la inyección de fallas, no al estado de la línea base.

## Firma

Revisado y aprobado por: Ing. Franklin Marcelo Tandalla Quimbita, MSc. · Fecha: ____________
