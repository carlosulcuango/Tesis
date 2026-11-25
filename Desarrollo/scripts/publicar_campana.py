"""Empaqueta la carpeta de una campaña en .tar (< 2 GB cada uno), verifica las capturas contra el manifiesto y,
con --subir, la publica como assets de una release de GitHub (25/11/2026).

Uso (desde Desarrollo/):
    python3 scripts/publicar_campana.py data/raw/gns3/E2b [--fecha 2026-11-25] [--salida ~/TESIS-releases] [--subir]

1. Comprueba que cada .pcap/.pcapng de la carpeta está en data/raw/manifiesto_capturas.sha256 con el mismo SHA-256
   (si falta alguno o no coincide, se detiene: hay que regenerar el manifiesto con manifiesto_capturas.py).
2. Reparte los archivos en uno o varios .tar sin comprimir de menos de 2 GB (límite de GitHub por asset). Cada .tar es
   independiente (se reparte por archivos, no se corta un archivo). Rutas dentro del .tar: relativas a Desarrollo/.
   El primero lleva además «manifiesto_campana.sha256» (las líneas del manifiesto de esa carpeta).
3. Relee cada .tar y comprueba el SHA-256 de cada captura frente al manifiesto; escribe <etiqueta>.SHA256SUMS con
   la suma de cada .tar.
4. Con --subir: gh release create campana-<Exx>-<fecha> <tars> <SHA256SUMS> (requiere gh con sesión iniciada).
"""
import argparse
import hashlib
import io
import os
import subprocess
import sys
import tarfile
import time

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
MANIFIESTO = os.path.join(RAIZ, "data", "raw", "manifiesto_capturas.sha256")
LIMITE = 2 * 1024 ** 3 - 64 * 1024 ** 2          # 2 GB menos un margen para las cabeceras del tar
CAPTURA = (".pcap", ".pcapng")


def sha256(f):
    h = hashlib.sha256()
    for bloque in iter(lambda: f.read(1 << 20), b""):
        h.update(bloque)
    return h.hexdigest()


def leer_manifiesto():
    m = {}
    for linea in open(MANIFIESTO):
        if linea.strip():
            suma, ruta = linea.rstrip("\n").split("  ", 1)
            m[ruta] = suma
    return m


def archivos(carpeta):
    out = []
    for d, subdirs, nombres in os.walk(carpeta):
        subdirs.sort()
        for n in sorted(nombres):
            p = os.path.join(d, n)
            out.append((os.path.relpath(p, RAIZ), os.path.getsize(p)))
    return out


def repartir(lista):
    grupos, actual, tam = [], [], 0
    for ruta, t in lista:
        if t > LIMITE:
            raise SystemExit("%s ocupa %.2f GB: no cabe en un asset de 2 GB" % (ruta, t / 1024 ** 3))
        if actual and tam + t + 1024 > LIMITE:
            grupos.append(actual)
            actual, tam = [], 0
        actual.append(ruta)
        tam += t + 1024
    if actual:
        grupos.append(actual)
    return grupos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("carpeta")
    ap.add_argument("--fecha", default=time.strftime("%Y-%m-%d"))
    ap.add_argument("--salida", default=os.path.expanduser("~/TESIS-releases"))
    ap.add_argument("--subir", action="store_true")
    ap.add_argument("--notas", default="")
    ap.add_argument("--limite-mb", type=float, help="solo para probar el reparto en partes (por defecto, < 2 GB)")
    o = ap.parse_args()
    global LIMITE
    if o.limite_mb:
        LIMITE = int(o.limite_mb * 1e6)
    carpeta = os.path.abspath(o.carpeta)
    esc = os.path.basename(carpeta.rstrip("/"))
    etiqueta = "campana-%s-%s" % (esc, o.fecha)
    man = leer_manifiesto()
    lista = archivos(carpeta)
    # 1. capturas frente al manifiesto
    caps = [r for r, _ in lista if r.endswith(CAPTURA)]
    faltan = [r for r in caps if r not in man]
    if faltan:
        raise SystemExit("capturas fuera del manifiesto (ejecuta manifiesto_capturas.py): %s" % faltan[:5])
    distintas = [r for r in caps if sha256(open(os.path.join(RAIZ, r), "rb")) != man[r]]
    if distintas:
        raise SystemExit("capturas que NO coinciden con el manifiesto: %s" % distintas[:5])
    print("%s: %d archivos (%.1f MB), %d capturas, todas coinciden con el manifiesto"
          % (etiqueta, len(lista), sum(t for _, t in lista) / 1e6, len(caps)))
    # 2. .tar de menos de 2 GB
    os.makedirs(o.salida, exist_ok=True)
    grupos = repartir(lista)
    sub = "".join("%s  %s\n" % (man[r], r) for r in caps)
    tars = []
    for i, g in enumerate(grupos, 1):
        nombre = os.path.join(o.salida, "%s%s.tar" % (etiqueta, "" if len(grupos) == 1 else "-parte%d" % i))
        with tarfile.open(nombre, "w", format=tarfile.PAX_FORMAT) as t:
            if i == 1:
                info = tarfile.TarInfo("manifiesto_campana.sha256")
                info.size, info.mtime = len(sub.encode()), int(time.time())
                t.addfile(info, io.BytesIO(sub.encode()))
            for r in g:
                t.add(os.path.join(RAIZ, r), arcname=r, recursive=False)
        tars.append(nombre)
    # 3. verificación de lo empaquetado
    vistas = set()
    for nombre in tars:
        if os.path.getsize(nombre) >= 2 * 1024 ** 3:
            raise SystemExit("%s supera 2 GB" % nombre)
        with tarfile.open(nombre) as t:
            for mi in t.getmembers():
                if mi.name.endswith(CAPTURA):
                    if sha256(t.extractfile(mi)) != man.get(mi.name):
                        raise SystemExit("%s: %s no coincide con el manifiesto" % (nombre, mi.name))
                    vistas.add(mi.name)
    if vistas != set(caps):
        raise SystemExit("faltan capturas en los .tar: %s" % sorted(set(caps) - vistas)[:5])
    sumas = os.path.join(o.salida, etiqueta + ".SHA256SUMS")
    with open(sumas, "w") as f:
        for nombre in tars:
            f.write("%s  %s\n" % (sha256(open(nombre, "rb")), os.path.basename(nombre)))
    for nombre in tars:
        print("  %s  %.1f MB" % (nombre, os.path.getsize(nombre) / 1e6))
    print("  %d capturas verificadas dentro de los .tar; sumas en %s" % (len(vistas), sumas))
    # 4. release
    if o.subir:
        notas = o.notas or ("Capturas y datos en bruto de la campaña %s (carpeta %s). Integridad: "
                            "manifiesto_campana.sha256 dentro del .tar y data/raw/manifiesto_capturas.sha256 en el "
                            "repositorio; sumas de los .tar en %s." % (esc, os.path.relpath(carpeta, RAIZ),
                                                                         os.path.basename(sumas)))
        r = subprocess.run(["gh", "release", "create", etiqueta, *tars, sumas, "--title", etiqueta, "--notes", notas],
                           cwd=RAIZ, capture_output=True, text=True)
        print(r.stdout.strip() or r.stderr.strip())
        return r.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
