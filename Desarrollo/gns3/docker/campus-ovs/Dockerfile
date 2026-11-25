# Imagen de los switches del modelo GNS3 (SPEC §5.2, D-15).
# Base: imagen Open vSwitch de GNS3 (OVS 2.17.12, Alpine 3.22.8), fijada por digest.
# Añade iproute2 de Alpine 3.22 para crear bonds 802.3ad del núcleo, que entran en RSTP como
# un único puerto OVS. Los bonds propios de OVS no participan en STP/RSTP (vswitch.xml).
#
# Construcción:  docker build -t campus-ovs:1.0 gns3/docker/campus-ovs
FROM docker.io/gns3/openvswitch@sha256:e06fc817d0030753014aee0399ca229adfa56bbe477cc4081a5f42cbb003112d

LABEL org.opencontainers.image.title="campus-ovs" \
      org.opencontainers.image.version="1.0" \
      org.opencontainers.image.description="Open vSwitch 2.17.12 (imagen GNS3) + iproute2 para bonds 802.3ad del núcleo"

RUN apk add --no-cache iproute2=6.15.0-r0

COPY campus-bonds.sh /usr/local/sbin/campus-bonds.sh
RUN chmod 0755 /usr/local/sbin/campus-bonds.sh

# Crea los bonds de /etc/openvswitch/bonds.conf (volumen persistente) y luego sigue el arranque original.
CMD ["/bin/bash", "-c", "/usr/local/sbin/campus-bonds.sh; /etc/openvswitch/init.sh && exec bash"]
