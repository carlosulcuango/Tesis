"""D-06 (SPEC §8.2): prueba de capacidad del plano de datos GNS3 y prueba del conformado tc HTB + FIFO (26/11/2026).

Uso (desde Desarrollo/, con el campus arrancado por etapas y verificado):
    python3 scripts/prueba_capacidad.py <salida> [--tramos a,b,...] [--barrido-bajo | --solo-barrido-bajo]
                                        [--conformado RATE_MBIT] [--limite PAQ]
Plano de datos: los OVS usan datapath_type=netdev (conmutación en espacio de usuario) y en GNS3 cada enlace Docker es un tap dentro del contenedor y un túnel UDP local de uBridge, en espacio
de usuario (captura_ns.py). Cada paquete cruza uBridge una vez por enlace, así que el coste de CPU crece con el número
de enlaces del camino.
Tramos medidos, sin conformado (iperf3 3.20, 30 s, un flujo):
    acceso-distribucion  H20 → D1A-R (10.10.20.2): H20–AA2, AA2–D1A-SW (el uplink medido) y D1A-SW–D1A-R
    distribucion-nucleo  D1A-R → C1 (10.255.0.5): solo el P2P D1A-R↔C1
    extremo-a-extremo    H20 → SRV1: los 8 enlaces y los 2 routers de distribución y el de núcleo del camino real
Los extremos que no son hosts (D1A-R, C1) ejecutan iperf3 en un contenedor auxiliar campus-host que comparte la red
del nodo (--network container:<nodo>), como captura_ns.py.
TCP: un flujo de 30 s. UDP: 30 s a tasas crecientes (TASAS_UDP); se para tras la primera con pérdida > 5 %.
ELECCIÓN (pendiente de confirmar): «máximo estable» UDP = la mayor tasa con pérdida ≤ 0,1 % y CPU ≤ 85 % (R-04).
CPU: vmstat -n -t 1 durante toda la prueba, resumido por prueba (us + sy, como run_escenario.cpu), y una foto de los
procesos con más CPU (top) a mitad de cada prueba.
--conformado R: además, en D1A-R eth1 (salida hacia C1), §8.2:
    tc qdisc replace dev eth1 root handle 1: htb default 10
    tc class add dev eth1 parent 1: classid 1:10 htb rate Rmbit ceil Rmbit quantum 1514
        (una sola clase: el quantum no reparte nada; se fija para evitar el aviso «quantum … is big». La ráfaga
        burst/cburst la calcula tc y se registra en tc/aplicado.txt)
    tc qdisc add dev eth1 parent 1:10 handle 10: pfifo limit L          (FIFO drop-tail explícita)
y se miden TCP y UDP a 1,2 R desde D1A-R hacia C1 (origen local) y reenviados de H10 a la loopback de C1 (un único
camino, por D1A-R eth1). Se registran
tc -s -d qdisc/class antes, con el conformado y después; al final se quita y se comprueba que queda como antes.
Salida: <salida>/resultado.json, iperf3/*.json, cpu.log, top/*.txt, tc/*.txt.
"""
import json
import os
import subprocess
import sys
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import arranque_por_etapas as a  # noqa: E402
from run_escenario import cpu as cpu_por_fases  # noqa: E402

IMAGEN = "campus-host:1.0"
DURACION_S = 30
TASAS_UDP = [10, 100, 200, 500, 1000, 2000]        # Mbit/s
# --barrido-bajo: CPU a tasas bajas (UDP, 15 s), las del orden de k = 1:100 y 1:1000 (26/11/2026: la CPU no escala
# linealmente; 10 Mbit/s extremo a extremo ya llevan la CPU al 60-75 %)
TASAS_BAJAS = [0.3, 1, 3, 10, 30]
DURACION_BAJA_S = 15
PERDIDA_ESTABLE_PCT = 0.1
CPU_MAX = 85
TRAMOS = {
    "acceso-distribucion": {"cliente": "H20", "servidor": "D1A-R", "destino": "10.10.20.2",   # servidor con -B
                            "enlaces": ["H20-AA2", "AA2-D1A-SW (medido)", "D1A-SW-D1A-R"]},
    "distribucion-nucleo": {"cliente": "D1A-R", "servidor": "C1", "destino": "10.255.0.5",
                            "enlaces": ["D1A-R-C1 (medido)"]},
    "extremo-a-extremo": {"cliente": "H20", "servidor": "SRV1", "destino": "10.20.100.11",
                          "enlaces": ["H20-AA2", "AA2-D1A-SW", "D1A-SW-D1A-R", "D1A-R-C1/C2", "C1/C2-D1B-R",
                                      "D1B-R-D1B-SW", "D1B-SW-AB1", "AB1-SRV1"]},
}
ES_HOST = {"H10", "H20", "H30", "H40", "SRV1", "SRV2"}


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


