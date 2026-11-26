"""Registro cada 0,5 s, en un router FRR, del vecino ARP, de los grupos de nexthops y del camino elegido (26/11/2026).

Diagnóstico del hallazgo de E2c P0 F-S (pruebas-FS-routers/): con grupos de nexthops del núcleo (FRR: «nhid»), Linux
descarta al elegir camino un siguiente salto cuyo vecino ARP no es válido, aunque fib_multipath_use_neigh = 0. Dentro
del router, un bucle imprime cada 0,5 s:
    ip -s neigh show dev <dev>          estado ARP (REACHABLE/STALE/DELAY/PROBE/FAILED) y used/confirmed/updated
    ip nexthop show                     grupos de nexthops instalados por zebra
    ip route get <dst> from <src> iif <iif>   siguiente salto que el núcleo elige para el flujo de la sonda
La marca de tiempo es la hora de llegada del bloque a la computadora (busybox date no da ms; el retardo del canal
docker exec es de unos ms). Se guardan todas las lecturas y, aparte, los cambios.
"""
import re
import subprocess
import threading
import time


class MonitorARP(threading.Thread):
    def __init__(self, contenedor, nombre, vecino, dev, flujo, periodo=0.5):
        """flujo = (dst, src, iif) de la sonda que cruza la falla."""
        super().__init__(daemon=True)
        self.nombre, self.vecino, self.dev, self.flujo, self.periodo = nombre, vecino, dev, flujo, periodo
        dst, src, iif = flujo
        bucle = ("while :; do echo '@@'; ip -s neigh show dev %s; echo '##'; ip nexthop show; echo '##'; "
                 "ip route get %s from %s iif %s; sleep %s; done" % (dev, dst, src, iif, periodo))
        self.lecturas, self.cambios, self.ultimo = [], [], None
        self.proc = subprocess.Popen(["docker", "exec", contenedor, "sh", "-c", bucle], stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True, bufsize=1)

    def resumir(self, t, lineas):
        partes = [[]]
        for l in lineas:
            if l.strip() == "##":
                partes.append([])
                continue
            partes[-1].append(l.rstrip())
        neigh, nh, ruta = (partes + [[], [], []])[:3]
        lin = next((l for l in neigh if l.split()[:1] == [self.vecino]), None)
        est = None
        if lin:
            c = lin.split()
            est = next((x for x in reversed(c) if x.isupper() and x.isalpha()), None)
        via = re.search(r" via (\S+) dev (\S+)", " ".join(ruta))
        return {"t": t, "vecino_estado": est, "vecino_linea": lin,
                "camino": "%s %s" % via.groups() if via else " ".join(ruta).strip(),
                "nexthops": [l for l in nh if l.strip()]}

    def run(self):
        bloque, t = [], None
        for linea in self.proc.stdout:
            if linea.startswith("@@"):
                if bloque and t is not None:
                    r = self.resumir(t, bloque)
                    self.lecturas.append(r)
                    clave = (r["vecino_estado"], r["camino"], tuple(r["nexthops"]))
                    if clave != self.ultimo:
                        self.cambios.append(r)
                        self.ultimo = clave
                t, bloque = round(time.time(), 3), []
            else:
                bloque.append(linea)

    def parar(self):
        self.proc.kill()
        self.join(timeout=5)
        dur = (self.lecturas[-1]["t"] - self.lecturas[0]["t"]) if len(self.lecturas) > 1 else 0
        return {"router": self.nombre, "vecino": self.vecino, "dev": self.dev,
                "flujo": {"dst": self.flujo[0], "src": self.flujo[1], "iif": self.flujo[2]},
                "periodo_s": self.periodo, "lecturas_por_s": round(len(self.lecturas) / dur, 2) if dur else None,
                "cambios": self.cambios, "lecturas": self.lecturas}
