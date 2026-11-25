"""Captura de enlaces sin uBridge (25/11/2026): tcpdump en el espacio de red del nodo, con el reloj del sistema.

GNS3 no crea interfaces veth en el equipo para los enlaces Docker: uBridge crea un tap «tap-gns3-eN», lo mueve al
espacio de red del contenedor (allí es ethN) y lleva el enlace por túneles UDP locales (docker_vm.py,
_add_ubridge_connection). Por eso la captura se hace con un contenedor auxiliar (campus-host, que trae tcpdump)
que comparte el espacio de red del nodo (--network container:<nodo>) y ejecuta
    tcpdump -i ethN -j host -U -w /cap/<archivo>.pcap
sobre la interfaz del enlace. El núcleo es el mismo, así que las marcas usan el reloj del sistema (-j host), el
mismo que fping -D en los hosts. Evita uBridge, cuyo proceso murió 2 de 3 veces al parar capturas largas
(data/raw/gns3/E2b/fallo-ubridge-run01/).
"""
import os
import subprocess
import time

IMAGEN = "campus-host:1.0"


def iniciar(contenedor, interfaz, destino_pcap, solo_entrada=False):
    """Arranca la captura en segundo plano; devuelve el nombre del contenedor auxiliar.
    solo_entrada: tcpdump -Q in (solo las tramas que llegan a la interfaz). Sirve para t0_evidencia: la última trama
    que entra por el extremo no inyectado es la última que cruzó el enlace desde el lado de la falla."""
    d = os.path.dirname(os.path.abspath(destino_pcap))
    os.makedirs(d, exist_ok=True)
    nombre = "cap-%s-%s-%d" % (contenedor.split(".")[1] if "." in contenedor else contenedor, interfaz,
                               int(time.time() * 1000) % 10 ** 9)
    # tcpdump corre como root dentro del auxiliar: con otro usuario Docker no le da CAP_NET_RAW («You don't have
    # permission to perform this capture»). Al parar, el pcap se devuelve al usuario del equipo (parar()).
    r = subprocess.run(["docker", "run", "-d", "--rm", "--name", nombre, "--network", "container:" + contenedor,
                        "--cap-add", "NET_RAW", "--cap-add", "NET_ADMIN",
                        "-v", "%s:/cap" % d, "--label", "captura_ns=%s" % os.path.abspath(destino_pcap),
                        "--entrypoint", "tcpdump", IMAGEN,
                        "-i", interfaz, "-j", "host", "-U", "-n"] + (["-Q", "in"] if solo_entrada else []) +
                       ["-w", "/cap/" + os.path.basename(destino_pcap)],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("captura %s %s: %s" % (contenedor, interfaz, r.stderr.strip()))
    return nombre


def parar(nombre):
    """SIGTERM a tcpdump (vacía el búfer y cierra el pcap), espera a que el auxiliar termine y devuelve el pcap
    al usuario del equipo."""
    r = subprocess.run(["docker", "inspect", "-f", '{{index .Config.Labels "captura_ns"}}', nombre],
                       capture_output=True, text=True)
    ruta = r.stdout.strip()
    subprocess.run(["docker", "stop", "-t", "10", nombre], capture_output=True, text=True)
    if ruta and os.path.exists(ruta):
        subprocess.run(["docker", "run", "--rm", "-v", "%s:/cap" % os.path.dirname(ruta), "--entrypoint", "chown", IMAGEN,
                        "%d:%d" % (os.getuid(), os.getgid()), "/cap/" + os.path.basename(ruta)], capture_output=True)
    return ruta
