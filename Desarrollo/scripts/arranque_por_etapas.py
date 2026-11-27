"""Arranque del campus por etapas con vigilante de tramas/s (D-15, 25/11/2026).

Etapa 1: routers FRR (con configs/frr/ copiado). Etapa 2: distribución (Dx-SW). Etapa 3: acceso, de uno en uno, con sus
enlaces suspendidos hasta aplicar la configuración nueva. Etapa 4: hosts. Después de configurar,
cada OVS se reinicia (stop + start) para comprobar que los bonds se recrean solos.
Vigilante: si un puerto de cualquier OVS supera UMBRAL tramas/s, suspende todos los enlaces
entre switches, detiene los OVS y aborta.

Uso (desde Desarrollo/):  python3 scripts/arranque_por_etapas.py <salida> [--capturar AA1,AA2]
"""
import json
import os
import subprocess
import sys
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import modelo as m  # noqa: E402
import restauracion as rst  # noqa: E402
from construir import proyecto, nodos, g, contenedor, CONFIGS  # noqa: E402

UMBRAL = 2000
OVS = list(m.SWITCHES)
DIST = [n for n in OVS if n.endswith("-SW")]
ACCESO = [n for n in OVS if not n.endswith("-SW")]
L2_SW = [(a, ia, b, ib) for a, ia, b, ib in m.L2 if a in OVS and b in OVS]


_PID = {}      # contenedor -> (pid, starttime): se vuelve a resolver si el proceso cambia (stop + start del nodo)


def _net_dev(cont):
    """Contenido de /proc/<pid>/net/dev del contenedor (su espacio de red), o None si no está en marcha."""
    for intento in (1, 2):
        pid_st = _PID.get(cont)
        if pid_st:
            try:
                st = open("/proc/%d/stat" % pid_st[0]).read().rsplit(")", 1)[1].split()[19]
                if st == pid_st[1]:
                    return open("/proc/%d/net/dev" % pid_st[0]).read()
            except (OSError, IndexError):
                pass
        if intento == 2:
            return None
        r = subprocess.run(["docker", "inspect", "-f", "{{.State.Pid}}", cont], capture_output=True, text=True)
        pid = int(r.stdout.strip() or 0) if r.returncode == 0 else 0
        if not pid:
            _PID.pop(cont, None)
            return None
        try:
            _PID[cont] = (pid, open("/proc/%d/stat" % pid).read().rsplit(")", 1)[1].split()[19])
        except OSError:
            return None
    return None


class Vigilante(threading.Thread):
    def __init__(self, pid, log):
        super().__init__(daemon=True)
        self.pid, self.log, self.alto, self.disparado = pid, log, False, False
        self.max = 0.0

    def rx(self):
        """rx_packets de las interfaces eth* de cada OVS, leídos de /proc/<pid>/net/dev del contenedor desde la
        computadora: una lectura de archivo por OVS y ronda, sin docker exec (26/11/2026; el método anterior,
        rx_docker, lanzaba un docker exec por OVS y ronda). Un OVS detenido o rearrancándose se omite en esa ronda,
        como antes."""
        out = {}
        for n in OVS:
            txt = _net_dev(contenedor(self.pid, n))
            for line in (txt or "").split("\n")[2:]:
                if ":" not in line:
                    continue
                nombre, datos = line.split(":", 1)
                nombre, c = nombre.strip(), datos.split()
                if nombre.startswith("eth") and len(c) > 1 and c[1].isdigit():
                    out[n + "." + nombre] = int(c[1])
        return out

    def rx_docker(self):
        """Método anterior (hasta el 26/11/2026): un docker exec por OVS y ronda. Se conserva para comparar."""
        out = {}
        for n in OVS:
            r = subprocess.run(["docker", "exec", contenedor(self.pid, n), "sh", "-c",
                                "for i in /sys/class/net/eth*; do echo $(basename $i) $(cat $i/statistics/rx_packets); done"],
                               capture_output=True, text=True)
            if r.returncode == 0:
                for line in r.stdout.split("\n"):
                    partes = line.split()
                    if len(partes) == 2 and partes[1].isdigit():   # ignora lecturas incompletas al arrancar
                        out[n + "." + partes[0]] = int(partes[1])
        return out

    def run(self):
        a, ta = self.rx(), time.time()
        while not self.alto:
            time.sleep(1)
            try:
                b, tb = self.rx(), time.time()
            except Exception as e:                       # nunca morir en silencio
                self.log["vigilante"].append([time.strftime("%H:%M:%S"), "error", str(e)[:80], None])
                continue
            tasas = {k: (b[k] - a[k]) / (tb - ta) for k in b if k in a}
            pico = max(tasas.values()) if tasas else 0.0
            self.max = max(self.max, pico)
            self.log["vigilante"].append([time.strftime("%H:%M:%S"), round(pico, 1),
                                          max(tasas, key=tasas.get) if tasas else None,
                                          open("/proc/loadavg").read().split()[0]])
            if pico > UMBRAL:
                self.disparado = True
                cortar(self.pid)
                return
            a, ta = b, tb


