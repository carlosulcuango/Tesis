"""Orquestación de un escenario GNS3 (SPEC §12.2). BORRADOR del 25/11/2026: E0, E2b, E2c y E3; perfiles P0 y P1.

Uso (desde Desarrollo/, con el campus arrancado por etapas):
    python3 scripts/run_escenario.py <Exx> <perfil> <método> <n> [--k K] [--fondo | --fondo-mbps X] [--monitor-l2] [--monitor-arp] [--dir-base D]
    ej.: python3 scripts/run_escenario.py E2b P0 F-P 2       ·  python3 scripts/run_escenario.py E0 P0 - 1
Sondas: fping -l -p 10 -t 1000 -D, un proceso por destino. H20 (referencia) en todos los escenarios y, además, el host
cuyo flujo atraviesa el elemento que falla. Antes de cada ejecución se comprueba con
ip route get <dst> from <src> en los routers del camino (y el puerto raíz del acceso en capa 2) que esa sonda cruza la
falla; se guarda en meta.json («cruce_de_la_falla») y, si no la cruza, se aborta.
E2c (27/11/2026): el par host→servidor se elige entre H10–H40 × SRV1/SRV2 para que la ida (D1A-R→C1) Y la vuelta
(C1→D1A-R) crucen la falla; si ningún par cumple, se rearranca el modelo (máx. 3 veces) y, si tampoco, se sigue con
vuelta_cruza = false. Los caminos de ida y vuelta de todas las sondas quedan en meta.json («caminos_sondas»).
Validez de la recuperación: recuperacion_valida = false si hay bucle (vigía) o si la CPU de la recuperación supera
el 85 % (R-04, motivo «CPU»). La CPU de la fase de falla se acepta y se registra.
    --monitor-l2: registra RSTP y tabla MAC cada 0,1 s (diagnóstico; añade carga, no usar en las campañas)
    --monitor-arp: registra cada 0,5 s en el router de esc["monitor_arp"] (E2c: D1A-R) el vecino ARP, los grupos de
        nexthops y el camino que elige el núcleo (diagnóstico; monitor-arp.json y meta.json «monitor_arp»)
V-02 (§10.2, scripts/v02_anclaje.py): en los escenarios con «v02» (E2c, E3) se activa en los routers vivos debug
ospf event, debug ospf nsm, debug ospf packet ls-update send y debug zebra rib (log en «debugging», ms) solo entre
justo antes de inyectar y el final de la ventana de falla; el log de la ventana queda en frr/<router>.log. Con él y
las capturas se calculan el anclaje (desfase captura − log del primer LSU tras t0, meta.json «anclaje») y T_det,
T_spf y T_fib por router (meta.json «v02», v02.json).
    --dir-base D: carpeta donde se crean los run-NN (por defecto data/raw/gns3/<Exx>/<perfil>-<método>)
Escenarios (§9.2) y métodos:
    E0  línea base, sin falla: 60 s de medición (pérdidas sueltas de fondo, RTT, estados). Método «-» (se acepta F-P
        y se ignora). Carpeta <perfil>-base.
    E1a saturación del uplink activo de AA2 (AA2 eth0 → D1A-SW): durante la ventana de 60 s, 1 flujo UDP al 120 % de la
        capacidad conformada y 2 flujos TCP de H20 a SRV1 (T-sat, §9.3; iperf3 --json-stream). Requiere --k. Carpeta
        <perfil>-carga-k<K>. meta.json «e1a»: goodput, cwnd y RTT TCP, pérdida UDP y descartes de la cola saturada.
    --k K: conformado del modelo a 1:K (scripts/conformado.py, cola de ~100 ms) antes de las ejecuciones; se retira
        al terminar. meta.json «conformado»: enlaces, contadores y descartes por cola en la ejecución.
    --fondo: T-fondo automático = 30 % del enlace más cargado (bajada a AB1, 1 Gbit/s/k; requiere --k), repartido
        entre H10, H20, H30 y H40 hacia SRV2 (iperf3 TCP pausado, -l 1448 --fq-rate). --fondo-mbps X: el total a mano.
        Provisional hasta tener G/k por host del Tema 1.
    E2b caída del uplink de acceso AA2↔D1A. F-P: ovs-ofctl mod-port br0 eth0 down en AA2. F-S: suspend link.
    E2c caída del P2P D1A↔C1. F-P: ip link set eth1 down en D1A-R. F-S: suspend link.
    E3  pérdida de D1A completo (D1A-R y D1A-SW). F-P: detener los dos nodos desde la API de GNS3, a la vez.
        Restauración: arranque por etapas de D1A (enlaces de D1A-SW suspendidos, configuración, verificación y
        reconexión con evento de portadora), como en arranque_por_etapas.py.
    F-S (E2b, E2c): suspend link (API GNS3) del enlace del escenario; se restaura con restauracion.py (evento de
        portadora en ambos extremos, switches y también routers, decisión del 26/11/2026; meta.json:
        restauracion.detalle.interfaces y tipo_extremo).
Perfiles (§4.4): P1 se aplica a los seis routers en paralelo antes de las ejecuciones (OSPF hello/dead 1/4 en las
interfaces P2P y timers throttle spf 0 50 1000) y, al terminar o si se aborta, el modelo vuelve a P0 (sin
temporizadores explícitos). VRRP (1 s, preempt), LACP (fast) y RSTP (hello 2 s) valen lo mismo en P0 y P1: no se
cambian, se leen. En cada ejecución, antes de inyectar y al final, se leen de vuelta todos los temporizadores en cada
nodo (show ip ospf interface, show ip ospf, show vrrp, /proc/net/bonding, ovs-appctl rstp/show) y van a meta.json
(«temporizadores»); si no coinciden con el perfil, se aborta. En E3 con P1, el router rearrancado carga configs/frr
(P0) y el perfil se le reaplica en cuanto vtysh responde.
Cada ejecución queda en data/raw/gns3/<Exx>/<perfil>-<método>/run-NN/ (§10.4):
    meta.json · fping-<destino>.log · cpu.log · capturas/*.pcap · estado-pre/ · estado-post/ · estado-recuperacion/
    temporizadores-pre/ · temporizadores-fin/
Capturas: tcpdump en el espacio de red del nodo (scripts/captura_ns.py, reloj del sistema), no uBridge (R-14). Se
captura en el extremo del enlace que NO recibe la inyección. t0_evidencia (§10.1) sale de una captura adicional solo
de entrada (tcpdump -Q in) en ese extremo: la última trama que entra es la última que cruzó el enlace desde el lado de
la falla.
Flujo (§12.2): 1 restaurar estado base · 2 verificar.py (si falla, abortar) · 3 capturas y sonda ·
4 tráfico de fondo · 5 esperar 10 s · 6 inyectar la falla y registrar t0 · 7 esperar 60 s · 8 estado posterior ·
9 restaurar y esperar ≥ 60 s a que verificar.py dé verde · 10 parar capturas y escribir meta.json (con la marca de
bucle de restauracion.py, EL-14). En E0 no hay pasos 6 ni 9: la ventana de 60 s empieza tras la espera del paso 5 y
al final se ejecuta verificar.py una vez.
Tiempos en meta.json: marcas en ms desde la época (reloj de la computadora, el mismo de capturas y fping -D) y
duraciones en ms. T_out es PRELIMINAR (cálculo directo sobre fping.log); el análisis definitivo va en analysis/.
"""
import json
import os
import re
import socket
import statistics
import subprocess
import sys
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import modelo as m  # noqa: E402
import restauracion as rst  # noqa: E402
import verificar  # noqa: E402
import arranque_por_etapas as a  # noqa: E402
import captura_ns  # noqa: E402
import monitor_l2  # noqa: E402
import monitor_arp  # noqa: E402
import v02_anclaje as v02  # noqa: E402
import conformado as conf  # noqa: E402

# --monitor-l2: RSTP y tabla MAC cada 0,1 s en esc["monitor_l2"] (diagnóstico, no forma parte del flujo §12.2)
MONITOR = {"activo": False, "obj": None, "res": None}
# --monitor-arp: vecino ARP, nexthops y camino elegido cada 0,5 s en esc["monitor_arp"] (diagnóstico del hallazgo de
# E2c P0 F-S, 26/11/2026)
MONITOR_ARP = {"activo": False, "obj": None, "res": None}
# T-fondo (§9.3, decisión del usuario del 26/11/2026): FONDO_FRACCION del enlace más cargado por el fondo, en total,
# repartido entre los hosts de usuario. Todos los flujos van al bloque B, así que el enlace más cargado es la bajada
# hacia AB1 (acceso-distribución, 1 Gbit/s/k). Servidor SRV2 (puertos 5300+): SRV1 recibe las sondas y la carga de E1a.
FONDO_FRACCION = 0.3
FONDO_HOSTS = ["H10", "H20", "H30", "H40"]
FONDO_SERVIDOR, FONDO_DESTINO = "SRV2", "10.20.100.12"
# --fondo-g: G_mod = G/k por host (SPEC §8.1). Versión 2 provisional del Tema 1 (17/12/2026; TCP individual por cable,
# 01–16/12/2026): G_down 108,1 y G_up 74,7 Mbit/s, con k = 1:1000 → subida 0,075 Mbit/s (host → SRV2) y bajada
# 0,108 Mbit/s (SRV2 → host, iperf3 -R), en cada host de usuario. Hasta el 16/12/2026: 0,09 y 0,13 (piloto del Tema 1)
FONDO_G = {"subida_mbit_s": 0.075, "bajada_mbit_s": 0.108}
FONDO_MODO = {"g": False}
# --k K: conformado del modelo con el factor de escala 1:K (conformado.py), aplicado antes de las ejecuciones y retirado
# al terminar (decisión del usuario del 26/11/2026: k = 1:1000 provisional, cola de ~100 ms)
CONFORMADO = {"k": None, "cola_ms": 100, "reg": None}
# V-02: routers con la depuración de FRR activa ahora mismo (para desactivarla también si la ejecución aborta)
DEBUG_FRR = {"estado": None}

RAIZ = os.path.join(AQUI, "..", "data", "raw", "gns3")
DESARROLLO = os.path.dirname(AQUI)
SONDA_MS = 10                    # T-sonda: fping -l -p 10 -D (§9.3)
# Decisión del usuario (25/11/2026): -t 1000. Con -l y sin -t, fping 5.5 espera solo el periodo -p (10 ms) y una
# respuesta más lenta cuenta como perdida (E0 run-01). El corte se sigue contando por sondas sin respuesta; las
# respuestas tardías quedan como RTT.
SONDA_TIMEOUT_MS = 1000
CPU_MAX_RECUPERACION = 85        # R-04: si la recuperación lo supera, recuperacion_valida = false (motivo «CPU»)
ESPERA_PRE_S, ESPERA_FALLA_S, RECUPERACION_MIN_S = 10, 60, 60
# Sondas (decisión del usuario, 25/11/2026): H20 es la referencia en todos los escenarios; además, cada escenario usa
# el host cuyo flujo atraviesa el elemento que falla. «cruza»: esa sonda se comprueba antes de cada ejecución (camino
# con ip route get … from <origen> y, en capa 2, el puerto raíz del acceso) y, si no cruza la falla, se aborta.
H20_REF = {"host": "H20", "destinos": ["10.20.100.11", "10.10.20.1"], "rol": "referencia"}   # SRV1 y gateway VLAN 20
SERVIDORES = {"10.20.100.11": "SRV1", "10.20.100.12": "SRV2"}
ROUTERS_A = ["D1A-R", "D2A-R"]
NUCLEO = ["C1", "C2"]

