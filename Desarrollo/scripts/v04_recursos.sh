#!/bin/sh
# V-04 (SPEC §5.5): RAM y CPU reales de la computadora con el modelo encendido.
# Uso: sh scripts/v04_recursos.sh <directorio_salida> <segundos>
# Escribe: resumen.txt (free, loadavg, nodos), vmstat.txt (1 s), docker-stats.txt
set -eu
OUT=$1; SEG=${2:-60}
mkdir -p "$OUT"
{
  echo "inicio: $(date -Iseconds)"; echo "equipo: $(hostname) $(uname -r)"
  echo "contenedores GNS3 en marcha: $(docker ps --filter name=GNS3. -q | wc -l)"
  echo; free -m; echo; echo "loadavg: $(cat /proc/loadavg)"
} > "$OUT/resumen.txt"
vmstat -n -t 1 "$SEG" > "$OUT/vmstat.txt" &
VM=$!
# docker stats: varias muestras repartidas en la ventana
i=0
while [ $i -lt 3 ]; do
  echo "== $(date -Iseconds)" >> "$OUT/docker-stats.txt"
  docker stats --no-stream --format '{{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}' \
    | sed 's/\.[0-9a-f-]\{36\}\t/\t/' | sort >> "$OUT/docker-stats.txt"
  i=$((i+1)); sleep $((SEG/3))
done
wait $VM
{ echo; echo "fin: $(date -Iseconds)"; free -m; echo "loadavg: $(cat /proc/loadavg)"; } >> "$OUT/resumen.txt"
