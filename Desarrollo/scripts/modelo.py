"""Definición única del modelo GNS3 de referencia (SPEC §4.1–§4.4, §5.2).

Routers con FRRouting en Docker (decisión del 24/11/2026), conmutación con
Open vSwitch en Docker y hosts/servidores con la imagen campus-host.
De aquí salen la topología GNS3 (construir.py) y los archivos de configs/
(generar_configs.py). Lo marcado «ELECCIÓN» no lo fija el SPEC y está
pendiente de revisión (ver gns3/divergencias-pendientes.md).
"""

TEMPLATES = {"frr": "FRR 10.7.1", "ovs": "campus-ovs 1.0", "host": "campus-host 1.0"}  # OVS: D-15

# --- VLAN (§4.2) -----------------------------------------------------------
VLAN_A = [10, 20, 30, 40]
VLAN_B = [100]
VLAN_GESTION = 99
VLAN_NATIVA = 999
SUBRED = {10: ("10.10.10", 24), 20: ("10.10.20", 24), 30: ("10.10.30", 23),
          40: ("10.10.40", 24), 100: ("10.20.100", 24)}
TRONCAL = {"A": VLAN_A + [VLAN_GESTION, VLAN_NATIVA], "B": VLAN_B + [VLAN_GESTION, VLAN_NATIVA]}

# --- Routers (§4.3) --------------------------------------------------------
LOOPBACK = {"C1": "10.0.0.1", "C2": "10.0.0.2", "D1A-R": "10.0.0.11",
            "D2A-R": "10.0.0.12", "D1B-R": "10.0.0.21", "D2B-R": "10.0.0.22"}
# Enlaces P2P en el orden de §4.3. D-09 (usuario, 24/11/2026): /30 en ambos modelos,
# porque PT 9.0.1 rechaza /31 (V-03). Enlace n (desde 0) -> 10.255.0.4n/30; .4n+1 en el
# primer equipo del par y .4n+2 en el segundo.
P2P = [("C1", 0, "C2", 0),
       ("C1", 1, "D1A-R", 1), ("C1", 2, "D2A-R", 1), ("C1", 3, "D1B-R", 1), ("C1", 4, "D2B-R", 1),
       ("C2", 1, "D1A-R", 2), ("C2", 2, "D2A-R", 2), ("C2", 3, "D1B-R", 2), ("C2", 4, "D2B-R", 2)]
P2P_PREFIJO = 30
# Distribución: eth0 = troncal 802.1Q interno hacia Dx-SW. D1 = .2, D2 = .3 (§4.2)
DIST_R = {"D1A-R": ("A", 2), "D2A-R": ("A", 3), "D1B-R": ("B", 2), "D2B-R": ("B", 3)}
# FHRP en GNS3 (D-03, usuario 25/11/2026): VRRPv3 con vrrpd de FRRouting. IP virtual .1 en cada VLAN,
# D1x prioridad 110 (maestro), D2x 100, preempt activado, anuncio cada 1000 ms (SPEC §4.4, P0 y P1).
# ELECCIÓN: VRID = número de VLAN; MAC virtual 00:00:5e:00:01:<VRID> (RFC 9568).
VRRP_ANUNCIO_MS = 1000
VRRP_PRIORIDAD = {2: 110, 3: 100}   # por el .2 / .3 del router en DIST_R
VRRP_VIP_HOST = 1

# --- Switches OVS ----------------------------------------------------------
# Puertos: ("acceso", vlan) | ("troncal", bloque) | ("bond", nombre, [miembros], bloque)
RSTP_PRIORIDAD = {"D1A-SW": 4096, "D2A-SW": 8192, "D1B-SW": 4096, "D2B-SW": 8192}  # §4.4
# D-15 (usuario, 25/11/2026): costes RSTP explícitos, iguales a los que Packet Tracer muestra en V-03
# (Port-channel de 2 Gi = 3, GigabitEthernet = 4), para que el agregado gane a un enlace suelto.
COSTE_RSTP = {"bond": 3, "troncal": 4}
# Bordes RSTP (usuario, 25/11/2026; data/raw/gns3/rafaga-aa1/): con el auto-edge por defecto de OVS, un puerto que
# deja de recibir BPDU (enlace suspendido en GNS3, sin pérdida de portadora) pasa a edge Forwarding y al restaurar
# el enlace se forma un bucle transitorio. Por eso:
#  - puertos entre switches (bonds y troncales): rstp-port-auto-edge=false (como los Catalyst de PT, sin portfast);
#  - troncal interno Dx-SW -> Dx-R: rstp-port-admin-edge=true (el router FRR no es un bridge);
#  - puertos de host: rstp-port-admin-edge=true (sin cambios).
RSTP_AUTO_EDGE_ENTRE_SWITCHES = False
# Bonds: 802.3ad del núcleo (campus-ovs: campus-bonds.sh), no bonds de OVS (no entran en RSTP).
SWITCHES = {
    "D1A-SW": {"bloque": "A", "troncales": [0, 5, 6], "bonds": {"po1": [1, 2], "po2": [3, 4]}, "acceso": {}},
    "D2A-SW": {"bloque": "A", "troncales": [0, 3, 4, 5], "bonds": {"po1": [1, 2]}, "acceso": {}},
    "D1B-SW": {"bloque": "B", "troncales": [0, 3], "bonds": {"po1": [1, 2]}, "acceso": {}},
    "D2B-SW": {"bloque": "B", "troncales": [0, 3], "bonds": {"po1": [1, 2]}, "acceso": {}},
    "AA1": {"bloque": "A", "troncales": [2], "bonds": {"po1": [0, 1]}, "acceso": {3: 10, 4: 40}},
    "AA2": {"bloque": "A", "troncales": [0, 1], "bonds": {}, "acceso": {2: 20}},
    "AA3": {"bloque": "A", "troncales": [0, 1], "bonds": {}, "acceso": {2: 30}},
    "AB1": {"bloque": "B", "troncales": [0, 1], "bonds": {}, "acceso": {2: 100, 3: 100}},
}

