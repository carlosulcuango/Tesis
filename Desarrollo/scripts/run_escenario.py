"""Orquestación de un escenario GNS3 (SPEC §12.2). BORRADOR del 25/11/2026: solo E2b, perfil P0, F-P y F-S.

Uso (desde Desarrollo/, con el campus arrancado por etapas):
    python3 scripts/run_escenario.py <Exx> <perfil> <método> <n> [--fondo-mbps X] [--monitor-l2] [--dir-base D]
    ej.: python3 scripts/run_escenario.py E2b P0 F-P 2
    --monitor-l2: registra RSTP y tabla MAC cada 0,1 s (diagnóstico; añade carga, no usar en las campañas)
    --dir-base D: carpeta donde se crean los run-NN (por defecto data/raw/gns3/<Exx>/<perfil>-<método>)
Cada ejecución queda en data/raw/gns3/<Exx>/<perfil>-<método>/run-NN/ (§10.4):
    meta.json · fping-<destino>.log · cpu.log · capturas/*.pcap · estado-pre/ · estado-post/ · estado-recuperacion/
Capturas: tcpdump en el espacio de red del nodo (scripts/captura_ns.py, reloj del sistema), no uBridge: su proceso
murió 2 de 3 veces al parar capturas largas (data/raw/gns3/E2b/fallo-ubridge-run01/). Se captura en el extremo del
enlace que NO recibe la inyección (si la interfaz capturada cae, tcpdump se detiene).
Flujo (§12.2): 1 restaurar estado base · 2 verificar.py (si falla, abortar) · 3 capturas y sonda ·
4 tráfico de fondo · 5 esperar 10 s · 6 inyectar la falla y registrar t0 · 7 esperar 60 s · 8 estado posterior ·
9 restaurar (F-S: evento de portadora, restauracion.py; F-P: subir el puerto) y esperar ≥ 60 s a que verificar.py
dé verde · 10 parar capturas y escribir meta.json (con la marca de bucle de restauracion.py, EL-14).
Tiempos en meta.json: marcas en ms desde la época (reloj de la computadora, el mismo de capturas y fping -D) y
duraciones en ms. T_out es PRELIMINAR (cálculo directo sobre fping.log); el análisis definitivo va en analysis/.
"""
import json
import os
import re
import socket
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import modelo as m  # noqa: E402
import restauracion as rst  # noqa: E402
import verificar  # noqa: E402
import arranque_por_etapas as a  # noqa: E402
import captura_ns  # noqa: E402
import monitor_l2  # noqa: E402

# --monitor-l2: RSTP y tabla MAC cada 0,1 s en esc["monitor_l2"] (diagnóstico, no forma parte del flujo §12.2)
MONITOR = {"activo": False, "obj": None, "res": None}

RAIZ = os.path.join(AQUI, "..", "data", "raw", "gns3")
SONDA_MS = 10                    # T-sonda: fping -l -p 10 -D (§9.3)
ESPERA_PRE_S, ESPERA_FALLA_S, RECUPERACION_MIN_S = 10, 60, 60

# Escenarios implementados. ELECCIÓN (E2b): la falla se inyecta en el extremo del acceso (AA2 eth0),
# que pierde la portadora; D1A-SW solo puede detectarla por temporizadores (DV-07).
ESCENARIOS = {
    "E2b": {
        "descripcion": "Caída de uplink de acceso AA2↔D1A (lado de capa 2)",
        "enlace": ("D1A-SW", 5, "AA2", 0),
        "extremo": ("AA2", "eth0"),
        "sonda": {"host": "H20", "destinos": ["10.20.100.11", "10.10.20.1"]},   # SRV1 y gateway virtual de la VLAN 20
        # (nodo, interfaz) donde se captura cada enlace: uplink, alternativo y los dos miembros del Po D1A–D2A
        "capturas": [("D1A-SW", "eth5", "D1A-SW5-AA20"), ("D2A-SW", "eth4", "D2A-SW4-AA21"),
                     ("D1A-SW", "eth1", "D1A-SW1-D2A-SW1"), ("D1A-SW", "eth2", "D1A-SW2-D2A-SW2")],
        "estado": ["AA2", "D1A-SW", "D2A-SW"],
        # t0_evidencia (§10.1): última trama desde AA2 por el enlace que falla (captura en D1A-SW, extremo no inyectado)
        "t0_evidencia": "D1A-SW5-AA20",
        # diagnóstico del corte de la recuperación (--monitor-l2): switches y MAC que se registran cada 0,1 s
        "monitor_l2": {"switches": ["AA2", "D1A-SW", "D2A-SW"],
                       "macs": [("H20", "eth0"), ("SRV1", "eth0"), ("D1A-R", "eth0"), ("D2A-R", "eth0")],
                       "mac_fija": {"00:00:5e:00:01:14": "VMAC-VRRP-20"}},
        "routers": ["D1A-R", "D2A-R"],
    },
}
PERFILES = {"P0"}            # P1 (OSPF 1/4) pendiente: falta el mecanismo de cambio de perfil
METODOS = {"F-P", "F-S"}


