"""Crea el proyecto GNS3 «campus-referencia» desde modelo.py y aplica configs/.

Uso (desde Desarrollo/):
  python3 scripts/construir.py crear     # proyecto, nodos y enlaces (no los arranca)
  python3 scripts/construir.py arrancar  # inicia todos los nodos
  python3 scripts/construir.py aplicar   # copia configs/ a los nodos y reinicia routers y hosts
  python3 scripts/construir.py detener
  python3 scripts/construir.py reiniciar NODO...   # stop + start
Aislamiento (§5.4): solo usa las plantillas FRR, OVS y campus-host. Nunca crea nodos Cloud ni NAT.
"""
import os
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import modelo as m  # noqa: E402
from gns3api import GNS3  # noqa: E402

PROYECTO = "campus-referencia"
CONFIGS = os.path.join(AQUI, "..", "configs")
g = GNS3()


def proyecto(crear=False):
    for p in g.get("/projects"):
        if p["name"] == PROYECTO:
            if p["status"] != "opened":
                g.post("/projects/%s/open" % p["project_id"])
            return p["project_id"]
    if not crear:
        sys.exit("No existe el proyecto %s" % PROYECTO)
    return g.post("/projects", {"name": PROYECTO, "auto_close": False})["project_id"]


def nodos(pid):
    return {n["name"]: n for n in g.get("/projects/%s/nodes" % pid)}


def crear():
    pid = proyecto(crear=True)
    tpl = {t["name"]: t["template_id"] for t in g.get("/templates")}
    tipos = {t["template_type"] for t in g.get("/templates") if t["name"] in m.TEMPLATES.values()}
    assert tipos == {"docker"}, tipos
    actuales = nodos(pid)
    for nombre, (x, y) in m.POS.items():
        if nombre in actuales:
            continue
        n = g.post("/projects/%s/templates/%s" % (pid, tpl[m.TEMPLATES[m.tipo(nombre)]]),
                   {"x": x, "y": y, "compute_id": "local"})
        g.put("/projects/%s/nodes/%s" % (pid, n["node_id"]), {"name": nombre})
        print("nodo", nombre)
    ids = {k: v["node_id"] for k, v in nodos(pid).items()}
    hechos = set()
    for l in g.get("/projects/%s/links" % pid):
        hechos.add(frozenset((e["node_id"], e["adapter_number"]) for e in l["nodes"]))
    for a, ia, b, ib in m.ENLACES:
        clave = frozenset(((ids[a], ia), (ids[b], ib)))
        if clave in hechos:
            continue
        g.post("/projects/%s/links" % pid, {"nodes": [
            {"node_id": ids[a], "adapter_number": ia, "port_number": 0},
            {"node_id": ids[b], "adapter_number": ib, "port_number": 0}]})
        print("enlace %s eth%d — %s eth%d" % (a, ia, b, ib))
    print("proyecto", pid, "nodos", len(ids), "enlaces", len(g.get("/projects/%s/links" % pid)))


def contenedor(pid, nombre):
    return "GNS3.%s.%s" % (nombre, pid)


def dexec(cont, cmd, entrada=None):
    r = subprocess.run(["docker", "exec", "-i", cont, "sh", "-c", cmd], input=entrada,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("%s: %s\n%s%s" % (cont, cmd, r.stdout, r.stderr))
    return r.stdout


def aplicar():
    pid = proyecto()
    ns = nodos(pid)
    for nombre in m.SWITCHES:
        # D-15: esperar a que ovsdb-server responda; si no, el script falla a medias (carrera del 25/11/2026).
        # Para arrancar el campus usar scripts/arranque_por_etapas.py, que además vigila tramas/s.
        for _ in range(60):
            if subprocess.run(["docker", "exec", contenedor(pid, nombre), "ovs-vsctl", "--timeout=2", "show"],
                              capture_output=True).returncode == 0:
                break
            time.sleep(1)
        with open(os.path.join(CONFIGS, "ovs", nombre + ".sh")) as f:
            dexec(contenedor(pid, nombre), "sh -s", f.read())
        print("ovs", nombre)
    reiniciar = []
    for nombre in m.LOOPBACK:
        c = contenedor(pid, nombre)
        for arch in ("daemons", "vtysh.conf", "frr.conf", "arranque.sh"):
            with open(os.path.join(CONFIGS, "frr", nombre, arch)) as f:
                dexec(c, "cat > /etc/frr/%s && chown frr:frr /etc/frr/%s" % (arch, arch), f.read())
        reiniciar.append(nombre)
        print("frr", nombre)
    for nombre in m.HOSTS:
        with open(os.path.join(CONFIGS, "hosts", nombre + ".interfaces")) as f:
            dexec(contenedor(pid, nombre), "cat > /etc/network/interfaces", f.read())
        reiniciar.append(nombre)
        print("host", nombre)
    reiniciar_nodos(pid, reiniciar)


def reiniciar_nodos(pid, nombres):
    # En GNS3 2.2.61, «reload» de un nodo Docker hace «docker restart» y no vuelve a
    # conectar las interfaces a uBridge: el contenedor queda sin eth*. Se usa stop + start.
    ns = nodos(pid)
    for nombre in nombres:
        nid = ns[nombre]["node_id"]
        g.post("/projects/%s/nodes/%s/stop" % (pid, nid), timeout=300)
        g.post("/projects/%s/nodes/%s/start" % (pid, nid), timeout=300)
    print("reiniciados (stop+start):", " ".join(nombres))


def main():
    acc = sys.argv[1] if len(sys.argv) > 1 else ""
    if acc == "crear":
        crear()
    elif acc in ("arrancar", "detener"):
        pid = proyecto()
        t0 = time.time()
        g.post("/projects/%s/nodes/%s" % (pid, "start" if acc == "arrancar" else "stop"), timeout=600)
        print(acc, "en %.1f s" % (time.time() - t0))
    elif acc == "aplicar":
        aplicar()
    elif acc == "reiniciar":
        reiniciar_nodos(proyecto(), sys.argv[2:])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
