# Reloj de las capturas `captura_ns.py` frente a `fping -D` (25/11/2026)

## Por qué no se captura en una veth del equipo

GNS3 2.2.61 no crea veth en el equipo para los enlaces de nodos Docker. uBridge crea un tap `tap-gns3-eN`, lo mueve al espacio de red del contenedor, donde pasa a ser `ethN`, y lleva el enlace por túneles UDP locales (`docker_vm.py`, `_add_ubridge_connection`). En el espacio de red del equipo no queda ninguna interfaz del enlace.

La alternativa equivalente (`scripts/captura_ns.py`) es esta:
- Un contenedor auxiliar `campus-host:1.0` comparte el espacio de red del nodo (`--network container:<nodo>`).
- Dentro ejecuta `tcpdump -i ethN -j host -U -n -w …`.
- tcpdump corre como root dentro del auxiliar, porque con otro usuario Docker no da `CAP_NET_RAW`. Al parar, el pcap pasa a ser del usuario.

El núcleo es el mismo que el de los hosts, así que `-j host` usa el reloj del sistema, el mismo que `fping -D`. La única marca de tiempo disponible es `host` (`tcpdump -J`). La precisión es de µs.

## Prueba (`scripts/prueba_reloj_captura.py`, `resultado.txt`)

- H20 ejecuta `fping -l -p 10 -D 10.10.20.1` durante 10 s.
- Se captura en dos puntos:
  - H20 `eth0`, el mismo espacio de red que fping;
  - AA2 `eth2`, otro contenedor: el puerto del switch hacia H20.
- Cada respuesta ICMP se empareja con su línea de fping por número de secuencia.

| Captura | Respuestas emparejadas | fping − captura: mediana | mín. | máx. | p99 |
|---|---|---|---|---|---|
| H20 `eth0` | 992 / 992 | 0,001 ms | −0,005 | 0,006 | 0,005 |
| AA2 `eth2` | 992 / 992 | 0,142 ms | 0,039 | 0,987 | 0,320 |

**Se usa el mismo reloj y el desfase es < 1 ms en todas las respuestas** (máximo de 0,987 ms en AA2). En AA2, los ~0,14 ms son el tránsito real AA2 → H20 por el enlace de GNS3, no un error de reloj.

## Incidencia en el primer intento

El primer intento dio −30 ms porque quedaban **fping huérfanos de pruebas anteriores dentro de H20**: 5 procesos y unas 4900 respuestas. El emparejamiento por secuencia mezcló sondas de procesos distintos.

La causa es que matar el `docker exec` en el equipo no termina el fping del contenedor. Se corrigió en los dos scripts:
- `run_escenario.py` (`parar_sondas`) y la prueba de reloj ejecutan `pkill -x fping` dentro del contenedor al empezar y al terminar.
- `run_escenario.py` también para iperf3.
- `run_escenario.py` cierra los procesos aunque la ejecución aborte.

El resultado de la tabla es el del segundo intento, ya sin huérfanos.
