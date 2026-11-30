"""Validación del criterio de bucle de las etapas de reconexión con un bucle real y controlado (26/11/2026).

Uso (desde Desarrollo/, con el campus en marcha y verificado):  python3 scripts/prueba_bucle_controlado.py <salida>
Con el conformado k = 1:1000 aplicado (limita la intensidad: 1 Mbit/s en D1A-SW eth6 y D2A-SW eth5), eth0 y eth1 de
AA3 salen de OVS y se unen con un puente del núcleo sin STP (AA3 hace de concentrador): se cierra el anillo
D1A-SW → AA3 → D2A-SW → Po → D1A-SW, por donde circulan las tramas de difusión (ARP, VRRP). Primer intento
(26/11/2026): desactivar RSTP en el OVS de AA3 no crea el bucle, porque el OVS (datapath netdev) deja de reenviar
del todo (los contadores tx de eth0/eth1/eth2 no se mueven). Segundo: el puente del núcleo sin STP reenvía los BPDU
y RSTP bloquea el anillo (pico de 522 tramas/s durante 0,5 s). Tercero (este): además se descartan los BPDU a la
entrada de eth0/eth1 de AA3 (tc flower), como un conmutador no gestionado que filtra BPDU.
El vigía de etapa (restauracion.Vigia con UMBRAL_BUCLE_ETAPA y MEDIA_MOVIL_ETAPA_S: media móvil de 3 s > 500
tramas/s en un puerto; el 26/11 era «> 500 tramas/s sostenidas 3 s», que no detectó el bucle) vigila desde 5 s antes. Corte del bucle: en cuanto el vigía lo detecta, a los MAX_S segundos o si un puerto supera
CORTE_TRAMAS_S, se vuelve a activar RSTP en AA3; si a los 10 s sigue habiendo más de 500 tramas/s, se suspenden los
enlaces de AA3 y se reconectan con evento de portadora. Al final se retira el conformado.
--r13 (30/11/2026): valida el vigía de la recuperación (R-13) en vez del de etapa: base por puerto medida 10 s antes
(máximo por puerto, como run_escenario.py) y bucle si la media móvil de 3 s supera la base en más de UMBRAL_BUCLE (200).
"""
import json
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import arranque_por_etapas as a  # noqa: E402
import conformado as conf  # noqa: E402
import restauracion as rst  # noqa: E402

MAX_S, CORTE_TRAMAS_S = 10, 4000
salida = os.path.abspath(sys.argv[1])
R13 = "--r13" in sys.argv
os.makedirs(salida, exist_ok=True)
pid = a.proyecto()
V = type("V", (), {"pid": pid})()
res = {"criterio": ({"vigia": "R-13 (recuperación)", "umbral_sobre_base_tramas_s": rst.UMBRAL_BUCLE,
                     "media_movil_s": rst.MEDIA_MOVIL_RECUPERACION_S} if R13 else
                    {"vigia": "etapa", "umbral_tramas_s": rst.UMBRAL_BUCLE_ETAPA, "media_movil_s": rst.MEDIA_MOVIL_ETAPA_S}),
       "conformado": conf.aplicar(pid, 1000, 100)["ok"], "eventos": []}


def ev(texto, t0=None):
    t = time.time()
    res["eventos"].append([round(t - (t0 or t), 2) if t0 else None, time.strftime("%H:%M:%S"), texto])
    print(texto, flush=True)


if R13:
    vb = rst.Vigia(lambda: a.Vigilante.rx(V), umbral=float("inf"))
    vb.start()
    time.sleep(10)
    vb.parar()
    res["base_tramas_s"] = {k: round(v, 1) for k, v in sorted(vb.maximos.items(), key=lambda kv: -kv[1])[:12]}
    vig = rst.Vigia(lambda: a.Vigilante.rx(V), base=vb.maximos, umbral=rst.UMBRAL_BUCLE,
                    media_movil_s=rst.MEDIA_MOVIL_RECUPERACION_S)
else:
    vig = rst.Vigia(lambda: a.Vigilante.rx(V), umbral=rst.UMBRAL_BUCLE_ETAPA, media_movil_s=rst.MEDIA_MOVIL_ETAPA_S)
