# V‑04 — Computadora de ejecución con el modelo GNS3 encendido (24/11/2026)

Modelo: proyecto GNS3 `campus-referencia` (id `1daff63f-1e91-4b04-a461-b4fb86ed4314`), 20 nodos Docker: 6 FRR 10.7.1, 8 Open vSwitch 2.17.12 y 6 campus‑host 1.0. Perfil P0, sin FHRP (DP‑01) y **sin tráfico iperf3**: solo protocolos de control y pings de 1/s.

## Computadora

Equipo **ensamblado**: la DMI no da marca ni modelo de sistema (`sys_vendor` = «System manufacturer», `product_name` = «System Product Name»). Placa base **ASUSTeK P8H61-M LX R2.0**, BIOS 0904 (06/02/2013). Datos leídos de `/sys/class/dmi/id`, que es la misma tabla que lee `dmidecode`, el 25/11/2026.

| Requisito §5.4 | Medido | ¿Cumple? |
|---|---|---|
| Linux con KVM y Docker | Ubuntu 26.04.1, núcleo 7.0.0‑44; KVM operativo; Docker 29.10.0 | Sí |
| CPU ≥ 4 núcleos con VT‑x (8 hilos recomendados) | i5‑3330, 4 núcleos / 4 hilos | Mínimo sí; recomendado no |
| RAM ≥ 16 GB | 6,9 GiB (7116 MiB) + 4 GiB de swap | **No** (D‑11 pendiente) |
| Disco ≥ 40 GB libres en SSD | 194 GB libres en **SSD** Kingston SA400S37240G de 240 GB (`lsblk`: ROTA 0, 25/11/2026) | Sí |

## RAM y CPU

| Estado | RAM usada | Disponible | Swap | CPU (vmstat 1 s, 60 muestras) |
|---|---|---|---|---|
| Sin modelo (08:05) | 2493 MiB | 4622 MiB | 0 | id ≈ 82–90 % (6 muestras) |
| 20 nodos encendidos (08:16–08:17) | 3187–3213 MiB | 3903–3929 MiB | 0 | media us 6,7 %, sy 4,1 %, id 88,3 %, wa 1,1 %; máx. us+sy 17 % |

Consumo por tipo de nodo (`docker stats`, media de 3 muestras):

| Tipo | Nodos | RAM total | RAM por nodo | CPU total |
|---|---|---|---|---|
| Open vSwitch | 8 | 155,8 MiB | 19,5 MiB | 7,3 % |
| FRR | 6 | 115,3 MiB | 19,2 MiB | 0,3 % |
| campus‑host | 6 | 7,1 MiB | 1,2 MiB | 0,1 % |
| **Contenedores** | **20** | **278,2 MiB** | | **7,7 % de 400 %** |
| uBridge (20 procesos) | | 88,7 MiB RSS | | |
| gns3server | | 76,2 MiB RSS | | |

Archivos: `linea-base-sin-modelo.txt`, `todos-encendidos/{resumen.txt,vmstat.txt,docker-stats.txt}`, generados con `scripts/v04_recursos.sh`.

**Pendiente:** el rendimiento **bajo carga** (iperf3 a los niveles de E0/E1 con el factor k de D‑06) y el umbral de CPU > 85 % de R‑04. Sin tráfico, estas cifras no sirven como prueba de capacidad.

## Aislamiento (§5.4, R‑11)

- No hay nodos Cloud ni NAT en el proyecto: 20 nodos, todos de tipo `docker`.
- GNS3 crea cada contenedor con `NetworkDisabled: true`. `enp3s0` no tiene `master` y el anfitrión no tiene puertos de puente.
- Captura `aislamiento-enp3s0.pcapng` (borrada, ver nota) en `enp3s0`, de 08:16:22 a 08:17:52 (90 s), con los 20 nodos encendidos y pings intra‑VLAN en marcha. 9823 tramas, 0 descartadas. SHA‑256 `63666fd15bea25eea78d3caad6cc994604e945f7ac9aea49f63cfc7971275f45`.

| Filtro | Tramas |
|---|---|
| Origen o destino en una de las 146 MAC de las interfaces del modelo (`macs-modelo.txt`) | **0** |
| LACP (`ether proto 0x8809`) | 0 |
| OSPF (`ip proto 89`) | 0 |
| VRRP (`ip proto 112`) | 0 |
| 802.1Q (`vlan`) | 0 |
| Subredes del modelo (10.0.0/24, 10.255.0/24, 10.10/16, 10.20.100/24, 10.99.0/24) | 0 |
| BPDU (`01:80:c2:00:00:00`) | 41, todas de **un mismo equipo externo**, entrantes hacia la computadora; ninguna con MAC del modelo |

Resultado: en esta ventana no salió ninguna trama del modelo por la tarjeta física. El SPEC pide repetir la prueba durante E0.

> La captura contenía tráfico ajeno de la red a la que está conectada la computadora. Por §1.2 se **borró** el 24/11/2026 a petición del usuario. Se conservan su SHA‑256 y estos conteos. No se registran identificadores de equipos externos. En E0 conviene capturar con un filtro que guarde solo las tramas con MAC del modelo (`macs-modelo.txt`).

---

# Actualización del 30/11/2026: aislamiento con captura filtrada y CPU con tráfico iperf3

