"""Resumen de una campaña de run_campana.py (27/11/2026).

Uso (desde Desarrollo/):  python3 scripts/resumen_campana.py data/raw/gns3/campanas/<nombre> [--json salida.json]
Lee estado.json y el meta.json de cada ejecución y escribe en pantalla:
  - duración total (primer inicio → último fin de estado.json) y de cada ejecución;
  - válidas, no válidas y repetidas (intento > 1);
  - T_out de falla y de recuperación por sonda (t_out_preliminar), con mediana y rango por combinación;
  - CPU máxima por fase;
  - vigía de la recuperación (R-13: > 200 tramas/s sobre la base): disparos, pico (puerto, tramas/s) y exceso máximo
    sobre la base (meta.json desde el 27/11/2026);
  - capturas de meta.json frente a los .pcap presentes y frente a data/raw/manifiesto_capturas.sha256.
"""
import hashlib
import json
import os
import statistics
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


def rango(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return None
    return {"mediana": statistics.median(xs), "min": min(xs), "max": max(xs), "n": len(xs)}


def main():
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
                                       "exceso_max": v.get("exceso_max"), "primer_exceso": v.get("primer_exceso")}
            f["recuperacion_valida"] = m.get("recuperacion_valida")
            f["sondas"] = [x["host"] + "→" + ",".join(x["destinos"]) for x in m.get("parametros", {}).get("sondas", [])]
            f["vuelta_cruza"] = m.get("vuelta_cruza")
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
        print("  %-34s h%d i%d %-24s %-10s %4.0f s  T_out %s  CPU %s  R-13 %s pico %s exceso máx. %s  capturas %s" % (
            f["clave"][:34], f["hueco"], f["intento"], f["run"], f["estado"], f["duracion_s"] or 0,
            {s: (v["falla"], v["recuperacion"]) for s, v in f.get("t_out_ms", {}).items()},
            f["cpu_fases_max"], "SALTA" if vg.get("disparo") else "no",
            (pk[2], pk[1]) if pk else None, (ex["puerto"], ex["exceso_tramas_s"]) if ex else "(no registrado)",
            f.get("capturas")))
    for clave, c in res["combinaciones"].items():
        print("  ·", clave, json.dumps(c, ensure_ascii=False))


if __name__ == "__main__":
    main()
