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
