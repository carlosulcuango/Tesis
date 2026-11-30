"""R-13 con media móvil de 3 s: reproceso sin conexión de las capturas de una ejecución (30/11/2026).

Uso (desde Desarrollo/):  python3 scripts/r13_reproceso.py <salida.json> <run-dir> [<run-dir> ...]
Para cada ejecución toma las capturas de puertos de switch que vigila el vigía de la recuperación (nombre
<prefijo>_<NODO>-<n>-<...>.pcap → puerto <NODO>.eth<n>; «<NODO>-ethN-entrada» → solo entrada) y, en la ventana de
la recuperación (de t_restauracion_ms al final de la captura), calcula sobre una rejilla de 0,5 s, como el vigía:
    - tasa por muestra (tramas en los últimos 0,5 s / 0,5 s): criterio anterior (exceso sobre la base > 200);
    - media móvil de 3 s (tramas en los últimos 3 s / 3 s): criterio nuevo (exceso sobre la base > 200).
Las capturas son bidireccionales (salvo «-entrada»). Se quitan las tramas cuya MAC de origen se aprendió (tabla MAC
de estado-pre, ovs-appctl fdb/show) en un puerto del switch por el que no llega ninguna MAC virtual VRRP: es el lado
propio del switch (AA2: H20; D2A-SW: D2A-R), cuyas tramas solo pueden salir por el puerto capturado. Lo que queda es
la entrada más el tráfico en tránsito hacia el otro lado y las BPDU/LACPDU propias. Además se quitan las tramas
dirigidas a una MAC virtual VRRP (host → puerta de enlace): en esos puertos la VMAC se aprende por el lado del maestro
(D1A-R, detrás de D1A-SW), así que van hacia él, es decir, salen. Validación: la tasa por muestra reprocesada se
compara con el exceso máximo que midió el vigía en línea (meta.json). Base: la de meta.json
(vigia_base_tramas_s y vigia_base_falla_tramas_s, máximo por puerto, igual que run_escenario.py).
"""
import bisect
import glob
import json
import os
import re
import subprocess
import sys

UMBRAL = 200
PERIODO, VENTANA = 0.5, 3.0


def tiempos(pcap, excluir_src=(), excluir_dst_vmac=False):
    """Marcas de las tramas de la captura, sin las de MAC de origen en excluir_src y, si excluir_dst_vmac, sin las
    dirigidas a una MAC virtual VRRP (host → puerta de enlace: salen hacia el maestro)."""
    out = subprocess.run(["tcpdump", "-r", pcap, "-tt", "-n", "-e"], capture_output=True, text=True).stdout
    ts = []
    for l in out.splitlines():
        mt = re.match(r"(\d+\.\d+) (\S+) > (\S+),", l)
        if excluir_dst_vmac and mt and mt.group(3).lower().startswith("00:00:5e:00:01:"):
            continue
        if mt and mt.group(2).lower() not in excluir_src:
            ts.append(float(mt.group(1)))
    return ts


def macs_de_hosts(run, acceso):
    """MAC aprendidas en los puertos de host de un acceso (estado-pre/<acceso>.txt, ovs-appctl fdb/show): las de los
    puertos donde no se aprende ninguna MAC virtual VRRP (00:00:5e:00:01:xx), que son los de subida."""
    ruta = os.path.join(run, "estado-pre", acceso + ".txt")
    if not os.path.exists(ruta):
        return set()
    txt = open(ruta).read().split("fdb/show", 1)[-1].split("###", 1)[0]
    filas = re.findall(r"^\s+(\d+)\s+\d+\s+([0-9a-f:]{17})", txt, re.M)
    subida = {pt for pt, mac in filas if mac.startswith("00:00:5e:00:01:")}
    return {mac for pt, mac in filas if pt not in subida}


def puerto(nombre):
    mt = re.search(r"_run-\d+_(.+?)\.pcap$", nombre)
    if not mt:
        return None, None
    s = mt.group(1)
    me = re.match(r"(.+)-eth(\d+)-entrada$", s)
    if me:
        return "%s.eth%s" % (me.group(1), me.group(2)), "entrada"
    mp = re.match(r"((?:D[12][AB]-SW)|(?:A[AB]\d))-?(\d+)-", s)
    if mp:
        return "%s.eth%s" % (mp.group(1), mp.group(2)), "ambos sentidos"
    return None, None


