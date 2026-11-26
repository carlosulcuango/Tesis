"""V-02 (SPEC §10.2): logs de FRRouting con depuración durante la ventana de la falla, anclaje log ↔ captura y
descomposición T_det / T_spf / T_fib (26/11/2026).

Depuración (solo entre justo antes de inyectar y el final de la ventana de falla):
    log file /var/log/frr/frr.log debugging      (la precisión de 3 decimales ya está en frr.conf)
    debug ospf event · debug ospf nsm · debug ospf packet ls-update send · debug zebra rib
Al terminar la ventana se desactiva y el log vuelve a «informational». Se guarda solo lo escrito en la ventana
(desde el tamaño que tenía el log al activar) en frr/<router>.log.
Formatos de FRR 10.7.1 (prueba del 26/11/2026, pruebas-arp-V02/prueba-formato-debug-*.log). El log va en UTC (los
contenedores dan «UTC+0000»), con milisegundos:
    envío de LSU:   «listcount = N, [eth2:10.255.0.9]dst 224.0.0.5»
    SPF:            «SPF: Timer (SPF calculation expire)» … «SPF Processing Time(usecs): N»
    zebra:          «default(0:254):10.20.100.0/24: Adding route …» (o Deleting/update_from_ctx)
    vecino caído:   líneas de NSM con «InactivityTimer» (dead) o «KillNbr» (la interfaz pierde la portadora:
                    «NSM[eth1:10.255.0.6:10.0.0.1:default]: Full (KillNbr)», E2c F-P del 26/11/2026)
Anclaje (RNF-04): para cada router e interfaz, el primer LSU enviado tras t0 en el log frente al primer LSU con esa
IP de origen en las capturas (tcpdump en la red del nodo, reloj de la computadora). desfase = t_captura − t_log.
Descomposición (§10.1), con marcas del log del MISMO nodo y t0 = t0_evidencia:
    T_det = t(vecino caído) − t0 · T_spf = t(fin del SPF siguiente) − t(vecino caído)
    T_fib = T_det + [t(primera línea de zebra del prefijo tras la detección) − t(vecino caído)]
"""
import calendar
import json
import os
import re
import statistics
import time

LOG = "/var/log/frr/frr.log"
DEBUG = ["debug ospf event", "debug ospf nsm", "debug ospf packet ls-update send", "debug zebra rib"]
BENIGNO = re.compile(r"^(OSPF|Zebra) .*debugging is (on|off)$|^% Configuration applied with notes:$|"
                     r"^No changes found to be committed!$")
LINEA = re.compile(r"^(\d{4}/\d\d/\d\d \d\d:\d\d:\d\d)\.(\d{3}) (\w+): \[[^\]]+\] (.*)$")
LSU_LOG = re.compile(r"listcount = \d+, \[(\S+?):([\d.]+)\]dst")


def ordenes(activar):
    if activar:
        return ["configure terminal", "log file %s debugging" % LOG, "end"] + DEBUG
    return ["no " + d for d in DEBUG] + ["configure terminal", "log file %s informational" % LOG, "end"]


def activar(sh, routers, si, en_paralelo):
    """sh(router, orden) -> str. Devuelve {router: {t_ms, offset (al activar), errores}}."""
    def f(r):
        off = None
        if si:
            x = sh(r, "wc -c < %s" % LOG).strip()
            off = int(x) if x.isdigit() else 0
        sal = sh(r, "vtysh " + " ".join("-c '%s'" % o for o in ordenes(si)))
        err = [l for l in sal.splitlines() if l.strip() and not BENIGNO.match(l.strip())]
        return {"t_ms": int(round(time.time() * 1000)), "offset": off, "errores": err}
    return en_paralelo(f, routers)


def recoger(sh, estado, destino):
    """Copia a destino/<router>.log lo escrito en el log desde el offset de activación."""
    os.makedirs(destino, exist_ok=True)
    out = {}
    for r, x in estado.items():
        txt = sh(r, "tail -c +%d %s" % ((x["offset"] or 0) + 1, LOG))
        with open(os.path.join(destino, r + ".log"), "w") as f:
            f.write(txt + "\n")
        out[r] = os.path.join(destino, r + ".log")
    return out


def leer(ruta):
    """[(t en s desde la época, demonio, mensaje)] de un log de FRR (UTC, ms)."""
    ev = []
    for l in open(ruta, errors="replace"):
        mt = LINEA.match(l.rstrip("\n"))
        if mt:
            t = calendar.timegm(time.strptime(mt.group(1), "%Y/%m/%d %H:%M:%S")) + int(mt.group(2)) / 1000
            ev.append((t, mt.group(3), mt.group(4)))
    return ev


