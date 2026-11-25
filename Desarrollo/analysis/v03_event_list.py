"""V-03: intervalos entre eventos de origen del Event List de Packet Tracer.

Entrada: JSON {total, now, origin: [[índice, sim_time, equipo, puerto_salida, tipo, destino, enviado], ...]}
leído con ipc.simulation().getFrameInstanceAt(i) (los mismos métodos que pt_read_packet_trace).
Uso: python3 -I analysis/v03_event_list.py data/raw/pt/V-03/event-list/01-origen-pasivo.json
Solo biblioteca estándar. No supone la unidad de sim_time: la infiere de los intervalos.
"""
import collections
import json
import sys

TIPOS = {0: "ICMP", 5: "ARP", 6: "CDP", 11: "STP", 12: "OSPF", 13: "DTP", 21: "LACP", 37: "HSRP"}


def main(ruta):
    r = json.load(open(ruta))
    ev = r["origin"]
    print("eventos totales en el Event List:", r["total"], "| de origen:", len(ev),
          "| sim_time actual:", r["now"])
    tiempos = sorted({e[1] for e in ev})
    tipos_t = {type(e[1]).__name__ for e in ev}
    print("tipo de dato de sim_time:", tipos_t, "| rango:", tiempos[0], "-", tiempos[-1])
    difs = sorted({b - a for a, b in zip(tiempos, tiempos[1:]) if b - a > 0})
    print("menor diferencia distinta de cero entre eventos (unidades de sim_time):", difs[:5])
    print("eventos de origen por tipo:",
          dict(collections.Counter(TIPOS.get(e[4], "tipo%s" % e[4]) for e in ev)))
    grupos = collections.defaultdict(list)
    for i, t, dev, port, tipo, dst, sent in ev:
        grupos[(TIPOS.get(tipo, "tipo%s" % tipo), dev, port or "")].append(t)
    print("\nintervalos entre emisiones consecutivas del mismo equipo y puerto:")
    for (tipo, dev, port), ts in sorted(grupos.items()):
        ts = sorted(ts)
        iv = [b - a for a, b in zip(ts, ts[1:])]
        if not iv:
            print("  %-5s %-4s %-22s n=1  t=%s" % (tipo, dev, port, ts[0]))
            continue
        print("  %-5s %-4s %-22s n=%-3d min=%-6s mediana=%-6s max=%-6s primeros=%s"
              % (tipo, dev, port, len(ts), min(iv), sorted(iv)[len(iv) // 2], max(iv), iv[:6]))


if __name__ == "__main__":
    main(sys.argv[1])