# Escenarios implementados. «tipo» fija cómo se inyecta y se restaura la falla. «capturas»: (nodo, interfaz,
# etiqueta), siempre en el extremo no inyectado. «evidencia»: (nodo, interfaz) del extremo no inyectado del enlace que
# falla; ahí se captura además solo la entrada para t0_evidencia.
ESCENARIOS = {
    "E0": {
        "descripcion": "Línea base sin falla: 60 s de medición (pérdidas sueltas de fondo, RTT, estados)",
        "tipo": "base", "metodos": {"-"}, "sondas": [H20_REF],
        "capturas": [("D1A-SW", "eth5", "D1A-SW5-AA20"), ("D1A-SW", "eth1", "D1A-SW1-D2A-SW1")],
        "estado": ["AA2", "D1A-SW", "D2A-SW"], "routers": ROUTERS_A + NUCLEO,
    },
    "E1a": {
        # §9.2 y §9.3 (T-sat): UDP al 120 % de la capacidad del uplink activo de AA2 + 2 flujos TCP concurrentes, de
        # H20 (el host de AA2) hacia SRV1. Requiere --k: la capacidad sale del conformado. ELECCIÓN: los tres flujos
        # van a SRV1 (puertos 5201-5203) y duran la ventana de 60 s; la sonda H20 mide el RTT bajo carga.
        "descripcion": "Saturación del uplink activo de AA2 (AA2 eth0 → D1A-SW): UDP al 120 % y 2 flujos TCP",
        "tipo": "saturacion", "metodos": {"-"},
        "sondas": [dict(H20_REF, cruza={"capa2": True})],
        "enlace": ("D1A-SW", 5, "AA2", 0), "saturado": ("AA2", "eth0"),
        "carga": {"cliente": "H20", "servidor": "SRV1", "destino": "10.20.100.11", "udp_factor": 1.2, "tcp_flujos": 2},
        "capturas": [("D1A-SW", "eth5", "D1A-SW5-AA20"), ("AA2", "eth0", "AA2-0-D1A-SW5")],
        "estado": ["AA2", "D1A-SW", "D2A-SW"], "routers": ROUTERS_A,
    },
    "E4a": {
        # §9.2: la raíz RSTP pasa a D2A-SW por prioridad y el maestro VRRP sigue en D1A-R. Camino esperado de H20
        # hacia su puerta de enlace: AA2 → D2A-SW → Po D2A-SW–D1A-SW → D1A-SW → D1A-R. Antes de inyectar, la sonda
        # debe ir por el uplink preferido (AA2 eth0 → D1A-SW).
        # Restauración, opción b (decisión del usuario, 26/11/2026): primero D1A-SW a una prioridad mejor que la de
        # D2A-SW, luego D2A-SW a 8192 y al final D1A-SW a su prioridad base. Devolver la raíz empeorando su
        # prioridad (run-01, D2A-SW 0 → 8192 siendo raíz) produjo un conteo a infinito de RSTP y un bucle.
        # ELECCIÓN: inyección con D2A-SW a 4096 (empata con D1A-SW y gana por MAC: 96:f2:f0:fc:e8:4d <
        # f2:ef:36:93:03:42), para que D1A-SW pueda ponerse por delante con 0. Con D2A-SW a 0 (run-01) no hay
        # prioridad mejor y el desempate por MAC favorece a D2A-SW.
        "descripcion": "Desalineación raíz/FHRP: raíz RSTP en D2A-SW (prioridad 0), maestro VRRP en D1A-R",
        "tipo": "raiz", "metodos": {"F-P"},
        "sondas": [dict(H20_REF, cruza={"capa2": True})],
        "enlace": ("D1A-SW", 5, "AA2", 0), "nueva_raiz": ("D2A-SW", 4096),
        # Decisión del usuario (26/11/2026, 2.ª): la recuperación de E4a no se analiza (conteo a infinito de RSTP en
        # OVS al devolver la raíz, también con la opción b). Para volver al estado base: prioridades base y
        # reconexión por etapas con evento de portadora de todos los enlaces entre switches (como
        # arranque_por_etapas.py); después, la verificación de siempre.
        "restauracion_por_etapas": True, "recuperacion_analizada": False,
        "motivo_recuperacion_no_analizada": "conteo a infinito RSTP en OVS",
        "instantaneas": {"po": [("D1A-SW", "po1"), ("D2A-SW", "po1")], "accesos": ["AA1", "AA2", "AA3"],
                         "fdb": ["AA2", "D2A-SW", "D1A-SW"],
                         "macs": {"00:00:5e:00:01:14": "VMAC-VRRP-20", "H20": None}},
        "capturas": [("AA2", "eth0", "AA2-0-D1A-SW5"), ("AA2", "eth1", "AA2-1-D2A-SW4"),
                     ("D1A-SW", "eth1", "D1A-SW1-D2A-SW1"), ("D1A-SW", "eth2", "D1A-SW2-D2A-SW2")],
        "estado": ["AA1", "AA2", "AA3", "D1A-SW", "D2A-SW"], "routers": ROUTERS_A,
        # --monitor-l2: los tres switches del camino de H20 (cada uno añade un bucle de 10 lecturas/s)
        "monitor_l2": {"switches": ["AA2", "D1A-SW", "D2A-SW"],
                       "macs": [("H20", "eth0"), ("SRV1", "eth0"), ("D1A-R", "eth0"), ("D2A-R", "eth0")],
                       "mac_fija": {"00:00:5e:00:01:14": "VMAC-VRRP-20"}},
    },
    "E2b": {
        # ELECCIÓN: la falla se inyecta en el extremo del acceso (AA2 eth0), que pierde la portadora; D1A-SW solo
        # puede detectarla por temporizadores (DV-07).
        "descripcion": "Caída de uplink de acceso AA2↔D1A (lado de capa 2)",
        "tipo": "puerto_ovs", "metodos": {"F-P", "F-S"},
        "sondas": [dict(H20_REF, cruza={"capa2": True})],     # H20 está detrás de AA2: su raíz va por el uplink
        "enlace": ("D1A-SW", 5, "AA2", 0), "extremo": ("AA2", "eth0"), "evidencia": ("D1A-SW", "eth5"),
        # uplink, alternativo y los dos miembros del Po D1A–D2A
        "capturas": [("D1A-SW", "eth5", "D1A-SW5-AA20"), ("D2A-SW", "eth4", "D2A-SW4-AA21"),
                     ("D1A-SW", "eth1", "D1A-SW1-D2A-SW1"), ("D1A-SW", "eth2", "D1A-SW2-D2A-SW2")],
        "estado": ["AA2", "D1A-SW", "D2A-SW"], "routers": ROUTERS_A,
        # diagnóstico del corte de la recuperación (--monitor-l2): switches y MAC que se registran cada 0,1 s
        "monitor_l2": {"switches": ["AA2", "D1A-SW", "D2A-SW"],
                       "macs": [("H20", "eth0"), ("SRV1", "eth0"), ("D1A-R", "eth0"), ("D2A-R", "eth0")],
                       "mac_fija": {"00:00:5e:00:01:14": "VMAC-VRRP-20"}},
    },
    "E2c": {
        # ELECCIÓN (usuario, 25/11/2026): ip link set down en D1A; C1 solo lo detecta por OSPF (DV-07).
        "descripcion": "Caída del enlace L3 de distribución D1A↔C1 (lado de capa 3)",
        "tipo": "interfaz_frr", "metodos": {"F-P", "F-S"},
        # H20→SRV1 va por C2 (hash ECMP de capa 3); H10→SRV1 sale por D1A↔C1 (prueba del 25/11/2026)
        # «candidatos» (26/11/2026): el ECMP de D1A-R depende del orden de los miembros del grupo de nexthops, que
        # cambia con el orden en que suben las adyacencias en cada arranque (62/63 con C1 primero; 60/64 con C2
        # primero): H10→SRV1 deja de cruzar D1A-R↔C1 en algunos arranques.
        # «pares» (decisión del usuario, 27/11/2026, opción a): la ida Y la vuelta cruzan D1A-R↔C1 (ida: ip route get
        # en D1A-R hacia C1; vuelta: en C1 hacia D1A-R; C1 tiene ECMP de vuelta hacia D1A y D2A, también en PT). Se
        # busca entre H10–H40 × SRV1, SRV2 (menos H20→SRV1, que es la sonda de referencia); si ningún par cruza en
        # los dos sentidos, se rearranca el modelo y se vuelve a buscar, como máximo REARRANQUES_PAR_MAX veces; si
        # tampoco, se usa un par cuya ida cruce y la ejecución queda con vuelta_cruza = false.
        "sondas": [H20_REF, {"host": "H10", "destinos": ["10.20.100.11"], "rol": "cruza la falla",
                             "pares": [(h, d) for h in ("H10", "H20", "H30", "H40")
                                       for d in ("10.20.100.11", "10.20.100.12") if (h, d) != ("H20", "10.20.100.11")],
                             "cruza": {"p2p_ida": ("D1A-R", "C1"), "p2p_vuelta": ("C1", "D1A-R")}}],
        "enlace": ("C1", 1, "D1A-R", 1), "extremo": ("D1A-R", "eth1"), "evidencia": ("C1", "eth1"),
        # V-02: vecino al otro lado de la falla y prefijo cuya ruta cambia, por router (ida H10→SRV1 en D1A-R y
        # vuelta hacia la VLAN 10 en C1)
        "v02": {"D1A-R": ("10.0.0.1", "10.20.100.0/24"), "C1": ("10.0.0.11", "10.10.10.0/24")},
        "monitor_arp": {"router": "D1A-R", "vecino": "10.255.0.5", "dev": "eth1",
                        "flujo": ("10.20.100.11", "10.10.10.11", "eth0.10")},
        # P2P que falla y caminos alternativos por el núcleo (D1A-R↔C2, D2A-R↔C1, D2A-R↔C2)
        "capturas": [("C1", "eth1", "C1-1-D1A-R1"), ("C2", "eth1", "C2-1-D1A-R2"),
                     ("C1", "eth2", "C1-2-D2A-R1"), ("C2", "eth2", "C2-2-D2A-R2")],
        "estado": [], "routers": ROUTERS_A + NUCLEO,
    },
    "E3": {
        "descripcion": "Pérdida del nodo de distribución D1A completo (router y switch: raíz y maestro FHRP)",
        "tipo": "nodos", "metodos": {"F-P"},
        "sondas": [dict(H20_REF, cruza={"nodo_l3": "D1A-R", "capa2": True})],
        "nodos": ["D1A-R", "D1A-SW"], "evidencia": ("AA2", "eth0"),
        "v02": {"C1": ("10.0.0.11", "10.10.20.0/24"), "C2": ("10.0.0.11", "10.10.20.0/24")},
        # uplink de AA2 hacia D1A-SW (lado AA2), alternativo, Po desde D2A-SW y P2P D1A-R↔C1 desde C1
        "capturas": [("AA2", "eth0", "AA2-0-D1A-SW5"), ("AA2", "eth1", "AA2-1-D2A-SW4"),
                     ("D2A-SW", "eth1", "D2A-SW1-D1A-SW1"), ("D2A-SW", "eth2", "D2A-SW2-D1A-SW2"),
                     ("C1", "eth1", "C1-1-D1A-R1"),
                     # V-02: C2 hacia D2A-R (vivo), donde salen los LSU de C2 tras detectar la caída de D1A-R; sin ella
                     # el anclaje no tenía pares en E3 (26/11/2026)
                     ("C2", "eth2", "C2-2-D2A-R2")],
        "estado": ["AA2", "D1A-SW", "D2A-SW"], "routers": ROUTERS_A + NUCLEO,
    },
}
# --- perfiles de temporizadores (§4.4) -----------------------------------------------------------------------------
# Valores esperados de cada perfil. En P0 los temporizadores OSPF y el SPF throttle son «por defecto»: no se
# configuran (la lectura debe dar los valores por defecto de FRR 10.7.1: hello 10 s, dead 40 s, SPF 0/50/5000 ms).
# VRRP, LACP y RSTP valen lo mismo en P0 y P1 (§4.4): VRRP 1 s con preempt (vrrpd no tiene retardo de preempt: es
# inmediato, 0 s); LACP fast (bond del núcleo, fijado al crearlo en campus-bonds.sh); RSTP por defecto (hello 2 s; OVS
# 2.17 no expone el hello en other_config, así que no es configurable). Lo que no coincide y no se puede aplicar en
# caliente aborta la ejecución: no se aproxima (§4.4).
SPF_DEFECTO_FRR = [0, 50, 5000]
PERFILES_T = {
    "P0": {"ospf_hello_ms": 10000, "ospf_dead_s": 40, "spf_throttle_ms": None, "vrrp_anuncio_ms": m.VRRP_ANUNCIO_MS,
           "vrrp_preempt": True, "lacp_rate": "fast", "rstp_hello_s": 2},
    "P1": {"ospf_hello_ms": 1000, "ospf_dead_s": 4, "spf_throttle_ms": [0, 50, 1000], "vrrp_anuncio_ms": 1000,
           "vrrp_preempt": True, "lacp_rate": "fast", "rstp_hello_s": 2},
}
PERFILES = set(PERFILES_T)
# interfaces OSPF no pasivas (las P2P de §4.3): las únicas que forman adyacencias y llevan los temporizadores
IF_OSPF = {r: sorted("eth%d" % i for (n, i) in m.p2p_direcciones() if n == r) for r in m.LOOPBACK}
# perfil en vigor en el modelo: lo usa la restauración de E3 para reaplicarlo a los routers que rearranca
PERFIL_ACTIVO = {"perfil": "P0"}
APLICACION_PERFIL = {"reg": None}     # registro de aplicar_perfil() de esta invocación (va a cada meta.json)


def _en_paralelo(f, nodos_):
    res, hilos = {}, []
    for n in nodos_:
        hilos.append(threading.Thread(target=lambda n=n: res.__setitem__(n, f(n))))
        hilos[-1].start()
    for h in hilos:
        h.join()
    return res


def leer_temporizadores(pid, destino=None):
    """Lee de vuelta, nodo a nodo, los temporizadores de §4.4: OSPF (show ip ospf interface json y show ip ospf json),
    VRRP (show vrrp json), LACP (/proc/net/bonding: rate del actor y bit de timeout corto del actor y del socio por
    miembro) y RSTP (ovs-appctl rstp/show br0). Con «destino», guarda también la salida en texto de cada nodo."""
    def router(r):
        out, txt = {"ospf": {}}, []
        js = json.loads(a.sh(pid, r, "vtysh -c 'show ip ospf interface json'") or "{}").get("interfaces", {})
        for ifc in IF_OSPF[r]:
            d = js.get(ifc, {})
            out["ospf"][ifc] = {"hello_ms": d.get("timerMsecs"), "dead_s": d.get("timerDeadSecs")}
        g_ = json.loads(a.sh(pid, r, "vtysh -c 'show ip ospf json'") or "{}")
        out["spf_throttle_ms"] = [g_.get("spfScheduleDelayMsecs"), g_.get("holdtimeMinMsecs"), g_.get("holdtimeMaxMsecs")]
        for cmd in ["show ip ospf interface %s" % i for i in IF_OSPF[r]] + ["show ip ospf"]:
            txt.append("### %s\n%s\n" % (cmd, a.sh(pid, r, "vtysh -c '%s'" % cmd)))
        if r in m.DIST_R:
            out["vrrp"] = {str(v["vrid"]): {"anuncio_ms": v.get("advertisementInterval"), "preempt": v.get("preemptMode"),
                                            "estado_v4": v.get("v4", {}).get("status")}
                           for v in json.loads(a.sh(pid, r, "vtysh -c 'show vrrp json'") or "[]")}
            txt.append("### show vrrp\n%s\n" % a.sh(pid, r, "vtysh -c 'show vrrp'"))
        txt.append("### show running-config (temporizadores)\n%s\n" % a.sh(
            pid, r, "vtysh -c 'show running-config' | grep -E 'interface|hello|dead|throttle|vrrp' || true"))
        return out, "\n".join(txt)

    def switch(n):
        rstp = a.sh(pid, n, "ovs-appctl rstp/show br0")
        hello = re.findall(r"stp-hello-time\s+(\d+)s", rstp)     # Root ID y Bridge ID
        out, txt = {"rstp_hello_s": sorted({int(x) for x in hello}), "lacp": {}}, ["### ovs-appctl rstp/show br0\n" + rstp]
        for b in sorted(m.SWITCHES[n]["bonds"]):
            t = a.sh(pid, n, "cat /proc/net/bonding/%s" % b)
            txt.append("### /proc/net/bonding/%s\n%s" % (b, t))
            rate = re.search(r"LACP rate: (\w+)", t)
            # por miembro: «details actor lacp pdu» y «details partner lacp pdu», con su «port state» (bit 0x02 =
            # LACP_Timeout corto, IEEE 802.1AX): el del socio confirma la tasa rápida en el otro extremo
            act = [int(x) for x in re.findall(r"details actor lacp pdu:.*?port state: (\d+)", t, re.S)]
            soc = [int(x) for x in re.findall(r"details partner lacp pdu:.*?port state: (\d+)", t, re.S)]
            out["lacp"][b] = {"rate": rate.group(1) if rate else None,
                              "actor_timeout_corto": [bool(x & 2) for x in act],
                              "socio_timeout_corto": [bool(x & 2) for x in soc]}
        return out, "\n\n".join(txt)

    res = _en_paralelo(router, list(m.LOOPBACK))
    res.update(_en_paralelo(switch, list(m.SWITCHES)))
    if destino:
        os.makedirs(destino, exist_ok=True)
        for n, (_, txt) in res.items():
            with open(os.path.join(destino, n + ".txt"), "w") as f:
                f.write(txt)
    return {n: v for n, (v, _) in res.items()}


def comparar_temporizadores(lectura, perfil):
    """Lista de discrepancias entre la lectura y los valores esperados del perfil (vacía = el perfil está en vigor)."""
    p, mal = PERFILES_T[perfil], []
    spf = p["spf_throttle_ms"] or SPF_DEFECTO_FRR
    for n, v in sorted(lectura.items()):
        if n in m.LOOPBACK:
            for ifc, o in v["ospf"].items():
                if (o["hello_ms"], o["dead_s"]) != (p["ospf_hello_ms"], p["ospf_dead_s"]):
                    mal.append("%s %s: OSPF hello %s ms / dead %s s (esperado %d / %d)" % (
                        n, ifc, o["hello_ms"], o["dead_s"], p["ospf_hello_ms"], p["ospf_dead_s"]))
            if v["spf_throttle_ms"] != spf:
                mal.append("%s: SPF throttle %s (esperado %s)" % (n, v["spf_throttle_ms"], spf))
            for vrid, x in v.get("vrrp", {}).items():
                if (x["anuncio_ms"], x["preempt"]) != (p["vrrp_anuncio_ms"], p["vrrp_preempt"]):
                    mal.append("%s VRRP %s: anuncio %s ms, preempt %s" % (n, vrid, x["anuncio_ms"], x["preempt"]))
        else:
            if v["rstp_hello_s"] != [p["rstp_hello_s"]]:
                mal.append("%s: RSTP hello %s s (esperado %d)" % (n, v["rstp_hello_s"], p["rstp_hello_s"]))
            for b, x in v["lacp"].items():
                if x["rate"] != p["lacp_rate"] or not all(x["actor_timeout_corto"]) or not all(x["socio_timeout_corto"]):
                    mal.append("%s %s: LACP %s" % (n, b, x))
    return mal