Modelo arrancado por etapas (`../correspondencia/arranque/`), con `verificar.py` en PASS. Perfil P0, OSPF *point-to-point* (EL‑02), k = 1:1000 y fondo G/k del Tema 1 (`--fondo-g`).

## Aislamiento (R‑11)

`scripts/v04_aislamiento.py` (nuevo) captura con `dumpcap` en `enp3s0` mientras se ejecutan escenarios. No hace falta sudo: `dumpcap` tiene `cap_net_raw`.

**Qué guarda la captura.** Solo las tramas del modelo, para no guardar tráfico ajeno (§1.2):
- origen o destino en una de las **145 MAC** de las interfaces de los 20 contenedores, leídas en ese momento (`macs-modelo.txt`);
- o en una MAC virtual VRRP (`00:00:5e:00:01:xx`);
- o OSPF (`ip proto 89`), VRRP (`ip proto 112`) o LACP (`ether proto 0x8809`);
- o las subredes exactas del modelo.

Las BPDU solo entran si su MAC de origen es del modelo: en esta red hay BPDU de un equipo externo (24/11).

| Captura | Ventana | Carga del modelo | Tráfico de la tarjeta (rx/tx) | **Tramas guardadas** |
|---|---|---|---|---|
| `aislamiento-30-11/` (filtro final) | 12:01:45–12:05:37 (232 s) | E0 completo (`carga-30-11/E0/run-02`) | 578 / 378 tramas, ajenas al modelo | **0** (`capinfos`: 0 paquetes) |
| `aislamiento-30-11-filtro-amplio/` (primer intento) | 11:53:31–12:01:11 (460 s) | E0 (`E0/run-01`) + E1a (`E1a/run-01`) | 1 679 / 1 496 | 2, ajenas: ver abajo. **0** con el filtro final |

**Primer intento.** Usaba `net 10.10.0.0/16`, más amplio que las subredes del modelo, y guardó **2 tramas ajenas**:
- eran ICMP *host unreachable* de un router de la red externa (10.10.26.2) hacia esta computadora, sobre conexiones propias del equipo;
- las MAC eran las de la puerta de enlace y la de la tarjeta;
- no hay ninguna trama del modelo.

Con el filtro final aplicado a esa captura (`conteos.txt`):
- MAC del modelo: 0;
- VMAC VRRP: 0;
- BPDU con MAC del modelo: 0;
- OSPF: 0;
- VRRP: 0;
- LACP: 0;
- 802.1Q: 0;
- subredes exactas: 0.

La captura se **borró** por contener tráfico ajeno. Se conservan su SHA‑256 (`48172245…a2fc7`, en `conteos.txt`) y los conteos. El filtro del script quedó acotado a las subredes reales: 10.10.10.0/24, 10.10.20.0/24, 10.10.30.0/23, 10.10.40.0/24, 10.20.100.0/24, 10.0.0.0/24, 10.255.0.0/24 y 10.99.0.0/24.

**La captura original del 24/11 (`aislamiento-enp3s0.pcapng`) ya no existe.** Se comprobó el 30/11:
- `find / -xdev -name "aislamiento-enp3s0*"`: sin resultados;
- no está en el historial de Git (`git log --all -- '*aislamiento*'`: vacío);
- no está en `data/raw/manifiesto_capturas.sha256`.

**Resultado:** con E0 y E1a en marcha, con conformado y fondo, **ninguna trama del modelo sale por la tarjeta física**. El aislamiento se cumple, también durante E0 como pide el SPEC.

## CPU con tráfico iperf3

`cpu.log` de cada ejecución, CPU de la computadora (4 núcleos) cada 1 s:

| Ejecución | Tráfico | CPU media | CPU máx. |
|---|---|---|---|
| E0 run‑01 | fondo G/k: 8 flujos TCP iperf3, 0,88 Mbit/s en total | 35,9 % | 66 % |
| E0 run‑02 | ídem | 37,6 % | 69 % |
| E1a run‑01 | fondo G/k + 1 UDP al 120 % de 1 Mbit/s + 2 TCP de H20 a SRV1 | 36,1 % (carga: 36,2 %) | 64 % (carga: 58 %) |

Con el modelo en reposo (24/11), la media era del 10,8 %.

En las pilotos con fondo G/k (27/11 y 30/11, 22 ejecuciones de E2b, E2c, E3 y E4a), la CPU máxima por fase fue del **77 %**, en la falla de E2c. Ninguna ejecución pasó del 85 % de R‑04.

RAM durante la prueba: 3 156 MiB usados y 3 959 MiB disponibles (`free -m`), sin swap.

**Observación sobre E1a, fuera de V‑04:** los 2 flujos TCP no consiguen *goodput*: 0,0 Mbit/s, `cwnd` de 1–2 MSS y RTT TCP de 122–133 ms. El UDP al 120 % y el fondo llenan la cola de 1 Mbit/s. El 26/11, sin fondo, daban 0,05 y 0,02 Mbit/s. Es efecto del escenario, no un fallo de la automatización.

## Estado de V‑04

**Cerrada por lo que se puede medir con el modelo:**
- aislamiento durante E0, con captura filtrada: 0 tramas;
- CPU con iperf3: máx. 69 % en E0 y E1a, y 77 % en las pilotos; por debajo del 85 %.

**Sigue abierto:** la RAM de 6,9 GiB frente a los 16 GB de §5.4 (D‑11). No es medible con el modelo, porque depende del equipo.
