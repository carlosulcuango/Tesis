"""Resumen de una campaña de run_campana.py (27/11/2026).

Uso (desde Desarrollo/):  python3 scripts/resumen_campana.py data/raw/gns3/campanas/<nombre> [--json salida.json]
                          python3 scripts/resumen_campana.py --e2c-fs [--json salida.json] <run-dir> ...
Lee estado.json y el meta.json de cada ejecución y escribe en pantalla:
  - duración total (primer inicio → último fin de estado.json) y de cada ejecución;
  - válidas, no válidas y repetidas (intento > 1);
  - T_out de falla y de recuperación por sonda (t_out_preliminar), con mediana y rango por combinación;
  - CPU máxima por fase;
  - E2c (decisión del usuario, 30/11/2026): T_out es la métrica principal (comparable con PT) y el cambio de ruta en
    C1 de V-02 (v02.por_router.C1.t_ruta_ms, desde t0_evidencia) la complementaria; se muestran las dos, por ejecución
    y con mediana y rango por combinación, junto con la detección y la FIB de D1A-R;
  - E2c F-S (DV-10, 30/11/2026): por ejecución, el evento de fin de corte (fallo ARP del vecino u OSPF dead, el más
    cercano al fin del corte de la sonda de cruce) con su instante desde la falla (t0_evidencia). ARP de C1: captura
    de C1 eth1 (sondas unicast + 1 s); ARP de D1A-R: solo si la ejecución tuvo --monitor-arp. OSPF: cambio de ruta de
    V-02 en D1A-R y C1 (el mayor si la vuelta también cruza). T_out sigue siendo la métrica principal;
  - vigía de la recuperación (R-13: > 200 tramas/s sobre la base): disparos, pico (puerto, tramas/s) y exceso máximo
    sobre la base (meta.json desde el 27/11/2026);
  - capturas de meta.json frente a los .pcap presentes y frente a data/raw/manifiesto_capturas.sha256.
"""
import glob
import hashlib
import json
import os
import re
import statistics
import subprocess
import sys
from datetime import datetime

AQUI = os.path.dirname(os.path.abspath(__file__))
DESARROLLO = os.path.dirname(AQUI)
RAIZ = os.path.join(DESARROLLO, "data", "raw", "gns3")
MANIFIESTO = os.path.join(DESARROLLO, "data", "raw", "manifiesto_capturas.sha256")


def segundos(a, b):
    f = lambda s: datetime.fromisoformat(s[:19])
    return (f(b) - f(a)).total_seconds()


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


# E2c (DV-10, decisión del usuario del 30/11/2026): en F-S, el corte de la sonda de cruce termina con el primero de
# dos eventos: el fallo de la resolución ARP del vecino al otro lado del enlace suspendido (Linux) o el cambio de ruta
# de OSPF tras el dead. Enlace D1A-R eth1 (10.255.0.6) ↔ C1 eth1 (10.255.0.5).
E2C_IP_D1A, E2C_IP_C1 = "10.255.0.6", "10.255.0.5"
E2C_TOLERANCIA_MS = 200     # distancia máxima entre el evento y la 1.ª respuesta para atribuirle el fin del corte
ARP_RETRANS_S = 1.0          # retrans_time_ms de los routers (pruebas-arp-V02, 26/11/2026): FAILED 1 s tras la última sonda