class Servidor:
    """iperf3 -s en el nodo: docker exec en los hosts; contenedor auxiliar con la red del nodo en los demás."""

    def __init__(self, pid, nodo, enlazar=None, puerto=5201):
        """enlazar: dirección para -B. Hace falta en los routers: el servidor UDP de iperf3 hace connect() hacia el
        cliente y, sin -B, el núcleo elige el origen por la ruta (en D1A-R, 10.10.20.1 de la macvlan VRRP; en C1, la
        IP de la P2P en lugar de la loopback) y el socket conectado del cliente descarta la respuesta: «unable to read
        from stream socket» (26/11/2026)."""
        self.pid, self.nodo, self.puerto, self.aux = pid, nodo, puerto, None
        c = a.contenedor(pid, nodo)
        if nodo in ES_HOST:
            a.sh(pid, nodo, "pkill -x iperf3; iperf3 -s -D -p %d" % puerto)
        else:
            self.aux = "ipf-%s-%d" % (nodo, int(time.time() * 1000) % 10 ** 9)
            r = run(["docker", "run", "-d", "--rm", "--name", self.aux, "--network", "container:" + c,
                     "--entrypoint", "iperf3", IMAGEN, "-s", "-p", str(puerto)] + (["-B", enlazar] if enlazar else []))
            if r.returncode:
                raise SystemExit("servidor iperf3 en %s: %s" % (nodo, r.stderr.strip()))
        time.sleep(1.5)

    def parar(self):
        if self.aux:
            run(["docker", "rm", "-f", self.aux])
        else:
            a.sh(self.pid, self.nodo, "pkill -x iperf3; true")


def cliente(pid, nodo, args):
    c = a.contenedor(pid, nodo)
    if nodo in ES_HOST:
        cmd = ["docker", "exec", c, "iperf3"] + args
    else:
        cmd = ["docker", "run", "--rm", "--network", "container:" + c, "--entrypoint", "iperf3", IMAGEN] + args
    r = run(cmd, timeout=DURACION_S + 60)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return {"error": (r.stdout + r.stderr)[-500:]}


def foto_top(destino, retraso):
    def f():
        time.sleep(retraso)
        r = run(["top", "-b", "-n", "2", "-d", "1", "-o", "%CPU", "-w", "200"])
        bloques = r.stdout.split("\ntop - ")
        with open(destino, "w") as fh:
            fh.write("top - " + bloques[-1] if len(bloques) > 1 else r.stdout)
    h = threading.Thread(target=f, daemon=True)
    h.start()
    return h


def resumir_iperf(js, udp):
    if "error" in js and "end" not in js:
        return {"error": js.get("error")}
    end = js.get("end", {})
    if udp:
        s = end.get("sum", {})
        rec = end.get("sum_received", {})
        return {"mbit_s_enviado": round(end.get("sum_sent", s).get("bits_per_second", 0) / 1e6, 1),
                "mbit_s_recibido": round(rec.get("bits_per_second", s.get("bits_per_second", 0)) / 1e6, 1),
                "perdida_%": round(s.get("lost_percent", rec.get("lost_percent", 0)), 3),
                "perdidos": s.get("lost_packets"), "paquetes": s.get("packets"),
                "jitter_ms": round(s.get("jitter_ms", 0), 3),
                "longitud_B": js.get("start", {}).get("test_start", {}).get("blksize")}
    return {"mbit_s_recibido": round(end.get("sum_received", {}).get("bits_per_second", 0) / 1e6, 1),
            "mbit_s_enviado": round(end.get("sum_sent", {}).get("bits_per_second", 0) / 1e6, 1),
            "retransmisiones": end.get("sum_sent", {}).get("retransmits")}


def prueba(pid, salida, nombre, cli, destino, udp=False, tasa=None, extra=(), duracion=None):
    duracion = duracion or DURACION_S
    args = ["-c", destino, "-t", str(duracion), "-J"] + (["-u", "-b", "%gM" % tasa] if udp else []) + list(extra)
    top = foto_top(os.path.join(salida, "top", nombre + ".txt"), duracion / 2)
    t_ini = time.time()
    js = cliente(pid, cli, args)
    t_fin = time.time()
    top.join(timeout=5)
    json.dump(js, open(os.path.join(salida, "iperf3", nombre + ".json"), "w"), indent=1)
    res = {"prueba": nombre, "orden": "iperf3 " + " ".join(args), "inicio_ms": int(t_ini * 1000),
           "fin_ms": int(t_fin * 1000), "resultado": resumir_iperf(js, udp), "tasa_ofrecida_mbit_s": tasa}
    res["_ventana"] = (t_ini + 1, t_fin - 1)           # sin el arranque y el cierre de iperf3
    print("  %-40s %s" % (nombre, res["resultado"]), flush=True)
    return res


