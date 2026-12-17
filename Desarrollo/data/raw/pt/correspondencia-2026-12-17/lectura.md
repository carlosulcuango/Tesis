# Columna PT de la matriz H2: relectura de los ítems 3 y 5 (17/12/2026)

`pt/campus_tesis_PT.pkt` del commit 889e398 (velocidades y costes del 15/12/2026), Packet Tracer 9.0.1, modo tiempo real. Salida literal de la CLI.

## Ítem 5: FIB entre bloques

D1A> show ip route 10.20.100.0
Known via "ospf 1", distance 110, metric 12, type intra area
  * 10.255.0.5, from 10.0.0.21, via GigabitEthernet1/0/1 — Route metric is 12
    10.255.0.21, from 10.0.0.21, via GigabitEthernet1/0/2 — Route metric is 12

D2A> show ip route 10.20.100.0
Known via "ospf 1", distance 110, metric 12, type intra area
  * 10.255.0.9, via GigabitEthernet1/0/1 — Route metric is 12
    10.255.0.25, via GigabitEthernet1/0/2 — Route metric is 12

D1B> show ip route 10.10.10.0
Known via "ospf 1", distance 110, metric 12, type intra area
  * 10.255.0.13, via GigabitEthernet1/0/1 — Route metric is 12
    10.255.0.29, via GigabitEthernet1/0/2 — Route metric is 12

D2B> show ip route 10.10.10.0
Known via "ospf 1", distance 110, metric 12, type intra area
  * 10.255.0.17, via GigabitEthernet1/0/1 — Route metric is 12
    10.255.0.33, via GigabitEthernet1/0/2 — Route metric is 12

## Ítem 3: Port-channel de D2B

D2B> show etherchannel summary
1      Po1(SU)           LACP   Gig1/0/3(P) Gig1/0/4(P)

Los demás ítems de PT (RSTP, LACP, OSPF, HSRP y rutas ECMP) se comprobaron tras el cambio del 15/12/2026 y no variaron (SPEC §8.3).