def ms(t):
    return int(round(t * 1000))


def siguiente_run(base):
    os.makedirs(base, exist_ok=True)
    usados = [int(x[4:]) for x in os.listdir(base) if re.fullmatch(r"run-\d+", x)]
    return os.path.join(base, "run-%02d" % (max(usados, default=0) + 1))


def volcar_estado(pid, esc, destino):
    os.makedirs(destino, exist_ok=True)
    for n in esc["estado"]:
        with open(os.path.join(destino, n + ".txt"), "w") as f:
            for cmd in ("ovs-appctl rstp/show br0", "ovs-ofctl dump-ports br0", "ovs-appctl fdb/show br0"):
                f.write("### %s\n%s\n\n" % (cmd, a.sh(pid, n, cmd)))
            for b in sorted(m.SWITCHES[n]["bonds"]):
                f.write("### /proc/net/bonding/%s\n%s\n\n" % (b, a.sh(pid, n, "cat /proc/net/bonding/%s" % b)))
    for r in esc["routers"]:
        with open(os.path.join(destino, r + ".txt"), "w") as f:
            for cmd in ("show vrrp", "show ip route", "show ip ospf neighbor"):
                f.write("### %s\n%s\n\n" % (cmd, a.sh(pid, r, "vtysh -c '%s'" % cmd)))


def respuestas_fping(ruta):
    """[(secuencia, marca de tiempo en s)] de las respuestas de fping -l -D a un destino."""
    out = []
    pat = re.compile(r"^\[(\d+\.\d+)\]\s+\S+\s+:\s+\[(\d+)\],\s+\d+ bytes")
    with open(ruta, errors="replace") as f:
        for linea in f:
            mt = pat.match(linea)
            if mt:
                out.append((int(mt.group(2)), float(mt.group(1))))
    return sorted(out)


def perdidas(resp, desde, hasta):
    """Tramos de sondas perdidas consecutivas (secuencias que faltan) que empiezan en [desde, hasta].
    T_out (§10.1) = nº de perdidas consecutivas × intervalo, y también t(primera después) − t(última antes)."""
    tramos = []
    for (s1, t1), (s2, t2) in zip(resp, resp[1:]):
        n = s2 - s1 - 1
        if n > 0 and desde <= t1 <= hasta:
            tramos.append({"inicio_ms": ms(t1), "perdidas": n, "t_out_sondas_ms": n * SONDA_MS,
                           "t_out_respuestas_ms": ms(t2) - ms(t1)})
    return tramos


