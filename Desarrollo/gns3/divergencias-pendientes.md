# Divergencias y elecciones pendientes del modelo GNS3 (FRR en Docker)

Registro abierto el 24/11/2026, al construir el modelo GNS3 con **FRRouting en Docker** en lugar de VyOS en QEMU (decisión del 24/11/2026). Aquí no se resuelve nada: cada punto queda **pendiente** hasta que se decida y se lleve al SPEC (§7.1, §13) y al Capítulo II, que se actualizan aparte.

## A. Choques entre el SPEC y la plataforma construida

| ID | SPEC | Qué ocurre en el modelo construido | Evidencia | Afecta |
|---|---|---|---|---|
| DP‑01 | §4.4 y D‑03: FHRP «VyOS VRRP» (VRRPv3) | VyOS implementa VRRP con keepalived; aquí no hay VyOS. FRR trae `vrrpd` (VRRPv3), que solo funciona si antes se crean en el contenedor interfaces macvlan con la MAC virtual 00:00:5e:00:01:VRID. **No hay FHRP configurado**: la IP virtual .1 de §4.2 no existe, así que los hosts no tienen gateway | `configs/frr/*/daemons` (`vrrpd=no`) | RF‑02, RF‑07, DV‑02, escenarios con T_FHRP |
| DP‑02 | §4.1 y §4.4: Port‑Channel LACP (D1x↔D2x y AA1↔D1A) **y** RSTP sobre la misma topología | En Open vSwitch 2.17.12, los bonds (`po1`, `po2`) **no participan en RSTP**: `ovs-appctl rstp/show` solo lista los puertos sueltos, y los bonds reenvían siempre. Resultado: AA1 elige como puerto raíz `eth2` (hacia D2A‑SW, coste 6000) y no su Po directo a la raíz D1A‑SW. En una primera prueba con una difusión ARP no hubo tormenta, pero **después de V‑01 sí se produjo una tormenta de difusión** (carga de 20; D2A‑SW `eth3`/`eth5` y AA2 `eth1` con más de 20 000 tramas/s). Se formaron los anillos D1A‑SW → AA2 → D2A‑SW → po1 → D1A‑SW y D2A‑SW → AA1 `eth2` → AA1 po1 → D1A‑SW po2: RSTP no puede cortarlos porque no ve los bonds. Se detuvo el modelo entero | `rstp/show` de D1A‑SW y AA1 (24/11/2026 08:12); `data/raw/gns3/V-01/tormenta-082528.txt` | RF‑04, RF‑05, §7 (puertos alternate), E2 (caída de un miembro), E4, R‑07 |
|  | **Estado (25/11/2026):** resuelta en GNS3 por la decisión D‑15 (a): bonds 802.3ad del núcleo en la imagen `campus-ovs:1.0` y costes RSTP 3/4. Campus arrancado por etapas, sin bucles; evidencia en `data/raw/gns3/D-15/resultado.md`. Falta llevarlo al SPEC (§4.4, RF‑05) | | |
| DP‑03 | §8.2 y §5.1: `shaper` de VyOS con `queue-type drop-tail` | No existe en FRR. La alternativa sería `tc` (iproute2 6.15.0, incluido en la imagen FRR) dentro del contenedor | — | §8.2, E1 |
| DP‑04 | RNF‑04 y §10.2: logs de FRR con «el reloj de cada VM VyOS», anclados a t₀ | Los contenedores no tienen reloj propio: comparten el de la computadora. El planteamiento del anclaje y de `meta.json` (desfase por nodo) cambia | — | RNF‑04, §10.1 (T_det, T_fib), §10.2, V‑02 |
| DP‑05 | §10.1: contadores `show interfaces` (VyOS) | En FRR se leerían con `ip -s link` o `/sys/class/net/*/statistics` | — | §10.1 (distribución de tráfico, pérdida en cola) |
| DP‑06 | RF‑09: appliances `.gns3a` de VyOS, OVS y Docker con versión y hash | No hay VyOS. El appliance FRR que trae GNS3 es una VM QEMU, así que se creó una plantilla Docker propia. La imagen OVS de GNS3 solo publica `latest`, por eso se fija por digest (ver `imagenes.md`). Faltan los `.gns3a` | `imagenes.md` | RF‑09 |
| DP‑07 | §9.2 E3r y §19: recuperación medida hasta que `verificar.py` da verde, por el arranque lento de VyOS | Un contenedor FRR arranca en segundos, así que la justificación cambia | `construir.py arrancar`: 20 nodos en 9,1 s | E3r |
| DP‑08 | §12.1 `configs/vyos/` y §12.2 «comandos por la consola telnet» | Las configuraciones están en `configs/frr/<nodo>/` y se aplican con `docker exec` (`scripts/construir.py aplicar`), no por telnet | `scripts/construir.py` | §12.1, §12.2 |
| DP‑09 | §12.2: control de nodos por la API REST | En GNS3 2.2.61, `nodes/{id}/reload` de un nodo Docker hace `docker restart` y **no vuelve a conectar las interfaces**: el contenedor queda sin `eth*`. Hay que usar `stop` + `start` | Contenedor C1 sin `eth*` tras `reload` (24/11/2026 08:09) | §12.2 (restauración), E3, E3r |
| DP‑10 | §8.2: cola `linux-htb` de una sola clase en OVS | La imagen OVS de GNS3 usa `datapath_type=netdev` (espacio de usuario). Falta comprobar que `linux-htb` se comporte igual con este modo | `init.sh` de la imagen OVS | §8.2, E1 |
| DP‑11 | §5.1 y §10.2: tshark exporta campos a CSV | `tshark` **no está instalado** en esta computadora (solo `wireshark` 4.6.4). Instalarlo requiere confirmación | `dpkg -l tshark` | §10.2, análisis |
| DP‑12 | RF‑08: arranque en frío reproducible desde el repositorio | En el **primer** arranque, el `init.sh` de la imagen OVS mete todos los puertos en `br0` **sin RSTP**. Con los bucles L2 de la topología hubo una tormenta breve (unos 50 800 paquetes en `eth1` de D1A‑SW y carga de 6,2) hasta aplicar `configs/ovs/`. En los arranques siguientes se conserva la configuración en `/etc/openvswitch` | contadores y `loadavg` del 24/11/2026 08:08–08:12 | RF‑08, §12.3 |

