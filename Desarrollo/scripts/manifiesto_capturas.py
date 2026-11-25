"""Manifiesto SHA-256 de las capturas pcap de data/raw (25/11/2026).

Las capturas de las campañas no se versionan en Git (.gitignore): ocupan unos MB por enlace y ejecución. Su
integridad se garantiza con este manifiesto, que SÍ se versiona. Formato estándar de sha256sum, con rutas relativas a
Desarrollo/, así que se comprueba con:
    cd Desarrollo && sha256sum -c data/raw/manifiesto_capturas.sha256
Uso:  python3 -I scripts/manifiesto_capturas.py     (desde Desarrollo/; reescribe el manifiesto)
Incluye TODAS las capturas de data/raw (en Git o no) para poder comprobar cualquier copia de respaldo.
"""
import hashlib
import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SALIDA = os.path.join(RAIZ, "data", "raw", "manifiesto_capturas.sha256")


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def main():
    filas, total = [], 0
    for d, _, archivos in os.walk(os.path.join(RAIZ, "data", "raw")):
        for a in sorted(archivos):
            if a.endswith((".pcap", ".pcapng")):
                p = os.path.join(d, a)
                total += os.path.getsize(p)
                filas.append("%s  %s" % (sha256(p), os.path.relpath(p, RAIZ)))
    filas.sort(key=lambda x: x.split("  ", 1)[1])
    with open(SALIDA, "w") as f:
        f.write("\n".join(filas) + "\n")
    print("%d capturas, %.1f MB -> %s" % (len(filas), total / 1e6, os.path.relpath(SALIDA, RAIZ)))


if __name__ == "__main__":
    sys.exit(main())