def resumir_recuperacion(resp, t_rest, t_verde):
    """Criterio del usuario (25/11/2026): T_out de la recuperación = el tramo MÁS LARGO de sondas perdidas
    consecutivas entre la restauración y el verde (fin de la verificación que da PASS); además, el total de
    sondas perdidas en esa ventana."""
    tramos = perdidas(resp, t_rest - 0.05, t_verde)
    for tr in tramos:
        tr["inicio_respecto_ref_ms"] = tr["inicio_ms"] - ms(t_rest)
    mayor = max(tramos, key=lambda x: x["perdidas"]) if tramos else None
    return {"criterio": "tramo más largo entre la restauración y el verde", "ventana_ms": ms(t_verde) - ms(t_rest),
            "t_out_ms": mayor["t_out_sondas_ms"] if mayor else 0,
            "t_out_respuestas_ms": mayor["t_out_respuestas_ms"] if mayor else 0,
            "t_out_inicio_respecto_ref_ms": mayor["inicio_respecto_ref_ms"] if mayor else None,
            "perdidas_totales": sum(x["perdidas"] for x in tramos), "tramos_con_perdida": tramos}


def resumir_tout(resp, ref, ventana_s):
    """T_out del evento = PRIMER tramo de pérdidas tras el evento (ref). El mayor tramo de la ventana y el total se
    registran aparte, porque hay pérdidas sueltas de fondo (1-3 sondas cada pocos segundos, prueba del 25/11/2026)."""
    tramos = perdidas(resp, ref - 0.05, ref + ventana_s)
    for tr in tramos:
        tr["inicio_respecto_ref_ms"] = tr["inicio_ms"] - ms(ref)
    primero = tramos[0] if tramos else None
    # criterio de la falla: el primer tramo de pérdidas tras t0
    mayor = max(tramos, key=lambda x: x["perdidas"]) if tramos else None
    return {"t_out_ms": primero["t_out_sondas_ms"] if primero else 0,
            "t_out_respuestas_ms": primero["t_out_respuestas_ms"] if primero else 0,
            "t_out_inicio_respecto_ref_ms": primero["inicio_respecto_ref_ms"] if primero else None,
            "mayor_tramo_ms": mayor["t_out_sondas_ms"] if mayor else 0,
            "mayor_tramo_inicio_respecto_ref_ms": mayor["inicio_respecto_ref_ms"] if mayor else None,
            "perdidas_totales": sum(x["perdidas"] for x in tramos), "tramos_con_perdida": tramos}


def lado_inyectado(nodo):
    """MAC del lado donde se inyecta la falla: todas las interfaces del nodo y los hosts conectados a él (modelo.L2)."""
    return [nodo] + [b if x == nodo else x for x, _, b, _ in m.L2 if nodo in (x, b) and (b if x == nodo else x) in m.HOSTS]


def t0_evidencia(dir_run, nombre_cap, macs, t0, t_rest):
    """Decisión del usuario (25/11/2026): t0_evidencia = última trama que entra por el enlace que falla desde el lado
    inyectado (origen en «macs»), en la captura de ese enlace, entre t0_orden − 1 s y t0_orden + 5 s (antes de restaurar).
    La captura está en el extremo que NO se inyecta, así que esa trama es la última que cruzó el enlace."""
    from rafaga_acceso import leer_pcap
    ruta = os.path.join(dir_run, "capturas", nombre_cap)
    if not os.path.exists(ruta):
        return None
    ts = [(t, b[6:12].hex(":")) for t, b in leer_pcap(ruta)
          if b[6:12].hex(":") in macs and t0 - 1 <= t <= min(t0 + 5, t_rest)]
    if not ts:
        return None
    t, mac = max(ts)
    return {"t0_evidencia_ms": ms(t), "t0_evidencia": hora(t), "mac_origen": mac, "captura": nombre_cap,
            "criterio": "última trama desde el lado inyectado por el enlace que falla (captura del extremo no inyectado)"}


def hora(t):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t)) + ".%03d" % (ms(t) % 1000)