def lsu_capturas(rutas_pcap, leer_pcap):
    """{ip_origen: [(t, captura)]} de los LSU OSPF (tipo 4) en las capturas."""
    out = {}
    for ruta in rutas_pcap:
        for t, b in leer_pcap(ruta):
            if len(b) > 40 and b[12:14] == b"\x08\x00" and b[23] == 89:
                o = 14 + (b[14] & 15) * 4
                if b[o + 1] == 4:
                    out.setdefault(".".join(map(str, b[26:30])), []).append((t, os.path.basename(ruta)))
    return {k: sorted(v) for k, v in out.items()}


def analizar(logs, rutas_pcap, leer_pcap, t0, vecinos, ventana_s=60):
    """logs = {router: ruta}; vecinos = {router: (router-id del vecino al otro lado de la falla, prefijo)}."""
    caps = lsu_capturas(rutas_pcap, leer_pcap)
    res = {"t0_ms": int(round(t0 * 1000)), "routers": {}, "anclaje": []}
    for r, ruta in sorted(logs.items()):
        ev = [x for x in leer(ruta) if t0 - 1 <= x[0] <= t0 + ventana_s]
        reg = {"lineas_en_ventana": len(ev)}
        # anclaje: primer envío de LSU tras t0 por interfaz
        vistos = set()
        for t, d, msg in ev:
            mt = LSU_LOG.search(msg)
            if d == "OSPF" and mt and t >= t0 and mt.group(1) not in vistos:
                vistos.add(mt.group(1))
                ip = mt.group(2)
                cand = [x for x in caps.get(ip, []) if t - 0.5 <= x[0] <= t + 0.5]
                if cand:
                    tc, cap = min(cand, key=lambda x: abs(x[0] - t))
                    res["anclaje"].append({"router": r, "interfaz": mt.group(1), "ip": ip, "t_log_ms": round(t * 1000),
                                           "t_captura_ms": round(tc * 1000, 3), "captura": cap,
                                           "desfase_ms": round((tc - t) * 1000, 3)})
                else:
                    res["anclaje"].append({"router": r, "interfaz": mt.group(1), "ip": ip, "t_log_ms": round(t * 1000),
                                           "t_captura_ms": None, "desfase_ms": None,
                                           "nota": "ese LSU no está en ninguna captura (interfaz no capturada)"})
        if r in vecinos:
            rid, pref = vecinos[r]
            det = next(((t, msg) for t, d, msg in ev if d == "OSPF" and t >= t0 and msg.startswith("NSM[")
                        and ("InactivityTimer" in msg or "KillNbr" in msg) and rid in msg), None)
            reg["vecino"], reg["prefijo"] = rid, pref
            if det:
                td = det[0]
                spf_fin = next(((t, msg) for t, d, msg in ev if d == "OSPF" and t >= td
                                and msg.startswith("SPF Processing Time(usecs): ") and msg.split()[-1].isdigit()), None)
                # primer cambio de la ruta del prefijo tras t0. Si es anterior a la detección propia, lo provocó el
                # LSU del router que detectó antes (E2c run-02: C1 cambia 10.10.10.0/24 2,5 s antes de su dead)
                rib = next(((t, msg) for t, d, msg in ev if d == "ZEBRA" and t >= t0 and (pref + ":") in msg), None)
                reg.update({
                    "t_det_ms": round((td - t0) * 1000), "evento_det": det[1][:200],
                    "causa_det": "portadora (KillNbr)" if "KillNbr" in det[1] else "dead (InactivityTimer)",
                    "t_spf_ms": round((spf_fin[0] - td) * 1000) if spf_fin else None,
                    "evento_spf": spf_fin[1][:200] if spf_fin else None,
                    "t_ruta_ms": round((rib[0] - t0) * 1000) if rib else None,
                    "evento_ruta": rib[1][:200] if rib else None,
                    "ruta_por": (None if not rib else "detección propia" if rib[0] >= td else
                                 "LSU de otro router (antes de la detección propia)")})
                # T_fib (§10.1) solo si la ruta cambia tras la detección propia
                reg["t_fib_ms"] = reg["t_ruta_ms"] if rib and rib[0] >= td else None
            else:
                reg["t_det_ms"] = None
                reg["nota"] = "sin línea de NSM con InactivityTimer o KillNbr y %s en la ventana" % rid
        res["routers"][r] = reg
    des = [x["desfase_ms"] for x in res["anclaje"] if x["desfase_ms"] is not None]
    res["desfase_ms"] = {"pares": len(des), "mediana": statistics.median(des) if des else None,
                         "min": min(des) if des else None, "max": max(des) if des else None}
    dets = [v["t_det_ms"] for v in res["routers"].values() if v.get("t_det_ms") is not None]
    res["t_det_ms"] = min(dets) if dets else None
    return res