def arp_c1(run, t0_s):
    """Fallo del vecino D1A-R en C1, desde la captura de C1 eth1 (lado de C1 del enlace; con suspend link, lo que C1
    envía se sigue capturando): ráfaga de sondas «who-has 10.255.0.6 tell 10.255.0.5» tras t0 sin respuesta; FAILED
    ≈ última sonda + ARP_RETRANS_S. None si no hay captura o C1 no llegó a sondear."""
    caps = glob.glob(os.path.join(run, "capturas", "*_C1-1-D1A-R1.pcap"))
    if not caps:
        return None
    out = subprocess.run(["tcpdump", "-r", caps[0], "-tt", "-n", "arp"], capture_output=True, text=True).stdout
    sondas = []
    for l in out.splitlines():
        t = float(l.split(" ", 1)[0])
        if t < t0_s:
            continue
        if "who-has %s tell %s" % (E2C_IP_D1A, E2C_IP_C1) in l:
            if sondas and t - sondas[-1] > 1.5:
                if len(sondas) >= 3:
                    break                    # primera ráfaga completa: es la de la falla
                sondas = []
            sondas.append(t)
        elif "Reply %s is-at" % E2C_IP_D1A in l and sondas:
            sondas = []                      # ráfaga con respuesta: el vecino no llegó a fallar
    if len(sondas) < 3:
        return None
    return {"sondas_ms": [round((t - t0_s) * 1000) for t in sondas],
            "fallido_ms": round((sondas[-1] + ARP_RETRANS_S - t0_s) * 1000), "fuente": "captura C1 eth1"}


def primera_respuesta_ms(run, sonda, t0_ms):
    """Recepción de la primera respuesta tras el mayor hueco de secuencia del log de fping (-D) de la sonda."""
    host, dst = sonda.split("→")
    ruta = os.path.join(run, "fping-%s-%s.log" % (host, dst))
    if not os.path.exists(ruta):
        return None
    prev, mejor = None, None
    for l in open(ruta):
        mt = re.match(r"\[(\d+\.\d+)\] \S+ : \[(\d+)\], \d+ bytes", l)     # solo respuestas, no «timed out»
        if not mt:
            continue
        t, n = float(mt.group(1)), int(mt.group(2))
        if prev and (mejor is None or n - prev[1] > mejor[0]):
            mejor = (n - prev[1], t)
        prev = (t, n)
    return None if mejor is None else round(mejor[1] * 1000 - t0_ms)


def fin_de_corte_e2c(run, m):
    """Evento que terminó el corte de la sonda de cruce en E2c (ms desde t0_evidencia, que es la falla)."""
    cr = [c for c in m.get("cruce_de_la_falla") or [] if c.get("host") != "H20" or "p2p_ida" in (c.get("requisito") or {})]
    cr = [c for c in cr if c.get("host") != "H20"] or cr
    if not cr:
        return None
    tp = m.get("t_out_preliminar") or {}
    sc = ("%s→%s" % (cr[0]["host"], cr[0]["destino"]) if cr[0].get("destino") else
          next((k for k in tp if k.startswith(cr[0]["host"] + "→")), None))
    tf = (tp.get(sc) or {}).get("falla") or {}
    if not tf.get("t_out_ms"):
        return {"sonda": sc, "t_out_ms": tf.get("t_out_ms"), "evento": "sin corte"}
    # fin del corte: envío de la primera sonda respondida tras el tramo más largo, desde t0_evidencia
    tramo = max(tf.get("tramos_con_perdida") or [{}], key=lambda x: x.get("t_out_sondas_ms", 0))
    fin = (tramo["inicio_ms"] + tramo["t_out_sondas_ms"] - m["t0_evidencia_ms"] if tramo.get("inicio_ms")
           else (tf.get("t_out_inicio_respecto_t0_evidencia_ms") or 0) + tf["t_out_ms"])
    pr = (m.get("v02") or {}).get("por_router") or {}
    vuelta = cr[0].get("vuelta_cruza", True)
    ospf = [pr[r]["t_ruta_ms"] for r in (("D1A-R", "C1") if vuelta else ("D1A-R",))
            if (pr.get(r) or {}).get("t_ruta_ms") is not None]
    ospf_ms = max(ospf) if ospf else None
    arp = {}
    c1 = arp_c1(run, m["t0_evidencia_ms"] / 1000.0)
    if c1:
        arp["C1 (vuelta)"] = c1
    ma = m.get("monitor_arp") or {}
    if ma.get("vecino_fallido_respecto_t0_ms") is not None:
        arp["D1A-R (ida)"] = {"fallido_ms": ma["vecino_fallido_respecto_t0_ms"],
                              "cambio_de_camino_ms": ma.get("cambio_de_camino_respecto_t0_ms"),
                              "fuente": "--monitor-arp (resolución 0,5 s)"}
    resp = primera_respuesta_ms(run, sc, m["t0_evidencia_ms"])
    ref = resp if resp is not None else fin
    cand = [("OSPF dead (cambio de ruta)", ospf_ms)] if ospf_ms is not None else []
    cand += [("ARP " + k, v.get("cambio_de_camino_ms") or v["fallido_ms"]) for k, v in arp.items()]
    if cand:
        evento, inst = min(cand, key=lambda x: abs(x[1] - ref))
        if resp is not None and abs(inst - resp) > E2C_TOLERANCIA_MS:
            # ningún candidato explica el fin: probablemente el ARP de D1A-R (ida), que sin --monitor-arp no se mide
            evento = "no determinado (ningún evento medido a ±%d ms del fin; probable ARP de D1A-R, ida)" % E2C_TOLERANCIA_MS
    else:
        evento, inst = ("no determinado (sin V-02 y sin sondas ARP de C1 antes del fin: falta el ARP de D1A-R)"
                        if os.path.exists(os.path.join(run, "capturas")) else "no determinado (sin datos)"), None
    return {"sonda": sc, "t_out_ms": tf["t_out_ms"], "fin_del_corte_ms": fin, "primera_respuesta_ms": resp,
            "evento": evento, "instante_evento_ms": inst,
            "diferencia_con_primera_respuesta_ms": None if inst is None or resp is None else inst - resp,
            "ospf_cambio_de_ruta_ms": ospf_ms, "ospf_dead_ms": {r: (pr.get(r) or {}).get("t_det_ms") for r in ("D1A-R", "C1")},
            "arp": arp}