def registrar_t0(meta, ev, resumen_falla):
    """Campos de t0 (decisión del usuario, 25/11/2026). El T_out se sigue midiendo con las sondas perdidas; la
    descomposición de tiempos usa t0_evidencia; t0_evidencia − t0_orden se registra como latencia de la orden."""
    meta["t0_evidencia_ms"] = ev["t0_evidencia_ms"] if ev else None
    meta["t0_evidencia"] = ev["t0_evidencia"] if ev else None
    meta["latencia_orden_ms"] = (ev["t0_evidencia_ms"] - meta["t0_orden_ms"]) if ev else None
    meta["t0_evidencia_detalle"] = ev
    meta["referencia_descomposicion"] = "t0_evidencia" if ev else "t0_orden (no hay evidencia en la captura)"
    if ev:
        for dst, v in resumen_falla.items():
            for tr in v["falla"]["tramos_con_perdida"]:
                tr["inicio_respecto_t0_evidencia_ms"] = tr["inicio_ms"] - ev["t0_evidencia_ms"]
            v["falla"]["t_out_inicio_respecto_t0_evidencia_ms"] = (
                v["falla"]["tramos_con_perdida"][0]["inicio_respecto_t0_evidencia_ms"]
                if v["falla"]["tramos_con_perdida"] else None)


def cpu(ruta):
    vals = []
    with open(ruta) as f:
        for linea in f:
            c = linea.split()
            if len(c) >= 16 and c[0].isdigit():
                vals.append(int(c[12]) + int(c[13]))      # us + sy
    return {"muestras": len(vals), "media_%": round(sum(vals) / len(vals), 1) if vals else None,
            "max_%": max(vals) if vals else None, "supera_85_%": bool(vals) and max(vals) > 85}


