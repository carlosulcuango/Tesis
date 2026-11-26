"""D-06, decisión 5 (26/11/2026): el conformado linux-htb de OVS en los enlaces entre switches limita a la tasa fijada.

Uso (desde Desarrollo/, con el campus en marcha):  python3 scripts/prueba_conformado_ovs.py <salida> [--k 1000]
Aplica el conformado completo (conformado.py), mide con iperf3 (30 s; UDP al 120 % de la tasa y TCP) a través de
    AA2 eth0 → D1A-SW (1 Mbit/s):      H20 → D1A-R 10.10.20.2
    D1A-SW eth5 → AA2 (1 Mbit/s):      D1A-R 10.10.20.2 → H20 (iperf3 -R)
    AA1 po1 → D1A-SW po2 (bond, 2 Mbit/s):  H10 → D1A-R 10.10.10.2
registra los descartes de la pfifo de cada cola antes y después de cada prueba, y retira el conformado.
"""
import json
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import arranque_por_etapas as a  # noqa: E402
import conformado as conf  # noqa: E402
import prueba_capacidad as pc  # noqa: E402
from run_escenario import cpu  # noqa: E402

salida = os.path.abspath(sys.argv[1])
k = int(sys.argv[sys.argv.index("--k") + 1]) if "--k" in sys.argv else 1000
for d in ("iperf3", "top"):
    os.makedirs(os.path.join(salida, d), exist_ok=True)
pid = a.proyecto()
res = {"k": k, "aplicacion": conf.aplicar(pid, k, 100), "pruebas": []}
json.dump(res["aplicacion"], open(os.path.join(salida, "conformado-aplicar.json"), "w"), indent=1, ensure_ascii=False)
if not res["aplicacion"]["ok"]:
    conf.retirar(pid, k, 100)
    raise SystemExit("conformado no aplicado correctamente")
CASOS = [("AA2-eth0", ("AA2", "eth0"), "H20", "D1A-R", "10.10.20.2", []),
         ("D1A-SW-eth5", ("D1A-SW", "eth5"), "H20", "D1A-R", "10.10.20.2", ["-R"]),
         ("AA1-po1", ("AA1", "po1"), "H10", "D1A-R", "10.10.10.2", [])]
f_cpu = open(os.path.join(salida, "cpu.log"), "w")
import subprocess  # noqa: E402
vm = subprocess.Popen(["vmstat", "-n", "-t", "1"], stdout=f_cpu)
try:
    for nombre, (nodo, ifc), cli, srv, ip, extra in CASOS:
        e = next(x for x in conf.enlaces(k, 100) if (x["nodo"], x["interfaz"]) == (nodo, ifc))
        tasa = e["tasa_bit_s"]
        s = pc.Servidor(pid, srv, ip)
        try:
            for tipo in ("udp", "tcp"):
                antes = conf.leer_extremo(pid, e)["pfifo"]
                x = pc.prueba(pid, salida, "%s_%s" % (nombre, tipo), cli, ip, udp=(tipo == "udp"),
                              tasa=round(1.2 * tasa / 1e6, 3) if tipo == "udp" else None, extra=extra)
                despues = conf.leer_extremo(pid, e)["pfifo"]
                x.update({"cola": "%s %s" % (nodo, ifc), "tasa_bit_s": tasa, "limite_paq": e["limite_paq"],
                          "descartes_pfifo": despues["descartes"] - antes["descartes"],
                          "enviados_pfifo": despues["enviados_paq"] - antes["enviados_paq"]})
                res["pruebas"].append(x)
        finally:
            s.parar()
finally:
    vm.kill()
    f_cpu.close()
    res["retirada"] = conf.retirar(pid, k, 100)
for x in res["pruebas"]:
    x["cpu"] = cpu(os.path.join(salida, "cpu.log"), {"p": x.pop("_ventana")})["p"]
    r = x["resultado"]
    # tramas Ethernet: carga útil + cabeceras UDP/IP/Ethernet (42 B) o TCP/IP/Ethernet con opciones (66 B)
    x["mbit_s_en_tramas"] = round(r["mbit_s_recibido"] * (1448 + (42 if "perdida_%" in r else 66)) / 1448, 3)
json.dump(res, open(os.path.join(salida, "resultado.json"), "w"), indent=1, ensure_ascii=False)
for x in res["pruebas"]:
    print(x["prueba"], x["cola"], "tasa", x["tasa_bit_s"], "| recibido", x["resultado"].get("mbit_s_recibido"),
          "Mbit/s (tramas %s)" % x["mbit_s_en_tramas"], "| pérdida", x["resultado"].get("perdida_%"),
          "| retx", x["resultado"].get("retransmisiones"), "| descartes pfifo", x["descartes_pfifo"],
          "| CPU máx", x["cpu"]["max_%"])
print("retirado:", res["retirada"]["ok"])
