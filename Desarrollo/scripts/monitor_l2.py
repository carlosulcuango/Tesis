"""Registro de RSTP y de la tabla MAC de OVS cada 0,1 s, con marca de tiempo del reloj del sistema (25/11/2026).

Dentro de cada switch hay un bucle que imprime «@@», `ovs-appctl rstp/show br0` y
`ovs-appctl fdb/show br0` cada 0,1 s. Aquí se resume cada bloque en el rol y el estado RSTP de cada puerto y en las
entradas fdb de las MAC de interés (puerto, VLAN, edad). Solo se guardan los cambios. El número de puerto OpenFlow
de fdb/show se traduce al nombre de la interfaz con `ovs-ofctl show br0`, que se lee una vez al empezar.
"""
import re
import subprocess
import threading
import time

# la date de busybox no admite %N: la marca es la hora de llegada del bloque al equipo (como Eventos en
# rafaga_banco.py); el retardo del canal docker exec es de unos ms
BUCLE = "while :; do echo '@@'; ovs-appctl rstp/show br0; echo '##'; ovs-appctl fdb/show br0; sleep 0.1; done"


class MonitorSwitch(threading.Thread):
    def __init__(self, contenedor, nombre, macs):
        super().__init__(daemon=True)
        self.nombre, self.contenedor, self.macs = nombre, contenedor, {k.lower(): v for k, v in macs.items()}
        sal = subprocess.run(["docker", "exec", contenedor, "ovs-ofctl", "show", "br0"],
                             capture_output=True, text=True).stdout
        self.puertos = {n: nom for n, nom in re.findall(r"^\s*(\d+)\((\S+)\):", sal, re.M)}
        self.cambios, self.ultimo, self.bloques = [], None, 0
        self.proc = subprocess.Popen(["docker", "exec", contenedor, "sh", "-c", BUCLE], stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True, bufsize=1)

    def resumir(self, lineas):
        rstp, fdb, en_fdb = {}, {}, False
        for l in lineas:
            if l.strip() == "##":
                en_fdb = True
                continue
            c = l.split()
            if not en_fdb:
                # «eth1  Designated Forwarding 4  128.2»; se descartan cabeceras y el bloque de la raíz
                if len(c) >= 3 and c[1] in ("Root", "Designated", "Alternate", "Backup", "Disabled") and c[0] != "Root":
                    rstp[c[0]] = "%s %s" % (c[1], c[2])
            elif len(c) >= 4 and c[2].lower() in self.macs:
                # una MAC puede estar en varias VLAN (subinterfaces del router): clave «etiqueta/vlan»
                fdb["%s/%s" % (self.macs[c[2].lower()], c[1])] = {"puerto": self.puertos.get(c[0], c[0]), "edad": c[3]}
        return rstp, fdb

    def run(self):
        bloque, t = [], None
        for linea in self.proc.stdout:
            if linea.startswith("@@"):
                if bloque and t is not None:
                    self.bloques += 1
                    rstp, fdb = self.resumir(bloque)
                    # la edad cambia en cada lectura: el estado para detectar cambios es sin la edad
                    clave = (rstp, {k: v["puerto"] for k, v in fdb.items()})
                    if clave != self.ultimo:
                        self.cambios.append({"t": t, "rstp": rstp, "fdb": fdb})
                        self.ultimo = clave
                # el bloque que empieza aquí se anota con la hora en que llega su marca «@@»
                t = round(time.time(), 3)
                bloque = []
            else:
                bloque.append(linea.rstrip("\n"))

    def parar(self):
        # matar el «docker exec» no termina el bucle del contenedor: se termina dentro (patrón con [] para no
        # coincidir con el propio pkill)
        subprocess.run(["docker", "exec", self.contenedor, "pkill", "-f", "[r]stp/show br0; echo"], capture_output=True)
        self.proc.kill()
        self.join(timeout=3)
        return {"switch": self.nombre, "puertos_openflow": self.puertos, "bloques_leidos": self.bloques,
                "cambios": self.cambios}


class MonitorL2:
    """Uno por switch; macs = {mac: etiqueta}."""

    def __init__(self, contenedores, macs):
        self.mon = [MonitorSwitch(c, n, macs) for n, c in contenedores.items()]
        self.macs = macs
        self.t_inicio = time.time()
        for x in self.mon:
            x.start()

    def parar(self):
        res = [x.parar() for x in self.mon]
        dur = time.time() - self.t_inicio
        return {"periodo_objetivo_s": 0.1, "duracion_s": round(dur, 1), "macs": self.macs,
                "lecturas_por_s": {r["switch"]: round(r["bloques_leidos"] / dur, 1) for r in res},
                "switches": res}