def version(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, shell=True)
    return (r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else None


def entorno():
    leer = lambda p: open(p).read().strip() if os.path.exists(p) else None
    cpu_modelo = next((l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), None)
    imgs = {}
    for i in ("quay.io/frrouting/frr:10.7.1", "campus-ovs:1.0", "campus-host:1.0"):
        imgs[i] = version("docker inspect -f '{{.Id}}' %s" % i)
    return {"computadora": {"hostname": socket.gethostname(), "placa": "%s %s" % (leer("/sys/class/dmi/id/board_vendor"),
                                                                                   leer("/sys/class/dmi/id/board_name")),
                            "cpu": cpu_modelo, "nucleo": os.uname().release},
            "versiones": {"gns3server": version("gns3server --version"), "docker": version("docker --version"),
                          "imagenes": imgs},
            "commit": version("git -C %s rev-parse HEAD" % AQUI),
            "arbol_modificado": bool(version("git -C %s status --porcelain --untracked-files=no" % AQUI))}


def parar_sondas(pid, host):
    """Termina fping e iperf3 DENTRO del contenedor: matar el «docker exec» del equipo no los termina (el 25/11/2026
    quedaron fping huérfanos de una ejecución a la siguiente, con la sonda duplicada)."""
    a.sh(pid, host, "pkill -x fping; pkill -x iperf3; true")


def cerrar(sondas, vmstat, iperf, caps, pid, host=None):
    """Para sondas, vmstat, iperf3 y capturas. Se llama también si la ejecución aborta (sin procesos huérfanos)."""
    if host:
        parar_sondas(pid, host)
    for x in sondas:
        x.kill()
    if vmstat:
        vmstat.kill()
    if iperf:
        iperf.kill()
        a.sh(pid, "SRV1", "pkill iperf3")
    for nombre_aux in caps.values():
        captura_ns.parar(nombre_aux)
    if MONITOR["obj"]:
        MONITOR["res"], MONITOR["obj"] = MONITOR["obj"].parar(), None


def ejecucion(pid, nombre_esc, perfil, metodo, dir_run, fondo_mbps):
    esc = ESCENARIOS[nombre_esc]
    lk = esc["enlace"]
    n_ext, if_ext = esc["extremo"]
    os.makedirs(os.path.join(dir_run, "capturas"), exist_ok=True)
    meta = {"escenario": nombre_esc, "descripcion": esc["descripcion"], "perfil": perfil, "metodo": metodo,
            "run": os.path.basename(dir_run), "inicio": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "unidades": "ms"}
    meta.update(entorno())
    meta["parametros"] = {"enlace": "%s%d-%s%d" % lk, "extremo_inyeccion": "%s %s" % esc["extremo"],
                          "sonda": "fping -l -p %d -D desde %s hacia %s" % (SONDA_MS, esc["sonda"]["host"],
                                                                         " y ".join(esc["sonda"]["destinos"])),
                          "fondo": ("iperf3 TCP %s Mbit/s" % fondo_mbps) if fondo_mbps else
                                   "sin tráfico de fondo: el 30 % de la capacidad escalada depende de D-06/D-10 (pendiente)",
                          "espera_pre_s": ESPERA_PRE_S, "espera_falla_s": ESPERA_FALLA_S,
                          "recuperacion_min_s": RECUPERACION_MIN_S}
    meta["anclaje"] = {"desfase_ms": None,
                       "nota": "contenedores con el reloj de la computadora; V-02 pendiente de confirmar (§10.2)"}

    # 1. estado base (incluye eliminar sondas o iperf3 que hayan quedado de una ejecución anterior)
    parar_sondas(pid, esc["sonda"]["host"])
    meta["sondas_previas_eliminadas"] = True
    if metodo == "F-P":
        a.sh(pid, n_ext, "ovs-ofctl mod-port br0 %s up" % if_ext)
    susp = {tuple(sorted((x["node_id"], x["adapter_number"]) for x in l["nodes"])): l["suspend"]
            for l in a.g.get("/projects/%s/links" % pid)}
    ns = a.nodos(pid)
    if susp[tuple(sorted(((ns[lk[0]]["node_id"], lk[1]), (ns[lk[2]]["node_id"], lk[3]))))]:
        a.reconectar(pid, [lk])
    # 2. verificación previa
    if not verificar.main(os.path.join(dir_run, "estado-pre")):
        meta["abortada"] = "verificar.py FAIL antes de inyectar"
        json.dump(meta, open(os.path.join(dir_run, "meta.json"), "w"), indent=1, ensure_ascii=False)
        raise SystemExit("%s: verificar.py FAIL; ejecución abortada" % dir_run)
    volcar_estado(pid, esc, os.path.join(dir_run, "estado-pre"))
    # 3. capturas (tcpdump en el espacio de red del nodo) y sonda
    caps = {}
    for nodo_c, ifc, etiqueta in esc["capturas"]:
        nombre = "%s_%s_%s_%s_%s.pcap" % (nombre_esc, perfil, metodo, meta["run"], etiqueta)
        caps[nombre] = captura_ns.iniciar(a.contenedor(pid, nodo_c), ifc, os.path.join(dir_run, "capturas", nombre))
    # un fping por destino: con varios destinos en un solo fping, el intervalo mínimo entre envíos (-i, 10 ms) se
    # reparte entre ellos y cada destino recibe 50 sondas/s en lugar de 100 (prueba del 25/11/2026)
    sondas, f_fping = [], []
    for dst in esc["sonda"]["destinos"]:
        f = open(os.path.join(dir_run, "fping-%s.log" % dst), "w")
        f_fping.append(f)
        sondas.append(subprocess.Popen(["docker", "exec", a.contenedor(pid, esc["sonda"]["host"]), "fping", "-l", "-p",
                                        str(SONDA_MS), "-D", dst], stdout=f, stderr=subprocess.STDOUT))
    f_cpu = open(os.path.join(dir_run, "cpu.log"), "w")
    vmstat = subprocess.Popen(["vmstat", "-n", "1"], stdout=f_cpu, stderr=subprocess.DEVNULL)
    # 4. tráfico de fondo
    iperf = None
    try:
        return _ejecucion_medida(pid, esc, nombre_esc, perfil, metodo, dir_run, fondo_mbps, meta, lk, n_ext, if_ext,
                                 caps, sondas, f_fping, vmstat, f_cpu)
    except BaseException:
        cerrar(sondas, vmstat, None, caps, pid, esc["sonda"]["host"])
        raise


def _ejecucion_medida(pid, esc, nombre_esc, perfil, metodo, dir_run, fondo_mbps, meta, lk, n_ext, if_ext,
                      caps, sondas, f_fping, vmstat, f_cpu):
    iperf = None
    if fondo_mbps:
        a.sh(pid, "SRV1", "iperf3 -s -D")
        iperf = subprocess.Popen(["docker", "exec", a.contenedor(pid, esc["sonda"]["host"]), "iperf3", "-c", "10.20.100.11",
                                  "-b", "%sM" % fondo_mbps, "-t", "200", "-i", "1", "-J"],
                                 stdout=open(os.path.join(dir_run, "iperf3-%s.json" % esc["sonda"]["host"]), "w"),
                                 stderr=subprocess.DEVNULL)
    if MONITOR["activo"] and esc.get("monitor_l2"):
        ml = esc["monitor_l2"]
        macs = dict(ml["mac_fija"])
        for nodo, ifc in ml["macs"]:
            macs[a.sh(pid, nodo, "cat /sys/class/net/%s/address" % ifc).strip()] = "%s-%s" % (nodo, ifc)
        MONITOR["obj"] = monitor_l2.MonitorL2({n: a.contenedor(pid, n) for n in ml["switches"]}, macs)
    # 5. espera; se mide el tráfico normal por puerto (sonda incluida) como base del vigía de bucles
    leer = lambda: a.Vigilante.rx(type("V", (), {"pid": pid})())
    vbase = rst.Vigia(leer, umbral=float("inf"))
    vbase.start()
    time.sleep(ESPERA_PRE_S)
    vbase.parar()
    base = vbase.maximos
    # 6. inyección y t0
    t0 = time.time()
    if metodo == "F-P":
        a.sh(pid, n_ext, "ovs-ofctl mod-port br0 %s down" % if_ext)
    else:
        a.suspender(pid, lk, True)
    t0_fin = time.time()
    meta["t0_orden_ms"] = ms(t0)
    meta["t0_orden"] = hora(t0)
    meta["inyeccion"] = {"orden": ("ovs-ofctl mod-port br0 %s down en %s" % (if_ext, n_ext)) if metodo == "F-P"
                         else "suspend link %s%d-%s%d (API GNS3)" % lk, "duracion_orden_ms": ms(t0_fin) - ms(t0)}
    # 7. falla
    time.sleep(ESPERA_FALLA_S)
    # 8. estado posterior
    volcar_estado(pid, esc, os.path.join(dir_run, "estado-post"))
    # 9. restauración y recuperación
    vig = rst.Vigia(leer, base=base)
    vig.start()
    t_rest = time.time()
    if metodo == "F-P":
        a.sh(pid, n_ext, "ovs-ofctl mod-port br0 %s up" % if_ext)
        rec, metodo_rest = {"orden": "ovs-ofctl mod-port br0 %s up en %s" % (if_ext, n_ext)}, "subir el puerto (F-P)"
    else:
        bonds_de = lambda n: m.SWITCHES[n]["bonds"] if n in m.SWITCHES else {}
        rec = rst.restaurar_con_portadora([lk], lambda x, si: a.suspender(pid, x, si), lambda n, c: a.sh(pid, n, c),
                                          bonds_de, lambda n: n in m.SWITCHES)
        metodo_rest = "evento de portadora (ip link down/up en ambos extremos)"
    meta["t_restauracion_ms"] = ms(t_rest)
    time.sleep(RECUPERACION_MIN_S)
    vg = vig.parar()
    verifs = []
    while len(verifs) < 3 and not (verifs and verifs[-1]["pass"]):
        ti = time.time()
        ok = verificar.main(os.path.join(dir_run, "estado-recuperacion"))
        verifs.append({"inicio_ms": ms(ti), "fin_ms": ms(time.time()), "duracion_ms": ms(time.time()) - ms(ti),
                       "inicio_respecto_restauracion_ms": ms(ti) - ms(t_rest), "pass": ok})
    meta["verificacion_recuperacion"] = {"espera_minima_s": RECUPERACION_MIN_S, "intentos": verifs,
                                         "pass": verifs[-1]["pass"],
                                         "nota": "la duración real del corte en la recuperación está en t_out_preliminar"}
    # 10. cierre
    cerrar(sondas, vmstat, iperf, caps, pid, esc["sonda"]["host"])
    for f in f_fping:
        f.close()
    f_cpu.close()
    meta["capturas"] = sorted(caps)
    if MONITOR["res"]:
        json.dump(MONITOR["res"], open(os.path.join(dir_run, "monitor-l2.json"), "w"), indent=1, ensure_ascii=False)
        meta["monitor_l2"] = {"archivo": "monitor-l2.json", "lecturas_por_s": MONITOR["res"]["lecturas_por_s"]}
        MONITOR["res"] = None
    meta["cpu"] = cpu(os.path.join(dir_run, "cpu.log"))
    # T_out preliminar (§10.1): t(1.ª respuesta tras la falla) − t(última respuesta antes), por destino
    tout = {}
    verde = next((v for v in verifs if v["pass"]), None)
    fin_rec = (verde["fin_ms"] / 1000) if verde else time.time()
    for dst in esc["sonda"]["destinos"]:
        resp = respuestas_fping(os.path.join(dir_run, "fping-%s.log" % dst))
        dur = resp[-1][1] - resp[0][1] if len(resp) > 1 else 0
        tout[dst] = {"respuestas": len(resp), "sondas_por_s": round(len(resp) / dur, 1) if dur else None,
                     "falla": resumir_tout(resp, t0, ESPERA_FALLA_S),
                     "recuperacion": resumir_recuperacion(resp, t_rest, fin_rec)}
    meta["t_out_preliminar"] = tout
    ev = None
    if esc.get("t0_evidencia"):
        macs = set()
        for nodo in lado_inyectado(n_ext):
            macs |= set(a.sh(pid, nodo, "cat /sys/class/net/eth*/address").split())
        nombre_cap = "%s_%s_%s_%s_%s.pcap" % (nombre_esc, perfil, metodo, meta["run"], esc["t0_evidencia"])
        ev = t0_evidencia(dir_run, nombre_cap, macs, t0, t_rest)
    registrar_t0(meta, ev, tout)
    meta["vigia_base_tramas_s"] = {k: round(v, 1) for k, v in base.items()}
    meta["fin"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    ruta = os.path.join(dir_run, "meta.json")
    json.dump(meta, open(ruta, "w"), indent=1, ensure_ascii=False)
    rst.marcar_meta(ruta, vg, rec, metodo_rest)           # añade la marca de bucle (EL-14)
    return json.load(open(ruta))


def main():
    if len(sys.argv) < 5:
        sys.exit(__doc__)
    nombre_esc, perfil, metodo, n = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
    fondo = float(sys.argv[sys.argv.index("--fondo-mbps") + 1]) if "--fondo-mbps" in sys.argv else None
    MONITOR["activo"] = "--monitor-l2" in sys.argv
    if nombre_esc not in ESCENARIOS:
        sys.exit("Escenario %s aún no implementado en este borrador (solo: %s)" % (nombre_esc, ", ".join(ESCENARIOS)))
    if perfil not in PERFILES:
        sys.exit("Perfil %s aún no implementado (solo: %s)" % (perfil, ", ".join(sorted(PERFILES))))
    if metodo not in METODOS:
        sys.exit("Método %s no válido (%s)" % (metodo, ", ".join(sorted(METODOS))))
    pid = a.proyecto()
    base = os.path.join(RAIZ, nombre_esc, "%s-%s" % (perfil, metodo))
    if "--dir-base" in sys.argv:
        base = os.path.abspath(sys.argv[sys.argv.index("--dir-base") + 1])
    for _ in range(n):
        d = siguiente_run(base)
        meta = ejecucion(pid, nombre_esc, perfil, metodo, d, fondo)
        t = meta["t_out_preliminar"]
        print("%s: T_out falla (ms) %s | recuperación %s | sondas/s %s | verde %s | CPU máx %s %% | fase recuperación válida %s"
              % (os.path.relpath(d, RAIZ), {k: v["falla"]["t_out_ms"] for k, v in t.items()},
                 {k: v["recuperacion"]["t_out_ms"] for k, v in t.items()}, {k: v["sondas_por_s"] for k, v in t.items()},
                 meta["verificacion_recuperacion"]["pass"], meta["cpu"]["max_%"], meta["fase_recuperacion_valida"]), flush=True)


if __name__ == "__main__":
    main()
