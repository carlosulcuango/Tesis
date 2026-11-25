"""Periodo real de las LACPDU en capturas pcap de GNS3 (DV‑08). Solo biblioteca estándar.

Para cada sentido (MAC de origen) da el intervalo entre LACPDU consecutivas (media, mínimo y máximo, en ms)
y los bits LACP_Timeout del actor y del socio (1 = timeout corto: el socio pide la tasa rápida de 1 s).
Una LACPDU es una trama Slow Protocols (ethertype 0x8809) con subtipo 1 (IEEE 802.1AX).
Uso:  python3 -I analysis/lacp_periodo.py <captura.pcap> [<captura.pcap> ...]
"""
import collections
import json
import struct
import sys


def leer_pcap(ruta):
    with open(ruta, "rb") as f:
        d = f.read()
    if len(d) < 24:
        return []
    magic = struct.unpack("<I", d[:4])[0]
    e = "<" if magic in (0xa1b2c3d4, 0xa1b23c4d) else ">"
    nano = magic in (0xa1b23c4d, 0x4d3cb2a1)
    pos, out = 24, []
    while pos + 16 <= len(d):
        s, us, incl, _ = struct.unpack(e + "IIII", d[pos:pos + 16])
        pos += 16
        out.append((s + us / (1e9 if nano else 1e6), d[pos:pos + incl]))
        pos += incl
    return out


def lacpdus(fr):
    """[(t, mac_origen, estado_actor, estado_socio, mac_sistema_actor)] de las LACPDU de una captura."""
    out = []
    for t, b in fr:
        if len(b) >= 60 and b[12:14] == b"\x88\x09" and b[14] == 0x01:
            # 14 subtipo · 15 versión · 16 TLV actor (tipo 1, long. 20): 18 prioridad, 20-25 MAC sistema, ...,
            # 32 estado actor · 36 TLV socio (tipo 2, long. 20): 52 estado socio
            out.append((t, b[6:12].hex(":"), b[32], b[52], b[20:26].hex(":")))
    return out


def resumen(ruta):
    por_origen = collections.defaultdict(list)
    for t, src, ea, es, sysmac in lacpdus(leer_pcap(ruta)):
        por_origen[src].append((t, ea, es, sysmac))
    res = {}
    for src, xs in sorted(por_origen.items()):
        ts = [x[0] for x in xs]
        iv = [(b - a) * 1000 for a, b in zip(ts, ts[1:])]
        res[src] = {
            "lacpdu": len(xs),
            "sistema_actor": xs[0][3],
            "intervalo_ms": ({"media": round(sum(iv) / len(iv), 1), "min": round(min(iv), 1), "max": round(max(iv), 1)}
                             if iv else None),
            "actor_timeout_corto": sorted({bool(x[1] & 0x02) for x in xs}),
            "socio_timeout_corto": sorted({bool(x[2] & 0x02) for x in xs}),
            "actor_activo": sorted({bool(x[1] & 0x01) for x in xs}),
            "actor_sincronizado": sorted({bool(x[1] & 0x08) for x in xs}),
        }
    return res


if __name__ == "__main__":
    print(json.dumps({r: resumen(r) for r in sys.argv[1:]}, indent=1))
