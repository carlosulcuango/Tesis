"""Genera el Anexo A de la tesis (configuraciones completas del modelo GNS3) a partir de configs/ y gns3/docker/.

Uso (desde Desarrollo/):  python3 scripts/anexo_configs.py > ../Escrito/Ingenieria_Tecnologias_Informacion/Anexos/01_Anexo.tex
Las líneas largas se parten con « \\» (continuación válida en sh) para que quepan en la página.
"""
import os

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ANCHO = 70


def partir(linea):
    if len(linea) <= ANCHO:
        return [linea]
    previa = linea[:len(linea) - len(linea.lstrip(" "))]
    sangria = previa + "    "
    linea = linea.lstrip(" ")
    out, actual = [], previa
    palabras = []
    for pal in linea.split(" "):  # una palabra sin espacios más ancha que la página (p. ej. un digest) se trocea
        while len(pal) > ANCHO - 8:
            palabras.append(pal[:ANCHO - 8])
            pal = pal[ANCHO - 8:]
        palabras.append(pal)
    for pal in palabras:
        if actual.strip() and len(actual) + 1 + len(pal) > ANCHO - 2:
            out.append(actual + " \\")
            actual = sangria + pal
        else:
            actual = (actual + " " + pal) if actual.strip() else actual + pal
    out.append(actual)
    return out


def bloque(ruta, titulo, filtro=None):
    txt = open(os.path.join(R, ruta), encoding="utf-8").read().rstrip("\n").split("\n")
    if filtro:
        txt = [l for l in txt if filtro(l)]
    lineas = [p for l in txt for p in partir(l.replace("\t", "    "))]
    ruta_tex = ruta.replace("_", "\\_").replace("/", "/\\allowbreak ").replace("-", "-\\allowbreak ")
    print("\\paragraph{%s}\\mbox{}\\\\ {\\small\\texttt{%s}}" % (titulo, ruta_tex))
    print("{\\scriptsize\n\\begin{verbatim}")
    print("\n".join(lineas))
    print("\\end{verbatim}\n}\n")


print(r"""\Anexo{Configuraciones completas del modelo GNS3}
\label{anexo:configs}

Este anexo reúne las configuraciones de todos los nodos del modelo emulado, descritas en la sección~\ref{sec:descripcion_solucion}. Se generan con el script \texttt{generar\_\allowbreak configs.py} a partir de \texttt{modelo.py} y corresponden al perfil de temporizadores P0; el perfil P1 se aplica en caliente. Se reproducen tal como están en la carpeta \texttt{Desarrollo} del repositorio; solo se parten las líneas largas con el carácter de continuación \texttt{\textbackslash}. De los archivos \texttt{daemons} se muestran únicamente los procesos activos.
""")

print("\\section*{A.1 Routers FRRouting}\n")
for n in ["C1", "C2", "D1A-R", "D2A-R", "D1B-R", "D2B-R"]:
    print("\\subsection*{%s}\n" % n)
    bloque("configs/frr/%s/frr.conf" % n, "Configuración de enrutamiento.")
    bloque("configs/frr/%s/daemons" % n, "Procesos activos.", lambda l: l.endswith("=yes"))
    bloque("configs/frr/%s/arranque.sh" % n, "Preparación del contenedor.")

print("\\section*{A.2 Conmutadores Open vSwitch}\n")
for n in ["D1A-SW", "D2A-SW", "D1B-SW", "D2B-SW", "AA1", "AA2", "AA3", "AB1"]:
    print("\\subsection*{%s}\n" % n)
    bloque("configs/ovs/%s.sh" % n, "Puente, VLAN, RSTP y agregados.")

print("\\section*{A.3 Hosts y servidores}\n")
for n in ["H10", "H20", "H30", "H40", "SRV1", "SRV2"]:
    bloque("configs/hosts/%s.interfaces" % n, "%s." % n)

print("\\section*{A.4 Imágenes Docker propias}\n")
bloque("gns3/docker/campus-ovs/Dockerfile", "Imagen de los conmutadores.")
bloque("gns3/docker/campus-ovs/campus-bonds.sh", "Creación de los agregados LACP.")
bloque("gns3/docker/campus-host/Dockerfile", "Imagen de hosts y servidores.")

print(r"""\Anexo{Configuraciones completas del modelo Packet Tracer}
\label{anexo:configs_pt}

Este anexo reúne la configuración en ejecución de los diez equipos de red del modelo de Cisco Packet Tracer 9.0.1, leída el 15/12/2026 del archivo del modelo y guardada en la carpeta \texttt{Desarrollo/\allowbreak configs/\allowbreak pt} del repositorio. Corresponde al perfil P0. Para abreviar se omiten las interfaces sin configuración y los puertos sin uso, que están desactivados. Las VLAN no aparecen en la configuración en ejecución porque IOS las guarda aparte, por lo que se listan al final.
""")
print("\\section*{B.1 Núcleo}\n")
for n in ["C1", "C2"]:
    bloque("configs/pt/%s.txt" % n, "%s." % n)
print("\\section*{B.2 Distribución}\n")
for n in ["D1A", "D2A", "D1B", "D2B"]:
    bloque("configs/pt/%s.txt" % n, "%s." % n)
print("\\section*{B.3 Acceso}\n")
for n in ["AA1", "AA2", "AA3", "AB1"]:
    bloque("configs/pt/%s.txt" % n, "%s." % n)
print("\\section*{B.4 VLAN}\n")
bloque("configs/pt/vlans.txt", "VLAN definidas.")