## B. Elecciones de implementación que el SPEC no fija (a revisar)

| ID | Elección provisional | Dónde |
|---|---|---|
| EL‑01 | **Decidido por el usuario el 24/11/2026 (D‑09):** /30 en ambos modelos, porque PT 9.0.1 rechaza /31 (V‑03, `data/raw/pt/V-03/01-mascara-31.txt`). El enlace n del orden de §4.3 usa 10.255.0.4n/30, con .4n+1 en el primer equipo: C1‑C2 .1/.2, C1‑D1A .5/.6, C1‑D2A .9/.10, C1‑D1B .13/.14, C1‑D2B .17/.18, C2‑D1A .21/.22, C2‑D2A .25/.26, C2‑D1B .29/.30, C2‑D2B .33/.34. `configs/` ya está regenerado; **falta aplicarlo** a los nodos (con GNS3 en marcha y Packet Tracer cerrado). Falta llevarlo al SPEC | `scripts/modelo.py` |
| EL‑02 | Tipo de red OSPF **por defecto (broadcast)** en los enlaces P2P: hay elección de DR/BDR. No se fijó `point-to-point`, porque cambia la convergencia y la equivalencia con PT | `configs/frr/*/frr.conf` |
| EL‑03 | Loopback y SVI (`eth0.<vlan>`) con `ip ospf passive`: las adyacencias solo se forman en los P2P | idem |
| EL‑04 | 4 hosts (H10, H20, H30, H40; uno por VLAN de usuarios, el mínimo del rango 4–8 de §5.3) y 2 servidores (SRV1, SRV2). Direcciones .11/.12 y gateway .1. AA1: H10 y H40; AA2: H20; AA3: H30; AB1: SRV1 y SRV2. No se añadieron VPCS | `scripts/modelo.py` |
| EL‑05 | La VLAN 99 va en todos los troncales, pero sin direcciones. §4.2 la sitúa en «A y B», aunque los bloques solo se unen por L3: no puede ser un mismo dominio L2 | idem |
| EL‑06 | Puertos de host como `rstp-port-admin-edge=true`. Nativa 999 con `vlan_mode=native-untagged` y VLAN permitidas explícitas (A: 10, 20, 30, 40, 99, 999; B: 100, 99, 999) | `configs/ovs/*.sh` |
| EL‑07 | `frr defaults traditional` y perfil P0 (sin temporizadores escritos) | `configs/frr/*/frr.conf` |
| EL‑08 | IPv6 queda activo por defecto (direcciones de enlace local) en los contenedores, aunque IPv6 está fuera de la línea base (D‑05) | — |
| EL‑09 | Distribución con troncal 802.1Q interno: Dx‑R `eth0` ↔ Dx‑SW `eth0`; SVI como subinterfaces VLAN de Linux creadas por `arranque.sh` | `configs/frr/D*/arranque.sh` |