def analizar(run):
    m = json.load(open(os.path.join(run, "meta.json")))
    b0, bf = m.get("vigia_base_tramas_s") or {}, m.get("vigia_base_falla_tramas_s") or {}
    base = {k: max(b0.get(k, 0.0), bf.get(k, 0.0)) for k in set(b0) | set(bf)}
    t_rest = m["t_restauracion_ms"] / 1000.0
    vg = (m.get("restauracion") or {}).get("vigilancia") or {}
    res = {"run": run, "t_restauracion_ms": m["t_restauracion_ms"],
           "vigia_en_linea": {"bucle_detectado": vg.get("bucle_detectado"), "exceso_max": vg.get("exceso_max")},
           "puertos": {}}
    for pcap in sorted(glob.glob(os.path.join(run, "capturas", "*.pcap"))):
        p, sentido = puerto(os.path.basename(pcap))
        if not p:
            continue
        excl = set()
        if sentido == "ambos sentidos":
            # lo aprendido en los puertos del lado propio del switch (sin MAC virtual VRRP) solo puede salir por el
            # puerto capturado: se quita. Queda la entrada más tramas en tránsito hacia el otro lado (cota superior)
            excl = macs_de_hosts(run, p.split(".")[0])
            sentido = "entrada (sin origen %s ni destino VMAC)" % ", ".join(sorted(excl))
        ts = sorted(tiempos(pcap, excl, excluir_dst_vmac=bool(excl)))
        if not ts:
            continue
        b = base.get(p, 0.0)
        fin = ts[-1]
        mejor = {"muestra": [-1e9, None, None], "media": [-1e9, None, None]}
        disparo = {"muestra": None, "media": None}
        t = t_rest + PERIODO
        while t <= fin:
            n05 = bisect.bisect_right(ts, t) - bisect.bisect_right(ts, t - PERIODO)
            r05 = n05 / PERIODO
            for crit, desde in (("muestra", PERIODO), ("media", VENTANA)):
                if crit == "media" and t - VENTANA < t_rest - VENTANA:
                    continue
                n = bisect.bisect_right(ts, t) - bisect.bisect_right(ts, t - desde)
                tasa = n / desde
                exc = tasa - b
                if exc > mejor[crit][0]:
                    mejor[crit] = [exc, tasa, round((t - t_rest), 2)]
                if exc > UMBRAL and disparo[crit] is None:
                    disparo[crit] = {"t_respecto_restauracion_s": round(t - t_rest, 2), "tramas_s": round(tasa, 1)}
            t += PERIODO
        res["puertos"][p] = {
            "captura": os.path.relpath(pcap, run), "sentido": sentido, "base_tramas_s": b,
            "ventana_s": round(fin - t_rest, 1),
            "muestra_0_5_s": {"exceso_max": round(mejor["muestra"][0], 1), "tramas_s": round(mejor["muestra"][1], 1),
                              "t_s": mejor["muestra"][2], "supera_200": disparo["muestra"] is not None,
                              "primer_disparo": disparo["muestra"]},
            "media_movil_3_s": {"exceso_max": round(mejor["media"][0], 1), "tramas_s": round(mejor["media"][1], 1),
                                "t_s": mejor["media"][2], "supera_200": disparo["media"] is not None,
                                "primer_disparo": disparo["media"]}}
    res["veredicto_media_movil"] = "BUCLE" if any(v["media_movil_3_s"]["supera_200"]
                                                  for v in res["puertos"].values()) else "PASS"
    res["veredicto_muestra"] = "BUCLE" if any(v["muestra_0_5_s"]["supera_200"]
                                              for v in res["puertos"].values()) else "PASS"
    return res


def main():
    salida, runs = sys.argv[1], sys.argv[2:]
    todo = [analizar(r) for r in runs]
    json.dump(todo, open(salida, "w"), indent=1, ensure_ascii=False)
    for r in todo:
        print(r["run"], "| en línea:", "BUCLE" if r["vigia_en_linea"]["bucle_detectado"] else "PASS",
              "| reproceso por muestra:", r["veredicto_muestra"], "| media móvil 3 s:", r["veredicto_media_movil"])
        for p, v in r["puertos"].items():
            print("   %-13s %-15s base %5.1f | muestra: exceso máx %6.1f (%.1f t/s, +%ss) | media 3 s: exceso máx %6.1f (%.1f t/s, +%ss)"
                  % (p, v["sentido"], v["base_tramas_s"], v["muestra_0_5_s"]["exceso_max"], v["muestra_0_5_s"]["tramas_s"],
                     v["muestra_0_5_s"]["t_s"], v["media_movil_3_s"]["exceso_max"], v["media_movil_3_s"]["tramas_s"],
                     v["media_movil_3_s"]["t_s"]))


if __name__ == "__main__":
    main()