# --- Hosts y servidores ----------------------------------------------------
# ELECCIÓN: 4 hosts (uno por VLAN de usuarios, mínimo del rango 4–8 de §5.3)
# y 2 servidores; dirección .11/.12 de cada subred; gateway = IP virtual .1.
HOSTS = {"H10": (10, 11), "H20": (20, 11), "H30": (30, 11), "H40": (40, 11),
         "SRV1": (100, 11), "SRV2": (100, 12)}

# --- Enlaces L2 (nodo, adaptador, nodo, adaptador) --------------------------
L2 = [("D1A-R", 0, "D1A-SW", 0), ("D2A-R", 0, "D2A-SW", 0),
      ("D1B-R", 0, "D1B-SW", 0), ("D2B-R", 0, "D2B-SW", 0),
      ("D1A-SW", 1, "D2A-SW", 1), ("D1A-SW", 2, "D2A-SW", 2),   # Po LACP bloque A
      ("D1B-SW", 1, "D2B-SW", 1), ("D1B-SW", 2, "D2B-SW", 2),   # Po LACP bloque B
      ("D1A-SW", 3, "AA1", 0), ("D1A-SW", 4, "AA1", 1),         # AA1: LACP 2 miembros a D1A
      ("D2A-SW", 3, "AA1", 2),
      ("D1A-SW", 5, "AA2", 0), ("D2A-SW", 4, "AA2", 1),
      ("D1A-SW", 6, "AA3", 0), ("D2A-SW", 5, "AA3", 1),
      ("D1B-SW", 3, "AB1", 0), ("D2B-SW", 3, "AB1", 1),
      ("AA1", 3, "H10", 0), ("AA1", 4, "H40", 0), ("AA2", 2, "H20", 0), ("AA3", 2, "H30", 0),
      ("AB1", 2, "SRV1", 0), ("AB1", 3, "SRV2", 0)]

# --- Posiciones en el lienzo de GNS3 -----------------------------------------
# Disposición (30/11/2026): la de diagramas/topologia-referencia.png, que es la del modelo PT. Núcleo arriba,
# distribución (Dx-R encima de su Dx-SW) en el medio, accesos debajo y hosts y servidores al pie.
POS = {"C1": (-155, -235), "C2": (180, -235),
       "D1A-R": (-300, -135), "D2A-R": (-105, -135), "D1B-R": (105, -135), "D2B-R": (300, -135),
       "D1A-SW": (-300, -55), "D2A-SW": (-105, -55), "D1B-SW": (105, -55), "D2B-SW": (300, -55),
       "AA1": (-325, 55), "AA2": (-200, 55), "AA3": (-75, 55), "AB1": (200, 55),
       "H10": (-370, 155), "H40": (-280, 155), "H20": (-200, 155), "H30": (-75, 155),
       "SRV1": (155, 155), "SRV2": (245, 155)}


def tipo(nodo):
    if nodo in LOOPBACK:
        return "frr"
    if nodo in SWITCHES:
        return "ovs"
    return "host"


def p2p_direcciones():
    """Devuelve {(nodo, adaptador): "a.b.c.d/prefijo"}."""
    out = {}
    for i, (a, ia, b, ib) in enumerate(P2P):
        base = 2 * i if P2P_PREFIJO == 31 else 4 * i
        off = 0 if P2P_PREFIJO == 31 else 1
        out[(a, ia)] = "10.255.0.%d/%d" % (base + off, P2P_PREFIJO)
        out[(b, ib)] = "10.255.0.%d/%d" % (base + off + 1, P2P_PREFIJO)
    return out


ENLACES = [(a, ia, b, ib) for a, ia, b, ib in P2P] + L2
