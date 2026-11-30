# Imágenes del modelo GNS3 (RF‑09, RNF‑02, D‑07)

Registro de las imágenes Docker usadas por el modelo GNS3. Todas son libres (RNF‑02) y se fijan por **digest**, no por etiqueta: una etiqueta puede cambiar de contenido, un digest no (R‑02).

> Decisión del 24/11/2026: los routers (C1, C2 y Dx‑R) son **FRRouting en contenedores Docker**, no VyOS en QEMU, porque la computadora de ejecución tiene unos 8 GB de RAM. Open vSwitch, hosts y servidores siguen en Docker.

Descarga y verificación: 24/11/2026, en la computadora de ejecución.

## Imágenes

| Rol | Imagen local | Versión verificada dentro de la imagen | Origen | Digest (manifiesto) | Licencia |
|---|---|---|---|---|---|
| Routers C1, C2, Dx‑R | `quay.io/frrouting/frr:10.7.1` | FRRouting 10.7.1 (`zebra --version` → `10.7.1_git`), Alpine 3.22, iproute2 6.15.0 | Imagen oficial del proyecto FRRouting en quay.io | `sha256:e995beaa50fdc9edb35eadcfefa29b7f062cc06f2b812613789b68fa541554d2` | GPL‑2.0‑or‑later |
| Dx‑SW, AA1–AA3, AB1 | `gns3/openvswitch:2.17.12-e06fc817` (etiqueta local; en Docker Hub solo existe `latest`) | Open vSwitch 2.17.12 (paquete `openvswitch-2.17.12-r0`), Alpine 3.22.8 | `docker.io/gns3/openvswitch`, construida por GNS3 desde `gns3-registry/docker/openvswitch` | `sha256:e06fc817d0030753014aee0399ca229adfa56bbe477cc4081a5f42cbb003112d` | Apache‑2.0 |
| **Dx‑SW, AA1–AA3, AB1 (desde D‑15)** | `campus-ovs:1.0` | Open vSwitch 2.17.12 y **iproute2 6.15.0‑r0** (`iproute2-6.15.0-r0` de Alpine 3.22 main), sobre Alpine 3.22.8 | **Construida localmente** desde `gns3/docker/campus-ovs/Dockerfile`, con base `gns3/openvswitch@sha256:e06fc817…` | ID de imagen `sha256:231600b07c497ac570454168bb58dbbfe8266a4bdafd4452ebb1686e652292d5` (25/11/2026 09:24 −05:00) | Apache‑2.0 (OVS), GPL‑2.0 (iproute2) |
| Base de hosts y servidores | `alpine@sha256:f59a…` | Alpine 3.24.4 | Imagen oficial `docker.io/library/alpine:3.24.4` | `sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf` | MIT (base) |
| Hosts y servidores | `campus-host:1.0` | fping 5.5‑r0, iperf3 3.20‑r0, mtr 0.96‑r2, tcpdump 4.99.6‑r1, iproute2 7.0.0‑r0 | **Construida localmente** desde `gns3/docker/campus-host/Dockerfile` | ID de imagen `sha256:048fea983dcf41da04aff48ba03e1a2126c2cad47ef2e2ac1c9caaab6a734ea2` (construida el 24/11/2026 08:02 −05:00) | Paquetes libres (BSD, GPL‑2.0) |

Notas:
- `campus-host:1.0` no está en ningún registro: lo que se registra es su ID de imagen. Reconstruirla más adelante da un ID distinto, aunque los paquetes sean los mismos. Para reproducirla exactamente hay que conservar la imagen (`docker save`) o reconstruirla mientras Alpine 3.24 publique esas mismas revisiones. Si alguna desaparece, el Dockerfile falla a propósito.
- **D‑15 (25/11/2026):** los switches pasan a `campus-ovs:1.0`. Antes de arrancar OVS, su `campus-bonds.sh` crea los bonds 802.3ad del núcleo listados en `/etc/openvswitch/bonds.conf`, un archivo del volumen persistente. Los bonds propios de OVS no entran en STP/RSTP (`vswitch.xml`), así que la agregación la hace el núcleo y OVS ve cada bond como un único puerto. El módulo `bonding` lo carga el núcleo automáticamente al crear el primer bond desde el contenedor; no hace falta configurar nada en la computadora.
- La imagen OVS de GNS3 crea los puentes con `datapath_type=netdev` (conmutación en espacio de usuario). No necesita el módulo `openvswitch` del núcleo de la computadora.
- La imagen FRR trae todos los demonios desactivados en `/etc/frr/daemons`. En cada nodo se activan `ospfd` y, si procede, `vrrpd`.

## Plataforma (parte de D‑07)

| Componente | Versión |
|---|---|
| Sistema operativo | Ubuntu 26.04.1 LTS, núcleo 7.0.0‑44‑generic |
| GNS3 (interfaz y servidor) | 2.2.61 (`ppa:gns3/ppa`, paquetes `2.2.61~resolute1`) |
| uBridge | 1.0.1 |
| Docker Engine | 29.10.0 (`docker-ce 5:29.10.0-1~ubuntu.26.04~resolute`, repositorio oficial `download.docker.com`); containerd 2.4.2; runc 1.5.3; buildx 0.39.1 |
| Wireshark | 4.6.4 |
| tshark | 4.6.4 (`tshark 4.6.4-1`, apt, instalado por el usuario el 30/11/2026) |
| Análisis en Python | `python3-pandas 2.3.3+dfsg-3ubuntu1`, `python3-matplotlib 3.10.7+dfsg1-2build1`, `python3-numpy 1:2.3.5+ds-3ubuntu1` (apt, 30/11/2026) |
| Python | 3.14.3 |
| Cisco Packet Tracer | 9.0.1, instalado el 24/11/2026 desde `CiscoPacketTracer_901_Ubuntu_64bit.deb` (descargado de NetAcad). SHA‑256 del `.deb`: `3683dd87e779885372ae9a35c1a6e594d12f493e649e7c697408729c1459479b`; de `/opt/pt/packettracer.AppImage`: `cd8d4fc74bbf31e47674ba5f27987a030a94e673d01bcac3dcb218904227c87e`. Dependencias añadidas por apt: `libfuse2t64` 2.9.9‑9build1, `libpcre2-dev` y `libpcre2-posix3` 10.46‑1ubuntu0.1. EULA y SEULA de Cisco aceptados por el usuario. **Regla:** Packet Tracer nunca debe estar abierto mientras se mide en GNS3 |

## Cómo obtener las imágenes en otro equipo

```sh
docker pull quay.io/frrouting/frr@sha256:e995beaa50fdc9edb35eadcfefa29b7f062cc06f2b812613789b68fa541554d2
docker tag  quay.io/frrouting/frr@sha256:e995beaa50fdc9edb35eadcfefa29b7f062cc06f2b812613789b68fa541554d2 quay.io/frrouting/frr:10.7.1
docker pull docker.io/gns3/openvswitch@sha256:e06fc817d0030753014aee0399ca229adfa56bbe477cc4081a5f42cbb003112d
docker tag  docker.io/gns3/openvswitch@sha256:e06fc817d0030753014aee0399ca229adfa56bbe477cc4081a5f42cbb003112d gns3/openvswitch:2.17.12-e06fc817
docker build -t campus-host:1.0 gns3/docker/campus-host
docker build -t campus-ovs:1.0 gns3/docker/campus-ovs     # necesita la imagen gns3/openvswitch de arriba
```