def texto_fin_de_corte(e):
    if e.get("instante_evento_ms") is None:
        return "evento de fin de corte: %s (T_out %s ms)" % (e.get("evento"), e.get("t_out_ms"))
    return ("evento de fin de corte: %s a +%.3f s (1.ª respuesta +%s s; T_out %s ms) · OSPF cambio de ruta +%s s · ARP %s"
            % (e["evento"], e["instante_evento_ms"] / 1000,
               None if e["primera_respuesta_ms"] is None else round(e["primera_respuesta_ms"] / 1000, 3), e["t_out_ms"],
               None if e["ospf_cambio_de_ruta_ms"] is None else round(e["ospf_cambio_de_ruta_ms"] / 1000, 3),
               {k: round(v["fallido_ms"] / 1000, 3) for k, v in e["arp"].items()}))


def rango(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return None
    return {"mediana": statistics.median(xs), "min": min(xs), "max": max(xs), "n": len(xs)}


def main():
    if sys.argv[1] == "--e2c-fs":
        # evento de fin de corte de ejecuciones sueltas de E2c F-S: --e2c-fs [--json salida] <run-dir> ...
        args = sys.argv[2:]
        dest = None
        if "--json" in args:
            i = args.index("--json")
            dest = args[i + 1]
            args = args[:i] + args[i + 2:]
        todo = {}
        for r in args:
            m = json.load(open(os.path.join(r, "meta.json")))
            todo[os.path.relpath(os.path.abspath(r), RAIZ)] = e = fin_de_corte_e2c(r, m)
            print(os.path.relpath(os.path.abspath(r), RAIZ), "·", texto_fin_de_corte(e))
        if dest:
            json.dump(todo, open(dest, "w"), indent=1, ensure_ascii=False)
        return
    dir_c = os.path.abspath(sys.argv[1])
    estado = json.load(open(os.path.join(dir_c, "estado.json")))
    manif = {}
    if os.path.exists(MANIFIESTO):
        for linea in open(MANIFIESTO):
            if "  " in linea:
                h, p = linea.rstrip("\n").split("  ", 1)
                manif[p] = h
    filas, por_comb = [], {}
    for e in estado["ejecuciones"]:
        f = {"clave": e["clave"], "hueco": e["hueco"], "intento": e["intento"], "run": e.get("run"),
             "estado": e.get("estado"), "motivos": e.get("motivos", []),
             "duracion_s": segundos(e["inicio"], e["fin"]) if e.get("fin") else None,
             "cpu_fases_max": e.get("cpu_fases_max")}
        ruta = os.path.join(RAIZ, e["run"]) if e.get("run") else None
        if ruta and os.path.exists(os.path.join(ruta, "meta.json")):
            m = json.load(open(os.path.join(ruta, "meta.json")))
            f["t_out_ms"] = {s: {"falla": v.get("falla", {}).get("t_out_ms"),
                                 "recuperacion": v.get("recuperacion", {}).get("t_out_ms")}
                             for s, v in (m.get("t_out_preliminar") or {}).items()}
            v = (m.get("restauracion") or {}).get("vigilancia") or {}
            f["vigia_recuperacion"] = {"umbral_sobre_base": v.get("umbral_bucle_tramas_s"),
                                       "disparo": v.get("bucle_detectado"), "pico": v.get("pico"),
                                       "exceso_max": v.get("exceso_max"), "primer_exceso": v.get("primer_exceso"),
                                       "media_movil_s": v.get("media_movil_s"),
                                       "exceso_media_movil_max": v.get("exceso_media_movil_max")}
            f["recuperacion_valida"] = m.get("recuperacion_valida")
            f["sondas"] = [x["host"] + "→" + ",".join(x["destinos"]) for x in m.get("parametros", {}).get("sondas", [])]
            f["vuelta_cruza"] = m.get("vuelta_cruza")
            if m.get("escenario") == "E2c" and m.get("metodo") == "F-S":
                f["fin_de_corte_e2c"] = fin_de_corte_e2c(ruta, m)
            if m.get("escenario") == "E2c":
                pr = (m.get("v02") or {}).get("por_router") or {}
                c1, d1 = pr.get("C1") or {}, pr.get("D1A-R") or {}
                cr = [c for c in m.get("cruce_de_la_falla") or [] if "p2p_ida" in (c.get("requisito") or {})]
                sc = "%s→%s" % (cr[0]["host"], cr[0].get("destino")) if cr else None
                tc = (m.get("t_out_preliminar") or {}).get(sc) or {}
                f["v02_e2c"] = {"sonda_cruce": sc, "vuelta_cruza": cr[0].get("vuelta_cruza") if cr else None,
                                "t_out_cruce_falla_ms": (tc.get("falla") or {}).get("t_out_ms"),
                                "c1_t_ruta_ms": c1.get("t_ruta_ms"), "c1_ruta_por": c1.get("ruta_por"),
                                "d1a_t_det_ms": d1.get("t_det_ms"), "d1a_t_fib_ms": d1.get("t_fib_ms")}
            caps = m.get("capturas") or []
            presentes, en_manif, coinciden = 0, 0, 0
            for c in caps:
                p = os.path.join(ruta, "capturas", c)
                rel = os.path.relpath(p, DESARROLLO)
                if os.path.exists(p):
                    presentes += 1
                    if rel in manif:
                        en_manif += 1
                        coinciden += sha256(p) == manif[rel]
            f["capturas"] = {"en_meta": len(caps), "presentes": presentes, "en_manifiesto": en_manif,
                             "sha256_coincide": coinciden}
        filas.append(f)
        por_comb.setdefault(e["clave"], []).append(f)
    inicios = [e["inicio"] for e in estado["ejecuciones"]]
    fines = [e["fin"] for e in estado["ejecuciones"] if e.get("fin")]
    res = {"campana": os.path.relpath(dir_c, DESARROLLO),
           "duracion_total_s": segundos(min(inicios), max(fines)) if fines else None,
           "ejecuciones": len(filas), "validas": sum(f["estado"] == "valida" for f in filas),
           "repetidas": sum(f["intento"] > 1 for f in filas), "detenida": estado.get("detenida"),
           "filas": filas, "combinaciones": {}}
    for clave, fs in por_comb.items():
        sondas = sorted({s for f in fs for s in f.get("t_out_ms", {})})
        res["combinaciones"][clave] = {
            "duracion_s": rango([f["duracion_s"] for f in fs]),
            "t_out_ms": {s: {fase: rango([f["t_out_ms"][s][fase] for f in fs if s in f.get("t_out_ms", {})])
                             for fase in ("falla", "recuperacion")} for s in sondas},
            "cpu_max_%": {fase: max((f["cpu_fases_max"] or {}).get(fase, 0) for f in fs)
                          for fase in ("antes", "falla", "recuperacion")},
            "vigia_recuperacion_disparos": sum(bool((f.get("vigia_recuperacion") or {}).get("disparo")) for f in fs)}
        if any("v02_e2c" in f for f in fs):
            res["combinaciones"][clave]["v02_e2c_ms"] = {
                k: rango([(f.get("v02_e2c") or {}).get(k) for f in fs])
                for k in ("t_out_cruce_falla_ms", "c1_t_ruta_ms", "d1a_t_det_ms", "d1a_t_fib_ms")}
    if "--json" in sys.argv:
        json.dump(res, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1, ensure_ascii=False)
    print("campaña %s: %d ejecuciones, %d válidas, %d repetidas, duración total %.0f s%s" % (
        res["campana"], res["ejecuciones"], res["validas"], res["repetidas"], res["duracion_total_s"] or 0,
        " · DETENIDA" if res["detenida"] else ""))
    for f in filas:
        vg = f.get("vigia_recuperacion") or {}
        pk = vg.get("pico")
        ex = vg.get("exceso_max")
        if f.get("vuelta_cruza") is not None:
            print("    sondas %s · vuelta_cruza %s" % (f["sondas"], f["vuelta_cruza"]))
        if f.get("v02_e2c"):
            v = f["v02_e2c"]
            print("    E2c · T_out de la sonda de cruce %s (principal) %s ms · V-02 C1 cambio de ruta %s ms (complementaria; %s)"
                  " · D1A-R det/FIB %s/%s ms" % (v["sonda_cruce"], v["t_out_cruce_falla_ms"], v["c1_t_ruta_ms"],
                                                 v["c1_ruta_por"], v["d1a_t_det_ms"], v["d1a_t_fib_ms"]))
        if f.get("fin_de_corte_e2c"):
            print("    E2c F-S · " + texto_fin_de_corte(f["fin_de_corte_e2c"]))
        print("  %-34s h%d i%d %-24s %-10s %4.0f s  T_out %s  CPU %s  R-13 %s pico %s exceso máx. %s  capturas %s" % (
            f["clave"][:34], f["hueco"], f["intento"], f["run"], f["estado"], f["duracion_s"] or 0,
            {s: (v["falla"], v["recuperacion"]) for s, v in f.get("t_out_ms", {}).items()},
            f["cpu_fases_max"], "SALTA" if vg.get("disparo") else "no",
            (pk[2], pk[1]) if pk else None,
            ((ex["puerto"], ex["exceso_tramas_s"]) if ex else "(no registrado)") if not vg.get("media_movil_s") else
            "media %g s: %s" % (vg["media_movil_s"], (vg["exceso_media_movil_max"] or {}).get("exceso_tramas_s")),
            f.get("capturas")))
    for clave, c in res["combinaciones"].items():
        print("  ·", clave, json.dumps(c, ensure_ascii=False))


if __name__ == "__main__":
    main()
