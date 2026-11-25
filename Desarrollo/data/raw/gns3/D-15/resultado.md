# D‑15 — LACP y RSTP a la vez: banco de dos switches (25/11/2026)

Proyecto GNS3 aparte, `D-15-prueba` (id `d2412bdd-8e86-4161-915b-31b8f6b8fe34`). El modelo del campus **no se encendió**. Script: `scripts/d15_prueba.py`. Imágenes: las de `gns3/imagenes.md`; no se instaló ni descargó nada. Packet Tracer estaba abierto: es una prueba funcional, no una medición.

```
H1 —eth4 SW1 eth1,eth2 ═══ eth1,eth2 SW2 eth4— H2      bond LACP de 2 miembros
          SW1 eth3 ──────────────── eth3 SW2           enlace paralelo: cierra un bucle con el bond
SW1 = raíz RSTP (prioridad 4096) · SW2 = 8192
```

Arranque seguro: el primer arranque se hizo con `eth2` y `eth3` suspendidos, porque el `init.sh` de la imagen OVS mete todos los puertos en `br0` sin RSTP (DP‑12). Durante T1 actuó un vigilante: si un puerto superaba 2 000 tramas/s, suspendía `eth3` y abortaba. No llegó a dispararse.

## Documentación de Open vSwitch

`vswitchd/vswitch.xml`, igual en `branch-2.17` y en `main` (3.x): *«Bond, internal, and mirror ports are not supported and will not participate in the spanning tree»*, y *«[RSTP] is enabled by default on all of the bridge's ports except bond, internal, and mirror ports (which do not work with RSTP)»*. Ninguna versión ni configuración de los **bonds propios** de OVS los hace participar en STP/RSTP.

## T0 — referencia: bond nativo de OVS (`t0-ovs-bond-nativo.json`)

`po1` (eth1+eth2, `lacp=active`, `balance-tcp`, `lacp-time=fast`), con el bucle **suspendido** todo el tiempo.

- `lacp_status: negotiated` en los dos switches.
- `rstp/show` solo lista `eth3` y `eth4`: **`po1` no está en RSTP**. Por ningún puerto RSTP pasan BPDU entre SW1 y SW2, así que **los dos se declaran raíz** («This bridge is the root»).

Reproduce la causa de la tormenta del 24/11 (DP‑02).

## T1 — alternativa (a): bond 802.3ad del núcleo como puerto OVS (`t1-ovs-bond-nucleo.json`, `t1-resumen.txt`)

En cada switch:
1. `ip link add bond0 type bond mode 802.3ad miimon 100 lacp_rate fast xmit_hash_policy layer3+4`, con eth1 y eth2 como miembros.
2. `ovs-vsctl add-port br0 bond0`, más `eth3` y `eth4` (este último como *edge*).

La imagen OVS solo trae el `ip` de BusyBox, así que el bond se creó con un contenedor auxiliar `campus-host:1.0`, que tiene iproute2 7.0, compartiendo el espacio de red del contenedor OVS (`docker run --network container:…`). El núcleo cargó el módulo `bonding` del kernel instalado (7.0.0‑44).

| Fase | SW2 (no raíz), RSTP | Bonds | Tráfico | Máx. tramas/s por puerto |
|---|---|---|---|---|
| Bucle suspendido | bond0 Root · eth3 Designated | 802.3ad, `rate=fast`, `active=on`; los 2 miembros en el mismo *aggregator*, con la MAC del socio | — | — |
| **Bucle activo** | **bond0 Root Forwarding · eth3 Alternate Discarding** | igual | ping H1→H2 5/5 | 2,4 |
| Difusión ARP con el bucle activo (`t1b-…`) | igual | igual | 5 ARP de difusión; en H2 se ve **una copia** de cada una (`t1b-tcpdump-H2.txt`) | 1,9 |
| Un miembro caído (SW1 eth1 down) | sin cambios | SW1: eth1 MII down, eth2 sigue en el bond | 5/5 | 1,4 |
| Bond completo caído en SW1 | **eth3 pasa a Root Forwarding** | SW2: los miembros siguen con portadora (V‑01), pero el socio pasa a `00:00:00:00:00:00` (LACP lo detecta) | 5/5 | 0,5 |
| Restaurado | bond0 Root · eth3 Alternate | igual que al principio | 5/5 | 1,9 |

La carga del sistema se mantuvo entre 1,8 y 2,4 durante toda la prueba.

**Resultado:** con el bond del núcleo, **LACP y RSTP funcionan a la vez sin bucles**. RSTP ve el agregado como un solo puerto, bloquea el camino redundante y conmuta a él cuando cae el agregado. La caída de un miembro no altera el árbol.

## (b) bridge de Linux + bonding 802.3ad + mstpd — **descartada** (decisión del usuario, 25/11/2026)