def ordenes_perfil(r, perfil):
    """Órdenes vtysh que dejan el router r en el perfil (solo OSPF: VRRP, LACP y RSTP son iguales en P0 y P1)."""
    p, c = PERFILES_T[perfil], ["configure terminal"]
    for ifc in IF_OSPF[r]:
        c.append("interface %s" % ifc)
        if perfil == "P0":           # por defecto: se quita la configuración explícita
            c += ["no ip ospf hello-interval", "no ip ospf dead-interval"]
        else:
            c += ["ip ospf hello-interval %d" % (p["ospf_hello_ms"] // 1000), "ip ospf dead-interval %d" % p["ospf_dead_s"]]
        c.append("exit")
    c.append("router ospf")
    c.append("no timers throttle spf" if p["spf_throttle_ms"] is None else
             "timers throttle spf %d %d %d" % tuple(p["spf_throttle_ms"]))
    c += ["exit", "end"]
    return c


def aplicar_perfil_router(pid, r, perfil):
    c = ordenes_perfil(r, perfil)
    sal = a.sh(pid, r, "vtysh " + " ".join("-c '%s'" % x for x in c))
    return {"ordenes": c, "salida": sal}


def aplicar_perfil(pid, perfil, destino=None):
    """Aplica el perfil (§4.4) a los seis routers a la vez (los temporizadores OSPF deben coincidir en los dos
    extremos: en serie, las adyacencias caerían por hello mismatch), espera las 18 adyacencias Full y lee de vuelta
    todos los temporizadores. Lo que no coincide tras aplicarlo aborta. Devuelve el registro para meta.json."""
    reg = {"perfil": perfil, "inicio": hora(time.time())}
    antes = leer_temporizadores(pid)
    no_ospf = [x for x in comparar_temporizadores(antes, perfil) if "OSPF" not in x and "SPF" not in x]
    if no_ospf:
        # VRRP, LACP y RSTP no se cambian entre perfiles; si no están en su valor, algo va mal en el modelo
        raise SystemExit("temporizadores fuera de %s que este script no cambia: %s" % (perfil, "; ".join(no_ospf)))
    t = time.time()
    reg["aplicacion"] = _en_paralelo(lambda r: aplicar_perfil_router(pid, r, perfil), list(m.LOOPBACK))
    reg["aplicado_ms"] = ms(t)
    # avisos benignos de vtysh (FRR 10 con mgmtd): una orden que no cambia nada; la lectura de vuelta decide
    benigno = ("% Configuration applied with notes:", "No changes found to be committed!")
    errores = {r: x["salida"] for r, x in reg["aplicacion"].items()
               if [l for l in x["salida"].splitlines() if l.strip() and l.strip() not in benigno]}
    if errores:
        raise SystemExit("vtysh rechazó órdenes del perfil %s: %s" % (perfil, errores))
    # FRR reinicia las adyacencias al cambiar hello/dead (prueba del 26/11/2026: justo después de aplicar aún se ven
    # las 18 antiguas en Full). Se espera el dead del perfil nuevo + 5 s y luego 18 Full durante 10 s seguidos.
    time.sleep(PERFILES_T[perfil]["ospf_dead_s"] + 5)
    seguidas = 0
    while seguidas < 10 and time.time() - t < 180:
        seguidas = seguidas + 1 if a.ospf_full(pid) == 18 else 0
        time.sleep(1)
    reg["ospf_full"], reg["s_hasta_18_full"] = a.ospf_full(pid), round(time.time() - t, 1)
    reg["criterio_convergencia"] = "dead del perfil + 5 s y 18 adyacencias Full en 10 lecturas seguidas (1 s)"
    reg["lectura"] = leer_temporizadores(pid, destino)
    reg["discrepancias"] = comparar_temporizadores(reg["lectura"], perfil)
    reg["fin"] = hora(time.time())
    if reg["discrepancias"] or reg["ospf_full"] < 18:
        raise SystemExit("perfil %s no queda en vigor: %s; OSPF Full %d/18" % (
            perfil, "; ".join(reg["discrepancias"]), reg["ospf_full"]))
    PERFIL_ACTIVO["perfil"] = perfil
    return reg


def ms(t):
    return int(round(t * 1000))


def hora(t):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t)) + ".%03d" % (ms(t) % 1000)


def siguiente_run(base):
    os.makedirs(base, exist_ok=True)
    usados = [int(x[4:]) for x in os.listdir(base) if re.fullmatch(r"run-\d+", x)]
    return os.path.join(base, "run-%02d" % (max(usados, default=0) + 1))


def volcar_estado(pid, esc, destino):
    """Estado de switches y routers; los nodos detenidos (E3) se anotan como tales."""
    os.makedirs(destino, exist_ok=True)
    for n in esc["estado"]:
        with open(os.path.join(destino, n + ".txt"), "w") as f:
            if not a.vivo(pid, n):
                f.write("### nodo detenido\n")
                continue
            for cmd in ("ovs-appctl rstp/show br0", "ovs-ofctl dump-ports br0", "ovs-appctl fdb/show br0"):
                f.write("### %s\n%s\n\n" % (cmd, a.sh(pid, n, cmd)))
            for b in sorted(m.SWITCHES[n]["bonds"]):
                f.write("### /proc/net/bonding/%s\n%s\n\n" % (b, a.sh(pid, n, "cat /proc/net/bonding/%s" % b)))
    for r in esc["routers"]:
        with open(os.path.join(destino, r + ".txt"), "w") as f:
            if not a.vivo(pid, r):
                f.write("### nodo detenido\n")
                continue
            for cmd in ("show vrrp", "show ip route", "show ip ospf neighbor"):
                f.write("### %s\n%s\n\n" % (cmd, a.sh(pid, r, "vtysh -c '%s'" % cmd)))
            # camino ECMP real de la sonda: con el origen del flujo (el hash L3 usa origen y destino; sin «from»,
            # ip route get usa la dirección del router y puede dar otro siguiente salto, prueba E2c del 25/11/2026)
            iif_ida = "eth0.20" if r in m.DIST_R else "eth1"
            for dst, src, iif in (("10.20.100.11", "10.10.20.11", iif_ida), ("10.10.20.11", "10.20.100.11", "eth1")):
                cmd = "ip route get %s from %s iif %s" % (dst, src, iif)
                f.write("### %s\n%s\n" % (cmd, a.sh(pid, r, cmd)))


def ip_p2p():
    """Dirección P2P -> (router, interfaz), con el plan de §4.3 (modelo.P2P: enlace n -> 10.255.0.4n/30)."""
    out = {}
    for n, (x, ix, y, iy) in enumerate(m.P2P):
        out["10.255.0.%d" % (4 * n + 1)] = (x, "eth%d" % ix)
        out["10.255.0.%d" % (4 * n + 2)] = (y, "eth%d" % iy)
    return out


def host_ip(h):
    v, i = m.HOSTS[h]
    return "%s.%d" % (m.SUBRED[v][0], i)


def gateway_de(h):
    """Router maestro VRRP (prioridad 110, el .2 del bloque) e interfaz de entrada de la VLAN del host."""
    v, _ = m.HOSTS[h]
    acc = next(x if y == h else y for x, _, y, _ in m.L2 if h in (x, y))
    bloque = m.SWITCHES[acc]["bloque"]
    r = next(r for r, (b, o) in m.DIST_R.items() if b == bloque and m.VRRP_PRIORIDAD[o] == max(m.VRRP_PRIORIDAD.values()))
    return r, "eth0.%d" % v, acc


def camino(pid, origen_h, destino_ip):
    """Saltos L3 de un flujo origen_h -> destino_ip con ip route get <dst> from <src> iif <ifc>, router a router
    (el hash ECMP de capa 3 depende de origen y destino; sin «from» el router usa su propia dirección)."""
    p2p = ip_p2p()
    src = host_ip(origen_h)
    r, iif, _ = gateway_de(origen_h)
    saltos = []
    for _ in range(8):
        cmd = "ip route get %s from %s iif %s" % (destino_ip, src, iif)
        sal = a.sh(pid, r, cmd).split("\n")[0]
        via = re.search(r" via (\S+)", sal)
        dev = re.search(r" dev (\S+)", sal)
        sig = p2p.get(via.group(1)) if via else None
        saltos.append({"router": r, "orden": cmd, "salida": sal, "dev": dev.group(1) if dev else None,
                       "siguiente": sig[0] if sig else "conectado"})
        if not sig:
            break
        r, iif = sig
    return saltos


REARRANQUES_PAR_MAX = 3
SELECCION_PAR = {}          # resultado de la búsqueda de main() (con rearranques), para meta.json


def probar_pares(pid, esc, sonda):
    """comprobar_cruce de cada par (host, destino) de sonda["pares"], en orden. Devuelve la lista de registros."""
    probados = []
    for h, d in sonda["pares"]:
        c = comprobar_cruce(pid, esc, dict(sonda, host=h, destinos=[d]))
        c["destino"] = d
        probados.append(c)
        if c["cruza"] and c.get("vuelta_cruza"):
            break
    return probados


def elegir_par(pid, esc, sonda):
    """El primer par con ida y vuelta por la falla; si no hay, el primero cuya ida cruce (vuelta_cruza = false);
    si tampoco, el primero (cruza = false: la ejecución se aborta como antes)."""
    probados = probar_pares(pid, esc, sonda)
    c = (next((y for y in probados if y["cruza"] and y.get("vuelta_cruza")), None)
         or next((y for y in probados if y["cruza"]), None) or probados[0])
    c = dict(c, pares_probados=[{"host": y["host"], "destino": y["destino"], "ida_cruza": y.get("ida_cruza"),
                                 "vuelta_cruza": y.get("vuelta_cruza")} for y in probados])
    return c


def id_arranque(pid):
    """Identifica el arranque del modelo: hora de inicio de los contenedores de los routers."""
    return {r: subprocess.run(["docker", "inspect", "-f", "{{.State.StartedAt}}", a.contenedor(pid, r)],
                              capture_output=True, text=True).stdout.strip() for r in sorted(m.LOOPBACK)}


