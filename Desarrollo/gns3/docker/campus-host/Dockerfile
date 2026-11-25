# Imagen de hosts de usuario y servidores del modelo GNS3 (SPEC §5.1, §5.3).
# Base y paquetes fijados a versiones exactas (RF-09, R-02). Si Alpine retira
# alguna de estas revisiones, la construcción falla a propósito: se registra el
# cambio antes de actualizar.
#
# Construcción:  docker build -t campus-host:1.0 gns3/docker/campus-host
FROM docker.io/library/alpine:3.24.4@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf

LABEL org.opencontainers.image.title="campus-host" \
      org.opencontainers.image.version="1.0" \
      org.opencontainers.image.description="Host/servidor del modelo GNS3: fping, iperf3, mtr, tcpdump, iproute2"

RUN apk add --no-cache \
      fping=5.5-r0 \
      iperf3=3.20-r0 \
      mtr=0.96-r2 \
      tcpdump=4.99.6-r1 \
      iproute2=7.0.0-r0

CMD ["/bin/sh"]