No se probó.
- `mstpd`, el demonio RSTP en espacio de usuario (GPL‑2.0, <https://github.com/mstpd/mstpd>), **no está disponible en Ubuntu 26.04**. Tampoco en Alpine 3.22 ni 3.24; en Debian solo está en *testing/unstable* (`0.2.0-2`).
- Queda **fuera de la lista cerrada de §5.1**.
- El STP propio del bridge de Linux es 802.1D, no RSTP.

## Decisión del usuario (25/11/2026): (a) con imagen OVS propia

- **Imagen `campus-ovs:1.0`** (`gns3/docker/campus-ovs/`): la imagen OVS de GNS3 fijada por digest, más `iproute2` 6.15.0‑r0 de Alpine 3.22 y `campus-bonds.sh`. Antes de arrancar OVS, ese script crea los bonds 802.3ad listados en `/etc/openvswitch/bonds.conf` (volumen persistente), con `miimon 100`, `lacp_rate fast` y `xmit_hash_policy layer3+4`. Versión, origen e ID en `gns3/imagenes.md`. Plantilla GNS3: `campus-ovs 1.0`. En el proyecto del campus se cambió la imagen de los 8 switches editando el `.gns3` (copia: `campus-referencia.gns3.antes-d15`), porque la API de GNS3 no permite cambiar la imagen de un nodo Docker.
- **Módulo `bonding`:** lo carga el núcleo al crear el primer bond desde un contenedor. Antes de la prueba no estaba cargado (`lsmod`) y apareció al crear `bond0` el 25/11 a las 09:06:53 (log del núcleo). **No hace falta ningún comando en la computadora.**
- **Costes RSTP** (`other_config:rstp-path-cost`), iguales a los que Packet Tracer mostró en V‑03 (`show spanning-tree`: Po1 = 3, GigabitEthernet = 4):

| Puerto OVS | Coste |
|---|---|
| Bond del núcleo (`po1`, `po2`): Po D1x–D2x y AA1–D1A | **3** |
| Troncal suelto: acceso–distribución, D2A–AA1 y troncal interno Dx‑SW–Dx‑R | **4** |
| Puerto de host (*edge*) | sin fijar (2000 por defecto); no interviene en el árbol |

  Definidos en `scripts/modelo.py` (`COSTE_RSTP`) y aplicados por `configs/ovs/*.sh`.

## Aplicación al campus (25/11/2026)

### Primer intento — fallido (`campus-intento1/`, ver `LEEME.txt`)

`configs/ovs/<nodo>.sh` se aplicó antes de que `ovsdb-server` respondiera. El script se detuvo y en `conf.db` quedaron los **bonds de OVS antiguos**, fuera de RSTP. Además, el hilo del vigilante murió por una lectura incompleta y no protegió las etapas 2–4. Resultado: **tormenta** (hasta 10 857 tramas/s por puerto, carga de 18,5). Se cortó a mano suspendiendo los 13 enlaces entre switches y deteniendo los OVS.

### Segundo intento — correcto (`campus/`)

`scripts/arranque_por_etapas.py`, ya corregido:
1. **Routers:** 18/18 adyacencias FULL.
2. **Cada OVS aislado**, con los 13 enlaces entre switches suspendidos: se espera a OVS, se aplica la configuración y se verifica (sin bonds de OVS, cada `po` en RSTP con coste 3, troncales con coste 4). Después se reinicia con *stop* + *start* y se verifica otra vez que los bonds se recrean solos.
3. **Po de distribución:** se reactivan los enlaces D1A–D2A y D1B–D2B, de uno en uno.
4. **Acceso:** se reactivan los uplinks de AA1, AA2, AA3 y AB1, de uno en uno.
5. **Hosts.**

El vigilante tomó 141 muestras, sin errores, con un umbral de 2 000 tramas/s. El pico fue de 228,1 tramas/s, en una sola muestra (AA1.eth2, al reactivar ese enlace); después, ≤ 48 y ≤ 4,7. En régimen estable, de 0,6 a 2 tramas/s por switch (5 s).

| Switch | RSTP | LACP (`/proc/net/bonding`) |
|---|---|---|
| D1A‑SW | **raíz**; todos sus puertos Designated | po1 (eth1, eth2) y po2 (eth3, eth4): 802.3ad fast, 2/2 en el agregador activo |
| D2A‑SW | puerto raíz **po1 (coste 3)** | po1: 2/2 |
| D1B‑SW | **raíz** | po1: 2/2 |
| D2B‑SW | puerto raíz **po1 (coste 3)** | po1: 2/2 |
| AA1 | puerto raíz **po1 (3)**; **eth2 Alternate/Discarding** | po1 (eth0, eth1): 2/2 |
| AA2 · AA3 | puerto raíz eth0 (4); **eth1 Alternate/Discarding** | — |
| AB1 | puerto raíz eth0 (4); **eth1 Alternate/Discarding** | — |

OSPF 18/18 FULL. Cada host hace ping a las SVI .2 y .3 de su VLAN: 12/12. Resumen en `campus/resumen-final.txt`.

**Resultado:** RF‑04 (D1x raíz, sin bucles) y RF‑05 (LACP con todos los miembros activos) se cumplen en GNS3. Al terminar se detuvo el modelo.

## Pendiente

- **Arranque en frío** (RF‑08): arrancar siempre con `scripts/arranque_por_etapas.py`. Sigue abierto DP‑12: un nodo OVS **nuevo**, sin `conf.db`, mete todos sus puertos en `br0` sin RSTP en el primer arranque.
- **Tiempo de detección** de la caída del agregado en el otro extremo (caducidad de LACP, 3 s con `fast`, o RSTP), sin medir.
- FHRP en GNS3 (D‑03): los hosts siguen sin puerta de enlace .1.
- Llevar a §4.4, RF‑05, D‑15 y R‑12 del SPEC el cambio de bond de OVS a bond 802.3ad del núcleo y los costes RSTP.