def buscar_par_con_rearranques(pid, esc, base):
    """main(), antes del conformado y del perfil: si ningún par cruza en los dos sentidos, rearranca el modelo con
    arranque_por_etapas.py (base/rearranque-<fecha>/) y vuelve a buscar, como máximo REARRANQUES_PAR_MAX veces.
    Un arranque que ya agotó los rearranques (base/seleccion-par.json) no se vuelve a rearrancar."""
    sonda = next(x for x in esc["sondas"] if x.get("pares"))
    os.makedirs(base, exist_ok=True)
    ruta = os.path.join(base, "seleccion-par.json")
    previo = json.load(open(ruta)) if os.path.exists(ruta) else {}
    reg = {"inicio": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "busquedas": [], "rearranques": []}
    for intento in range(REARRANQUES_PAR_MAX + 1):
        ida = id_arranque(pid)
        c = elegir_par(pid, esc, sonda)
        reg["busquedas"].append({"arranque": ida, "par": [c["host"], c["destino"]], "ida_cruza": c.get("ida_cruza"),
                                 "vuelta_cruza": c.get("vuelta_cruza"), "pares_probados": c["pares_probados"]})
        print("par de cruce: %s→%s (ida %s, vuelta %s)" % (c["host"], c["destino"], c.get("ida_cruza"),
                                                             c.get("vuelta_cruza")), flush=True)
        if c.get("ida_cruza") and c.get("vuelta_cruza"):
            break
        if previo.get("agotado") and previo.get("arranque") == ida:
            reg["nota"] = "este arranque ya agotó los rearranques en una ejecución anterior: se sigue sin rearrancar"
            break
        if intento == REARRANQUES_PAR_MAX:
            reg["agotado"] = True
            break
        d = os.path.join(base, "rearranque-%s" % time.strftime("%Y%m%d-%H%M%S"))
        print("ningún par cruza en los dos sentidos: rearranque %d/%d del modelo (%s)" % (
            intento + 1, REARRANQUES_PAR_MAX, os.path.relpath(d, DESARROLLO)), flush=True)
        with open(d + ".log", "w") as f:
            cod = subprocess.run([sys.executable, os.path.join(AQUI, "arranque_por_etapas.py"), d],
                                 cwd=DESARROLLO, stdout=f, stderr=subprocess.STDOUT).returncode
        ok = cod == 0 and verificar.main(os.path.join(d, "verificacion"))
        reg["rearranques"].append({"dir": os.path.relpath(d, DESARROLLO), "codigo": cod, "verificar": ok})
        if not ok:
            raise SystemExit("rearranque para buscar el par de cruce: arranque %d, verificar %s" % (cod, ok))
    reg["fin"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    os.makedirs(base, exist_ok=True)
    json.dump({"arranque": id_arranque(pid), "agotado": bool(reg.get("agotado") or
                                                             (previo.get("agotado") and "nota" in reg)),
               "ultimo": reg}, open(ruta, "w"), indent=1, ensure_ascii=False)
    SELECCION_PAR["reg"] = reg
    return reg


def adaptar_a_la_sonda(esc, sonda):
    """V-02 (prefijo de la vuelta en C1) y --monitor-arp siguen al par elegido (antes, fijos para H10→SRV1)."""
    v, _ = m.HOSTS[sonda["host"]]
    red, pref = m.SUBRED[v]
    if esc.get("v02") and "C1" in esc["v02"]:
        esc["v02"] = dict(esc["v02"], C1=(esc["v02"]["C1"][0], "%s.0/%d" % (red, pref)))
    if esc.get("monitor_arp"):
        esc["monitor_arp"] = dict(esc["monitor_arp"], flujo=(sonda["destinos"][0], host_ip(sonda["host"]),
                                                            "eth0.%d" % v))


def comprobar_cruce(pid, esc, sonda):
    """Comprueba antes de cada ejecución que la sonda «cruza» atraviesa el elemento que falla. Devuelve el registro
    para meta.json; si no cruza, aborta (decisión del usuario, 25/11/2026)."""
    req = sonda.get("cruza")
    reg = {"host": sonda["host"], "requisito": req, "caminos": {}, "cruza": True, "motivos": []}
    for dst in sonda["destinos"]:
        if dst in SERVIDORES:
            reg["caminos"][dst] = {"ida": camino(pid, sonda["host"], dst),
                                   "vuelta": camino(pid, SERVIDORES[dst], host_ip(sonda["host"]))}
    pares = [(x["router"], x["siguiente"]) for c in reg["caminos"].values() for sentido in ("ida", "vuelta")
             for x in c[sentido]]
    routers = {x for par in pares for x in par}
    for clave, sentido in (("p2p_ida", "ida"), ("p2p_vuelta", "vuelta")):
        if clave in req:
            u, v = req[clave]
            ok = any((x["router"], x["siguiente"]) == (u, v) for c in reg["caminos"].values() for x in c[sentido])
            reg["%s_cruza" % sentido] = ok
            reg["motivos"].append("%s por %s→%s: %s" % (sentido, u, v, ok))
            if sentido == "ida":
                reg["cruza"] &= ok          # la vuelta no aborta: queda en vuelta_cruza (27/11/2026)
    if "p2p" in req:
        u, v = req["p2p"]
        ok = (u, v) in pares or (v, u) in pares
        reg["motivos"].append("P2P %s-%s en el camino L3: %s" % (u, v, ok))
        reg["cruza"] &= ok
    if "nodo_l3" in req:
        ok = req["nodo_l3"] in routers
        reg["motivos"].append("%s en el camino L3: %s" % (req["nodo_l3"], ok))
        reg["cruza"] &= ok
    if req.get("capa2"):
        # puerto raíz del switch de acceso del host: su vecino (modelo.L2) debe ser el elemento que falla
        _, _, acc = gateway_de(sonda["host"])
        rstp = a.sh(pid, acc, "ovs-appctl rstp/show br0")
        raiz = next((l.split()[0] for l in rstp.splitlines() if len(l.split()) > 2 and l.split()[1] == "Root"), None)
        ad = int(raiz[3:]) if raiz and raiz.startswith("eth") else None
        vecino = next(((y, iy) if x == acc else (x, ix) for x, ix, y, iy in m.L2
                       if (x == acc and ix == ad) or (y == acc and iy == ad)), None)
        falla_l2 = set(esc.get("nodos", []))
        if esc.get("enlace"):
            e = esc["enlace"]
            ok = vecino is not None and {(acc, ad), vecino} == {(e[0], e[1]), (e[2], e[3])}
        else:
            ok = vecino is not None and vecino[0] in falla_l2
        reg["capa2"] = {"switch_acceso": acc, "puerto_raiz": raiz, "vecino": vecino}
        reg["motivos"].append("puerto raíz de %s (%s) hacia %s: %s" % (acc, raiz, vecino, ok))
        reg["cruza"] &= ok
    return reg


FPING = re.compile(r"^\[(\d+\.\d+)\]\s+\S+\s+:\s+\[(\d+)\],\s+\d+ bytes,\s+([\d.]+) ms")


def respuestas_fping(ruta, con_rtt=False):
    """[(secuencia, marca de tiempo en s)] (y RTT en ms si con_rtt) de las respuestas de fping -l -D a un destino."""
    out = []
    with open(ruta, errors="replace") as f:
        for linea in f:
            mt = FPING.match(linea)
            if mt:
                x = (int(mt.group(2)), float(mt.group(1)))
                out.append(x + (float(mt.group(3)),) if con_rtt else x)
    return sorted(out)


def rtt(resp_rtt, desde, hasta):
    """RTT de la ventana y, como J (§8.1 no fija el estimador; pendiente de confirmar con el Tema 1): variación entre
    sondas consecutivas (IPDV, media de |RTT_i − RTT_i−1| en orden de secuencia), el J suavizado de RFC 3550
    (J += (|D| − J)/16, media sobre la ventana), la desviación típica y p95 − p50."""
    orden = [(s_, r) for s_, t, r in resp_rtt if desde <= t <= hasta]
    v = sorted(r for _, r in orden)
    if not v:
        return None
    d = [abs(b - a_) for (sa, a_), (sb, b) in zip(orden, orden[1:]) if sb == sa + 1]
    j, js = 0.0, []
    for x in d:
        j += (x - j) / 16
        js.append(j)
    return {"respuestas": len(v), "mediana_ms": round(statistics.median(v), 3), "media_ms": round(statistics.mean(v), 3),
            "p95_ms": v[int(0.95 * (len(v) - 1))], "p99_ms": v[int(0.99 * (len(v) - 1))], "max_ms": v[-1], "min_ms": v[0],
            "j_ipdv_media_ms": round(statistics.mean(d), 3) if d else None,
            "j_rfc3550_media_ms": round(statistics.mean(js), 3) if js else None,
            "desv_tipica_ms": round(statistics.pstdev(v), 3), "p95_menos_p50_ms": round(v[int(0.95 * (len(v) - 1))]
                                                                                        - statistics.median(v), 3)}


def perdidas(resp, desde, hasta):
    """Tramos de sondas perdidas consecutivas (secuencias que faltan) que empiezan en [desde, hasta].
    T_out (§10.1) = nº de perdidas consecutivas × intervalo, y también t(primera después) − t(última antes)."""
    tramos = []
    for (s1, t1), (s2, t2) in zip(resp, resp[1:]):
        n = s2 - s1 - 1
        if n > 0 and desde <= t1 <= hasta:
            tramos.append({"inicio_ms": ms(t1), "perdidas": n, "t_out_sondas_ms": n * SONDA_MS,
                           "t_out_respuestas_ms": ms(t2) - ms(t1)})
    return tramos


def resumir_recuperacion(resp, t_rest, t_verde):
    """Criterio del usuario (25/11/2026, §10.1): T_out de la recuperación = el tramo MÁS LARGO de sondas perdidas
    consecutivas entre la restauración y el verde (fin de la verificación que da PASS); además, el total de
    sondas perdidas en esa ventana."""
    tramos = perdidas(resp, t_rest - 0.05, t_verde)
    for tr in tramos:
        tr["inicio_respecto_ref_ms"] = tr["inicio_ms"] - ms(t_rest)
    mayor = max(tramos, key=lambda x: x["perdidas"]) if tramos else None
    return {"criterio": "tramo más largo entre la restauración y el verde", "ventana_ms": ms(t_verde) - ms(t_rest),
            "t_out_ms": mayor["t_out_sondas_ms"] if mayor else 0,
            "t_out_respuestas_ms": mayor["t_out_respuestas_ms"] if mayor else 0,
            "t_out_inicio_respecto_ref_ms": mayor["inicio_respecto_ref_ms"] if mayor else None,
            "perdidas_totales": sum(x["perdidas"] for x in tramos), "tramos_con_perdida": tramos}


def resumir_tout(resp, ref, ventana_s):
    """T_out del evento = PRIMER tramo de pérdidas tras el evento (ref). El mayor tramo de la ventana y el total se
    registran aparte, porque hay pérdidas sueltas de fondo (se contrastan con E0)."""
    tramos = perdidas(resp, ref - 0.05, ref + ventana_s)
    for tr in tramos:
        tr["inicio_respecto_ref_ms"] = tr["inicio_ms"] - ms(ref)
    primero = tramos[0] if tramos else None
    mayor = max(tramos, key=lambda x: x["perdidas"]) if tramos else None
    return {"t_out_ms": primero["t_out_sondas_ms"] if primero else 0,
            "t_out_respuestas_ms": primero["t_out_respuestas_ms"] if primero else 0,
            "t_out_inicio_respecto_ref_ms": primero["inicio_respecto_ref_ms"] if primero else None,
            "mayor_tramo_ms": mayor["t_out_sondas_ms"] if mayor else 0,
            "mayor_tramo_inicio_respecto_ref_ms": mayor["inicio_respecto_ref_ms"] if mayor else None,
            "perdidas_totales": sum(x["perdidas"] for x in tramos), "tramos_con_perdida": tramos}


def resumir_base(resp, desde, hasta):
    """E0: todas las pérdidas de la ventana sin falla (pérdidas sueltas de fondo)."""
    tramos = perdidas(resp, desde, hasta)
    for tr in tramos:
        tr["inicio_respecto_ref_ms"] = tr["inicio_ms"] - ms(desde)
    enviadas = [s for s, t in resp if desde <= t <= hasta]
    esperadas = (max(enviadas) - min(enviadas) + 1) if enviadas else 0
    tam = {}
    for tr in tramos:
        tam[tr["perdidas"]] = tam.get(tr["perdidas"], 0) + 1
    return {"ventana_ms": ms(hasta) - ms(desde), "sondas_en_ventana": esperadas,
            "perdidas_totales": sum(x["perdidas"] for x in tramos), "tramos": len(tramos),
            "tramos_por_tamano": {str(k): v for k, v in sorted(tam.items())},
            "mayor_tramo_ms": max((x["t_out_sondas_ms"] for x in tramos), default=0),
            "tasa_perdida_%": round(100 * sum(x["perdidas"] for x in tramos) / esperadas, 3) if esperadas else None,
            "tramos_con_perdida": tramos}


def t0_evidencia(dir_run, nombre_cap, t0, t_fin_orden, t_rest):
    """Decisión del usuario (25/11/2026, §10.1): t0_evidencia = última trama que cruza el enlace desde el lado de la
    falla, tomada de la captura del otro extremo. Aquí: la última trama de la captura SOLO DE ENTRADA (tcpdump -Q in)
    del extremo no inyectado, entre t0_orden − 1 s y el fin de la orden + 5 s (y antes de restaurar)."""
    from rafaga_acceso import leer_pcap
    ruta = os.path.join(dir_run, "capturas", nombre_cap)
    if not os.path.exists(ruta):
        return None
    ts = [(t, b[6:12].hex(":")) for t, b in leer_pcap(ruta) if t0 - 1 <= t <= min(t_fin_orden + 5, t_rest)]
    if not ts:
        return None
    t, mac = max(ts)
    return {"t0_evidencia_ms": ms(t), "t0_evidencia": hora(t), "mac_origen": mac, "captura": nombre_cap,
            "criterio": "última trama que entra por el extremo no inyectado del enlace que falla (tcpdump -Q in)"}


def registrar_t0(meta, ev, resumen_falla):
    """Campos de t0 (§10.1). El T_out se sigue midiendo con las sondas perdidas; la descomposición de tiempos usa
    t0_evidencia; t0_evidencia − t0_orden se registra como latencia de la orden."""
    meta["t0_evidencia_ms"] = ev["t0_evidencia_ms"] if ev else None
    meta["t0_evidencia"] = ev["t0_evidencia"] if ev else None
    meta["latencia_orden_ms"] = (ev["t0_evidencia_ms"] - meta["t0_orden_ms"]) if ev else None
    meta["t0_evidencia_detalle"] = ev
    meta["referencia_descomposicion"] = "t0_evidencia" if ev else "t0_orden (no hay evidencia en la captura)"
    if ev:
        for v in resumen_falla.values():
            for tr in v["falla"]["tramos_con_perdida"]:
                tr["inicio_respecto_t0_evidencia_ms"] = tr["inicio_ms"] - ev["t0_evidencia_ms"]
            v["falla"]["t_out_inicio_respecto_t0_evidencia_ms"] = (
                v["falla"]["tramos_con_perdida"][0]["inicio_respecto_t0_evidencia_ms"]
                if v["falla"]["tramos_con_perdida"] else None)


def cpu(ruta, fases=None):
    """CPU (us + sy) de vmstat -n -t 1. fases = {nombre: (desde_s, hasta_s)}: además, máximo y media por fase, con la
    marca de tiempo de cada muestra (columnas de fecha y hora de vmstat -t, hora local, resolución de 1 s)."""
    muestras = []
    with open(ruta) as f:
        for linea in f:
            c = linea.split()
            if len(c) >= 16 and c[0].isdigit():
                t = None
                if re.fullmatch(r"\d{4}-\d\d-\d\d", c[-2]) and re.fullmatch(r"\d\d:\d\d:\d\d", c[-1]):
                    t = time.mktime(time.strptime(c[-2] + " " + c[-1], "%Y-%m-%d %H:%M:%S"))
                muestras.append((t, int(c[12]) + int(c[13])))      # us + sy
    vals = [v for _, v in muestras]
    out = {"muestras": len(vals), "media_%": round(sum(vals) / len(vals), 1) if vals else None,
           "max_%": max(vals) if vals else None, "supera_85_%": bool(vals) and max(vals) > 85}
    for nombre, (desde, hasta) in (fases or {}).items():
        # una muestra con marca T cubre el segundo (T − 1, T]: entra si se solapa con la fase
        v = [x for t, x in muestras if t is not None and desde < t <= hasta + 1]
        out[nombre] = {"muestras": len(v), "media_%": round(sum(v) / len(v), 1) if v else None,
                       "max_%": max(v) if v else None}
    return out


def version(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, shell=True)
    return (r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else None


def entorno():
    leer = lambda p: open(p).read().strip() if os.path.exists(p) else None
    cpu_modelo = next((l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), None)
    imgs = {}
    for i in ("quay.io/frrouting/frr:10.7.1", "campus-ovs:1.0", "campus-host:1.0"):
        imgs[i] = version("docker inspect -f '{{.Id}}' %s" % i)
    return {"computadora": {"hostname": socket.gethostname(), "placa": "%s %s" % (leer("/sys/class/dmi/id/board_vendor"),
                                                                                   leer("/sys/class/dmi/id/board_name")),
                            "cpu": cpu_modelo, "nucleo": os.uname().release},
            "versiones": {"gns3server": version("gns3server --version"), "docker": version("docker --version"),
                          "imagenes": imgs},
            "commit": version("git -C %s rev-parse HEAD" % AQUI),
            "arbol_modificado": bool(version("git -C %s status --porcelain --untracked-files=no" % AQUI))}


def parar_sondas(pid, host):
    """Termina fping e iperf3 DENTRO del contenedor: matar el «docker exec» del equipo no los termina (el 25/11/2026
    quedaron fping huérfanos de una ejecución a la siguiente, con la sonda duplicada)."""
    a.sh(pid, host, "pkill -x fping; pkill -x iperf3; true")


def cerrar(sondas, vmstat, iperf, caps, pid, hosts=()):
    """Para sondas, vmstat, iperf3 y capturas. Se llama también si la ejecución aborta (sin procesos huérfanos)."""
    for host in hosts:
        parar_sondas(pid, host)
    for x in sondas:
        x.kill()
    if vmstat:
        vmstat.kill()
    if iperf:
        for x in iperf:
            x.kill()
        a.sh(pid, FONDO_SERVIDOR, "pkill -x iperf3; true")
        for h in FONDO_HOSTS:
            a.sh(pid, h, "pkill -x iperf3; true")
    for nombre_aux in caps.values():
        captura_ns.parar(nombre_aux)
    if MONITOR["obj"]:
        MONITOR["res"], MONITOR["obj"] = MONITOR["obj"].parar(), None
    if MONITOR_ARP["obj"]:
        MONITOR_ARP["res"], MONITOR_ARP["obj"] = MONITOR_ARP["obj"].parar(), None
    if DEBUG_FRR["estado"]:                 # la ejecución abortó con la depuración activa
        v02.activar(lambda r, c: a.sh(pid, r, c), [r for r in DEBUG_FRR["estado"] if a.vivo(pid, r)], False,
                    _en_paralelo)
        DEBUG_FRR["estado"] = None


# --- inyección y restauración por tipo de escenario -------------------------------------------------------------

def esta_suspendido(pid, lk):
    ns = a.nodos(pid)
    obj = {(ns[lk[0]]["node_id"], lk[1]), (ns[lk[2]]["node_id"], lk[3])}
    return next(l["suspend"] for l in a.g.get("/projects/%s/links" % pid)
                if {(x["node_id"], x["adapter_number"]) for x in l["nodes"]} == obj)


def estado_base(pid, esc, metodo):
    """Paso 1: deja el enlace o los nodos del escenario como en el estado base."""
    tipo = esc["tipo"]
    if tipo == "puerto_ovs":
        a.sh(pid, esc["extremo"][0], "ovs-ofctl mod-port br0 %s up" % esc["extremo"][1])
    elif tipo == "interfaz_frr":
        a.sh(pid, esc["extremo"][0], "ip link set %s up" % esc["extremo"][1])
    elif tipo == "raiz":
        for n in {esc["nueva_raiz"][0]} | {x for x, _ in esc.get("restauracion_raiz", [])}:
            a.sh(pid, n, "ovs-vsctl set bridge br0 other_config:rstp-priority=%d" % m.RSTP_PRIORIDAD[n])
    elif tipo == "nodos":
        parados = [n for n in esc["nodos"] if not a.vivo(pid, n)]
        if parados:
            raise SystemExit("%s detenidos: arranca el campus con arranque_por_etapas.py antes de E3" % parados)
    if esc.get("enlace") and esta_suspendido(pid, esc["enlace"]):
        a.reconectar(pid, [esc["enlace"]])


def inyectar(pid, esc, metodo):
    """Paso 6. Devuelve (t0_orden, t_fin_orden, detalle)."""
    tipo = esc["tipo"]
    if tipo == "nodos":
        # los nodos se detienen a la vez (un hilo por nodo); t0_orden = envío de las órdenes
        dur = {}

        def parar(n):
            ti = time.time()
            a.nodo(pid, n, "stop")
            dur[n] = ms(time.time()) - ms(ti)
        hilos = [threading.Thread(target=parar, args=(n,)) for n in esc["nodos"]]
        t0 = time.time()
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        return t0, time.time(), {"orden": "stop de %s (API GNS3, en paralelo)" % " y ".join(esc["nodos"]),
                                 "duracion_por_nodo_ms": dur}
    if tipo == "raiz":
        n, prio = esc["nueva_raiz"]
        orden = "ovs-vsctl set bridge br0 other_config:rstp-priority=%d" % prio
        t0 = time.time()
        a.sh(pid, n, orden)
        return t0, time.time(), {"orden": "%s en %s (antes %d)" % (orden, n, m.RSTP_PRIORIDAD[n])}
    n_ext, if_ext = esc["extremo"]
    if metodo == "F-S":
        t0 = time.time()
        a.suspender(pid, esc["enlace"], True)
        return t0, time.time(), {"orden": "suspend link %s%d-%s%d (API GNS3)" % esc["enlace"]}
    orden = ("ovs-ofctl mod-port br0 %s down" if tipo == "puerto_ovs" else "ip link set %s down") % if_ext
    t0 = time.time()
    a.sh(pid, n_ext, orden)
    return t0, time.time(), {"orden": "%s en %s" % (orden, n_ext)}


def restaurar_nodos(pid, nodos):
    """E3: arranque por etapas de los nodos detenidos (como arranque_por_etapas.py, etapas 1–3), con el Vigilante
    (corte de seguridad a 2000 tramas/s) en marcha. Los enlaces entre switches del switch se suspenden antes de
    arrancarlo y se reconectan con evento de portadora tras configurarlo y verificarlo."""
    reg = {"pasos": []}
    log = {"vigilante": []}
    vig = a.Vigilante(pid, log)
    vig.start()
    try:
        sw = [n for n in nodos if n in m.SWITCHES]
        lks = [lk for lk in a.L2_SW if lk[0] in sw or lk[2] in sw]
        for lk in lks:
            a.suspender(pid, lk, True)
        reg["pasos"].append([ms(time.time()), "enlaces suspendidos: %d" % len(lks)])
        for r in [n for n in nodos if n not in m.SWITCHES]:
            a.arrancar_router(pid, r)
            a.aplicar_frr(pid, r)
            reg["pasos"].append([ms(time.time()), "%s arrancado y configurado" % r])
            if CONFORMADO["k"]:
                # el rearranque pierde el tc de sus interfaces: se reaplica el conformado del router
                x = conf.aplicar(pid, CONFORMADO["k"], CONFORMADO["cola_ms"], nodos=[r])
                reg.setdefault("conformado_reaplicado", {})[r] = {"ok": x["ok"], "ms": ms(time.time())}
                reg["pasos"].append([ms(time.time()), "%s: conformado reaplicado (%s)" % (r, x["ok"])])
            if PERFIL_ACTIVO["perfil"] != "P0":
                # aplicar_frr carga configs/frr (P0): el perfil en vigor se reaplica en cuanto vtysh responde
                x = aplicar_perfil_router(pid, r, PERFIL_ACTIVO["perfil"])
                reg.setdefault("perfil_reaplicado", {})[r] = dict(x, ms=ms(time.time()))
                reg["pasos"].append([ms(time.time()), "%s: perfil %s reaplicado" % (r, PERFIL_ACTIVO["perfil"])])
        for n in sw:
            a.nodo(pid, n, "start")
            a.esperar_eth(pid, n)
            a.aplicar_ovs(pid, n)
            a.verificar_cfg(pid, n)
            a.nodo(pid, n, "stop")           # reinicio: los bonds deben salir de bonds.conf
            a.nodo(pid, n, "start")
            a.esperar_eth(pid, n)
            a.verificar_cfg(pid, n)
            a.comprobar(vig)
            reg["pasos"].append([ms(time.time()), "%s configurado, reiniciado y verificado (aislado)" % n])
            if CONFORMADO["k"]:
                # aplicar_ovs rehace los puertos de br0 y se pierden sus QoS: se reaplican antes de reconectar
                x = conf.aplicar(pid, CONFORMADO["k"], CONFORMADO["cola_ms"], nodos=[n])
                reg.setdefault("conformado_reaplicado", {})[n] = {"ok": x["ok"], "ms": ms(time.time())}
                reg["pasos"].append([ms(time.time()), "%s: conformado reaplicado (%s)" % (n, x["ok"])])
        po = [lk for lk in lks if lk[0] in a.DIST and lk[2] in a.DIST]
        reg["reconexion_po"] = a.reconectar(pid, po)
        a.comprobar(vig)
        reg["pasos"].append([ms(time.time()), "Po reconectado"])
        for n in a.ACCESO:
            mios = [lk for lk in lks if n in (lk[0], lk[2])]
            if mios:
                reg.setdefault("reconexion_acceso", {})[n] = a.reconectar(pid, mios)
                a.comprobar(vig)
                reg["pasos"].append([ms(time.time()), "%s reconectado" % n])
    finally:
        vig.alto = True
        vig.join(timeout=5)
        reg["vigilante"] = {"pico_tramas_s": round(vig.max, 1), "disparado": vig.disparado}
    return reg


def restaurar_l2_por_etapas(pid, esc):
    """E4a: todos los enlaces entre switches suspendidos, prioridades RSTP base en los switches del escenario y
    reconexión con evento de portadora como en arranque_por_etapas.py (primero los Po de distribución y después cada
    acceso), con el Vigilante (corte de seguridad a 2000 tramas/s) en marcha."""
    reg = {"pasos": []}
    vig = a.Vigilante(pid, {"vigilante": []})
    vig.start()
    try:
        for lk in a.L2_SW:
            a.suspender(pid, lk, True)
        reg["pasos"].append([ms(time.time()), "enlaces entre switches suspendidos: %d" % len(a.L2_SW)])
        for n in {esc["nueva_raiz"][0], "D1A-SW"}:
            a.sh(pid, n, "ovs-vsctl set bridge br0 other_config:rstp-priority=%d" % m.RSTP_PRIORIDAD[n])
        reg["prioridades"] = {n: a.sh(pid, n, "ovs-vsctl get bridge br0 other_config:rstp-priority")
                              for n in {esc["nueva_raiz"][0], "D1A-SW"}}
        reg["pasos"].append([ms(time.time()), "prioridades base: %s" % reg["prioridades"]])
        po = [lk for lk in a.L2_SW if lk[0] in a.DIST and lk[2] in a.DIST]
        reg["reconexion_po"] = a.reconectar(pid, po)
        a.comprobar(vig)
        reg["pasos"].append([ms(time.time()), "Po reconectados"])
        for n in a.ACCESO:
            mios = [lk for lk in a.L2_SW if n in (lk[0], lk[2])]
            reg.setdefault("reconexion_acceso", {})[n] = a.reconectar(pid, mios)
            a.comprobar(vig)
            reg["pasos"].append([ms(time.time()), "%s reconectado" % n])
    finally:
        vig.alto = True
        vig.join(timeout=5)
        reg["vigilante"] = {"pico_tramas_s": round(vig.max, 1), "disparado": vig.disparado}
    return reg


def restaurar(pid, esc, metodo):
    """Paso 9. Devuelve (detalle, descripción del método)."""
    tipo = esc["tipo"]
    if tipo == "nodos":
        return restaurar_nodos(pid, esc["nodos"]), "arranque por etapas de %s" % " y ".join(esc["nodos"])
    if tipo == "raiz" and esc.get("restauracion_por_etapas"):
        return restaurar_l2_por_etapas(pid, esc), ("prioridades base y reconexión por etapas con evento de portadora "
                                                    "de los enlaces entre switches (arranque_por_etapas.py)")
    if tipo == "raiz":
        pasos = esc.get("restauracion_raiz") or [(esc["nueva_raiz"][0], None)]
        reg = {"pasos": []}
        for i, (n, prio) in enumerate(pasos):
            if i:
                time.sleep(esc.get("pausa_pasos_s", 0))
            prio = m.RSTP_PRIORIDAD[n] if prio is None else prio
            orden = "ovs-vsctl set bridge br0 other_config:rstp-priority=%d" % prio
            t = time.time()
            a.sh(pid, n, orden)
            reg["pasos"].append({"t_ms": ms(t), "nodo": n, "prioridad": prio, "orden": orden})
        return reg, "prioridad RSTP en %d pasos: %s" % (len(pasos), " → ".join("%s=%d" % (x["nodo"], x["prioridad"])
                                                                              for x in reg["pasos"]))
    if metodo == "F-S":
        bonds_de = lambda n: m.SWITCHES[n]["bonds"] if n in m.SWITCHES else {}
        # decisión del usuario (26/11/2026): los extremos router también hacen el evento de portadora (E2c)
        rec = rst.restaurar_con_portadora([esc["enlace"]], lambda x, si: a.suspender(pid, x, si),
                                          lambda n, c: a.sh(pid, n, c), bonds_de, lambda n: n in m.SWITCHES,
                                          es_router=lambda n: n in m.LOOPBACK)
        tipos = sorted(set(rec["tipo_extremo"].values()))
        return rec, "evento de portadora (ip link down/up en ambos extremos: %s)" % " y ".join(tipos)
    n_ext, if_ext = esc["extremo"]
    orden = ("ovs-ofctl mod-port br0 %s up" if tipo == "puerto_ovs" else "ip link set %s up") % if_ext
    a.sh(pid, n_ext, orden)
    return {"orden": "%s en %s" % (orden, n_ext)}, "subir la interfaz (F-P)"


# --- ejecución -----------------------------------------------------------------------------------------------------

def ejecucion(pid, nombre_esc, perfil, metodo, dir_run, fondo_mbps):
    esc = ESCENARIOS[nombre_esc]
    os.makedirs(os.path.join(dir_run, "capturas"), exist_ok=True)
    meta = {"escenario": nombre_esc, "descripcion": esc["descripcion"], "perfil": perfil,
            "metodo": metodo if esc["tipo"] != "base" else "sin falla",
            "run": os.path.basename(dir_run), "inicio": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "unidades": "ms"}
    meta.update(entorno())
    hosts = [x["host"] for x in esc["sondas"]]
    meta["parametros"] = {"fondo_hosts": FONDO_HOSTS if fondo_mbps else [], "sonda": "fping -l -p %d -t %d -D, un proceso por destino" % (SONDA_MS, SONDA_TIMEOUT_MS),
                          "sondas": [{"host": x["host"], "destinos": x["destinos"], "rol": x["rol"]} for x in esc["sondas"]],
                          "fondo": ("T-fondo: %s Mbit/s en total, repartidos entre %s (%s Mbit/s cada uno), iperf3 TCP "
                                    "pausado (-l 1448 --fq-rate) hacia %s" % (fondo_mbps, ", ".join(FONDO_HOSTS),
                                                                            round(fondo_mbps / len(FONDO_HOSTS), 4),
                                                                            FONDO_SERVIDOR))
                                   if fondo_mbps else
                                   "sin tráfico de fondo: el 30 % de la capacidad escalada depende de D-06/D-10 (pendiente)",
                          "espera_pre_s": ESPERA_PRE_S, "espera_falla_s": ESPERA_FALLA_S,
                          "recuperacion_min_s": RECUPERACION_MIN_S,
                          "fib_multipath_hash_policy": {r: a.sh(pid, r, "sysctl -n net.ipv4.fib_multipath_hash_policy")
                                                        for r in ROUTERS_A + NUCLEO}}
    if esc.get("enlace"):
        meta["parametros"]["enlace"] = "%s%d-%s%d" % esc["enlace"]
    if esc.get("extremo"):
        meta["parametros"]["extremo_inyeccion"] = ("%s %s" % esc["extremo"]) if metodo != "F-S" else (
            "ninguno: suspend link actúa sobre el enlace (los dos extremos conservan la portadora, V-01)")
    if esc.get("nodos"):
        meta["parametros"]["nodos"] = esc["nodos"]
    if CONFORMADO["k"]:
        r_ = CONFORMADO["reg"]
        meta["conformado"] = {"k": CONFORMADO["k"], "cola_ms": CONFORMADO["cola_ms"], "aplicacion_ok": r_["ok"],
                              "enlaces": [{x: e[x] for x in ("nivel", "nodo", "interfaz", "mecanismo", "tasa_bit_s",
                                                              "limite_bytes", "hacia")} for e in r_["extremos"]],
                              "archivo_aplicacion": "../conformado-aplicar.json"}
    meta["anclaje"] = {"desfase_ms": None,
                       "nota": "contenedores con el reloj de la computadora; V-02 pendiente de confirmar (§10.2)"}

    # 1. estado base (incluye eliminar sondas o iperf3 que hayan quedado de una ejecución anterior)
    candidatos = ({h for x in esc["sondas"] for h in x.get("candidatos", [])} |
                  {h for x in esc["sondas"] for h, _ in x.get("pares", [])})
    for h in sorted(set(hosts) | candidatos | set(FONDO_HOSTS if fondo_mbps else [])):
        parar_sondas(pid, h)
    meta["sondas_previas_eliminadas"] = True
    estado_base(pid, esc, metodo)
    # 2. verificación previa
    if not verificar.main(os.path.join(dir_run, "estado-pre")):
        meta["abortada"] = "verificar.py FAIL antes de inyectar"
        json.dump(meta, open(os.path.join(dir_run, "meta.json"), "w"), indent=1, ensure_ascii=False)
        raise SystemExit("%s: verificar.py FAIL; ejecución abortada" % dir_run)
    volcar_estado(pid, esc, os.path.join(dir_run, "estado-pre"))
    # 2a. temporizadores de §4.4 leídos de vuelta en cada nodo; si no son los del perfil, se aborta
    lect = leer_temporizadores(pid, os.path.join(dir_run, "temporizadores-pre"))
    meta["temporizadores"] = {"perfil": perfil, "esperados": PERFILES_T[perfil], "lectura": lect,
                              "discrepancias": comparar_temporizadores(lect, perfil),
                              "texto": "temporizadores-pre/<nodo>.txt",
                              "aplicacion_del_perfil": APLICACION_PERFIL.get("reg")}
    if meta["temporizadores"]["discrepancias"]:
        meta["abortada"] = "temporizadores fuera del perfil %s" % perfil
        json.dump(meta, open(os.path.join(dir_run, "meta.json"), "w"), indent=1, ensure_ascii=False)
        raise SystemExit("%s: %s: %s" % (dir_run, meta["abortada"], meta["temporizadores"]["discrepancias"]))
    # 2b. la sonda que debe cruzar la falla la cruza (ip route get … from <origen> y puerto raíz); si no, se aborta
    # sondas con «candidatos»: la primera cuyo camino cruce la falla (el host elegido queda en meta.json)
    esc = dict(esc, sondas=[dict(x) for x in esc["sondas"]])
    cruces = []
    for x in esc["sondas"]:
        if not x.get("cruza"):
            continue
        if x.get("pares"):
            c = elegir_par(pid, esc, x)
            x["host"], x["destinos"] = c["host"], [c["destino"]]
            c["seleccion_en_main"] = SELECCION_PAR.get("reg")
            cruces.append(c)
            adaptar_a_la_sonda(esc, x)
            continue
        probados = []
        for h in x.get("candidatos", [x["host"]]):
            x["host"] = h
            c = comprobar_cruce(pid, esc, x)
            probados.append(c)
            if c["cruza"]:
                break
        if len(probados) > 1 or x.get("candidatos"):
            c["candidatos_probados"] = [{"host": y["host"], "cruza": y["cruza"]} for y in probados]
        cruces.append(c)
    meta["cruce_de_la_falla"] = cruces
    meta["parametros"]["sondas"] = [{"host": x["host"], "destinos": x["destinos"], "rol": x["rol"]} for x in esc["sondas"]]
    hosts = [x["host"] for x in esc["sondas"]]
    # camino de ida y vuelta de TODAS las sondas hacia servidores (27/11/2026), y vuelta_cruza de la sonda de cruce
    meta["caminos_sondas"] = {"%s→%s" % (x["host"], d): {"ida": camino(pid, x["host"], d),
                                                         "vuelta": camino(pid, SERVIDORES[d], host_ip(x["host"]))}
                              for x in esc["sondas"] for d in x["destinos"] if d in SERVIDORES}
    vc = [c["vuelta_cruza"] for c in cruces if "vuelta_cruza" in c]
    if vc:
        meta["vuelta_cruza"] = all(vc)
    malos = [c for c in meta["cruce_de_la_falla"] if not c["cruza"]]
    if malos:
        meta["abortada"] = "la sonda no cruza el elemento que falla: %s" % "; ".join(
            "%s: %s" % (c["host"], ", ".join(c["motivos"])) for c in malos)
        json.dump(meta, open(os.path.join(dir_run, "meta.json"), "w"), indent=1, ensure_ascii=False)
        raise SystemExit("%s: %s; ejecución abortada" % (dir_run, meta["abortada"]))
    if CONFORMADO["k"]:
        # contadores de las colas conformadas antes de la medición, con vmstat aún parado: la lectura (64 docker exec
        # en paralelo) llevó la CPU al 100 % justo antes de la fase «antes» (E0 run-01/02 k1000, 26/11/2026)
        meta["conformado"]["contadores_pre"] = conf.contadores(conf.leer(pid, CONFORMADO["k"], CONFORMADO["cola_ms"]))
    # 3. capturas (tcpdump en el espacio de red del nodo) y sonda
    caps = {}
    pref = "%s_%s_%s_%s_" % (nombre_esc, perfil, meta["metodo"].replace(" ", "-"), meta["run"])
    try:
        for nodo_c, ifc, etiqueta in esc["capturas"]:
            caps[pref + etiqueta + ".pcap"] = captura_ns.iniciar(a.contenedor(pid, nodo_c), ifc,
                                                                 os.path.join(dir_run, "capturas", pref + etiqueta + ".pcap"))
        if esc.get("evidencia"):
            nodo_c, ifc = esc["evidencia"]
            nombre_ev = pref + "%s-%s-entrada.pcap" % (nodo_c, ifc)
            caps[nombre_ev] = captura_ns.iniciar(a.contenedor(pid, nodo_c), ifc,
                                                 os.path.join(dir_run, "capturas", nombre_ev), solo_entrada=True)
    except BaseException:
        cerrar([], None, None, caps, pid)
        raise
    # un fping por destino: con varios destinos en un solo fping, el intervalo mínimo entre envíos (-i, 10 ms) se
    # reparte entre ellos y cada destino recibe 50 sondas/s en lugar de 100 (prueba del 25/11/2026)
    sondas, f_fping = [], []
    for x in esc["sondas"]:
        for dst in x["destinos"]:
            f = open(os.path.join(dir_run, "fping-%s-%s.log" % (x["host"], dst)), "w")
            f_fping.append(f)
            sondas.append(subprocess.Popen(["docker", "exec", a.contenedor(pid, x["host"]), "fping", "-l", "-p",
                                            str(SONDA_MS), "-t", str(SONDA_TIMEOUT_MS), "-D", dst],
                                           stdout=f, stderr=subprocess.STDOUT))
    f_cpu = open(os.path.join(dir_run, "cpu.log"), "w")
    vmstat = subprocess.Popen(["vmstat", "-n", "-t", "1"], stdout=f_cpu, stderr=subprocess.DEVNULL)
    try:
        return _ejecucion_medida(pid, esc, metodo, dir_run, fondo_mbps, meta, caps, sondas, f_fping, vmstat, f_cpu)
    except BaseException:
        cerrar(sondas, vmstat, None, caps, pid, hosts)
        raise


def _ejecucion_medida(pid, esc, metodo, dir_run, fondo_mbps, meta, caps, sondas, f_fping, vmstat, f_cpu):
    hosts = [x["host"] for x in esc["sondas"]]
    # 4. tráfico de fondo (desde la sonda de referencia)
    iperf = []
    if fondo_mbps:
        # T-fondo (decisión del usuario, 26/11/2026): el total no supera el 30 % del enlace más cargado y se reparte
        # a partes iguales entre los hosts de usuario (FONDO_HOSTS → FONDO_SERVIDOR). PROVISIONAL: se reemplazará por
        # G_mod = G/k por host cuando lleguen los datos del Tema 1 (§8.1, §8.2.2, D-10, D-12).
        # --json-stream: un JSON por intervalo, también si iperf3 se termina antes de tiempo (con -J solo se escribe
        # al final y, al matarlo en el cierre, el archivo quedaba vacío)
        a.sh(pid, FONDO_SERVIDOR, "pkill -x iperf3; " + "; ".join(
            "iperf3 -s -D -p %d" % (5300 + i) for i in range(2 * len(FONDO_HOSTS))))
        time.sleep(1)
        dur = ESPERA_PRE_S + ESPERA_FALLA_S + 5 if esc["tipo"] in ("base", "saturacion") else 600
        # TCP pausado (E0 k = 1:1000, 26/11/2026): con -b solo, iperf3 escribe bloques de 128 KB y salen en ráfagas
        # de ~86 tramas hacia una cola de 100 ms a 1 Mbit/s: 1418 descartes en AA2 eth0 y sondas perdidas. Con
        # -l 1448 (un segmento por escritura) y --fq-rate (SO_MAX_PACING_RATE: el núcleo espacia los segmentos)
        # el flujo sale a la tasa media.
        flujos = ([(h, "subida", 5300 + i, int(round(FONDO_G["subida_mbit_s"] * 1e6)), []) for i, h in enumerate(FONDO_HOSTS)]
                  + [(h, "bajada", 5300 + len(FONDO_HOSTS) + i, int(round(FONDO_G["bajada_mbit_s"] * 1e6)), ["-R"])
                     for i, h in enumerate(FONDO_HOSTS)]) if FONDO_MODO["g"] else \
            [(h, None, 5300 + i, int(round(fondo_mbps * 1e6 / len(FONDO_HOSTS))), []) for i, h in enumerate(FONDO_HOSTS)]
        for h, sentido, puerto, bps, extra in flujos:
            iperf.append(subprocess.Popen(
                ["docker", "exec", a.contenedor(pid, h), "iperf3", "-c", FONDO_DESTINO, "-p", str(puerto),
                 "-b", str(bps), "-l", "1448", "--fq-rate", str(bps), "-t", str(dur), "-i", "1", "--json-stream",
                 "--forceflush"] + extra,
                stdout=open(os.path.join(dir_run, "iperf3-fondo-%s%s.jsonl" % (h, "-" + sentido if sentido else "")), "w"),
                stderr=subprocess.DEVNULL))
    if MONITOR["activo"] and esc.get("monitor_l2"):
        ml = esc["monitor_l2"]
        macs = dict(ml["mac_fija"])
        for nodo, ifc in ml["macs"]:
            macs[a.sh(pid, nodo, "cat /sys/class/net/%s/address" % ifc).strip()] = "%s-%s" % (nodo, ifc)
        MONITOR["obj"] = monitor_l2.MonitorL2({n: a.contenedor(pid, n) for n in ml["switches"]}, macs)
    if MONITOR_ARP["activo"] and esc.get("monitor_arp"):
        ma = esc["monitor_arp"]
        MONITOR_ARP["obj"] = monitor_arp.MonitorARP(a.contenedor(pid, ma["router"]), ma["router"], ma["vecino"],
                                                    ma["dev"], ma["flujo"])
        MONITOR_ARP["obj"].start()
    # 5. espera; se mide el tráfico normal por puerto (sonda incluida) como base del vigía de bucles
    leer = lambda: a.Vigilante.rx(type("V", (), {"pid": pid})())
    instantanea(pid, esc, meta, "inicio_antes")
    vbase = rst.Vigia(leer, umbral=float("inf"))
    vbase.start()
    time.sleep(ESPERA_PRE_S)
    vbase.parar()
    base = vbase.maximos
    base_sin_falla = esc["tipo"] in ("base", "saturacion")
    if base_sin_falla:
        # E0: ventana de medición de 60 s sin falla, con el vigía de bucles en marcha. E1a: la misma ventana con la
        # carga T-sat (UDP al 120 % del uplink + 2 TCP), que empieza en t0 y dura la ventana
        umbral = rst.UMBRAL_BUCLE
        if esc["tipo"] == "saturacion" and CONFORMADO["k"]:
            # la carga legítima de E1a sube las tramas/s por puerto: se suma al umbral el doble de lo que ofrece
            # (UDP al 120 % + TCP hasta la capacidad), en tramas de 1514 B. Sigue por debajo de los bucles medidos
            # (688-24755 tramas/s, R-13)
            cap = next(e["tasa_bit_s"] for e in conf.enlaces(CONFORMADO["k"], CONFORMADO["cola_ms"])
                       if (e["nodo"], e["interfaz"]) == esc["saturado"])
            umbral += round(2 * (esc["carga"]["udp_factor"] + 1) * cap / (8 * 1514))
            meta["vigia_umbral_tramas_s"] = {"umbral": umbral, "motivo": "UMBRAL_BUCLE + 2 × carga ofrecida de E1a"}
        vig = rst.Vigia(leer, base=base, umbral=umbral)
        vig.start()
        carga = iniciar_carga(pid, esc, dir_run) if esc["tipo"] == "saturacion" else None
        t0 = time.time()
        meta["ventana_inicio_ms"], meta["ventana_inicio"] = ms(t0), hora(t0)
        time.sleep(ESPERA_FALLA_S)
        if carga:
            meta["carga"] = esperar_carga(carga)
        t_fin = time.time()
        meta["ventana_fin_ms"] = ms(t_fin)
        vg = vig.parar()
        volcar_estado(pid, esc, os.path.join(dir_run, "estado-post"))
        ti = time.time()
        ok = verificar.main(os.path.join(dir_run, "estado-final"))
        meta["verificacion_final"] = {"inicio_ms": ms(ti), "duracion_ms": ms(time.time()) - ms(ti), "pass": ok}
        rec, metodo_rest = None, "sin restauración (E0, sin falla)"
    else:
        # 5b. V-02: depuración de FRR solo durante la ventana de la falla (de justo antes de inyectar al final de 7)
        r_v02 = [r for r in esc["routers"] if a.vivo(pid, r)] if esc.get("v02") else []
        if r_v02:
            DEBUG_FRR["estado"] = v02.activar(lambda r, c: a.sh(pid, r, c), r_v02, True, _en_paralelo)
            meta["v02"] = {"depuracion": v02.DEBUG, "activacion": DEBUG_FRR["estado"]}
        instantanea(pid, esc, meta, "t0", completa=True)
        # 6. inyección y t0
        t0, t0_fin, det = inyectar(pid, esc, metodo)
        meta["t0_orden_ms"], meta["t0_orden"] = ms(t0), hora(t0)
        det["duracion_orden_ms"] = ms(t0_fin) - ms(t0)
        meta["inyeccion"] = det
        # 7. falla. En los últimos 10 s se mide otra vez el tráfico por puerto: durante la falla el tráfico legítimo
        # cambia de camino (E3: la sonda pasa por D2A-SW eth4, que antes recibía 0 tramas/s) y, con la base previa,
        # el vigía lo tomaba por bucle al empezar la restauración (falso positivo en E3 run-01, 25/11/2026).
        time.sleep(max(0, ESPERA_FALLA_S - ESPERA_PRE_S - (time.time() - t0)))
        vfalla = rst.Vigia(leer, umbral=float("inf"))
        vfalla.start()
        time.sleep(max(0, ESPERA_FALLA_S - (time.time() - t0)))
        vfalla.parar()
        base_falla = vfalla.maximos
        if DEBUG_FRR["estado"]:
            # solo los routers vivos (en E3, D1A-R está detenido; al rearrancar carga configs/frr, sin depuración)
            est = {r: x for r, x in DEBUG_FRR["estado"].items() if a.vivo(pid, r)}
            meta["v02"]["no_recogidos_detenidos"] = sorted(set(DEBUG_FRR["estado"]) - set(est))
            meta["v02"]["desactivacion"] = v02.activar(lambda r, c: a.sh(pid, r, c), list(est), False, _en_paralelo)
            DEBUG_FRR["estado"] = None
            meta["v02"]["logs"] = {r: os.path.relpath(x, dir_run) for r, x in
                                   v02.recoger(lambda r, c: a.sh(pid, r, c), est, os.path.join(dir_run, "frr")).items()}
        meta["vigia_base_falla_tramas_s"] = {k: round(v, 1) for k, v in base_falla.items()}
        instantanea(pid, esc, meta, "fin_falla", completa=True)
        # 8. estado posterior
        volcar_estado(pid, esc, os.path.join(dir_run, "estado-post"))
        # 9. restauración y recuperación; base del vigía = máximo por puerto antes de la falla y al final de la falla
        base_rest = {k: max(base.get(k, 0.0), base_falla.get(k, 0.0)) for k in set(base) | set(base_falla)}
        meta["vigia_base_restauracion"] = "máximo por puerto de la base previa y de los últimos 10 s de la falla"
        # R-13 (30/11/2026): media móvil de 3 s del exceso sobre la base, umbral 200 tramas/s
        vig = rst.Vigia(leer, base=base_rest, media_movil_s=rst.MEDIA_MOVIL_RECUPERACION_S)
        vig.start()
        instantanea(pid, esc, meta, "restauracion")
        t_rest = time.time()
        rec, metodo_rest = restaurar(pid, esc, metodo)
        t_listo = time.time()
        meta["t_restauracion_ms"] = ms(t_rest)
        meta["restauracion_completa_ms"] = ms(t_listo)
        meta["duracion_orden_restauracion_ms"] = ms(t_listo) - ms(t_rest)
        time.sleep(RECUPERACION_MIN_S)
        instantanea(pid, esc, meta, "fin_recuperacion_minima")
        vg = vig.parar()
        verifs = []
        while len(verifs) < 3 and not (verifs and verifs[-1]["pass"]):
            ti = time.time()
            ok = verificar.main(os.path.join(dir_run, "estado-recuperacion"))
            verifs.append({"inicio_ms": ms(ti), "fin_ms": ms(time.time()), "duracion_ms": ms(time.time()) - ms(ti),
                           "inicio_respecto_restauracion_ms": ms(ti) - ms(t_rest), "pass": ok})
        meta["verificacion_recuperacion"] = {"espera_minima_s": RECUPERACION_MIN_S, "intentos": verifs,
                                             "pass": verifs[-1]["pass"],
                                             "nota": "la duración real del corte en la recuperación está en t_out_preliminar"}
    # 10. cierre
    cerrar(sondas, vmstat, iperf, caps, pid, hosts)
    # el perfil sigue en vigor al final (en E3 se reaplica a los routers rearrancados). Se lee con vmstat ya parado:
    # la lectura (14 nodos en paralelo) llevó la CPU al 97 % y caía en la última muestra de la recuperación (E2b P1
    # F-P run-01, 26/11/2026)
    lect = leer_temporizadores(pid, os.path.join(dir_run, "temporizadores-fin"))
    meta["temporizadores_fin"] = {"discrepancias": comparar_temporizadores(lect, meta["perfil"]),
                                  "texto": "temporizadores-fin/<nodo>.txt", "leido": hora(time.time())}
    for f in f_fping:
        f.close()
    f_cpu.close()
    meta["capturas"] = sorted(caps)
    if MONITOR["res"]:
        json.dump(MONITOR["res"], open(os.path.join(dir_run, "monitor-l2.json"), "w"), indent=1, ensure_ascii=False)
        meta["monitor_l2"] = {"archivo": "monitor-l2.json", "lecturas_por_s": MONITOR["res"]["lecturas_por_s"]}
        MONITOR["res"] = None
    if CONFORMADO["k"]:
        # tras parar vmstat: contadores de las colas al final y descartes durante la ejecución
        lect = conf.leer(pid, CONFORMADO["k"], CONFORMADO["cola_ms"])
        post = conf.contadores(lect)
        pre = meta["conformado"]["contadores_pre"]
        meta["conformado"]["lectura_post_ok"] = lect["ok"]
        meta["conformado"]["descartes_en_la_ejecucion"] = {
            k_: post[k_][1] - pre[k_][1] for k_ in post if pre.get(k_) and None not in (post[k_][1], pre[k_][1])
            and post[k_][1] - pre[k_][1] > 0}
        meta["conformado"]["enviados_en_la_ejecucion"] = {
            k_: post[k_][0] - pre[k_][0] for k_ in post if pre.get(k_) and None not in (post[k_][0], pre[k_][0])}
    if base_sin_falla:
        fases = {"antes": (t0 - ESPERA_PRE_S, t0), ("carga" if esc["tipo"] == "saturacion" else "ventana"): (t0, t_fin)}
    else:
        verde = next((v for v in verifs if v["pass"]), None)
        fin_rec = (verde["fin_ms"] / 1000) if verde else time.time()
        fases = {"antes": (t0 - ESPERA_PRE_S, t0), "falla": (t0, t_rest), "recuperacion": (t_rest, fin_rec)}
    meta["cpu"] = cpu(os.path.join(dir_run, "cpu.log"), fases)
    tout = {}
    for x in esc["sondas"]:
        for dst in x["destinos"]:
            clave = "%s→%s" % (x["host"], dst)
            r3 = respuestas_fping(os.path.join(dir_run, "fping-%s-%s.log" % (x["host"], dst)), con_rtt=True)
            resp = [(s_, t) for s_, t, _ in r3]
            dur = resp[-1][1] - resp[0][1] if len(resp) > 1 else 0
            tout[clave] = {"host": x["host"], "destino": dst, "rol": x["rol"], "respuestas": len(resp),
                           "sondas_por_s": round(len(resp) / dur, 1) if dur else None}
            if base_sin_falla:
                tout[clave]["ventana_base"] = resumir_base(resp, t0, t_fin)
                tout[clave]["rtt_antes"] = rtt(r3, t0 - ESPERA_PRE_S, t0)
                tout[clave]["rtt_ventana"] = rtt(r3, t0, t_fin)
            else:
                tout[clave]["rtt_antes_de_la_falla"] = rtt(r3, t0 - ESPERA_PRE_S, t0)
                tout[clave]["rtt_falla"] = rtt(r3, t0, t_rest)
                tout[clave]["falla"] = resumir_tout(resp, t0, ESPERA_FALLA_S)
                tout[clave]["recuperacion"] = resumir_recuperacion(resp, t_rest, fin_rec)
    meta["t_out_preliminar"] = tout
    if fondo_mbps:
        fin_f = t_fin if base_sin_falla else t0 + ESPERA_FALLA_S
        sentidos = ["-subida", "-bajada"] if FONDO_MODO["g"] else [""]
        por_host = {h + s_: resumir_iperf_stream(os.path.join(dir_run, "iperf3-fondo-%s%s.jsonl" % (h, s_)), t0, fin_f)
                    for h in FONDO_HOSTS for s_ in sentidos}
        meta["fondo"] = {"modo": "G/k del Tema 1 por host (subida y bajada)" if FONDO_MODO["g"] else "30 % repartido",
                         "G_mod_mbit_s": FONDO_G if FONDO_MODO["g"] else None,
                         "total_mbit_s": fondo_mbps, "por_host_mbit_s": round(fondo_mbps / len(FONDO_HOSTS), 4),
                         "destino": "%s (%s)" % (FONDO_SERVIDOR, FONDO_DESTINO), "por_host": por_host,
                         "goodput_total_mbit_s": round(sum(x.get("mbit_s_media_intervalos") or 0
                                                           for x in por_host.values()), 4),
                         "retransmisiones_total": sum(x.get("retransmisiones_intervalos") or 0 for x in por_host.values()),
                         "ventana": "de t0 a %s" % ("t_fin" if base_sin_falla else "t0 + 60 s (fase de falla)"),
                         "nota": "provisional: se reemplazará por G/k por host con los datos del Tema 1"}
    if esc["tipo"] == "raiz":
        ins = meta.get("instantaneas", {})
        t0i, ffi = ins.get("t0", {}), ins.get("fin_falla", {})
        meta["e4a"] = {
            "raiz_antes": [n for n, v in t0i.get("raiz", {}).items() if v],
            "raiz_en_la_falla": [n for n, v in ffi.get("raiz", {}).items() if v],
            "puerto_raiz_antes": t0i.get("puerto_raiz"), "puerto_raiz_en_la_falla": ffi.get("puerto_raiz"),
            "fdb_antes": t0i.get("fdb"), "fdb_en_la_falla": ffi.get("fdb"),
            "carga_po_antes": carga_po(ins, "inicio_antes", "t0"),
            "carga_po_falla": carga_po(ins, "t0", "fin_falla"),
            "carga_po_recuperacion": carga_po(ins, "restauracion", "fin_recuperacion_minima"),
            "nota": "carga del Po: contadores de /proc/<pid>/net/dev del bond po1 (rx/tx de cada extremo)"}
    if esc["tipo"] == "saturacion":
        sat = esc["saturado"]
        clave = "%s:%s" % sat
        meta["e1a"] = {"enlace_saturado": "%s %s (salida)" % sat,
                       "capacidad_bit_s": meta["carga"]["capacidad_bit_s"],
                       "descartes_cola_saturada": meta.get("conformado", {}).get("descartes_en_la_ejecucion", {}).get(clave, 0),
                       "enviados_cola_saturada": meta.get("conformado", {}).get("enviados_en_la_ejecucion", {}).get(clave),
                       "flujos": {f: resumir_iperf_stream(x["archivo"], t0, t_fin) for f, x in meta["carga"]["flujos"].items()}}
    if not base_sin_falla:
        ev = None
        if esc.get("evidencia"):
            nombre_ev = [c for c in caps if c.endswith("-entrada.pcap")][0]
            ev = t0_evidencia(dir_run, nombre_ev, t0, t0_fin, t_rest)
        registrar_t0(meta, ev, tout)
        t_ref = (meta["t0_evidencia_ms"] or meta["t0_orden_ms"]) / 1000
        if meta.get("v02", {}).get("logs"):
            from rafaga_acceso import leer_pcap
            an = v02.analizar({r: os.path.join(dir_run, x) for r, x in meta["v02"]["logs"].items()},
                              [os.path.join(dir_run, "capturas", c) for c in caps], leer_pcap, t_ref, esc["v02"],
                              ESPERA_FALLA_S)
            json.dump(an, open(os.path.join(dir_run, "v02.json"), "w"), indent=1, ensure_ascii=False)
            meta["v02"]["referencia"] = meta["referencia_descomposicion"]
            meta["v02"]["t_det_ms"] = an["t_det_ms"]
            meta["v02"]["por_router"] = {r: {k: v.get(k) for k in ("vecino", "prefijo", "t_det_ms", "causa_det", "t_spf_ms",
                                                                    "t_fib_ms", "t_ruta_ms", "ruta_por", "evento_det")} for r, v in an["routers"].items()
                                         if r in esc["v02"]}
            meta["anclaje"] = {"desfase_ms": an["desfase_ms"]["mediana"], "detalle": an["desfase_ms"],
                               "criterio": "primer LSU enviado tras t0 por router e interfaz: t(captura) − t(log)",
                               "archivo": "v02.json"}
        if MONITOR_ARP["res"]:
            json.dump(MONITOR_ARP["res"], open(os.path.join(dir_run, "monitor-arp.json"), "w"), indent=1,
                      ensure_ascii=False)
            meta["monitor_arp"] = resumir_arp(MONITOR_ARP["res"], t_ref, tout, esc)
            MONITOR_ARP["res"] = None
    meta["vigia_base_tramas_s"] = {k: round(v, 1) for k, v in base.items()}
    meta["fin"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    ruta = os.path.join(dir_run, "meta.json")
    json.dump(meta, open(ruta, "w"), indent=1, ensure_ascii=False)
    meta = rst.marcar_meta(ruta, vg, rec, metodo_rest)    # añade la marca de bucle (EL-14)
    if not base_sin_falla:
        # validez de la recuperación (decisión del usuario, 25/11/2026): bucle (vigía) o CPU > 85 % (R-04) en la
        # fase de recuperación. La CPU de la fase de falla se acepta y solo se registra.
        motivos = []
        if meta["bucle_en_restauracion"]:
            motivos.append("bucle")
        cpu_rec = meta["cpu"]["recuperacion"]["max_%"]
        if cpu_rec is not None and cpu_rec > CPU_MAX_RECUPERACION:
            motivos.append("CPU")
        meta["recuperacion_valida"] = not motivos
        meta["recuperacion_no_valida_motivos"] = motivos
        if esc.get("recuperacion_analizada") is False:
            meta["recuperacion_analizada"] = False
            meta["recuperacion_no_analizada_motivo"] = esc["motivo_recuperacion_no_analizada"]
        if "CPU" in motivos:
            meta["recuperacion_no_valida_detalle"] = "CPU máxima de %d %% en la recuperación (> %d %%, R-04)" % (
                cpu_rec, CPU_MAX_RECUPERACION)
        json.dump(meta, open(ruta, "w"), indent=1, ensure_ascii=False)
    return json.load(open(ruta))


def contadores_po(pid, pares):
    """Bytes y paquetes rx/tx de puertos (p. ej. po1) leídos de /proc/<pid>/net/dev del contenedor (sin docker exec)."""
    out = {}
    for n, ifc in pares:
        for linea in (a._net_dev(a.contenedor(pid, n)) or "").split("\n")[2:]:
            if ":" in linea and linea.split(":")[0].strip() == ifc:
                c = linea.split(":", 1)[1].split()
                out["%s.%s" % (n, ifc)] = {"rx_bytes": int(c[0]), "rx_paq": int(c[1]), "tx_bytes": int(c[8]),
                                           "tx_paq": int(c[9])}
    return out


def instantanea(pid, esc, meta, nombre, completa=False):
    """E4a: contadores del Po en cada frontera de fase y, si completa, puerto raíz de cada acceso, raíz de cada
    switch y puerto por el que cada switch aprende la MAC virtual y la de H20 (fdb/show)."""
    ins = esc.get("instantaneas")
    if not ins:
        return
    x = {"t_ms": ms(time.time()), "po": contadores_po(pid, ins["po"])}
    if completa:
        macs = {k: v for k, v in ins["macs"].items() if v}
        for h in [k for k, v in ins["macs"].items() if v is None]:
            macs[a.sh(pid, h, "cat /sys/class/net/eth0/address").strip().lower()] = h
        x["raiz"], x["puerto_raiz"], x["fdb"] = {}, {}, {}
        for n in sorted(set(ins["accesos"]) | set(ins["fdb"]) | {esc["nueva_raiz"][0], "D1A-SW"}):
            rstp = a.sh(pid, n, "ovs-appctl rstp/show br0")
            x["raiz"][n] = "This bridge is the root" in rstp
            x["puerto_raiz"][n] = next((l.split()[0] for l in rstp.splitlines() if len(l.split()) > 2
                                        and l.split()[1] == "Root"), None)
            if n in ins["fdb"]:
                fdb = a.sh(pid, n, "ovs-appctl fdb/show br0")
                pto = {num: nom for num, nom in re.findall(r"^\s*(\d+)\((\S+)\):",
                                                          a.sh(pid, n, "ovs-ofctl show br0"), re.M)}
                x["fdb"][n] = {macs[c[2].lower()] + "/" + c[1]: pto.get(c[0], c[0]) for c in
                               (l.split() for l in fdb.splitlines()) if len(c) >= 4 and c[2].lower() in macs}
    meta.setdefault("instantaneas", {})[nombre] = x


def carga_po(ins, desde, hasta):
    """Mbit/s y paq/s por sentido en cada puerto del Po entre dos instantáneas."""
    a_, b_ = ins.get(desde), ins.get(hasta)
    if not (a_ and b_):
        return None
    dt = (b_["t_ms"] - a_["t_ms"]) / 1000
    return {"segundos": round(dt, 1), **{p: {s_: {"mbit_s": round((b_["po"][p][s_ + "_bytes"] - a_["po"][p][s_ + "_bytes"]) * 8
                                                                 / dt / 1e6, 4),
                                                  "paq_s": round((b_["po"][p][s_ + "_paq"] - a_["po"][p][s_ + "_paq"]) / dt, 1)}
                                             for s_ in ("rx", "tx")} for p in a_["po"] if p in b_["po"]}}


def iniciar_carga(pid, esc, dir_run):
    """E1a (T-sat, §9.3): servidores iperf3 en el destino y, a la vez, 1 flujo UDP al udp_factor de la capacidad del
    enlace saturado y N flujos TCP desde el cliente, con --json-stream, durante la ventana (ESPERA_FALLA_S)."""
    c = esc["carga"]
    if not CONFORMADO["k"]:
        raise SystemExit("E1a necesita --k: la capacidad del uplink sale del conformado")
    sat = next(e for e in conf.enlaces(CONFORMADO["k"], CONFORMADO["cola_ms"])
               if (e["nodo"], e["interfaz"]) == esc["saturado"])
    cap = sat["tasa_bit_s"]
    puertos = list(range(5201, 5202 + c["tcp_flujos"]))
    a.sh(pid, c["servidor"], "pkill -x iperf3; " + "; ".join("iperf3 -s -D -p %d" % p_ for p_ in puertos))
    time.sleep(1)
    flujos = {}
    for i, p_ in enumerate(puertos):
        nombre = "udp" if i == 0 else "tcp%d" % i
        args = ["-c", c["destino"], "-p", str(p_), "-t", str(ESPERA_FALLA_S), "-i", "1", "--json-stream", "--forceflush"]
        if i == 0:
            args += ["-u", "-b", "%d" % round(c["udp_factor"] * cap)]
        ruta = os.path.join(dir_run, "iperf3-%s-%s.jsonl" % (c["cliente"], nombre))
        flujos[nombre] = {"orden": "iperf3 " + " ".join(args), "archivo": ruta,
                          "proc": subprocess.Popen(["docker", "exec", a.contenedor(pid, c["cliente"]), "iperf3"] + args,
                                                   stdout=open(ruta, "w"), stderr=subprocess.STDOUT)}
    return {"capacidad_bit_s": cap, "udp_bit_s": round(c["udp_factor"] * cap), "flujos": flujos,
            "servidor": c["servidor"], "pid": pid, "inicio_ms": ms(time.time())}


def esperar_carga(carga):
    for x in carga["flujos"].values():
        try:
            x["proc"].wait(timeout=30)
        except subprocess.TimeoutExpired:
            x["proc"].kill()
        x["codigo_salida"] = x.pop("proc").returncode
    a.sh(carga.pop("pid"), carga["servidor"], "pkill -x iperf3; true")
    carga["fin_ms"] = ms(time.time())
    return carga


def resumir_iperf_stream(ruta, desde, hasta):
    """Goodput, retransmisiones, cwnd y RTT TCP, o pérdida y jitter UDP, de un iperf3 --json-stream: el resumen final
    («end») si existe y la media de los intervalos dentro de [desde, hasta]."""
    if not os.path.exists(ruta):
        return {"error": "sin archivo"}
    ev, ini = [], None
    for linea in open(ruta, errors="replace"):
        try:
            ev.append(json.loads(linea))
        except ValueError:
            continue
    for e in ev:
        if e.get("event") == "start":
            ini = e["data"].get("timestamp", {}).get("timesecs")
    ints = [e["data"] for e in ev if e.get("event") == "interval"]
    fin = next((e["data"] for e in ev if e.get("event") == "end"), None)
    err = next((e["data"] for e in ev if e.get("event") == "error"), None)
    out = {"intervalos": len(ints), "error": err}
    if ini:
        ints = [x for x in ints if desde - 1 <= ini + x["sum"]["end"] <= hasta + 1]
    if ints:
        bps = [x["sum"]["bits_per_second"] for x in ints]
        out["mbit_s_media_intervalos"] = round(statistics.mean(bps) / 1e6, 4)
        st = [s_ for x in ints for s_ in x.get("streams", [])]
        if st and "snd_cwnd" in st[0]:
            out["cwnd_bytes"] = {"media": round(statistics.mean(s_["snd_cwnd"] for s_ in st)),
                                 "max": max(s_["snd_cwnd"] for s_ in st), "min": min(s_["snd_cwnd"] for s_ in st)}
            out["rtt_tcp_ms"] = {"media": round(statistics.mean(s_["rtt"] for s_ in st) / 1000, 2),
                                 "max": round(max(s_["rtt"] for s_ in st) / 1000, 2)}
            out["retransmisiones_intervalos"] = sum(s_.get("retransmits", 0) for s_ in st)
    if fin:
        if "sum_received" in fin and "sum_sent" in fin and "lost_percent" not in fin.get("sum", {}):
            out["goodput_mbit_s"] = round(fin["sum_received"]["bits_per_second"] / 1e6, 4)
            out["retransmisiones"] = fin["sum_sent"].get("retransmits")
        else:
            s_ = fin.get("sum", {})
            out["udp"] = {"enviado_mbit_s": round(fin.get("sum_sent", s_).get("bits_per_second", 0) / 1e6, 4),
                          "recibido_mbit_s": round(fin.get("sum_received", s_).get("bits_per_second", 0) / 1e6, 4),
                          "perdida_%": round(s_.get("lost_percent", 0), 2), "perdidos": s_.get("lost_packets"),
                          "paquetes": s_.get("packets"), "jitter_ms": round(s_.get("jitter_ms", 0), 3)}
    return out


def resumir_arp(res, t_ref, tout, esc):
    """Cambios del vecino ARP y del camino elegido respecto de t0 (t0_evidencia si existe), frente al fin del corte de
    la sonda que cruza la falla."""
    cambios = [{"t_respecto_t0_ms": round((c["t"] - t_ref) * 1000), "vecino": c["vecino_estado"], "camino": c["camino"]}
               for c in res["cambios"]]
    cruza = next((x for x in esc["sondas"] if x.get("cruza")), esc["sondas"][0])
    f = tout["%s→%s" % (cruza["host"], cruza["destinos"][0])]["falla"]
    tr = f["tramos_con_perdida"][0] if f["tramos_con_perdida"] else None
    fin_corte = round(tr["inicio_ms"] + tr["t_out_respuestas_ms"] - t_ref * 1000) if tr else None
    tras = [c for c in cambios if c["t_respecto_t0_ms"] >= 0]
    fallo = next((c for c in tras if c["vecino"] in ("FAILED", "INCOMPLETE")), None)
    via0 = cambios[0]["camino"] if cambios else None
    cambio_camino = next((c for c in tras if c["camino"] != via0), None)
    return {"archivo": "monitor-arp.json", "lecturas_por_s": res["lecturas_por_s"], "cambios": cambios,
            "fin_del_corte_respecto_t0_ms": fin_corte,
            "vecino_fallido_respecto_t0_ms": fallo["t_respecto_t0_ms"] if fallo else None,
            "cambio_de_camino_respecto_t0_ms": cambio_camino["t_respecto_t0_ms"] if cambio_camino else None,
            "nota": "resolución de 0,5 s (periodo del registro)"}


def resumen(d, meta):
    t = meta["t_out_preliminar"]
    if meta["escenario"] == "E1a":
        e, h = meta["e1a"], t["H20→10.20.100.11"]
        return ("%s: UDP %s | TCP %s | descartes en la cola %s | RTT H20→SRV1 mediana antes/carga %s/%s ms | "
                "pérdidas de sonda %s | verde %s | CPU máx antes/carga %s/%s %%" % (
                    os.path.relpath(d, RAIZ), e["flujos"]["udp"].get("udp"),
                    {f: e["flujos"][f].get("goodput_mbit_s") for f in e["flujos"] if f != "udp"},
                    e["descartes_cola_saturada"], (h["rtt_antes"] or {}).get("mediana_ms"),
                    (h["rtt_ventana"] or {}).get("mediana_ms"), h["ventana_base"]["perdidas_totales"],
                    meta["verificacion_final"]["pass"], meta["cpu"]["antes"]["max_%"], meta["cpu"]["carga"]["max_%"]))
    if meta["escenario"] == "E0":
        return "%s: pérdidas en 60 s sin falla %s | mayor tramo (ms) %s | RTT mediana (ms) %s | verde %s | CPU máx %s %%" % (
            os.path.relpath(d, RAIZ), {k: v["ventana_base"]["perdidas_totales"] for k, v in t.items()},
            {k: v["ventana_base"]["mayor_tramo_ms"] for k, v in t.items()},
            {k: (v["rtt_ventana"] or {}).get("mediana_ms") for k, v in t.items()},
            meta["verificacion_final"]["pass"], meta["cpu"]["max_%"])
    return ("%s: T_out falla (ms) %s | recuperación %s | sondas/s %s | latencia orden %s ms | verde %s | CPU máx %s %% "
            "| recuperación válida %s" % (
                os.path.relpath(d, RAIZ), {k: v["falla"]["t_out_ms"] for k, v in t.items()},
                {k: v["recuperacion"]["t_out_ms"] for k, v in t.items()}, {k: v["sondas_por_s"] for k, v in t.items()},
                meta["latencia_orden_ms"], meta["verificacion_recuperacion"]["pass"],
                {k: meta["cpu"][k]["max_%"] for k in ("falla", "recuperacion")},
                "%s %s" % (meta["recuperacion_valida"], meta["recuperacion_no_valida_motivos"] or "")))


def main():
    if len(sys.argv) < 5:
        sys.exit(__doc__)
    nombre_esc, perfil, metodo, n = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
    fondo = float(sys.argv[sys.argv.index("--fondo-mbps") + 1]) if "--fondo-mbps" in sys.argv else None
    if "--fondo-g" in sys.argv:
        FONDO_MODO["g"] = True
        fondo = round(len(FONDO_HOSTS) * (FONDO_G["subida_mbit_s"] + FONDO_G["bajada_mbit_s"]), 6)
    elif "--fondo" in sys.argv:
        # automático: el 30 % del enlace más cargado (la bajada a AB1, acceso-distribución) con el k del conformado
        if "--k" not in sys.argv:
            sys.exit("--fondo necesita --k (la capacidad del enlace más cargado sale del conformado)")
        fondo = round(FONDO_FRACCION * conf.NIVELES_GBIT["acceso-distribucion"] * 1e3 /
                      int(sys.argv[sys.argv.index("--k") + 1]), 6)
    MONITOR["activo"] = "--monitor-l2" in sys.argv
    MONITOR_ARP["activo"] = "--monitor-arp" in sys.argv
    if nombre_esc not in ESCENARIOS:
        sys.exit("Escenario %s aún no implementado en este borrador (solo: %s)" % (nombre_esc, ", ".join(ESCENARIOS)))
    if perfil not in PERFILES:
        sys.exit("Perfil %s aún no implementado (solo: %s)" % (perfil, ", ".join(sorted(PERFILES))))
    esc = ESCENARIOS[nombre_esc]
    if esc["tipo"] in ("base", "saturacion"):
        metodo = "-"
    if "--k" in sys.argv:
        CONFORMADO["k"] = int(sys.argv[sys.argv.index("--k") + 1])
    if metodo not in esc["metodos"]:
        sys.exit("Método %s no válido en %s (%s)" % (metodo, nombre_esc, ", ".join(sorted(esc["metodos"]))))
    pid = a.proyecto()
    sufijo = {"base": "base", "saturacion": "carga"}.get(esc["tipo"], metodo)
    base = os.path.join(RAIZ, nombre_esc, "%s-%s%s" % (perfil, sufijo, "-k%d" % CONFORMADO["k"] if CONFORMADO["k"] else ""))
    if "--dir-base" in sys.argv:
        base = os.path.abspath(sys.argv[sys.argv.index("--dir-base") + 1])
    d = None
    try:
        if any(x.get("pares") for x in esc["sondas"]) and esc["tipo"] not in ("base", "saturacion"):
            # el par de cruce se busca con el modelo en P0 y sin conformado: si hay que rearrancar, no hay nada
            # que volver a aplicar (27/11/2026)
            buscar_par_con_rearranques(pid, esc, base)
        if CONFORMADO["k"]:
            CONFORMADO["reg"] = conf.aplicar(pid, CONFORMADO["k"], CONFORMADO["cola_ms"])
            os.makedirs(base, exist_ok=True)
            json.dump(CONFORMADO["reg"], open(os.path.join(base, "conformado-aplicar.json"), "w"), indent=1,
                      ensure_ascii=False)
            if not CONFORMADO["reg"]["ok"]:
                raise SystemExit("el conformado k = 1:%d no quedó como se esperaba (conformado-aplicar.json)" % CONFORMADO["k"])
            print("conformado k = 1:%d aplicado y leído de vuelta (%d extremos)" % (
                CONFORMADO["k"], len(CONFORMADO["reg"]["extremos"])), flush=True)
        if perfil != "P0":
            # el modelo arranca siempre en P0 (configs/frr); el perfil se aplica antes de las ejecuciones
            APLICACION_PERFIL["reg"] = aplicar_perfil(pid, perfil)
            print("perfil %s aplicado y leído de vuelta: OSPF Full %d/18 a los %s s" % (
                perfil, APLICACION_PERFIL["reg"]["ospf_full"], APLICACION_PERFIL["reg"]["s_hasta_18_full"]), flush=True)
        for _ in range(n):
            d = siguiente_run(base)
            meta = ejecucion(pid, nombre_esc, perfil, metodo, d, fondo)
            print(resumen(d, meta), flush=True)
    except BaseException as e:
        # se muestra antes de volver a P0, para que un fallo de la vuelta no lo oculte
        print("ABORTADA: %r" % (e,), file=sys.stderr, flush=True)
        raise
    finally:
        if CONFORMADO["k"] and CONFORMADO["reg"] is not None:
            ret = conf.retirar(pid, CONFORMADO["k"], CONFORMADO["cola_ms"])
            json.dump(ret, open(os.path.join(base, "conformado-retirar.json"), "w"), indent=1, ensure_ascii=False)
            print("conformado retirado: %s" % ("sin htb en ningún extremo" if ret["ok"] else "QUEDA htb: ver json"),
                  flush=True)
        if perfil != "P0":
            # al terminar (también si se aborta) el modelo vuelve a P0, leído de vuelta
            ret = aplicar_perfil(pid, "P0")
            ret = {k: ret[k] for k in ("inicio", "fin", "aplicado_ms", "ospf_full", "s_hasta_18_full", "discrepancias",
                                       "lectura")}
            print("vuelta a P0: discrepancias %s; OSPF Full %d/18" % (ret["discrepancias"] or "ninguna",
                                                                     ret["ospf_full"]), flush=True)
            ruta = os.path.join(d, "meta.json") if d else None
            if ruta and os.path.exists(ruta):
                mt = json.load(open(ruta))
                mt["retorno_a_P0"] = ret
                json.dump(mt, open(ruta, "w"), indent=1, ensure_ascii=False)
            elif d:
                os.makedirs(d, exist_ok=True)
                json.dump(ret, open(os.path.join(d, "retorno-a-P0.json"), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