def enlace(pid, a, ia, b, ib):
    ns = nodos(pid)
    obj = {(ns[a]["node_id"], ia), (ns[b]["node_id"], ib)}
    for l in g.get("/projects/%s/links" % pid):
        if {(e["node_id"], e["adapter_number"]) for e in l["nodes"]} == obj:
            return l["link_id"]
    raise KeyError((a, ia, b, ib))


def suspender(pid, lk, si):
    g.put("/projects/%s/links/%s" % (pid, enlace(pid, *lk)), {"suspend": si})


def cortar(pid):
    for lk in L2_SW:
        try:
            suspender(pid, lk, True)
        except Exception:
            pass
    ns = nodos(pid)
    for n in OVS:
        try:
            g.post("/projects/%s/nodes/%s/stop" % (pid, ns[n]["node_id"]), timeout=120)
        except Exception:
            pass


def sh(pid, n, cmd, entrada=None):
    r = subprocess.run(["docker", "exec", "-i", contenedor(pid, n), "sh", "-c", cmd], input=entrada,
                       capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()


def nodo(pid, n, accion):
    g.post("/projects/%s/nodes/%s/%s" % (pid, nodos(pid)[n]["node_id"], accion), timeout=300)


def esperar_eth(pid, n):
    for _ in range(60):
        if "eth" in sh(pid, n, "ls /sys/class/net"):
            return
        time.sleep(1)


def esperar_ovs(pid, n):
    for _ in range(60):
        r = subprocess.run(["docker", "exec", contenedor(pid, n), "ovs-vsctl", "--timeout=2", "show"],
                           capture_output=True, text=True)
        if r.returncode == 0:
            return
        time.sleep(1)
    raise SystemExit("%s: OVS no responde" % n)


def aplicar_ovs(pid, n):
    """Aplica configs/ovs/<n>.sh con OVS ya listo y aborta si el script falla."""
    esperar_ovs(pid, n)
    with open(os.path.join(CONFIGS, "ovs", n + ".sh")) as f:
        r = subprocess.run(["docker", "exec", "-i", contenedor(pid, n), "sh", "-s"], input=f.read(),
                           capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("%s: el script OVS falló (%d): %s" % (n, r.returncode, (r.stdout + r.stderr)[-300:]))


def verificar_cfg(pid, n):
    """Sin bonds de OVS; cada bond del modelo es puerto RSTP con coste 3; troncales con coste 4."""
    esperar_ovs(pid, n)
    sw = m.SWITCHES[n]
    rstp = sh(pid, n, "ovs-appctl rstp/show br0")
    errores = []
    if sh(pid, n, "ovs-appctl bond/show").strip():
        errores.append("quedan bonds de OVS")
    for b in sw["bonds"]:
        if not any(l.split()[:1] == [b] for l in rstp.splitlines()):
            errores.append("%s no está en RSTP" % b)
        if "802.3ad" not in sh(pid, n, "cat /proc/net/bonding/%s" % b):
            errores.append("%s no es un bond 802.3ad del núcleo" % b)
        if sh(pid, n, "ovs-vsctl get port %s other_config:rstp-path-cost" % b) != '"%d"' % m.COSTE_RSTP["bond"]:
            errores.append("%s sin coste %d" % (b, m.COSTE_RSTP["bond"]))
    for i in sw["troncales"]:
        if sh(pid, n, "ovs-vsctl get port eth%d other_config:rstp-path-cost" % i) != '"%d"' % m.COSTE_RSTP["troncal"]:
            errores.append("eth%d sin coste %d" % (i, m.COSTE_RSTP["troncal"]))
    # bordes RSTP: auto-edge=false entre switches; admin-edge=true hacia el router FRR
    hacia_router = {ib for a_, ia, b_, ib in m.L2 if b_ == n and a_ in m.DIST_R}
    for p_ in list(sw["bonds"]) + ["eth%d" % i for i in sw["troncales"] if i not in hacia_router]:
        if sh(pid, n, "ovs-vsctl get port %s other_config:rstp-port-auto-edge" % p_) != '"false"':
            errores.append("%s sin auto-edge=false" % p_)
    for i in hacia_router:
        if sh(pid, n, "ovs-vsctl get port eth%d other_config:rstp-port-admin-edge" % i) != '"true"':
            errores.append("eth%d (router) sin admin-edge=true" % i)
    if errores:
        cortar(pid)
        raise SystemExit("%s: verificación fallida: %s" % (n, "; ".join(errores)))


def copiar(pid, n, origen, destino, propietario=None):
    with open(origen) as f:
        cmd = "cat > %s" % destino + (" && chown %s %s" % (propietario, destino) if propietario else "")
        r = subprocess.run(["docker", "exec", "-i", contenedor(pid, n), "sh", "-c", cmd], input=f.read(),
                           capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("%s: no se pudo escribir %s: %s" % (n, destino, r.stderr))


REINTENTOS = []   # (router, motivo): se guarda en 0-vigilante.json


def vivo(pid, n):
    r = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", contenedor(pid, n)],
                       capture_output=True, text=True)
    return r.stdout.strip() == "true"


def arrancar_router(pid, r):
    """start (o stop+start) y comprobar que el contenedor sigue vivo y vtysh responde; un reintento."""
    for intento in (1, 2):
        if intento == 2 or nodos(pid)[r]["status"] == "started":
            nodo(pid, r, "stop")
        nodo(pid, r, "start")
        esperar_eth(pid, r)
        bien = False
        for _ in range(30):
            time.sleep(1)
            if not vivo(pid, r):
                break
            if subprocess.run(["docker", "exec", contenedor(pid, r), "vtysh", "-c", "show version"],
                              capture_output=True).returncode == 0:
                time.sleep(3)
                bien = vivo(pid, r)
                break
        if bien:
            return
        REINTENTOS.append([r, intento, time.strftime("%H:%M:%S"), "contenedor caído o vtysh sin respuesta"])
    raise SystemExit("%s: FRR no arranca tras 2 intentos" % r)


def aplicar_frr(pid, r):
    """configs/frr/<r>/ -> /etc/frr (volumen persistente) y stop + start para que arranque.sh y FRR la lean."""
    for arch in ("daemons", "vtysh.conf", "frr.conf", "arranque.sh"):
        copiar(pid, r, os.path.join(CONFIGS, "frr", r, arch), "/etc/frr/" + arch, "frr:frr")
    arrancar_router(pid, r)


def aplicar_host(pid, h):
    copiar(pid, h, os.path.join(CONFIGS, "hosts", h + ".interfaces"), "/etc/network/interfaces")
    nodo(pid, h, "stop")
    nodo(pid, h, "start")


def estado_sw(pid, n):
    bonds = sorted(m.SWITCHES[n]["bonds"])
    return {"rstp": sh(pid, n, "ovs-appctl rstp/show br0"),
            "puertos": sh(pid, n, "ovs-vsctl list-ports br0"),
            "costes": sh(pid, n, "for p in $(ovs-vsctl list-ports br0); do echo $p $(ovs-vsctl get port $p other_config:rstp-path-cost 2>/dev/null); done"),
            "bonds": {b: sh(pid, n, "cat /proc/net/bonding/%s" % b) for b in bonds},
            "bonds_conf": sh(pid, n, "cat /etc/openvswitch/bonds.conf 2>/dev/null"),
            "campus_bonds_log": sh(pid, n, "tail -5 /var/log/campus-bonds.log 2>/dev/null")}


def ospf_full(pid):
    return sum(sh(pid, r, "vtysh -c 'show ip ospf neighbor'").count("Full") for r in m.LOOPBACK)


CAPTURAR = []     # switches de acceso cuya conexión se captura (--capturar AA1,AA2)


def iniciar_capturas(pid, acc, salida):
    """Captura (uBridge) en los uplinks del acceso y en el Po de distribución de su bloque."""
    bloque = m.SWITCHES[acc]["bloque"]
    dist = [d for d in DIST if m.SWITCHES[d]["bloque"] == bloque]
    lks = [lk for lk in L2_SW if acc in (lk[0], lk[2])] + [lk for lk in L2_SW if lk[0] in dist and lk[2] in dist]
    caps = {}
    for lk in lks:
        nombre = "arranque_%s_%s%d-%s%d.pcap" % (acc, lk[0], lk[1], lk[2], lk[3])
        g.post("/projects/%s/links/%s/start_capture" % (pid, enlace(pid, *lk)),
               {"capture_file_name": nombre, "data_link_type": "DLT_EN10MB"})
        caps["%s%d-%s%d" % lk] = (lk, nombre)
    return {"acceso": acc, "enlaces": caps, "t_ultimo_uplink": None,
            "ultimo": "%s%d-%s%d" % [lk for lk in L2_SW if acc in (lk[0], lk[2])][-1]}


def parar_capturas(pid, caps, salida):
    import shutil
    from rafaga_acceso import analizar
    cap_dir = os.path.join(g.get("/projects/%s" % pid)["path"], "project-files", "captures")
    os.makedirs(os.path.join(salida, "capturas"), exist_ok=True)
    rutas = {}
    for k, (lk, nombre) in caps["enlaces"].items():
        g.post("/projects/%s/links/%s/stop_capture" % (pid, enlace(pid, *lk)))
        rutas[k] = os.path.join(cap_dir, nombre)
    time.sleep(1)
    for r in rutas.values():
        if os.path.exists(r):
            shutil.copy2(r, os.path.join(salida, "capturas", os.path.basename(r)))
    t_ult = min(os.path.getmtime(r) for r in rutas.values() if os.path.exists(r)) if rutas else time.time()
    # referencia temporal: el primer paquete de la captura del último uplink tras reactivarlo
    return analizar(rutas, t_ult - 9)


def reconectar(pid, lks, vig_log=None):
    """(c) Reactiva enlaces suspendidos con evento de portadora, por grupos de puerto RSTP, cada 3 s.
    Devuelve el registro de la restauración y la vigilancia de bucle: media móvil de rst.MEDIA_MOVIL_ETAPA_S (3 s)
    por encima de rst.UMBRAL_BUCLE_ETAPA (500) tramas/s en un mismo puerto (decisión del usuario, 27/11/2026)."""
    bonds_de = lambda n: m.SWITCHES[n]["bonds"] if n in m.SWITCHES else {}
    # criterio de etapa (27/11/2026): media móvil de 3 s > 500 tramas/s en un mismo puerto
    v = rst.Vigia(lambda: Vigilante.rx(type("V", (), {"pid": pid})()), umbral=rst.UMBRAL_BUCLE_ETAPA,
                  media_movil_s=rst.MEDIA_MOVIL_ETAPA_S)
    v.start()
    hechos = []
    for gr in rst.grupos(lks, bonds_de):
        hechos.append(rst.restaurar_con_portadora(
            gr, lambda lk, si: suspender(pid, lk, si), lambda n, c: sh(pid, n, c), bonds_de, lambda n: n in m.SWITCHES))
        time.sleep(3)
    time.sleep(3)
    return {"restauracion": hechos, "vigilancia": v.parar()}


def guardar(salida, nombre, obj):
    with open(os.path.join(salida, nombre), "w") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    print("  evidencia:", nombre, flush=True)


def comprobar(vig):
    if vig.disparado:
        vig.join(timeout=300)          # esperar a que el corte (suspender + detener OVS) termine del todo
        raise SystemExit("VIGILANTE: tormenta detectada, enlaces suspendidos y OVS detenidos")
    if not vig.is_alive():
        cortar(vig.pid)
        raise SystemExit("VIGILANTE caído: se cortó la red por precaución")


def main(salida):
    os.makedirs(salida, exist_ok=True)
    pid = proyecto()
    log = {"inicio": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "umbral_tramas_s": UMBRAL, "vigilante": []}
    vig = Vigilante(pid, log)
    vig.start()
    try:
        # Etapa 1: routers (si ya estaban en marcha, se dejan)
        for r in m.LOOPBACK:
            arrancar_router(pid, r)
            aplicar_frr(pid, r)           # configuración desde el repositorio (RF-08)
        t0 = time.time()
        while ospf_full(pid) < 18 and time.time() - t0 < 120:
            time.sleep(2)
        guardar(salida, "1-routers.json", {"ospf_full": ospf_full(pid), "segundos": round(time.time() - t0, 1)})
        print("etapa 1: OSPF Full", ospf_full(pid), "/18", flush=True)

        # Etapas 2 y 3: todos los enlaces entre switches suspendidos mientras se configuran los OVS
        for lk in L2_SW:
            suspender(pid, lk, True)
        conf = {}
        for n in DIST + ACCESO:
            nodo(pid, n, "start")
            esperar_eth(pid, n)
            aplicar_ovs(pid, n)
            verificar_cfg(pid, n)
            nodo(pid, n, "stop")          # reinicio: los bonds deben salir de bonds.conf
            nodo(pid, n, "start")
            esperar_eth(pid, n)
            verificar_cfg(pid, n)
            conf[n] = estado_sw(pid, n)
            comprobar(vig)
            print("  %s configurado, reiniciado y verificado (aislado)" % n, flush=True)
        guardar(salida, "2-ovs-aislados.json", conf)
        # Etapa 2: Po de distribución (D1A-D2A, D1B-D2B), de uno en uno
        po = [lk for lk in L2_SW if lk[0] in DIST and lk[2] in DIST]
        rec_po = reconectar(pid, po)
        comprobar(vig)
        time.sleep(8)
        comprobar(vig)
        svi = {"D1A-R->D2A-R VLAN10": sh(pid, "D1A-R", "ping -c 3 -W 1 10.10.10.3"),
               "D1B-R->D2B-R VLAN100": sh(pid, "D1B-R", "ping -c 3 -W 1 10.20.100.3")}
        guardar(salida, "2-distribucion.json", {"estado": {d: estado_sw(pid, d) for d in DIST}, "ping_svi": svi,
                                                "reconexion_po": rec_po})
        print("etapa 2: Po de distribución activos; pico", round(vig.max, 1), flush=True)
        # Etapa 3: uplinks de acceso, de uno en uno
        e3 = {}
        for n in ACCESO:
            caps = iniciar_capturas(pid, n, salida) if n in CAPTURAR else None
            rec = reconectar(pid, [lk for lk in L2_SW if n in (lk[0], lk[2])])
            e3.setdefault("reconexion", {})[n] = rec
            time.sleep(3)
            comprobar(vig)
            if caps:
                e3.setdefault("capturas", {})[n] = parar_capturas(pid, caps, salida)
            e3[n] = {"acceso": estado_sw(pid, n), "distribucion": {d: estado_sw(pid, d) for d in DIST}}
            print("etapa 3:", n, "conectado (evento de portadora); bucle detectado:", rec["vigilancia"]["bucle_detectado"],
                  "| pico de la ventana", rec["vigilancia"]["pico"], flush=True)
        guardar(salida, "3-acceso.json", e3)

        # Etapa 4: hosts (si ya estaban en marcha, se dejan)
        for h in m.HOSTS:
            if nodos(pid)[h]["status"] != "started":
                nodo(pid, h, "start")
            esperar_eth(pid, h)
            aplicar_host(pid, h)
        time.sleep(8)
        comprobar(vig)
        pings = {}
        for h, (v, i) in m.HOSTS.items():
            red, _ = m.SUBRED[v]
            pings[h] = {d: sh(pid, h, "ping -c 2 -W 1 %s.%d | tail -2" % (red, d)) for d in (2, 3)}
        time.sleep(5)
        comprobar(vig)
        final = {n: estado_sw(pid, n) for n in OVS}
        guardar(salida, "4-hosts-y-final.json", {"pings_svi": pings, "estado": final, "ospf_full": ospf_full(pid)})
        print("etapa 4: hosts en marcha", flush=True)
    finally:
        vig.alto = True
        vig.join(timeout=5)
        log["pico_tramas_s"] = round(vig.max, 1)
        log["disparado"] = vig.disparado
        log["reintentos_router"] = REINTENTOS
        log["fin"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        guardar(salida, "0-vigilante.json", log)
        print("vigilante: pico", round(vig.max, 1), "tramas/s; disparado:", vig.disparado, flush=True)


if __name__ == "__main__":
    if "--capturar" in sys.argv:
        CAPTURAR = sys.argv[sys.argv.index("--capturar") + 1].split(",")
    main(sys.argv[1])