vig.start()
try:
    time.sleep(5)
    t0 = time.time()
    sal = a.sh(pid, "AA3", "ip link add lb0 type bridge stp_state 0 && ip link set lb0 up && "
                           "ovs-vsctl del-port br0 eth0 -- del-port br0 eth1 && "
                           "ip link set eth0 master lb0 && ip link set eth1 master lb0 && "
                           # filtro de BPDU (como un conmutador no gestionado que no los reenvía): sin él, el puente
                           # del núcleo sin STP reenvía los BPDU y RSTP de D1A-SW/D2A-SW bloquea el anillo (2.º intento)
                           "for i in eth0 eth1; do tc qdisc add dev $i ingress && tc filter add dev $i ingress "
                           "protocol all flower dst_mac 01:80:c2:00:00:00 action drop; done && bridge link show")
    res["t_inyeccion"] = t0
    ev("AA3: eth0 y eth1 en un puente del núcleo sin STP (%s)" % " ".join(sal.split())[:150], t0)
    motivo = "tiempo máximo"
    while time.time() - t0 < MAX_S:
        time.sleep(0.25)
        if vig.bucle:
            motivo = "detectado por el vigía"
            break
        if vig.muestras and vig.muestras[-1][1] > CORTE_TRAMAS_S:
            motivo = "corte de seguridad (%d tramas/s)" % vig.muestras[-1][1]
            break
    t_corte = time.time()
    a.sh(pid, "AA3", "ip link set eth0 nomaster; ip link set eth1 nomaster; ip link del lb0; "
                     "tc qdisc del dev eth0 ingress; tc qdisc del dev eth1 ingress; true")
    res["t_corte"], res["motivo_corte"] = t_corte, motivo
    ev("bucle cortado: eth0 y eth1 fuera del puente (%s)" % motivo, t0)
    a.aplicar_ovs(pid, "AA3")            # configs/ovs/AA3.sh: vuelve a crear los puertos de br0 con su RSTP
    a.verificar_cfg(pid, "AA3")
    ev("AA3 reconfigurado con configs/ovs/AA3.sh y verificado", t0)
    time.sleep(10)
    if vig.muestras and vig.muestras[-1][1] > rst.UMBRAL_BUCLE_ETAPA:
        lks = [lk for lk in a.L2_SW if "AA3" in (lk[0], lk[2])]
        for lk in lks:
            a.suspender(pid, lk, True)
        res["reconexion_aa3"] = a.reconectar(pid, lks)
        ev("bucle persistente: enlaces de AA3 suspendidos y reconectados con evento de portadora", t0)
    time.sleep(5)
finally:
    r = vig.parar()
    res["retirada_conformado"] = conf.retirar(pid, 1000, 100)["ok"]
t0 = res["t_inyeccion"]
res["vigia"] = {k: r[k] for k in ("bucle_detectado", "primer_exceso", "pico", "mayor_tramo_s", "tramos_sobre_umbral",
                                "media_movil_max", "media_movil_max_por_puerto", "exceso_media_movil_max")}
if r["media_movil_max"]:
    res["vigia"]["media_movil_max"]["t_respecto_inyeccion_s"] = round(r["media_movil_max"]["t"] - t0, 2)
if r["primer_exceso"]:
    res["deteccion_tras_inyeccion_s"] = round(r["primer_exceso"]["t"] - t0, 2)
res["vigia"]["tramos_sobre_umbral"] = [dict(x, inicio_respecto_inyeccion_s=round(x["inicio"] - t0, 2))
                                       for x in r["tramos_sobre_umbral"]]
res["pico_respecto_inyeccion_s"] = round(r["pico"][0] - t0, 2) if r["pico"] else None
res["muestras"] = [[round(t - t0, 2), tr, p] for t, tr, p in vig.muestras]
res["medias_moviles"] = [[round(t - t0, 2), tr, p] for t, tr, p in vig.medias]
json.dump(res, open(os.path.join(salida, "resultado.json"), "w"), indent=1, ensure_ascii=False)
print(json.dumps({k: res.get(k) for k in ("motivo_corte", "deteccion_tras_inyeccion_s", "pico_respecto_inyeccion_s")},
                 ensure_ascii=False), "| media móvil máx.", res["vigia"]["media_movil_max"])
print("pico", r["pico"], "| tramos > 500:", [(x["puerto"], x["inicio_respecto_inyeccion_s"], x["duracion_s"],
                                              x["pico_tramas_s"]) for x in res["vigia"]["tramos_sobre_umbral"]][:8])