def tc_estado(pid, r, ifc, destino):
    txt = "\n".join("### %s\n%s\n" % (c, a.sh(pid, r, c)) for c in
                    ("tc -s -d qdisc show dev %s" % ifc, "tc -s -d class show dev %s" % ifc, "ip link show %s" % ifc))
    with open(destino, "w") as f:
        f.write(txt)
    return txt


def main():
    salida = os.path.abspath(sys.argv[1])
    for d in ("iperf3", "top", "tc"):
        os.makedirs(os.path.join(salida, d), exist_ok=True)
    tramos = sys.argv[sys.argv.index("--tramos") + 1].split(",") if "--tramos" in sys.argv else list(TRAMOS)
    conformado = float(sys.argv[sys.argv.index("--conformado") + 1]) if "--conformado" in sys.argv else None
    limite = int(sys.argv[sys.argv.index("--limite") + 1]) if "--limite" in sys.argv else 100
    bajo = "--barrido-bajo" in sys.argv or "--solo-barrido-bajo" in sys.argv
    solo_bajo = "--solo-barrido-bajo" in sys.argv
    pid = a.proyecto()
    res = {"inicio": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "duracion_s": DURACION_S,
           "criterio_estable": "UDP: mayor tasa con pérdida <= %.1f %% y CPU máx <= %d %%" % (PERDIDA_ESTABLE_PCT, CPU_MAX),
           "computadora": {"cpu": next(l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo")
                                       if l.startswith("model name")), "nucleos": os.cpu_count()},
           "iperf3": run(["docker", "run", "--rm", "--entrypoint", "iperf3", IMAGEN, "--version"]).stdout.split("\n")[0],
           "tc_inicial": {}, "pruebas": [], "tramos": {}}
    # sin conformado: comprobar que ninguna interfaz del camino tiene qdisc propia
    for r in ("D1A-R", "C1"):
        res["tc_inicial"][r] = a.sh(pid, r, "tc qdisc show")
    f_cpu = open(os.path.join(salida, "cpu.log"), "w")
    vm = subprocess.Popen(["vmstat", "-n", "-t", "1"], stdout=f_cpu, stderr=subprocess.DEVNULL)
    try:
        # referencia: modelo en marcha sin tráfico de prueba
        t = time.time()
        time.sleep(20)
        res["reposo_ventana"] = (t + 1, time.time() - 1)
        for nombre in tramos:
            tr = TRAMOS[nombre]
            print("tramo", nombre, flush=True)
            srv = Servidor(pid, tr["servidor"], None if tr["servidor"] in ES_HOST else tr["destino"])
            try:
                pr = []
                if bajo:
                    for tasa in TASAS_BAJAS:
                        pr.append(prueba(pid, salida, "%s_bajo_udp_%g" % (nombre, tasa), tr["cliente"], tr["destino"],
                                         udp=True, tasa=tasa, duracion=DURACION_BAJA_S))
                pr.append(prueba(pid, salida, "%s_tcp" % nombre, tr["cliente"], tr["destino"]))
                for tasa in ([] if solo_bajo else TASAS_UDP):
                    x = prueba(pid, salida, "%s_udp_%d" % (nombre, tasa), tr["cliente"], tr["destino"], udp=True, tasa=tasa)
                    pr.append(x)
                    if x["resultado"].get("perdida_%", 100) > 5 or "error" in x["resultado"]:
                        break
            finally:
                srv.parar()
            res["pruebas"] += pr
            res["tramos"][nombre] = {"enlaces": tr["enlaces"], "cliente": tr["cliente"], "servidor": tr["servidor"],
                                     "destino": tr["destino"]}
        if conformado:
            print("conformado D1A-R eth1: %g Mbit/s, pfifo limit %d" % (conformado, limite), flush=True)
            r, ifc = "D1A-R", "eth1"
            antes = tc_estado(pid, r, ifc, os.path.join(salida, "tc", "antes.txt"))
            ordenes = ["tc qdisc replace dev %s root handle 1: htb default 10" % ifc,
                       "tc class add dev %s parent 1: classid 1:10 htb rate %gmbit ceil %gmbit quantum 1514" % (
                           ifc, conformado, conformado),
                       "tc qdisc add dev %s parent 1:10 handle 10: pfifo limit %d" % (ifc, limite)]
            sal = [a.sh(pid, r, o) for o in ordenes]
            if any(s.strip() for s in sal):
                raise SystemExit("tc rechazó el conformado: %s" % sal)
            con = tc_estado(pid, r, ifc, os.path.join(salida, "tc", "aplicado.txt"))
            # reenviado: H10 → loopback de C1 (10.0.0.1). Desde D1A-R hay un único camino, por eth1 (coste 10 frente
            # a 20 por C2); hacia SRV1 hay ECMP y el hash puede sacar el flujo por eth2 (prueba del 26/11/2026)
            ruta = a.sh(pid, r, "ip route get 10.0.0.1 from 10.10.10.11 iif eth0.10")
            if " dev %s " % ifc not in ruta + " ":
                raise SystemExit("H10 → 10.0.0.1 no sale por %s en %s: %s" % (ifc, r, ruta))
            pc = []
            for nombre_srv, ip_srv, cli, etiqueta in (("C1", "10.255.0.5", r, "D1A-R-C1 (origen local)"),
                                                      ("C1", "10.0.0.1", "H10", "H10-C1lo (reenviado)")):
                srv = Servidor(pid, nombre_srv, ip_srv)
                try:
                    et = etiqueta.split()[0]
                    pc.append(prueba(pid, salida, "conformado_tcp_" + et, cli, ip_srv))
                    pc.append(prueba(pid, salida, "conformado_udp_%d_%s" % (round(1.2 * conformado), et), cli, ip_srv,
                                     udp=True, tasa=round(1.2 * conformado)))
                    tc_estado(pid, r, ifc, os.path.join(salida, "tc", "tras-%s.txt" % et))
                finally:
                    srv.parar()
            durante = tc_estado(pid, r, ifc, os.path.join(salida, "tc", "tras-las-pruebas.txt"))
            a.sh(pid, r, "tc qdisc del dev %s root" % ifc)
            despues = tc_estado(pid, r, ifc, os.path.join(salida, "tc", "retirado.txt"))
            q = lambda txt: [" ".join(l.split()[:4]) for l in txt.splitlines() if l.startswith("qdisc ")]
            res["conformado"] = {"router": r, "interfaz": ifc, "tasa_mbit_s": conformado, "pfifo_limit_paquetes": limite,
                                 "ordenes": ordenes, "ruta_H10_C1lo_en_D1A-R": ruta, "pruebas": pc,
                                 "tc_aplicado": con, "tc_tras_las_pruebas": durante,
                                 "qdisc_antes": q(antes), "qdisc_despues": q(despues),
                                 "restaurado_como_antes": q(antes) == q(despues)}
    finally:
        vm.kill()
        f_cpu.close()
    ruta_cpu = os.path.join(salida, "cpu.log")
    res["cpu_reposo"] = cpu_por_fases(ruta_cpu, {"reposo": res.pop("reposo_ventana")})["reposo"]
    for x in res["pruebas"] + res.get("conformado", {}).get("pruebas", []):
        x["cpu"] = cpu_por_fases(ruta_cpu, {"p": x.pop("_ventana")})["p"]
    for nombre in res["tramos"]:
        pr = [x for x in res["pruebas"] if x["prueba"].startswith(nombre + "_")]
        tcp = next(x for x in pr if x["prueba"].endswith("_tcp"))
        # estable: sin error, recibido >= 95 % de lo ofrecido, pérdida <= 0,1 % y CPU <= 85 % (las pruebas fallidas
        # del 26/11 daban 0 Mbit/s y 0 % de pérdida)
        ok = lambda x: ("error" not in x["resultado"] and x["resultado"].get("perdida_%", 100) <= PERDIDA_ESTABLE_PCT
                        and (x["resultado"].get("mbit_s_recibido") or 0) >= 0.95 * x["tasa_ofrecida_mbit_s"])
        estables = [x for x in pr if x["tasa_ofrecida_mbit_s"] and "_bajo_" not in x["prueba"] and ok(x)]
        estables_cpu = [x for x in estables if (x["cpu"]["max_%"] or 0) <= CPU_MAX]
        res["tramos"][nombre].update({
            "tcp_mbit_s": tcp["resultado"].get("mbit_s_recibido"), "tcp_cpu_max_%": tcp["cpu"]["max_%"],
            "udp_max_sin_perdida_mbit_s": max((x["tasa_ofrecida_mbit_s"] for x in estables), default=None),
            "udp_max_estable_mbit_s": max((x["tasa_ofrecida_mbit_s"] for x in estables_cpu), default=None),
            "udp": [{"tasa": x["tasa_ofrecida_mbit_s"], "recibido": x["resultado"].get("mbit_s_recibido"),
                     "perdida_%": x["resultado"].get("perdida_%"), "cpu_media_%": x["cpu"]["media_%"],
                     "cpu_max_%": x["cpu"]["max_%"], "duracion_s": x["orden"].split(" -t ")[1].split()[0]}
                    for x in pr if x["tasa_ofrecida_mbit_s"]]})
    res["fin"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    json.dump(res, open(os.path.join(salida, "resultado.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps({"cpu_reposo": res["cpu_reposo"], "tramos": res["tramos"],
                      "conformado": {k: v for k, v in res.get("conformado", {}).items()
                                     if k in ("restaurado_como_antes", "qdisc_antes", "qdisc_despues")}},
                     indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
