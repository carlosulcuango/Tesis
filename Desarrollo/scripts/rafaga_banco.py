"""Ráfaga al reactivar enlaces suspendidos: reproducción en el banco de dos switches (D-15-prueba).

Banco: SW1 (raíz) y SW2 unidos por bond 802.3ad del núcleo (m1, m2) y por un enlace paralelo (bucle).
Cada repetición: suspende los 3 enlaces ESPERA_S s, anota RSTP, captura en los 3 enlaces con H1 generando
peticiones ARP de difusión, reactiva m1 y m2, y 3 s después el enlace paralelo.
Uso (desde Desarrollo/):  python3 scripts/rafaga_banco.py <salida> <repeticiones> [sin-autoedge]
                          python3 scripts/rafaga_banco.py <salida> fs [--portadora]
                          python3 scripts/rafaga_banco.py <salida> fs-eventos [n]   (eventos LACP/RSTP con marca de tiempo)
Modo «fs»: con auto-edge=false (configuración aprobada el 25/11/2026), falla F-S como en E2 (§12.2): 10 s de
base, suspensión de 60 s y restauración con 20 s de observación, con fping H1->H2 cada 100 ms y ARP de difusión.
Vigilante: si un puerto supera 2000 tramas/s, suspende el enlace paralelo y termina la repetición.
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import d15_prueba as d  # noqa: E402
import restauracion as rst  # noqa: E402
from rafaga_acceso import analizar  # noqa: E402

ESPERA_S = 15
UMBRAL = 2000
ENL = ["m1", "m2", "bucle"]


def preparar(p):
    ns = d.nodos(p)
    for n in ("SW1", "SW2", "H1", "H2"):
        if ns[n]["status"] != "started":
            d.g.post("/projects/%s/nodes/%s/start" % (p, ns[n]["node_id"]), timeout=300)
    for e in ENL:
        d.suspender(p, e, True)
    time.sleep(3)
    for n in ("SW1", "SW2"):
        for _ in range(30):
            if subprocess.run(["docker", "exec", d.cont(p, n), "ovs-vsctl", "--timeout=2", "show"],
                              capture_output=True).returncode == 0:
                break
            time.sleep(1)
        d.base_ovs(p, n)
        d.helper(p, n, "ip link add bond0 type bond mode 802.3ad miimon 100 lacp_rate fast xmit_hash_policy layer3+4"
                       " && for s in eth1 eth2; do ip link set $s down; ip link set $s master bond0; done"
                       " && ip link set bond0 up")
        d.sh(d.cont(p, n), "ovs-vsctl add-port br0 bond0 && ovs-vsctl add-port br0 eth3"
                           " && ovs-vsctl add-port br0 eth4 -- set port eth4 other_config:rstp-port-admin-edge=true")
    for h, ip in d.IP.items():
        d.sh(d.cont(p, h), "ip addr replace %s dev eth0 && ip link set eth0 up" % ip)


def rstp(p):
    out = {}
    for n in ("SW1", "SW2"):
        c = d.cont(p, n)
        out[n] = {"rstp_show": [" ".join(l.split()[:3]) for l in d.sh(c, "ovs-appctl rstp/show br0", ok=False).splitlines()
                                if l.strip().startswith(("eth", "bond"))],
                  "rstp_status": {pt: d.sh(c, "ovs-vsctl get port %s rstp_status" % pt, ok=False) for pt in ("bond0", "eth3")}}
    return out


def una(p, salida, k, sufijo, cap_dir, ids):
    for e in ENL:
        d.suspender(p, e, True)
    time.sleep(ESPERA_S)
    antes = rstp(p)
    caps = {}
    for e in ENL:
        nombre = "banco_%s_r%d_%s.pcap" % (sufijo, k, e)
        d.g.post("/projects/%s/links/%s/start_capture" % (p, ids[e]),
                 {"capture_file_name": nombre, "data_link_type": "DLT_EN10MB"})
        caps[e] = os.path.join(cap_dir, nombre)
    alto, muestras = [False], []
    # tráfico de difusión: H1 borra su vecino y vuelve a resolver H2 cada ~0,2 s (petición ARP a ff:ff:ff:ff:ff:ff)
    trafico = subprocess.Popen(["docker", "exec", d.cont(p, "H1"), "sh", "-c",
                                "i=0; while [ $i -lt 120 ]; do ip neigh flush dev eth0; ping -c 1 -W 1 192.168.15.2 >/dev/null 2>&1;"
                                " sleep 0.2; i=$((i+1)); done"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def muestrear():
        x, tx = d.rx(p), time.time()
        while not alto[0]:
            time.sleep(0.5)
            y, ty = d.rx(p), time.time()
            tasas = {q: (y[q] - x[q]) / (ty - tx) for q in y if q in x}
            pico = max(tasas.values())
            muestras.append([round(ty, 2), round(pico, 1), max(tasas, key=tasas.get)])
            if pico > UMBRAL:
                d.suspender(p, "bucle", True)
                muestras.append(["CORTE", pico])
                alto[0] = True
            x, tx = y, ty
    th = threading.Thread(target=muestrear, daemon=True)
    th.start()
    time.sleep(2)
    t = {}
    for e in ("m1", "m2"):
        t[e] = time.time()
        d.suspender(p, e, False)
    time.sleep(3)
    t["bucle"] = time.time()
    if not alto[0]:
        d.suspender(p, "bucle", False)
    time.sleep(8)
    alto[0] = True
    th.join(timeout=5)
    trafico.kill()
    for e in ENL:
        d.g.post("/projects/%s/links/%s/stop_capture" % (p, ids[e]))
    time.sleep(1)
    despues = rstp(p)
    for c in caps.values():
        if os.path.exists(c):
            shutil.copy2(c, os.path.join(salida, "capturas", os.path.basename(c)))
    an = analizar(caps, t["bucle"])
    num = [m for m in muestras if isinstance(m[0], float)]
    pico = max(num, key=lambda m: m[1]) if num else None
    return {"rep": k, "rstp_antes_de_reactivar": antes, "rstp_despues": despues, "t_reactivacion": t,
            "muestreo_0_5s": muestras, "pico": pico, "pico_respecto_bucle_s": round(pico[0] - t["bucle"], 2) if pico else None,
            "corte_vigilante": any(m[0] == "CORTE" for m in muestras), "capturas": an}


FS_CASOS = [("bond", ["m1", "m2"]), ("bond", ["m1", "m2"]), ("bond", ["m1", "m2"]),
            ("miembro", ["m1"]), ("alternativo", ["bucle"])]


def fs(salida, portadora=False):
    """Suspensión y restauración F-S, como en E2, con la configuración de bordes nueva.
    portadora=True: 5 fallas del bond entero restauradas con evento de portadora y meta.json por repetición."""
    casos = [("bond", ["m1", "m2"])] * 5 if portadora else FS_CASOS
    os.makedirs(os.path.join(salida, "capturas"), exist_ok=True)
    p = d.pid()
    cap_dir = os.path.join(d.g.get("/projects/%s" % p)["path"], "project-files", "captures")
    preparar(p)
    ids = {e: d.enlace_id(p, e) for e in ENL}
    for sw in ("SW1", "SW2"):
        for pt in ("bond0", "eth3"):
            d.sh(d.cont(p, sw), "ovs-vsctl set port %s other_config:rstp-port-auto-edge=false" % pt)
    for e in ENL:
        d.suspender(p, e, False)
    time.sleep(10)
    res = []
    try:
        for k, (caso, enlaces) in enumerate(casos, 1):
            caps = {}
            for e in ENL:
                nombre = "fs_r%d_%s_%s.pcap" % (k, caso, e)
                d.g.post("/projects/%s/links/%s/start_capture" % (p, ids[e]),
                         {"capture_file_name": nombre, "data_link_type": "DLT_EN10MB"})
                caps[e] = os.path.join(cap_dir, nombre)
            alto, muestras = [False], []
            sonda = subprocess.Popen(["docker", "exec", d.cont(p, "H1"), "fping", "-D", "-p", "100", "-c", "950",
                                      "192.168.15.2"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            arp = subprocess.Popen(["docker", "exec", d.cont(p, "H1"), "sh", "-c",
                                    "i=0; while [ $i -lt 300 ]; do ping -c 1 -W 1 192.168.15.99 >/dev/null 2>&1; "
                                    "i=$((i+1)); done"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            def muestrear():
                x, tx = d.rx(p), time.time()
                while not alto[0]:
                    time.sleep(0.5)
                    y, ty = d.rx(p), time.time()
                    tasas = {q: (y[q] - x[q]) / (ty - tx) for q in y if q in x}
                    pico = max(tasas.values())
                    muestras.append([round(ty, 2), round(pico, 1), max(tasas, key=tasas.get)])
                    if pico > UMBRAL:
                        for e in ENL:
                            d.suspender(p, e, True)
                        muestras.append(["CORTE", pico])
                        alto[0] = True
                    x, tx = y, ty
            th = threading.Thread(target=muestrear, daemon=True)
            th.start()
            time.sleep(10)
            t_falla = time.time()
            for e in enlaces:
                d.suspender(p, e, True)
            time.sleep(30)
            durante = rstp(p)
            time.sleep(30)
            t_rest = time.time()
            rec = None
            if not alto[0]:
                if portadora:
                    nombre_de = {d.ENLACES[e]: e for e in d.ENLACES}
                    vig = rst.Vigia(lambda: d.rx(p))
                    vig.start()
                    rec = rst.restaurar_con_portadora(
                        [d.ENLACES[e] for e in enlaces], lambda lk, si: d.suspender(p, nombre_de[lk], si),
                        lambda n, c: d.sh(d.cont(p, n), c, ok=False), lambda n: {"bond0": [1, 2]} if n in ("SW1", "SW2") else {},
                        lambda n: n in ("SW1", "SW2"))
                    t_rest = rec["t"]["arriba"]
                else:
                    for e in enlaces:
                        d.suspender(p, e, False)
            time.sleep(20)
            if rec is not None:
                vg = vig.parar()
                meta = rst.marcar_meta(os.path.join(salida, "fs-portadora", "rep%d" % k, "meta.json"), vg, rec)
            alto[0] = True
            th.join(timeout=5)
            arp.kill()
            sonda.kill()
            salida_fping = sonda.communicate()[0]
            for e in ENL:
                d.g.post("/projects/%s/links/%s/stop_capture" % (p, ids[e]))
            time.sleep(1)
            despues = rstp(p)
            for c in caps.values():
                if os.path.exists(c):
                    shutil.copy2(c, os.path.join(salida, "capturas", os.path.basename(c)))
            an = analizar(caps, t_rest)
            # T_out aproximado con fping -D: huecos entre respuestas
            ts = [float(l.split("]")[0].strip("[")) for l in salida_fping.splitlines()
                  if l.startswith("[") and "bytes" in l]
            huecos = sorted(((b - a_) for a_, b in zip(ts, ts[1:])), reverse=True)[:3]
            tras = [m_ for m_ in muestras if isinstance(m_[0], float) and m_[0] >= t_rest]
            pico_rest = max(tras, key=lambda m_: m_[1]) if tras else None
            r = {"rep": k, "caso": caso, "enlaces": enlaces, "t_falla": t_falla, "t_restauracion": t_rest,
                 "rstp_durante_falla": durante, "rstp_despues": despues, "muestreo_0_5s": muestras,
                 "pico_tras_restaurar": pico_rest, "corte_vigilante": any(m_[0] == "CORTE" for m_ in muestras),
                 "fping_respuestas": len(ts), "fping_mayores_huecos_s": [round(h, 3) for h in huecos],
                 "capturas": an}
            if rec is not None:
                r["restauracion"] = rec
                r["vigilancia_restauracion"] = vg
                r["meta_fase_recuperacion_valida"] = meta["fase_recuperacion_valida"]
            res.append(r)
            print("fs rep %d (%s): pico tras restaurar %s tramas/s | corte %s | máx copias %s | huecos fping %s | SW2 durante: %s"
                  % (k, caso, pico_rest[1] if pico_rest else None, r["corte_vigilante"],
                     max(v.get("max_copias_de_una_trama", 0) for v in an.values()), r["fping_mayores_huecos_s"],
                     durante["SW2"]["rstp_show"][:2]), flush=True)
            time.sleep(10)
    finally:
        for e in ENL:
            d.suspender(p, e, True)
        nombre = "banco-fs-portadora.json" if portadora else "banco-fs.json"
        with open(os.path.join(salida, nombre), "w") as f:
            json.dump({"auto_edge": False, "evento_portadora": portadora, "casos": res}, f, indent=1, ensure_ascii=False)
        print("evidencia:", nombre)


class Eventos(threading.Thread):
    """Registra con marca de tiempo (reloj de la computadora) los cambios de LACP y RSTP en un switch del banco.
    Un bucle dentro del contenedor imprime el estado cada 0,1 s; aquí se anota la hora de llegada de cada bloque."""

    CMD = ("while :; do echo '@@'; cat /sys/class/net/bond0/carrier 2>/dev/null; "
           "grep -E 'Slave Interface|MII Status|Aggregator ID|Partner Mac Address|Number of ports' /proc/net/bonding/bond0; "
           "ovs-appctl rstp/show br0 | grep -E '^ +(bond0|eth3) '; sleep 0.1; done")

    def __init__(self, p, sw):
        super().__init__(daemon=True)
        self.sw, self.cambios, self.ultimo = sw, [], None
        self.proc = subprocess.Popen(["docker", "exec", d.cont(p, sw), "sh", "-c", self.CMD],
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)

    @staticmethod
    def resumir(lineas):
        txt = "\n".join(lineas)
        import re
        car = lineas[0].strip() if lineas else "?"
        slaves = re.findall(r"Slave Interface: (\S+)\s+MII Status: (\w+)", txt)
        aggs = re.findall(r"Aggregator ID: (\d+)", txt)
        socio = re.findall(r"Partner Mac Address: (\S+)", txt)
        nports = re.findall(r"Number of ports: (\d+)", txt)
        rstp = {l.split()[0]: " ".join(l.split()[1:3]) for l in lineas if l.strip().startswith(("bond0", "eth3"))}
        return {"bond_carrier": car, "miembros": slaves, "agregador_activo": aggs[:1], "puertos_activos": nports[:1],
                "socio": socio[:1], "rstp_bond0": rstp.get("bond0"), "rstp_eth3": rstp.get("eth3")}

    def run(self):
        bloque = []
        for linea in self.proc.stdout:
            if linea.strip() == "@@":
                if bloque:
                    est = self.resumir(bloque)
                    if est != self.ultimo:
                        self.cambios.append([round(time.time(), 3), est])
                        self.ultimo = est
                bloque = []
            else:
                bloque.append(linea.rstrip("\n"))

    def parar(self):
        self.proc.kill()
        self.join(timeout=3)
        return self.cambios


def fs_eventos(salida, n=3):
    """n fallas F-S del bond entero con restauración por evento de portadora, registrando eventos LACP/RSTP."""
    os.makedirs(os.path.join(salida, "capturas"), exist_ok=True)
    p = d.pid()
    cap_dir = os.path.join(d.g.get("/projects/%s" % p)["path"], "project-files", "captures")
    preparar(p)
    ids = {e: d.enlace_id(p, e) for e in ENL}
    for sw in ("SW1", "SW2"):
        for pt in ("bond0", "eth3"):
            d.sh(d.cont(p, sw), "ovs-vsctl set port %s other_config:rstp-port-auto-edge=false" % pt)
    for e in ENL:
        d.suspender(p, e, False)
    time.sleep(15)
    res = []
    nombre_de = {d.ENLACES[e]: e for e in d.ENLACES}
    try:
        for k in range(1, n + 1):
            caps = {}
            for e in ENL:
                nombre = "eventos_r%d_%s.pcap" % (k, e)
                d.g.post("/projects/%s/links/%s/start_capture" % (p, ids[e]),
                         {"capture_file_name": nombre, "data_link_type": "DLT_EN10MB"})
                caps[e] = os.path.join(cap_dir, nombre)
            ev = {sw: Eventos(p, sw) for sw in ("SW1", "SW2")}
            for x in ev.values():
                x.start()
            sonda = subprocess.Popen(["docker", "exec", d.cont(p, "H1"), "fping", "-D", "-p", "100", "-c", "950",
                                      "192.168.15.2"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            time.sleep(10)
            t_falla = time.time()
            for e in ("m1", "m2"):
                d.suspender(p, e, True)
            time.sleep(60)
            vig = rst.Vigia(lambda: d.rx(p))
            vig.start()
            rec = rst.restaurar_con_portadora(
                [d.ENLACES[e] for e in ("m1", "m2")], lambda lk, si: d.suspender(p, nombre_de[lk], si),
                lambda nn, c: d.sh(d.cont(p, nn), c, ok=False), lambda nn: {"bond0": [1, 2]} if nn in ("SW1", "SW2") else {},
                lambda nn: nn in ("SW1", "SW2"))
            time.sleep(20)
            vg = vig.parar()
            sonda.kill()
            out = sonda.communicate()[0]
            cambios = {sw: x.parar() for sw, x in ev.items()}
            for e in ENL:
                d.g.post("/projects/%s/links/%s/stop_capture" % (p, ids[e]))
            time.sleep(1)
            for c in caps.values():
                if os.path.exists(c):
                    shutil.copy2(c, os.path.join(salida, "capturas", os.path.basename(c)))
            ts = [float(l.split("]")[0].strip("[")) for l in out.splitlines() if l.startswith("[") and "bytes" in l]
            huecos = [[round(a_, 3), round(b - a_, 3)] for a_, b in zip(ts, ts[1:]) if b - a_ > 0.3]
            meta = rst.marcar_meta(os.path.join(salida, "eventos", "rep%d" % k, "meta.json"), vg, rec)
            r = {"rep": k, "t_falla": round(t_falla, 3), "restauracion": rec, "vigilancia": vg,
                 "fase_recuperacion_valida": meta["fase_recuperacion_valida"],
                 "fping_huecos_mayores_0_3s": huecos, "fping_respuestas": len(ts), "eventos": cambios,
                 "capturas": analizar(caps, rec["t"]["arriba"])}
            res.append(r)
            print("eventos rep %d: huecos %s | bucle %s" % (k, [(round(h[0] - t_falla, 2), h[1]) for h in huecos],
                                                            vg["bucle_detectado"]), flush=True)
            time.sleep(10)
    finally:
        for e in ENL:
            d.suspender(p, e, True)
        with open(os.path.join(salida, "banco-fs-eventos.json"), "w") as f:
            json.dump({"auto_edge": False, "evento_portadora": True, "casos": res}, f, indent=1, ensure_ascii=False)
        print("evidencia: banco-fs-eventos.json")


def main():
    if sys.argv[2] == "fs-eventos":
        return fs_eventos(sys.argv[1], int(sys.argv[3]) if len(sys.argv) > 3 else 3)
    if sys.argv[2] == "fs":
        return fs(sys.argv[1], portadora="--portadora" in sys.argv)
    salida, n = sys.argv[1], int(sys.argv[2])
    control = len(sys.argv) > 3 and sys.argv[3] == "sin-autoedge"
    sufijo = "sin-autoedge" if control else "base"
    os.makedirs(os.path.join(salida, "capturas"), exist_ok=True)
    p = d.pid()
    cap_dir = os.path.join(d.g.get("/projects/%s" % p)["path"], "project-files", "captures")
    preparar(p)
    ids = {e: d.enlace_id(p, e) for e in ENL}
    if control:
        for sw in ("SW1", "SW2"):
            for pt in ("bond0", "eth3"):
                d.sh(d.cont(p, sw), "ovs-vsctl set port %s other_config:rstp-port-auto-edge=false" % pt)
    res = []
    try:
        for k in range(1, n + 1):
            r = una(p, salida, k, sufijo, cap_dir, ids)
            res.append(r)
            c = r["capturas"]
            print("%s rep %d: pico %s tramas/s a %+.2f s del enlace paralelo | corte: %s | máx copias de una trama: %s | "
                  "SW2 antes: %s" % (sufijo, k, r["pico"][1] if r["pico"] else None, r["pico_respecto_bucle_s"] or 0,
                                    r["corte_vigilante"], max(v.get("max_copias_de_una_trama", 0) for v in c.values()),
                                    r["rstp_antes_de_reactivar"]["SW2"]["rstp_show"]), flush=True)
    finally:
        for e in ENL:
            d.suspender(p, e, True)
        if control:
            for sw in ("SW1", "SW2"):
                for pt in ("bond0", "eth3"):
                    d.sh(d.cont(p, sw), "ovs-vsctl remove port %s other_config rstp-port-auto-edge" % pt, ok=False)
        with open(os.path.join(salida, "banco-%s.json" % sufijo), "w") as f:
            json.dump({"control_sin_autoedge": control, "espera_s": ESPERA_S, "repeticiones": res}, f,
                      indent=1, ensure_ascii=False)
        print("evidencia: banco-%s.json" % sufijo)


if __name__ == "__main__":
    main()
