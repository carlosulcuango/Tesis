# SPEC.md — Evaluación comparada de convergencia L2/L3 y congestión en una red de campus jerárquica (GNS3 vs. Cisco Packet Tracer)

| Campo | Valor |
|---|---|
| Proyecto | TFG · Tema 2 · ITI (Ingeniería en Tecnologías de la Información) |
| Período / sede | B26 · Quito |
| Duración | 10 semanas |
| Ejecutor | 1 estudiante · Tutor: 1 docente |
| Estado del documento | Borrador v0.4 — candidata a v1.0. Incorpora los resultados de V‑01, V‑03 y V‑04. Se congela como v1.0 (hito H1) cuando el tutor apruebe las decisiones abiertas de §13. Cambios en §19 |
| Fuente | Propuesta de TFG «Tema 2 — Emulación GNS3 y Simulación Packet Tracer» |
| Plataforma de ejecución | Una computadora con Linux (Ubuntu 26.04, 8 GB de RAM); GNS3 instalado de forma nativa, con todos los nodos en contenedores Docker (§5.2, §5.4, D‑11, D‑14) |
| Herramientas | **Exclusivamente** las de «Tecnologías sugeridas» de la propuesta (ver §5.1) |

> **Convenciones.** «DEBE» indica un requisito obligatorio; «DEBERÍA», uno recomendado; «PUEDE», uno opcional. Los valores marcados con `⟨TBD⟩` se fijan durante la planificación (semanas 1–2) y se registran en §13 (Registro de decisiones).

---

## 1. Propósito y contexto

### 1.1 Propósito
Construir **dos modelos funcionalmente equivalentes** de una arquitectura de campus jerárquica de tres capas (núcleo, distribución y acceso): uno **emulado en GNS3**, con sistemas operativos de red reales, y otro **simulado en Cisco Packet Tracer**. Sobre ambos se ejecuta un **catálogo idéntico de escenarios** de congestión y falla para medir la convergencia de capa 2 y de capa 3 y el comportamiento ante la saturación. Al final se comparan la fidelidad y los límites de aplicabilidad de cada técnica.

### 1.2 Restricción de diseño (no negociable)
El trabajo **NO** accede al plano de gestión de la infraestructura institucional, **NO** lee sus configuraciones y **NO** interviene sobre sus equipos. La única entrada procedente de la red real son los **valores de goodput y retardo medidos desde el extremo cliente** que aporta el tema complementario (caracterización del desempeño extremo a extremo).

### 1.3 Declaración de validez (obligatoria en el informe)
Los modelos representan una **arquitectura de referencia**, no la red institucional. La correspondencia con la red real se limita a los parámetros de goodput y retardo medidos desde el extremo cliente. El modelo no reproduce las condiciones físicas ni radioeléctricas.

### 1.4 Marco metodológico
Conforme a la propuesta, el trabajo sigue el ciclo de vida de red **PPDIOO** en sus fases de planificación y diseño, con validación experimental sobre los modelos:

| Fase PPDIOO | Aplicación en el proyecto | Semanas |
|---|---|---|
| Planificar | Requisitos, decisiones §13, verificaciones previas §5.5 | 1–2 |
| Diseñar | Arquitectura de referencia (§4) y su construcción en GNS3 y PT como validación del diseño (§6, §7) | 1–5 |
| Validación experimental | Parametrización, catálogo de escenarios y análisis comparado (§8–§11) | 6–9 |

Las fases de Implementar, Operar y Optimizar quedan fuera del alcance, porque el trabajo no interviene sobre la red real (§1.2). Las recomendaciones de diseño (§11.3) son la entrada para una futura fase de Optimizar.

---

## 2. Objetivos y trazabilidad

| ID | Objetivo específico | Entregables | Secciones del SPEC |
|---|---|---|---|
| OE1 | Definir la arquitectura de referencia | E3 Documento de arquitectura | §4, §5 |
| OE2 | Construir el modelo GNS3 y el modelo PT, verificar su correspondencia funcional y parametrizarlos con el goodput y el retardo medidos | E1, E2, informe de correspondencia, E4 Documento de parametrización | §6, §7, §8 |
| OE3 | Diseñar y ejecutar un catálogo idéntico de escenarios | E5 Catálogo y resultados | §9, §10 |
| OE4 | Comparar las técnicas y elaborar la matriz de hallazgos | E6 Informe comparado, E7 Matriz | §11 |

Los objetivos coinciden con los cuatro objetivos específicos del Capítulo I del informe. Respecto de la propuesta, que enunciaba cinco, la construcción y la parametrización de los modelos se agrupan en OE2 (D‑16, pendiente de registrar su aprobación con fecha).

---

## 3. Alcance

### 3.1 Dentro del alcance
- Arquitectura jerárquica de 3 capas con IEEE 802.1Q, troncales redundantes, IEEE 802.1AX (LACP), IEEE 802.1w (RSTP), IGP entre segmentos y FHRP.
- Dos modelos (GNS3 y PT) documentados, versionados y reproducibles.
- Parametrización con los valores medidos desde el extremo cliente.
- Escenarios: saturación de troncal, caída de enlace de distribución, pérdida de nodo de distribución y alteración de la topología redundante (desplazamiento del puente raíz).
- Medición de T_L2, T_L3 (desglosado) y T_FHRP, rutas alternativas en la FIB y efecto del descarte sobre el control de congestión de TCP.
- Análisis comparado, matriz de hallazgos y recomendaciones de diseño.

### 3.2 Fuera del alcance
Las exclusiones de la propuesta se mantienen sin cambios:
- Configuraciones reales, plano de gestión, SNMP/NETCONF y contadores de la red institucional.
- Intervención sobre la red real o aplicación de las recomendaciones.
- Capa física y radioeléctrica (Wi‑Fi).
- Servicios, aplicaciones y bases de datos.
- Cortafuegos perimetral, NAT y servicios del ISP.
- QoS por clase y disciplinas de cola avanzadas (AQM, CBWFQ, etc.).
- Pruebas de intrusión o de vulnerabilidades.
- Volumen real de tráfico (solo se usa tráfico sintético controlado).
- Imágenes sin licencia lícita.
- **IPv6**: queda fuera de la línea base. Solo PUEDE incorporarse como extensión (OSPFv3) si el calendario lo permite (ver D‑05).

---

## 4. Arquitectura de referencia

### 4.1 Topología lógica

```
                         ┌───────────┐   L3 /30   ┌───────────┐
                         │    C1     │────────────│    C2     │      NÚCLEO
                         └─┬───────┬─┘            └─┬───────┬─┘   (OSPF área 0)
              L3 /30 ┌─────┘       └──────┐  ┌──────┘       └─────┐
                     │           (malla completa C↔D)             │
              ┌──────┴────┐   L2 Po (LACP)  ┌───────────┐  ┌───────────┐  ┌───────────┐
 BLOQUE A     │   D1A     │═════════════════│   D2A     │  │   D1B     │══│   D2B     │  BLOQUE B
 (usuarios)   │ raíz RSTP │                 │ raíz sec. │  │ raíz RSTP │  │ raíz sec. │  (servidores)
              │ VRRP mstr │                 │ VRRP bkp  │  └─────┬─────┘  └─────┬─────┘
              └─┬───┬───┬─┘                 └─┬───┬───┬─┘        └──────┬───────┘
                │   │   └──────────┐ ┌────────┘   │   │                 │
                │   └────────┐ ┌───┼─┘ ┌──────────┘   │              ┌──┴──┐
              ┌─┴──┐       ┌─┴─┴┐ ┌┴───┴┐            ┌─┴──┐           │ AB1 │  ACCESO
              │AA1 │       │AA2 │ │ AA3 │ (doble     │... │           └──┬──┘
              └─┬──┘       └─┬──┘ └──┬──┘ uplink)    └────┘              │
              hosts        hosts   hosts                              SRV1..n
```

- **Núcleo:** C1 y C2, routers L3 con enlaces punto a punto /30 entre sí y hacia cada nodo de distribución (malla completa C↔D).
- **Distribución:** dos bloques. Cada bloque tiene un par de nodos de distribución unidos entre sí por un Port‑Channel L2 (LACP, 2 miembros). Cada par es frontera L2/L3: aloja las SVI/VIF, el FHRP y el OSPF.
- **Acceso:** bloque A con 3 switches de acceso (AA1–AA3) y bloque B con 1 (AB1). Cada switch de acceso tiene **doble uplink**, uno a cada nodo de distribución del bloque. **AA1 usa uplinks LACP de 2 miembros hacia D1A** para poder ensayar la caída de un miembro del bundle.
- **Nodos finales:** hosts de usuario en el bloque A y servidores (destino iperf3) en el bloque B.

Según la observación de la propuesta, la fidelidad se concentra en el núcleo y la distribución. La capa de acceso se representa con el mínimo de nodos que permite los escenarios.

### 4.2 Plan de VLAN

| VLAN | Nombre | Bloque | Subred IPv4 | Gateway virtual (FHRP) | D1 real | D2 real |
|---|---|---|---|---|---|---|
| 10 | ADMINISTRATIVOS | A | 10.10.10.0/24 | .1 | .2 | .3 |
| 20 | DOCENTES | A | 10.10.20.0/24 | .1 | .2 | .3 |
| 30 | ESTUDIANTES | A | 10.10.30.0/23 | .1 | .2 | .3 |
| 40 | LABORATORIOS | A | 10.10.40.0/24 | .1 | .2 | .3 |
| 100 | SERVIDORES | B | 10.20.100.0/24 | .1 | .2 | .3 |
| 99 | GESTION‑MODELO | A y B | 10.99.0.0/24 | — | — | — |
| 999 | NATIVA‑NO‑USADA | todas | — | — | — | — |

Reglas:
- La VLAN nativa de todos los troncales es la 999 (sin hosts). Las VLAN permitidas en cada troncal se enumeran explícitamente.
- La VLAN 99 sirve solo para gestionar **el modelo**. No tiene relación con la red institucional.

### 4.3 Direccionamiento de infraestructura

| Elemento | Rango | Asignación |
|---|---|---|
| Loopbacks (router‑id OSPF) | 10.0.0.0/24 | C1 .1, C2 .2, D1A .11, D2A .12, D1B .21, D2B .22 |
| Enlaces P2P núcleo/distribución | 10.255.0.0/24 en /30 | El enlace n‑ésimo usa 10.255.0.4n/30; el primer equipo nombrado toma .1 y el segundo .2 (tabla siguiente) |
| Gestión de nodos del modelo | 10.99.0.0/24 | .11–.99 |

Packet Tracer 9.0.1 rechaza las máscaras /31 en enlaces enrutados («Bad mask /31», V‑03), así que **ambos** modelos usan /30 dentro del mismo rango para conservar la equivalencia (D‑09):

| n | Enlace | Subred | Direcciones | n | Enlace | Subred | Direcciones |
|---|---|---|---|---|---|---|---|
| 0 | C1‑C2 | 10.255.0.0/30 | .1 / .2 | 5 | C2‑D1A | 10.255.0.20/30 | .21 / .22 |
| 1 | C1‑D1A | 10.255.0.4/30 | .5 / .6 | 6 | C2‑D2A | 10.255.0.24/30 | .25 / .26 |
| 2 | C1‑D2A | 10.255.0.8/30 | .9 / .10 | 7 | C2‑D1B | 10.255.0.28/30 | .29 / .30 |
| 3 | C1‑D1B | 10.255.0.12/30 | .13 / .14 | 8 | C2‑D2B | 10.255.0.32/30 | .33 / .34 |
| 4 | C1‑D2B | 10.255.0.16/30 | .17 / .18 | | | | |

### 4.4 Selección de protocolos

| Función | Estándar | GNS3 (FRRouting + Open vSwitch, en Docker) | Packet Tracer (Catalyst 3650‑24PS y 2960‑24TT) | Justificación |
|---|---|---|---|---|
| Segmentación | IEEE 802.1Q | Open vSwitch (OVS) | Catalyst 2960/3650 | Soporte nativo en ambos |
| Agregación | IEEE 802.1AX (LACP) | *Bonding* 802.3ad del núcleo Linux (`lacp_rate fast`, hash `layer3+4`) creado en el contenedor OVS y conectado a Open vSwitch como un puerto (D‑15) | `channel-group N mode active` | LACP en ambos; PAgP descartado por ser propietario |
| Árbol de expansión | IEEE 802.1w | OVS RSTP (instancia única), con costes fijados: agregado 3 y troncal suelto 4, como en PT | `spanning-tree mode rapid-pvst` | Ver divergencia DV‑01 |
| IGP | OSPFv2, área única 0 | FRRouting (`ospfd`) | IOS (3650) | Común a ambos entornos y abierto; EIGRP descartado por ser de origen propietario y no estar disponible de forma equivalente en ambos entornos |
| FHRP | RFC 9568 (VRRPv3) | VRRPv3 con `vrrpd` de FRRouting sobre interfaces *macvlan* (VRID = número de VLAN) | **HSRPv2** | Packet Tracer 9.0.1 no implementa VRRP (V‑03). Ver DV‑02 |
| Detección rápida | BFD (RFC 5880) | Solo extensión opcional | No soportado | Excluido de la comparación |

**Temporizadores de línea base (idénticos en ambos entornos cuando la plataforma lo permite):**

| Parámetro | Perfil P0 «por defecto» | Perfil P1 «ajustado» |
|---|---|---|
| OSPF hello / dead | 10 s / 40 s | 1 s / 4 s |
| OSPF SPF throttle (FRR) | por defecto | `timers throttle spf 0 50 1000` (si es aplicable) |
| VRRP advert / HSRP hello‑hold | 1 s / (≈3,6 s master‑down) · HSRP 3 s / 10 s | VRRP 1 s · HSRP 1 s / 3 s |
| Preempt FHRP | activado, retardo 0 s | activado, retardo 0 s |
| LACP rate | GNS3: fast (1 s, configurado) · PT: no configurable; se observan LACPDU cada 1 s | igual que P0 |
| RSTP | por defecto (hello 2 s) | por defecto (en GNS3, OVS 2.17 no permite cambiar el hello) |

Resultado de V‑03 en Packet Tracer 9.0.1: los temporizadores OSPF 1 s / 4 s y HSRP 1 s / 3 s se aceptan y quedan en vigor. `lacp rate fast` no existe, pero el *Event List* muestra LACPDU cada 1 s (DV‑08). En GNS3 la tasa rápida está activa en los dos extremos y el periodo medido es de 1 040 ms (mín. 1 038, máx. 1 042; `data/raw/gns3/lacp-periodo/`). Los temporizadores HSRP no se guardan en el `.pkt`: el procedimiento de P1 en PT DEBE volver a aplicarlos tras abrir el archivo y verificarlos con `show standby` (DV‑09). Lo que la versión instalada no admita se registra como divergencia en §7.1, no se aproxima.

**Alineación de roles (línea base):** D1x es **raíz RSTP** (prioridad 4096) y **maestro FHRP** (prioridad 110) de todas las VLAN de su bloque. D2x es raíz secundaria (8192) y respaldo FHRP (100). El escenario E4 rompe deliberadamente esta alineación.

---

## 5. Plataforma e inventario de nodos

### 5.1 Herramientas del proyecto (lista cerrada)

El proyecto usa **solo** las herramientas enumeradas en la propuesta. Para incorporar cualquier otra, primero hay que registrar una decisión en §13 con la aprobación del tutor.

| Herramienta (según propuesta) | Uso en el proyecto |
|---|---|
| **GNS3** (interfaz y servidor instalados de forma nativa en Linux) | Emulación. Todos los nodos se ejecutan como contenedores Docker (D‑14). También se usan sus funciones integradas: captura de enlaces, filtros de enlace (retardo, *jitter*, pérdida), suspensión de enlaces y API REST |
| **Cisco Packet Tracer** (cuenta en Cisco Networking Academy) | Simulación, incluidos el modo simulación (*Event List*) y el *Traffic Generator* |
| **Oracle VirtualBox o VMware Workstation Pro** | **No se usa.** La propuesta los sugiere para la GNS3 VM, que solo hace falta en sistemas sin KVM ni Docker nativos. La computadora de ejecución funciona con Linux, por lo que el servidor GNS3 se instala directamente (D‑11) |
| **VyOS** | **No se usa** (D‑14). Cada nodo VyOS es una máquina virtual de ≈ 1 GB de RAM, y los seis necesarios no caben en los 8 GB de la computadora de ejecución. Se sustituye por FRRouting, que es el motor de enrutamiento que VyOS integra |
| **FRRouting** | Núcleo y función L3 de la distribución, en contenedor Docker (imagen oficial, versión en D‑07): OSPF y VRRP. Sus logs con marca temporal en milisegundos sirven para medir intervalos **dentro de cada nodo** (T_spf, instalación en la FIB) según §10.2. El conformado de tráfico de estos nodos se hace con `tc` de Linux (§8.2) |
| **Open vSwitch** | Conmutación: 802.1Q, RSTP, LACP, contadores por puerto, cola de salida `linux-htb` de una sola clase (§8.2) |
| **VPCS** | Pruebas rápidas de alcanzabilidad |
| **Contenedores Docker livianos** con utilidades de red | Hosts y servidores con iperf3, fping, mtr y tcpdump |
| **iperf3** (TCP/UDP) | Tráfico de fondo y de saturación. Su salida JSON da goodput, retransmisiones, cwnd y RTT por intervalo |
| **fping** | Sonda de alta frecuencia con marca temporal para medir el corte de servicio |
| **mtr** | Verificación del camino y de la ruta alternativa efectiva |
| **Wireshark** (incluye tshark) | Análisis de BPDU, OSPF, VRRP y LACPDU. tshark exporta los campos a CSV |
| **tcpdump** | Captura dentro de los contenedores |
| **draw.io (diagrams.net)** | Diagramas de arquitectura y de escenarios |
| **Python + pandas + matplotlib** (o **LibreOffice Calc**) | Consolidación, estadística y gráficos. Solo se usa la biblioteca estándar de Python más pandas y matplotlib |
| **Git** | Versionado de configuraciones, proyectos, scripts y datos |

### 5.2 Plataforma GNS3

| Capa | Nodo | Implementación |
|---|---|---|
| Núcleo | C1, C2 | FRRouting (Docker) |
| Distribución | D1A, D2A, D1B, D2B | **Nodo lógico** = Open vSwitch (L2: RSTP, LACP, troncales) + FRRouting (L3: subinterfaces 802.1Q, VRRP, OSPF), unidos por un troncal 802.1Q interno |
| Acceso | AA1–AA3, AB1 | Open vSwitch (Docker) |
| Hosts y servidores | — | Contenedores Docker (Alpine) + VPCS |

Un «nodo de distribución» consta de dos nodos GNS3 (`D1A‑SW` + `D1A‑R`). En el escenario E3 se detienen ambos simultáneamente con el mismo script.

El servidor GNS3 se ejecuta de forma nativa en la computadora con Linux, sin GNS3 VM ni hipervisor de escritorio, y arranca todos los nodos como contenedores Docker. Los contenedores comparten el núcleo y el reloj de la computadora. La línea base no usa QEMU/KVM.

Las imágenes, con versión, origen, *digest* y licencia, se registran en `gns3/imagenes.md` (D‑07). La imagen de hosts y servidores es propia y se construye sobre Alpine con el `Dockerfile` versionado en `gns3/docker/campus-host/`.

### 5.3 Inventario

| Rol | Cant. | Imagen |
|---|---|---|
| Núcleo C1, C2 | 2 | FRRouting (Docker) |
| Distribución L3 (Dx‑R) | 4 | FRRouting (Docker) |
| Distribución L2 (Dx‑SW) | 4 | Imagen propia `campus-ovs` = imagen Open vSwitch de GNS3 + `iproute2` de Alpine, que crea los *bonds* 802.3ad al arrancar (D‑15) |
| Acceso | 4 | Imagen propia `campus-ovs` |
| Hosts de usuario | 4 | Imagen propia sobre Alpine con iperf3, fping, mtr y tcpdump |
| Servidores | 2 | Imagen propia sobre Alpine (iperf3 en modo servidor) |
| VPCS | 0–2 | integrado (solo pruebas rápidas) |
| **Total** | **20** | **Medido en V‑04: ≈ 278 MiB los 20 contenedores, ≈ 89 MiB uBridge y ≈ 76 MiB el servidor GNS3**, sin tráfico |

La cifra medida corresponde al modelo en reposo. Con tráfico iperf3 se vuelve a medir en la prueba de capacidad de la semana 6 (D‑06).

### 5.4 Equipos de ejecución
Las mediciones de los escenarios (E0–E4), en GNS3 y en Packet Tracer, se ejecutan en **una única computadora con Linux** (D‑11). La computadora del estudiante se usa para preparar configuraciones, scripts y documentación. Sus resultados no entran en el análisis.

**Computadora de ejecución identificada** (V‑04):

| Característica | Valor |
|---|---|
| Propietario | Universidad Tecnológica Indoamérica (computadora de la universidad asignada al estudiante) |
| Modelo | Ensamblada; placa base ASUS P8H61‑M LX R2.0 |
| Sistema operativo | Ubuntu 26.04.1 LTS, núcleo 7.0.0‑44 |
| CPU | Intel Core i5‑3330, 3,0 GHz (hasta 3,2 GHz), 4 núcleos / 4 hilos, VT‑x habilitado |
| RAM | 8 GB (6,9 GiB disponibles para el sistema) + 4 GiB de *swap* |
| Disco | SSD Kingston SA400S37240G de 240 GB; 219 GB en la partición raíz, con 194 GB libres al instalar |
| Acceso | Presencial y remoto por escritorio remoto |
| Disponibilidad en las semanas 6–8 | Confirmada por el estudiante (25/11/2026) |

**Requisitos de la computadora de ejecución** (se comprueban en V‑04):
- **Sistema operativo** Linux, con Docker disponible para el servidor GNS3 nativo.
- **CPU** de 4 núcleos o más. La virtualización por hardware no es necesaria con nodos en contenedores (D‑14).
- **RAM** mínima de 8 GB. El modelo en reposo ocupa menos de 0,5 GB (§5.3), y el resto queda para el sistema, el tráfico de prueba y las capturas.
- **Disco** con al menos 40 GB libres.
- **Permisos** de administrador para instalar el software.
- **AppArmor:** Ubuntu 26.04 aplica a `/usr/lib/frr/vrrpd` un perfil que no permite sockets *raw*, también dentro de los contenedores. Se amplía, sin modificar el perfil original, con `/etc/apparmor.d/local/vrrpd` (`capability net_raw,`) y se recarga con `apparmor_parser -r` (D‑03). Es la única configuración del sistema que requiere el modelo.
- **Persistencia:** lo instalado y los datos DEBEN conservarse al apagar. En la computadora identificada se observó que lo instalado se conservó tras apagados completos (23 y 24/11/2026).
- **Internet** para iniciar sesión en Packet Tracer (Cisco Networking Academy) y para el *push* a Git.
- **Software** (versiones exactas fijadas en D‑07):
  - GNS3 (interfaz y servidor) y Docker.
  - Cisco Packet Tracer.
  - Wireshark (con tshark).
  - Python 3 con pandas y matplotlib, o LibreOffice Calc.
  - Git.
  - draw.io.

**Reglas de ejecución:**
- **Aislamiento.** El proyecto GNS3 NO DEBE contener nodos *Cloud* o *NAT* puenteados a la tarjeta de red física de la computadora. Si las BPDU, los mensajes OSPF, VRRP o las LACPDU del modelo salieran a la red de la universidad, sería una intervención sobre la infraestructura y violaría §1.2. Se comprueba capturando en la tarjeta física: no DEBE aparecer ninguna trama del modelo. En V‑04 (90 s de captura) no apareció ninguna de las MAC del modelo. La captura solo se conserva como *hash* SHA‑256 y conteos, porque contiene tráfico ajeno. En E0 se repite con un filtro que guarda únicamente las tramas con MAC del modelo.
- **Una sola computadora por campaña.** Toda la matriz de §9.4 se ejecuta en la misma computadora, y su identificador se registra en `meta.json`. Mezclar equipos añade una variación que no se debe a la técnica.
- **Separación de campañas.** Packet Tracer NO DEBE estar abierto mientras se mide en GNS3, y el servidor GNS3 DEBE estar detenido mientras se mide en Packet Tracer. Ambos compiten por la misma CPU y memoria (R‑04).
- **Escritorio remoto.** La sesión remota se cierra mientras corre una campaña GNS3, porque su codificación de vídeo consume CPU (R‑04).
- **Tiempo de máquina.** Los escenarios obligatorios requieren unas 10,8 h de ejecución automatizada, medidas el 17/12/2026 (§9.4); los opcionales no se han medido. Se deja la computadora ejecutando sin supervisión (R‑09).
- **Respaldo.** *Push* a Git de `data/raw` al final de cada sesión (R‑08).

### 5.5 Verificaciones previas (semana 1)
Estas pruebas se hacen antes de congelar el SPEC, porque sus resultados cambian decisiones de §13:

| ID | Verificación | Método | Decide | Resultado (evidencia en `data/raw/`) |
|---|---|---|---|---|
| V‑01 | Propagación de la pérdida de portadora en GNS3 | Para cada tipo de nodo (FRRouting, OVS y hosts en Docker) y cada forma de inyección (desactivar interfaz, puerto *down* en OVS, suspender enlace, detener nodo), observar con Wireshark y con el estado de interfaz **en ambos extremos** si el extremo remoto detecta la caída | D‑13, §9.2 | **Superada (30/11/2026).** 25 combinaciones repetidas con capturas en el extremo remoto y tras D‑15: el remoto no pierde la portadora en ninguna forma de inyección (DV‑07); las tramas dejan de llegar en el instante de la inyección. Tras D‑15, los miembros de un bond se inyectan con `ip link down` (`data/raw/gns3/V-01/`) |
| V‑02 | Anclaje temporal | Comprobar que el evento ancla de cada nodo (§10.2) aparece en el log de FRRouting y en la captura, y medir su desfase | §10.2 | **Superada (26/11/2026).** El LSU aparece en la captura unos 3 ms después que en el log de FRRouting (mediana 2,9–3,6 ms; extremos 0,8 y 4,3 ms): es el tiempo de envío de ospfd, no un desfase de relojes. Es menor que la resolución de 10 ms, no se aplica y se registra en `meta.json` (`data/raw/gns3/pruebas-arp-V02/`) |
| V‑03 | Soporte en Packet Tracer | Máscaras /31, `lacp rate fast`, temporizadores HSRP 1 s / 3 s, ausencia o presencia de VRRP, ECMP en OSPF. Además, resolución de la columna *Time (sec)* del *Event List* e intervalo mínimo de la sonda | D‑03, D‑09, §4.4, §10.3 | **Hecha (PT 9.0.1).** /31 rechazado; sin VRRP; sin `lacp rate fast` (LACPDU observadas cada 1 s); LACP activo, HSRPv2 y ECMP en OSPF funcionan; HSRP 1/3 y OSPF 1/4 aceptados. Tiempo interno con resolución de 1 ms. `ping` sin opción de intervalo: una sonda por segundo. Interfaz (17/12/2026): *Time (sec)* con 3 decimales (1 ms); *PDU Information* no muestra tiempo; PDU complejo periódico con intervalo mínimo de 0,001 s y máximo de 1 000 000 s; con 10 ms, el periodo real medido es exactamente 10 ms (propuesta de sonda de PT, igual que `fping -p 10`) (`data/raw/pt/V-03/interfaz-2026-12-17/`). Línea base a 10 ms (19/12/2026): con el ARP resuelto, 0 pérdidas en 99 sondas; recién abierto el `.pkt`, 11 de 31 descartadas en los primeros 150 ms porque los routers no tienen el ARP del siguiente salto (`data/raw/pt/V-03/sonda-10ms-2026-12-19/`) |
| V‑04 | Computadora de ejecución | Requisitos de §5.4, rendimiento del servidor GNS3 con el inventario de §5.3 y prueba de aislamiento | D‑11, D‑06 | **Superada salvo la RAM (D‑11).** 20 contenedores ≈ 278 MiB; CPU en reposo 10,8 % (máx. 17 %); con iperf3, máx. 69 % en E0 y E1a y 77 % en la piloto. Aislamiento: 0 tramas del modelo en la tarjeta física con captura filtrada durante E0 (30/11/2026). La RAM (6,9 GiB frente a 16 GB) es del equipo y queda como límite (`data/raw/gns3/V-04/`) |

---

## 6. Requisitos funcionales de los modelos

| ID | Requisito | Verificación |
|---|---|---|
| RF‑01 | Ambos modelos DEBEN implementar la topología y el plan de §4 sin desviaciones no documentadas | Revisión de diagramas y configuraciones |
| RF‑02 | Todos los hosts DEBEN alcanzar todos los servidores y los gateways de su VLAN | Matriz de ping completa (pérdida 0 %) |
| RF‑03 | El aislamiento entre VLAN en L2 DEBE ser efectivo; el tráfico inter‑VLAN solo DEBE pasar por L3 | Captura con Wireshark y verificación de etiquetas |
| RF‑04 | RSTP DEBE converger con D1x como raíz y sin bucles | `show spanning-tree` / `ovs-appctl rstp/show` |
| RF‑05 | Los Port‑Channel DEBEN negociarse vía LACP con todos los miembros activos | `show etherchannel summary` / `/proc/net/bonding/bond*` en los switches OVS |
| RF‑06 | OSPF DEBE formar adyacencias FULL en todos los enlaces P2P y la FIB DEBE contener rutas ECMP núcleo‑distribución | `show ip ospf neighbor`, `show ip route` |
| RF‑07 | El FHRP DEBE presentar a D1x como maestro y a D2x como respaldo en todas las VLAN | `show vrrp` / `show standby brief` |
| RF‑08 | Los modelos DEBEN arrancar a un estado operativo reproducible solo con los archivos del repositorio | Procedimiento de arranque en frío (§12) |
| RF‑09 | El modelo GNS3 DEBE exportarse como proyecto portable (`.gns3project`). Las imágenes Docker (FRRouting, OVS y hosts) se referencian mediante sus appliances `.gns3a`, con versión y *digest* registrados | Importación en un equipo limpio |

### 6.1 Requisitos no funcionales

| ID | Requisito |
|---|---|
| RNF‑01 | **Reproducibilidad.** Configuraciones, scripts y datos crudos versionados en Git. Cada ejecución queda identificada por su commit. |
| RNF‑02 | **Herramientas.** Solo se usan las de §5.1, todas gratuitas o de código abierto. No se usan imágenes propietarias de fabricante en GNS3. |
| RNF‑03 | **Resolución temporal.** La medición de convergencia en GNS3 DEBE tener una resolución ≤ 10 ms. |
| RNF‑04 | **Coherencia temporal.** Nunca se restan marcas de relojes distintos. Las capturas pcap (`tcpdump` en la red de cada nodo), `fping` y los logs de FRRouting se ejecutan en la computadora de ejecución o en contenedores que comparten su reloj, y con ellas se fijan t₀ y T_out. V‑02 confirma que las marcas de los logs son directamente comparables con las de las capturas; si no lo fueran, se aplica el anclaje de §10.2. |
| RNF‑05 | **Documentación.** Todo en español, en Markdown dentro del repositorio, exportable a PDF para el informe. |

---

## 7. Verificación de correspondencia funcional (GNS3 ↔ PT)

Antes de ejecutar escenarios se DEBE completar y firmar con el tutor la **matriz de correspondencia** (`docs/correspondencia.md`):

| Ítem | GNS3 | PT | ¿Equivalente? | Observación |
|---|---|---|---|---|
| Raíz RSTP por VLAN | | | | OVS: instancia única · PT: por VLAN (DV‑01) |
| Puertos alternate/backup en cada acceso | | | | |
| Miembros activos por Port‑Channel | | | | |
| Vecinos OSPF y estado | | | | |
| Entradas de FIB hacia 10.20.100.0/24 desde cada Dx | | | | ECMP |
| Maestro/respaldo FHRP por VLAN | | | | VRRP vs. HSRP (DV‑02) |
| Matriz de alcanzabilidad | | | | |
| Traceroute host→servidor (camino) | | | | |

**Criterio de salida (hito H2):** todos los ítems deben estar en «Equivalente» o en «Divergencia documentada» con su causa atribuida.

### 7.1 Divergencias estructurales conocidas a priori

| ID | Divergencia | Tratamiento |
|---|---|---|
| DV‑01 | OVS ejecuta RSTP de instancia única; PT ejecuta rapid‑PVST por VLAN | Igual raíz y prioridades para todas las VLAN, de modo que el árbol sea idéntico. Se registra como límite de equivalencia |
| DV‑02 | VRRPv3 (GNS3) frente a HSRPv2 (PT) | Temporizadores alineados (perfil P1). La comparación FHRP es funcional, no de protocolo idéntico |
| DV‑03 | PT no ejecuta un reloj real: el modo realtime no es fiable en milisegundos y muestra pérdidas esporádicas de ping (5–15 % hacia SRV2 con el modelo estable; más justo tras abrir el `.pkt`, también en el modelo previo a los cambios del 15/12/2026) que no se reproducen en simulación | Medición en modo simulación por eventos (§10.3). RF‑02 en PT se comprueba también en simulación: matriz de 11 PDU con 11/11 respuestas (15/12/2026) |
| DV‑04 | PT no modela colas, buffers ni TCP de forma fiel. **Además, PT no puede simular la saturación de E1a** (ensayo del 25/12/2026, [`data/raw/pt/ensayo-2026-12-19/`](data/raw/pt/ensayo-2026-12-19/resultado.md)): para superar el 120 % del uplink de 100 Mbit/s hace falta un PDU de 1 472 B cada ≈ 0,1 ms, y el intervalo mínimo probado en PT es 1 ms (≈ 11,8 Mbit/s por PDU). Con UDP cada 1 o 2 ms, PT se congela entre 70 y 400 ms simulados; cada 10 ms funciona. Las pilas de llamadas del congelamiento ([`pilas-congelamiento-E1a.txt`](data/raw/pt/ensayo-2026-12-19/pilas-congelamiento-E1a.txt)) muestran la causa: el hilo único de PT se satura redibujando la *Event List* y, con el panel oculto, procesando cada trama en el motor (copia de cabeceras y conmutación). No es falta de memoria ni de CPU del equipo. Con saturación ICMP, el búfer de eventos se llena en ≈ 150 ms simulados y no deja una ventana medible | E1 en PT se limita a lo observable; la diferencia es un resultado (§11). **Propuesta (requiere aprobación del tutor):** E1a se mide solo en GNS3; en PT se declara no ejecutable a la tasa de saturación y se informa como límite de la herramienta, con la evidencia del ensayo. La fila E1a de §9.4 (n en PT) y la columna PT de T‑sat se ajustan cuando se apruebe |
| DV‑05 | PT no permite inyectar retardo ni limitar ancho de banda arbitrarios | La parametrización en PT se limita a velocidades de interfaz (§8.3) |
| DV‑06 | En GNS3 el nodo de distribución son 2 nodos (OVS + FRRouting); en PT es un único switch multicapa | El escenario E3 los detiene de forma atómica (script único). En PT, E3 se inyecta apagando el equipo |
| DV‑07 | En GNS3, ninguna forma de inyección hace caer la portadora en el extremo remoto (V‑01); en PT se espera que apagar un equipo o hacer `shutdown` sí la haga caer en el vecino (se verifica al preparar E2/E3 en PT) | Los vecinos de la falla en GNS3 solo la detectan por temporizadores. La diferencia resultante en E2/E3 se atribuye a la causa (b), limitación del entorno, y no a la naturaleza de la técnica |
| DV‑08 | PT no permite configurar la tasa de LACP (`lacp rate fast` no existe); en GNS3 se usa `lacp-time=fast` | En PT se observan LACPDU cada 1 000–1 004 ms (V‑03); en GNS3, cada 1 040 ms (captura del 25/11/2026). Ambos son el periodo rápido de 1 s: se registra como límite de equivalencia y no como divergencia de periodo. El tiempo de detección de un miembro silencioso solo importa en F‑S, que en PT es NR |
| DV‑09 | PT no guarda los temporizadores HSRP en el `.pkt` (vuelven a 3 s / 10 s al abrir el archivo) | El procedimiento de P1 en PT reaplica `standby … timers 1 3` y lo verifica con `show standby` antes de cada ejecución |
| DV‑10 | En GNS3, en una falla silenciosa (F‑S) el corte puede terminar cuando falla la resolución ARP del vecino en Linux, antes del *dead* de OSPF (piloto: E2c P0 F‑S, T_out ≈ 30,6 s con el cambio de ruta OSPF a +37,3 s). En PT el corte termina con el *dead* de OSPF | Se informa T_out como métrica principal y, por ejecución, el evento que terminó el corte (ARP u OSPF) con su instante. La comparación E2c F‑S con PT se clasifica como divergencia con causa conocida |
| DV‑11 | En PT, cada vez que cambia el puerto raíz de un switch de acceso, RSTP bloquea el puerto del host aunque tenga PortFast y lo hace pasar por *listening* y *learning* (2 × 15 s). En el ensayo del 19/12/2026, E2b (recuperación), E3 y E4a cortaron de 31,1 a 31,6 s, frente a milisegundos o pocos segundos en GNS3. Diagnóstico del 25/12/2026 (`data/raw/pt/diagnostico-DV-11-2026-12-25/`): los ocho switches están en rapid‑pvst, el puerto tiene la configuración estándar de IOS y aparece como «P2p», no «P2p Edge»; en E2b, E3 y E4a Fa0/1 pasa a BLK y LRN; tres variantes válidas (sin BPDU Guard, `portfast default`, `bpdufilter`) no lo evitan de forma constante | Limitación de la implementación de RSTP de PT, no de la configuración. Se mantiene la configuración estándar, se miden los cortes tal como ocurren y en cada ejecución de E2b, E3 y E4a se registra el estado de Fa0/1 y el motivo de los descartes. En la comparación se declara como límite de PT. No cambia la matriz H2 (estado estable) |
| DV‑12 | El *Event List* de PT guarda como máximo 3 000 eventos. Al llenarse, la simulación deja de avanzar; si se vacía, el reloj salta de 4,6 a 9,9 s sin registro, y los ajustes del búfer no se guardan entre sesiones (ensayo del 19/12/2026, `data/raw/pt/ensayo-2026-12-19/`) | En cada apertura: «Auto Clear Event List», «Buffer Filtered Events Only» y solo el filtro ICMP (≈ 15 s simulados por búfer durante un corte). Cada tramo ciego se anota; T_out es válido si el tramo cae dentro del corte, con sondas perdidas antes y después |
| DV‑13 | El Catalyst 2960‑24TT de PT solo tiene dos puertos Gigabit, que ocupa el agregado de AA1 hacia D1A, por lo que el enlace de AA1 hacia D2A es FastEthernet (Fa0/24); PT ignora en ese puerto el coste RSTP configurado y mantiene 19 en lugar de 4 | No cambia los roles del árbol: el puerto sigue siendo alternativo. Su velocidad, 100 Mbit/s, es la misma que la de los demás enlaces de acceso (`speed 100`, §8.3). Antes del 21/12/2026 figuraba como DV‑10 en el Capítulo II y en la matriz H2, número que en este SPEC ya correspondía al fin de corte por ARP en F‑S |

---

## 8. Parametrización

### 8.1 Variables de entrada (aportadas por el tema complementario)

> **Valores provisionales** (D‑10). Versión 2 del Tema 1 (campaña por cable hasta el 16/12/2026), actualizada el 17/12/2026; sustituye a la del piloto del 24–27/11/2026. El Tema 1 propone entregar los definitivos el 26/12/2026 (campaña por cable hasta el 22/12), a confirmar con el tutor.
>
> **Acuerdo con el Tema 1 (17/12/2026).** El retardo del campus se representa hacia **dos servidores DNS internos** (no hacia el servidor del sistema académico, que está en un segmento más lento); se usa la **mediana** como línea base (la media se reporta aparte). Para la variación entre paquetes se usa el **jitter consecutivo**, media de \|RTT(i) − RTT(i−1)\| (el Tema 1 también reporta IPDV = p99,9 − mínimo y el jitter UDP de iperf3, que no se mezclan). La pérdida se toma del DNS interno sin caídas. Los valores de 3,1 ms (RTT₅₀) y 2,8 ms (J) usados hasta el 16/12 correspondían al segmento del sistema académico y se reemplazan.

| Variable | Símbolo | Unidad | Valor | Fuente |
|---|---|---|---|---|
| Goodput de bajada (mediana) | G_down | Mbit/s | **108,1** (88,7–153,7; 14 pruebas) | iperf3 TCP individual (un sentido cada vez; RFC 6349), 30 s, hacia un servidor público en Ecuador; sesiones de las 10:00 y las 17:00 del 01 al 16/12/2026, sin errores |
| Goodput de subida (mediana) | G_up | Mbit/s | **74,7** (56,5–134,8; 14 pruebas) | idem. No se usa la prueba simultánea (bajada y subida a la vez) |
| RTT p50 / p95 | RTT₅₀ / RTT₉₅ | ms | **0,28–0,34 / 0,32–0,37** (medianas por bloque de los dos DNS internos; media 0,30–0,36) | Monitoreo continuo (1 sonda/s) hacia dos servidores DNS internos; 27 y 14 bloques, 24/11–16/12/2026 |
| Variación del retardo | J | ms | **0,035–0,040** (mediana por bloque; rango de bloques 0,024–0,30) | Jitter consecutivo: media de \|RTT(i) − RTT(i−1)\| hacia los dos DNS internos |
| Pérdida | L | % | **0,00** | Monitoreo continuo hacia el DNS interno sin caídas (13 bloques), sin el bloque del 03/12/2026 por la tarde con corte de red general (78 % de pérdida en todos los destinos) |
| Ventana y condiciones de medición | — | — | Retardo y pérdida: 24/11–16/12/2026, 27 bloques de monitoreo de 5 h. Goodput: 01–16/12/2026, 14 sesiones con iperf3 (sin datos del 03/12 por la tarde al 10/12 al mediodía, con el equipo desconectado). Un solo punto, acceso por cable a 1 Gbit/s; sin datos inalámbricos | Tema 1 |

**Datos recibidos (26/11/2026).** Proceden de la medición del Tema 1 (carpeta compartida del estudiante del tema complementario). Se excluyen las 4 sesiones piloto y, para L, los dos bloques en que el servidor interno no respondió durante todo el bloque (100 % de pérdida mientras el resto de destinos respondía), atribuidos a cortes de energía. El goodput se midió hacia internet, por lo que refleja la salida del campus y se usa solo como carga ofrecida por host (D‑12): con k = 1:1000, G/k ≈ 0,108 Mbit/s de bajada y 0,075 Mbit/s de subida (`FONDO_G` en `run_escenario.py`; hasta el 16/12/2026, 0,13 y 0,09 con los valores del piloto, que son los de las campañas piloto). Los valores se verificaron con los datos en bruto del Tema 1 el 17/12/2026. Los nombres y direcciones de la institución que contienen los datos no se reproducen en el repositorio ni en el informe.

Quién aporta estos valores y en qué fecha se acuerda con el tutor en la semana 1 (D‑10). Si los valores no están disponibles al inicio de la semana 6, se usa un **conjunto provisional** declarado como tal (por ejemplo, valores típicos de la literatura) y se reemplaza al recibir los datos. El riesgo correspondiente es R‑03.

### 8.2 Traslación al modelo GNS3

1. **Escalado de capacidad (D‑06).** El plano de datos emulado no sostiene tasas de gigabit de forma estable. En esta computadora el límite es la CPU, no el ancho de banda: cada paquete atraviesa uBridge y Open vSwitch (*datapath* netdev) en espacio de usuario. La prueba de capacidad del 26/11/2026 (`data/raw/gns3/D-06/`) descartó k = 1:100 (E1a pasaba del 85 % de CPU) y fijó un **factor de escala k = 1:1000**, confirmado con E0, E1a, E2b, E2c y E3 con toda la instrumentación (CPU máxima del 79 %):
   - Acceso‑distribución: 1 Gbit/s → 1 Mbit/s (Port‑Channel de dos miembros: 2 Mbit/s).
   - Distribución‑núcleo, núcleo‑núcleo (C1–C2) y Port‑Channel entre distribuciones: 10 Gbit/s → 10 Mbit/s.
   - El troncal interno Dx‑SW–Dx‑R (división de un switch de capa 3 en dos contenedores) y los puertos de host no se conforman: el cuello de botella queda en el uplink, como en el diseño.
   - Criterio de máximo estable: pérdida ≤ 0,1 %, recepción ≥ 95 % de lo ofrecido y CPU ≤ 85 %. E1b (opcional) no es viable en esta computadora con ningún k.
   - Se **preserva la relación de sobresuscripción** entre capas, que es la magnitud relevante para la congestión.
   - Toda magnitud de **capacidad o tasa** medida se traslada al modelo dividida por k: G_mod = G / k. Las magnitudes **temporales** (RTT, J) no se escalan.
2. **Supuesto de traslación (D‑12).** El goodput medido desde el extremo cliente refleja el cuello de botella de todo el camino (que puede ser el acceso inalámbrico o el proveedor de internet), no la capacidad de los enlaces del campus. Por eso G **no** se usa para dimensionar enlaces, que salen de las capacidades nominales escaladas, sino como **carga ofrecida por host** (G_mod) en el tráfico de fondo T‑fondo y en E0. Este supuesto DEBE declararse en `docs/parametrizacion.md` y en el informe.
3. **Conformado de enlaces.**
   - En los enlaces con extremo FRRouting se usa `tc` de Linux en la salida de la interfaz del contenedor: HTB de una sola clase con cola FIFO de descarte por cola (*drop‑tail*) fijada de forma explícita, porque la cola por defecto de las interfaces es `fq_codel`. La cola es `bfifo` dimensionada **en tiempo**, 100 ms a la tasa del enlace (12 500 B a 1 Mbit/s, 25 000 B a 2 Mbit/s y 125 000 B a 10 Mbit/s): una cola fija en paquetes multiplicaría su retardo por k (100 paquetes son 1,2 s a 1 Mbit/s). `scripts/conformado.py` aplica el conformado en los 38 extremos, lo lee de vuelta, lo registra con los descartes por cola en `meta.json` y lo retira; tras el rearranque de un nodo (E3) se vuelve a aplicar antes de reconectar sus enlaces.
   - HTB no emula el tiempo de serialización: el retardo solo aparece cuando la cola crece. El RTT base no depende de k y se fija con los filtros de retardo del punto 4.
   - El tráfico de prueba de la saturación debe ser **reenviado** por el router: el generado en el propio router no se descarta en la cola, porque la cola frena al emisor.
   - En los enlaces entre switches se usa una cola de salida `linux-htb` de **una sola clase** en Open vSwitch (`max-rate` = capacidad escalada), y **no** `ingress_policing`. El *policing* descarta sin encolar, así que no reproduciría el crecimiento de la cola ni el aumento del RTT que mide E1.
   - Una cola FIFO de una sola clase no es una disciplina avanzada de gestión de colas, por lo que se respeta la exclusión §3.2.
   - El mecanismo de cada enlace se documenta con su ráfaga o búfer.
4. **Retardo y pérdida.** Se usan los **filtros de enlace integrados en GNS3** (*delay*, *jitter*, *packet loss*) en el enlace núcleo→bloque B, de modo que el RTT host→servidor reproduzca RTT₅₀ y J. La pérdida L solo se aplica en E0 de validación, no en los escenarios de convergencia, para no contaminar la medición.
5. **Verificación.** Tras parametrizar, una ejecución E0 con iperf3 y fping DEBE sostener G_mod por host sin pérdida; RTT₅₀ y J se informan junto a los del campus (propuesta del 17/12/2026, pendiente de aprobación del tutor; antes se exigía reproducir RTT₅₀ y J con un error ≤ 10 %).
   - **Medición base (26/11/2026, `data/raw/gns3/parametrizacion/`).** Sin filtros de retardo, con k = 1:1000 y fondo G/k, H20→SRV1 da RTT₅₀ = 4,67–4,75 ms (unas 15 veces los 0,28–0,34 ms del campus) y J = 1,86–2,17 ms (unas 50 veces los 0,035–0,040 ms del campus) (variación entre sondas consecutivas). El RTT propio procede de la emulación (uBridge y OVS en espacio de usuario en cada salto; 5,1 ms sin conformado ni fondo) y los filtros de GNS3 solo pueden sumar retardo.
   - **Propuesta (pendiente de aprobación del tutor; revisada el 17/12/2026).** El RTT₅₀ y el J base se declaran **limitaciones del modelo**: los dos proceden de la emulación en espacio de usuario y superan los valores del campus, y los filtros de GNS3 solo pueden sumar retardo y variación. No se añade retardo ni *jitter*. El criterio de E0 se limita a sostener G_mod sin pérdida; RTT₅₀ y J se informan junto a los del campus. La comparación GNS3↔PT se basa en tiempos de convergencia, que no dependen de esa base. Antes del 17/12 el criterio pedía reproducir J (±10 %); con el J del campus no es alcanzable.

### 8.3 Traslación al modelo PT
- **Aplicado el 15/12/2026.** Los enlaces acceso↔distribución se fijan con `speed 100` en ambos extremos (incluidos los miembros del Po de AA1 y Fa0/24) y el resto queda en 1 Gbit/s: relación 1:10, la **misma sobresuscripción** que en GNS3 (1 Mbit/s frente a 10 Mbit/s). Los Po entre distribuciones quedan en 2 × 1 Gbit/s (relación 1:20 frente a 1:10 en GNS3, aproximación declarada).
- Costes RSTP explícitos iguales a GNS3: `spanning-tree cost 4` en los enlaces sueltos y `spanning-tree cost 3` en Po2 (AA1↔D1A). PT ignora el coste en Fa0/24 de AA1 y mantiene 19, sin cambiar roles (DV‑13).
- OSPF: `auto-cost reference-bandwidth 1000` en los seis routers de **ambos** modelos. Como FRRouting toma las veth como 10 Mbit/s (coste 10 en V‑04), en GNS3 el coste se fija explícito con el valor que calcula PT: `ip ospf cost 1` en los P2P y `ip ospf cost 10` en las interfaces de VLAN (`generar_configs.py`). **Verificado en GNS3 (15/12/2026, commit 889e398):** 18/18 adyacencias Full, coste 1 en los 18 P2P y 10 en las 10 interfaces de VLAN, ECMP con 2 caminos desde cada Dx‑R, métrica 12 entre bloques (igual que PT), arranque sin bucles (pico de 10 tramas/s) y `verificar.py` PASS (`data/raw/gns3/costes-ospf/`).
- **No hay inyección de retardo.** Esta limitación se declara (DV‑05).

### 8.4 Entregable
El documento `docs/parametrizacion.md` contiene la tabla de entrada, el factor k, los comandos exactos, los supuestos de traslación y los resultados de la verificación E0 en ambos entornos.

---

## 9. Catálogo de escenarios

### 9.1 Estructura común de un escenario
Cada escenario se documenta en `docs/escenarios/Exx.md` con esta plantilla:

```
ID / Nombre / Objetivo
Precondiciones (estado verificado: raíz, maestro FHRP, vecinos OSPF, FIB)
Tráfico de fondo (perfil T-x de §9.3)
Acción de inyección (comando/script exacto, por entorno)
Fase de restauración (comando/script exacto)
Métricas a registrar (§10.1)
Resultado esperado (hipótesis)
Repeticiones (GNS3: n=10 · PT: n=3)
Diferencias de procedimiento GNS3/PT
```

### 9.2 Escenarios

Los escenarios **obligatorios** cubren los cuatro del catálogo de la propuesta, más la línea base E0, que hace falta para validar la parametrización (OE2). Los **opcionales** amplían ese catálogo y solo se ejecutan si queda tiempo (§9.4).

La propuesta pide los tiempos de convergencia de capa 2 ante la pérdida de un enlace troncal y los de capa 3 del protocolo de enrutamiento. Por eso la «caída de enlace de distribución» se ensaya en sus dos lados: E2b (troncal acceso‑distribución, capa 2) y E2c (enlace distribución‑núcleo, capa 3).

| ID | Nombre | Escenario de la propuesta | Carácter | Acción | Hipótesis principal |
|---|---|---|---|---|---|
| **E0** | Línea base | — (validación de OE2) | Obligatorio | Sin falla. Medición de goodput, RTT y estados | Valida la parametrización y el estado estable |
| **E1a** | Saturación de uplink de acceso | Saturación de enlace troncal | Obligatorio | Flujos UDP de AA2 hacia SRV al 120 % de la capacidad del uplink activo + 2 flujos TCP concurrentes | Descarte en la cola de salida, aumento del RTT y reducción de cwnd/goodput TCP |
| **E1b** | Saturación de enlace distribución‑núcleo | — (amplía E1a al enlace distribución‑núcleo) | Opcional | Agregado de varios **pares host→servidor distintos** que supera la capacidad de D1A→C1. ECMP con hash de capa 4 en los nodos FRRouting (`net.ipv4.fib_multipath_hash_policy=1` del núcleo Linux). Se observa el reparto ECMP | ECMP reparte por flujo; el punto de concentración depende del hash. En PT el reparto depende de su implementación y se documenta |
| **E2a** | Caída de un miembro del bundle LACP (AA1↔D1A) | — (amplía a la agregación de enlaces) | Opcional | Desactivar un miembro | Sin cambio en la topología RSTP; rehash del bundle; pérdida ≈ 0 o sub‑segundo |
| **E2b** | Caída de uplink de acceso (AA2↔D1A) | Caída de enlace de distribución (lado de capa 2) | Obligatorio | Desactivar el uplink hacia la raíz | El puerto alternate pasa a root (RSTP); T_L2 sub‑segundo con detección por portadora |
| **E2c** | Caída de enlace L3 de distribución (D1A↔C1) | Caída de enlace de distribución (lado de capa 3) | Obligatorio | Desactivar el P2P | OSPF retira la ruta y se mantiene el camino por C2; T_L3 dominado por la detección |
| **E3** | Pérdida de nodo de distribución (D1A completo) | Pérdida de nodo de distribución | Obligatorio | Detener D1A (raíz + maestro FHRP) | Reelección de raíz en D2A, conmutación FHRP y reconvergencia OSPF. T_total = máx(T_L2, T_FHRP, T_L3 del camino de vuelta), porque C1 y C2 siguen enviando por ECMP hacia D1A el tráfico servidor→usuario hasta detectar su caída. La sonda de ida y vuelta (`fping`) ya refleja esa pérdida en el camino de vuelta |
| **E3r** | Recuperación de D1A | — (recuperación tras E3) | Opcional | Arrancar D1A | Preempt FHRP y retorno de la raíz; posible segundo corte (impacto de la recuperación). La ventana de medición empieza cuando D1A termina de arrancar y termina cuando `verificar.py` da verde |
| **E4a** | Desalineación raíz/FHRP | Alteración de la topología redundante con desplazamiento del puente raíz | Obligatorio | La raíz pasa a D2A (prioridad) y el maestro FHRP permanece en D1A | Camino subóptimo: tráfico de AA2 → D2A → enlace D1A‑D2A → D1A; aumenta la carga del inter‑switch |
| **E4b** | Raíz no deseada en la capa de acceso | — (variante de E4a con la raíz en el acceso) | Opcional | AA3 con prioridad 0 | El árbol se recalcula con raíz en el acceso; caminos degradados y posible bloqueo de uplinks; se mide el corte transitorio |

**Dos métodos de inyección de falla (por cada E2/E3).** En GNS3 la clasificación de cada forma de inyección **no se supone**: se determinó en V‑01 (§5.5) y se registra en D‑13. Ninguna forma baja la portadora en el extremo remoto, así que en GNS3 «F‑P» significa pérdida de portadora **solo en el extremo donde se inyecta**:

| Método | GNS3 (según V‑01) | PT | Qué se observa |
|---|---|---|---|
| **F‑P (con pérdida de portadora local)** | FRRouting y hosts: `ip link set <if> down` en el extremo de la falla. OVS: `ovs-ofctl mod-port <br> <puerto> down`. E3: detener los nodos desde la API de GNS3 | `shutdown`, eliminar el cable o, en E3, apagar el equipo | Detección inmediata en el extremo que pierde la portadora; el vecino solo la detecta por temporizadores (DV‑07) |
| **F‑S (silenciosa)** | *Suspend link* de GNS3 (API REST). Se restaura con evento de portadora (R‑13) | No reproducible → se registra como «NR» | Detección solo por temporizadores en ambos extremos (hello/dead, RSTP hello×3, FHRP) |

En PT, `shutdown` en la SVI del activo HSRP no produjo una conmutación limpia en un ensayo de V‑03 (el antiguo activo siguió como activo); el ensayo se repetirá. Por eso E3 en PT se inyecta apagando el equipo, y el comportamiento con `shutdown` de la SVI se registra como hallazgo de PT.

**Restauración tras F‑S.** Al reactivar el enlace con evento de portadora, el puerto pasa por Discarding y negociación RSTP, como un cable físico reconectado. En el banco esto añade un segundo corte de 0,5 a 1,5 s que coincide con el retorno del puerto raíz al camino de menor coste, no con la renegociación de LACP (`data/raw/gns3/portadora/resultado.md`). Ese corte forma parte de la fase de recuperación y se mide como tal.

**Hallazgo en E2b (GNS3, F‑P).** En la recuperación hay un corte de 1 990 ms hacia SRV1 en las cuatro ejecuciones de prueba. Empieza cuando el puerto raíz de AA2 vuelve al uplink preferido y termina con el segundo aviso de cambio de topología (TC) de RSTP, un hello (2 s) después, que es cuando D2A‑SW borra la entrada MAC antigua del host (`data/raw/gns3/E2b/corte-recuperacion/`). Se registra como hallazgo de GNS3; se clasificará como coincidencia o divergencia al comparar con PT. RSTP usa el mismo hello en P0 y P1 (2 s, no configurable en OVS 2.17), así que el corte de la recuperación no debe variar entre perfiles: confirmado en E2b P1 F‑P (1 990 ms, igual que en P0).

**Hallazgos de las pruebas de E2c y E3 (GNS3, P0, F‑P; `data/raw/gns3/pruebas-E0-E2c-E3/` y `pruebas-sondas/`).**
- **E2c:** con la falla inyectada en D1A‑R, el corte es de 0 ms: D1A‑R pierde la portadora local y reencamina por C2 antes de la siguiente sonda. El resultado depende del extremo de inyección: en el lado de C1, D1A‑R no perdería la portadora (DV‑07) y dependería del *dead‑interval* de OSPF. El extremo de inyección se fija y se registra en `meta.json`.
- **F‑S (pruebas del 26/11/2026, n = 1).** E2b P0 F‑S: 5 830 ms, frente a 10 ms con F‑P, porque sin pérdida de portadora AA2 solo detecta la caída por la caducidad de las BPDU. E2c P1 F‑S: de 2 990 a 3 850 ms, coherente con el *dead‑interval* de 4 s.
- **E2c P0 F‑S (efecto del ARP).** El corte terminó a los ~20 s, antes del *dead‑interval* de 40 s: FRR instala la ruta como grupo de *nexthops* del núcleo y Linux descarta el siguiente salto cuyo ARP falla (con los temporizadores ARP por defecto, entre unos 8 s y el *dead*, en un instante aleatorio). Es un comportamiento de la pila real de Linux/FRRouting: se registra como hallazgo de GNS3 y el modelo no se modifica. No afecta a la comparación entre entornos, porque F‑S es NR en PT. En P0 F‑S se reportan por separado T_out (fin del corte) y T_det (detección OSPF en el log, V‑02); con n = 3 (26/11/2026), T_out fue de 4 540, 19 040 y 32 110 ms: el corte termina con el primero de dos mecanismos, el fallo del ARP del vecino (instante aleatorio, porque el tiempo de validez del vecino varía entre 15 y 45 s) o la detección OSPF por *dead‑interval* (T_det de D1A‑R ≈ 32,4–32,6 s). El grupo de *nexthops* no cambia: el núcleo deja de usar el miembro con ARP fallido sin quitarlo del grupo. Se reporta con mediana y rango, explicando ambos mecanismos.
- **Desglose L3 (V‑02).** Con la depuración de `ospfd` y `zebra` acotada a la ventana de la falla, en E2c P0 F‑S: T_spf de 2–3 ms en D1A‑R y T_fib = T_det + 13 ms. C1 cambia su ruta antes de su propia detección, por el LSU que recibe de D1A‑R; ese caso se registra aparte y no como T_fib.
- **E3:** corte de 3,7 a 5,1 s. D2A‑R pasa a maestro VRRP a los +2,7 s, pero el corte termina cuando el puerto alternativo de AA2 pasa a raíz: AA2 no pierde la portadora al detenerse D1A‑SW y solo detecta la caída por la caducidad de las BPDU. En PT, apagar el equipo hace perder la portadora al vecino, así que se espera una divergencia cuantitativa con causa DV‑07.
- **E4a (26/11/2026, n = 2).** El corte al mover la raíz es de 0–10 ms. La recuperación no se analiza: toda restauración que empeora la prioridad de la raíz activa provoca conteo a infinito de RSTP en OVS. La vuelta al estado base (~66 s) suspende los 17 enlaces entre switches, fija las prioridades base y reconecta con evento de portadora por etapas (primero los Po y después cada acceso); la siguiente ejecución arranca con la verificación previa en PASS. Se registra como hallazgo de GNS3. La comprobación de bucle de cada etapa (arranque, restauración de E3 y vuelta al estado base de E4a) marca bucle si la **media móvil de 3 s** de un puerto supera 500 tramas/s: la inundación tras vaciar las tablas MAC es transitoria (picos sueltos de hasta 620 tramas/s, media máxima 269), mientras que un bucle real provocado va a pulsos por los descartes de la cola y no se mantiene 3 s seguidos, pero su media sí supera el umbral (detección a +2,74 s; `data/raw/gns3/vigia-media-movil/`).

Cada escenario de falla se ejecuta en **P0 y P1** (perfiles de temporizadores) × **F‑P y F‑S**, siempre que el entorno lo permita.

### 9.3 Perfiles de tráfico sintético

| ID | Uso | GNS3 | PT |
|---|---|---|---|
| T‑sonda | Medición de corte | `fping -l -p 10 -t 1000 -D` (100 pps) hacia SRV1 y hacia el gateway virtual desde H20 (referencia en todos los escenarios) y, si el flujo de H20 no cruza el elemento que falla, desde el host cuyo flujo sí lo cruza (E2c: H10). El `-t 1000` evita contar como perdidas las respuestas que tardan más que el periodo; se registran como RTT. Antes de cada ejecución se comprueba el camino en los dos sentidos (`ip route get <dst> from <src>` en cada router y puerto raíz del acceso), se guarda en `meta.json` y la ejecución se aborta si la sonda no cruza la falla | PDU complejo periódico con el intervalo mínimo que admita PT (V‑03). `ping -t` envía una sonda por segundo y no sirve para medir en milisegundos |
| T‑fondo | Carga moderada | iperf3 TCP pausado (`-l 1448 --fq-rate`), repartido entre los hosts H10, H20, H30 y H40 hacia SRV2; el total no supera el 30 % del enlace más cargado (bajada a AB1: 0,3 Mbit/s, 0,075 Mbit/s por host). Provisional: se reemplaza por G/k (D‑12) al recibir los datos del Tema 1 | Traffic Generator, PDUs periódicos |
| T‑sat | Saturación (E1) | iperf3 UDP `-b` = 1,2 × capacidad + 2 × iperf3 TCP `-t 60` | Traffic Generator a la tasa máxima permitida (ver DV‑04: no alcanza la saturación; propuesta de no ejecutar E1a en PT) |

### 9.4 Matriz de ejecución

| Escenario | Carácter | Perfiles | Métodos | Rep. GNS3 | Rep. PT | Ejecuciones GNS3 |
|---|---|---|---|---|---|---|
| E0 | Obligatorio | — | — | 5 | 3 | 5 |
| E1a | Obligatorio | — | — | 5 | 3 | 5 |
| E2b, E2c | Obligatorio | P0, P1 | F‑P, F‑S | 10 | 3 (solo F‑P) | 80 |
| E3 | Obligatorio | P0, P1 | F‑P | 10 | 3 | 20 |
| E4a | Obligatorio | P0 | F‑P | 5 | 3 | 5 |
| **Subtotal obligatorio** | | | | | | **115** |
| E1b | Opcional | — | — | 5 | 3 | 5 |
| E2a | Opcional | P0, P1 | F‑P, F‑S | 10 | 3 (solo F‑P) | 40 |
| E3r | Opcional | P0, P1 | F‑P | 10 | 3 | 20 |
| E4b | Opcional | P0 | F‑P | 5 | 3 | 5 |
| **Total con opcionales** | | | | | | **185** |

Cada ejecución DEBE estar automatizada (§12.2) para que el volumen sea viable en las semanas 7–8.

**Tiempo de máquina medido y plazo (17/12/2026; quinta revisión del tutor, punto 2).** Las repeticiones de control (`data/raw/gns3/campanas/control-2026-12-17/`) y las campañas piloto midieron de 226 a 439 s por ejecución, según escenario y perfil. Con esas duraciones, la matriz obligatoria (115 ejecuciones) requiere unos 38 700 s, ≈ **10,8 h** de máquina, y ≈ 11,4 h con una repetición cada 17 ejecuciones (`piloto-resto/resultado.md`). Los opcionales no se han medido. La computadora de medición está disponible sin restricción de horario, y `run_campana.py` corre sin supervisión y se puede reanudar, así que la matriz obligatoria cabe en una sola noche y la completa, en unos dos días, **dentro de las semanas 7–8 del cronograma (§14), sin reducir la matriz.** Responsable de lanzar y vigilar la campaña: el estudiante. El checklist de Packet Tracer (n = 3 por escenario) se ejecuta en paralelo en la otra computadora. La campaña empieza cuando se cumplan dos condiciones: la firma de H1 y H2 y la entrega de los valores definitivos del Tema 1, prevista para el 26/12/2026. Si algo impide completarla, se aplica el recorte ya previsto: los obligatorios pasan de n = 10 a n = 5.

**Ejecuciones de E0 y estadístico (20/12/2026; séptima revisión, M1).** La campaña ejecuta E0 cinco veces en GNS3 y tres en Packet Tracer (tabla anterior). De RTT₅₀, J y pérdida se informan la **mediana y el rango** entre ejecuciones, junto a los valores del campus. Relación del J con la CPU, revisada en las tres ejecuciones de control de E0 (`data/raw/gns3/E0/P0-base-k1000/run-06` a `run-08`, campo `cpu.ventana` de `meta.json`):

| Ejecución | J IPDV (ms) | CPU media en la ventana (%) | CPU máx. en la ventana (%) |
|---|---|---|---|
| run‑06 | 3,484 | 35,4 | 42 |
| run‑07 | 1,492 | 35,0 | 41 |
| run‑08 | 0,533 | 36,1 | 65 |

La CPU media fue casi igual en las tres (35,0–36,1 %), mientras J varió 6,5 veces, y la ejecución con la CPU máxima más alta tuvo el J más bajo. La variación de J no sigue a la CPU muestreada cada segundo. Su causa queda sin determinar con estos datos.

**Repeticiones de control (17/12/2026; quinta revisión, A1).** Con la configuración del 15/12 y el fondo G/k de la versión 2 del Tema 1 se repitieron E0, E2b, E2c y E3 (P0, F‑P, n = 3): 12/12 ejecuciones válidas, CPU máxima del 77 %, sin bucles. T_out en la falla: E2b 10 ms (10–20), E2c 10 ms (10–20, sonda de cruce), E3 4 210 ms (4 150–4 610). En la recuperación: E2b 1 990 ms y E3 1 990 ms (1 970–2 030). Las diferencias con el piloto son de 0 a 30 ms, dentro de la resolución o muy por debajo de la tolerancia D‑08: el cambio del 15/12 no altera los tiempos. E4a no se repitió. Los escenarios opcionales solo se ejecutan cuando los obligatorios están completos. Si el tiempo no alcanza ni para los obligatorios, sus repeticiones se reducen de 10 a 5.

---

## 10. Métricas y método de medición

### 10.1 Definición de métricas

| Métrica | Definición operativa | Unidad |
|---|---|---|
| **T_out** (corte de servicio) | (nº de sondas perdidas consecutivas) × intervalo de sonda, o t(primera respuesta tras la falla) − t(última respuesta antes de la falla) | ms |
| **T_L2** | t(primera trama de datos reenviada por el nuevo puerto root/designated) − t₀ | ms |
| **T_det** | t(evento de pérdida de vecino: portadora, dead‑interval, master‑down) − t₀, con t(evento) llevado al reloj de la computadora mediante el anclaje de §10.2 | ms |
| **T_spf** | t(cálculo SPF completado) − t(detección), ambas marcas del log de FRRouting **del mismo nodo** | ms |
| **T_fib** | T_det + [t(ruta alternativa instalada, log de *zebra* con `debug zebra rib`) − t(detección)], con el intervalo tomado del log del mismo nodo | ms |
| **T_L3** | T_fib (desglosado en T_det + T_spf + resto) | ms |
| **T_FHRP** | t(primer advertisement/hello del nuevo maestro + GARP) − t₀ | ms |
| Ruta alternativa | Entrada FIB instalada (`show ip route`: siguiente salto e interfaz) + `mtr --report` | texto |
| Distribución de tráfico | Bytes por enlace durante la falla: contadores de interfaz `ip -s link` (FRRouting) y `ovs-ofctl dump-ports` (OVS), antes y después | % |
| Goodput TCP | iperf3 `-J` (intervalos de 0,5–1 s) | Mbit/s |
| Retransmisiones / cwnd / RTT TCP | iperf3 `-J`: `retransmits`, `snd_cwnd` y `rtt` por intervalo | n / bytes / µs |
| RTT bajo carga | fping durante T‑sat | ms |
| Pérdida en cola | Contadores de descarte de la interfaz saturada (`tc -s qdisc` en FRRouting, `ovs-ofctl dump-ports` en OVS) | paquetes |

t₀ = instante de la inyección. En GNS3 se registran dos marcas en `meta.json`:
- `t0_orden`: el instante en que el script ejecuta la acción;
- `t0_evidencia`: la última trama que atraviesa el enlace desde el lado de la falla, tomada de la captura del otro extremo.

La descomposición de tiempos (T_L2, T_det, T_FHRP…) se mide desde `t0_evidencia`; la diferencia con `t0_orden` se registra como `latencia_orden_ms` (46–53 ms en las pruebas de E2b). T_out no depende de t₀, porque se calcula con las sondas perdidas.

**T_out en la recuperación.** Tras restaurar la falla se reportan dos valores en la ventana entre la restauración y el verde de `verificar.py`: el **tramo más largo** de sondas perdidas consecutivas × intervalo, y el **total** de sondas perdidas. Las pérdidas sueltas de 1–3 sondas se contrastan con E0 para separar el ruido de fondo.

### 10.2 Medición en GNS3
- **Fuente de verdad temporal:** capturas pcap en los enlaces relevantes, más `fping -D` en un único host de medición. Las capturas se toman con `tcpdump -j host` desde un contenedor auxiliar que comparte la red del nodo (`scripts/captura_ns.py`), y no con la captura de GNS3 (uBridge), por R‑14. Todas las marcas provienen del mismo reloj, el de la computadora (RNF‑04): frente a `fping -D`, el desfase es menor de 1 ms en las 992 respuestas comprobadas.
- **Evidencias de protocolo:**
  - BPDU RSTP (flags proposal/agreement, TC).
  - OSPF Hello/LSU/LSAck.
  - VRRP advertisements y GARP.
  - LACPDU.
  - Filtros Wireshark guardados en `analysis/filtros/`. tshark exporta los campos relevantes (marca temporal, tipo, flags) a CSV para procesarlos con pandas.
- **Logs:** FRRouting con `log timestamp precision 3`, `debug ospf event` y `debug zebra rib` acotados a la ventana de la falla, para obtener T_det, T_spf y T_fib.
- **Anclaje temporal (RNF‑04).** Los contenedores FRRouting comparten el reloj de la computadora, así que sus logs y las capturas usan la misma base de tiempo. V‑02 lo confirma con un **evento ancla** que aparece a la vez en el log y en la captura; por ejemplo, el LSU que el nodo emite tras detectar la falla. Si el desfase t_ancla(captura) − t_ancla(log) no es despreciable frente a la resolución de 10 ms, se registra por ejecución en `meta.json` y se aplica.
- **Resolución:** sonda de 10 ms ⇒ error de ±10 ms en T_out.

### 10.3 Medición en Packet Tracer
- Se usa el **modo simulación** con filtros de eventos (STP, OSPF, HSRP, ICMP, LACP). El tiempo se toma de la columna *Time (sec)* del *Event List*: t₀ es el evento de caída y t₁ el primer ICMP entregado por el camino nuevo.
- **Complementariamente**, en modo realtime se usa el ping continuo para contar las pérdidas. Este valor se reporta **solo como indicativo** (DV‑03), y su resolución depende del intervalo mínimo de envío que admita la versión instalada, que se determina en V‑03.
- Se registran los estados de puerto (`show spanning-tree`), la FIB (`show ip route`) y el FHRP (`show standby`) antes y después de cada ejecución.
- **Resolución (V‑03).** El reloj interno del *Event List* avanza en milisegundos enteros: la menor diferencia observada entre eventos es 1 ms.
- **Sonda.** `ping -t` no admite intervalo: envía una sonda por segundo, y una sonda sin respuesta tarda unos 6 s en darse por perdida. Por eso no sirve para medir T_out en milisegundos. Se usa como sonda el PDU complejo periódico con el menor intervalo que admita PT. Si ese intervalo es de 1 s o más, en PT se miden T_L2, T_FHRP y T_L3 con los eventos de protocolo del *Event List* (BPDU, *hello* HSRP, LSU OSPF), y T_out con ICMP queda como dato indicativo con su resolución declarada (D‑08).
- **Ventana previa (19/12/2026, V‑03).** Cada router de PT descarta el primer paquete hacia un siguiente salto sin ARP resuelto, y esa pérdida se confundiría con T_out. Antes de inyectar la falla se lanza la sonda y se DEBE obtener una ventana sin pérdidas de al menos 200 ms (20 sondas). Los descartes por ARP posteriores a la falla forman parte del corte y se anotan aparte.
- **Repeticiones:** n = 3. Se espera alta determinación; la varianza observada se reporta.
- **Equivalencia con GNS3** (exigida por la propuesta). Los instrumentos difieren, pero la magnitud es la misma: T_out es el intervalo sin respuesta del flujo ICMP host→servidor desde la falla hasta la primera respuesta por el camino nuevo (§10.1). Se declara la resolución de cada instrumento (±10 ms en GNS3; en PT, 1 ms en el reloj del *Event List* más el intervalo de la sonda), la tolerancia D‑08 se fija tras E0 a partir de esa resolución y de la variabilidad observada, la diferencia de repeticiones (10 frente a 3) responde a la variabilidad de cada técnica, y las combinaciones NR se registran como resultado.

### 10.4 Registro de datos
Cada ejecución produce un directorio `data/raw/<entorno>/<escenario>/<perfil>-<metodo>/run-NN/` con:

```
meta.json         # commit, fecha, computadora, versión de herramientas, t0, desfases de anclaje, parámetros, CPU de la computadora
fping.log         # sondas con marca temporal
iperf3-*.json     # si aplica
frr.log           # logs de FRRouting de los nodos afectados
capturas/*.pcapng
estado-pre/*.txt  # show/ovs-appctl antes
estado-post/*.txt # después
eventos.csv       # PT: Event List transcrito/exportado con LibreOffice Calc
```

Esquema consolidado `data/processed/resultados.csv`:

```
entorno,escenario,perfil,metodo,run,t_out_ms,t_l2_ms,t_det_ms,t_spf_ms,t_fib_ms,t_fhrp_ms,ruta_alt,goodput_mbps,retx,notas
```

**Ejecución de campañas.** `run_campana.py` es reanudable (`estado.json`, `campana.log`), repite una vez la ejecución no válida y, si `verificar.py` falla, rearranca el modelo por etapas (~5 min) y vuelve a verificar; si sigue fallando, detiene la campaña y lo registra. Se lanza dentro de `tmux`.

**Almacenamiento de las capturas.** Los `.pcap` de las campañas no se versionan en Git: el repositorio guarda `data/raw/manifiesto_capturas.sha256`. Al terminar cada campaña, `scripts/publicar_campana.py` empaqueta su carpeta en un `.tar` (menos de 2 GB por archivo), lo verifica contra el manifiesto y lo publica como *release* del repositorio (`campana-<Exx>-<fecha>`) con su archivo de sumas SHA‑256. Cualquier copia se comprueba con `sha256sum -c`.

### 10.5 Tratamiento estadístico
- Por cada combinación se reportan la media, la mediana, la desviación estándar, el mín./máx., el p95 y el IC 95 %.
  - Con pandas, el IC se calcula por *bootstrap* (`DataFrame.sample(replace=True)`, 1000 remuestreos).
  - Con LibreOffice Calc, se usa `INTERVALO.CONFIANZA.T`.
  - En PT (n = 3) se reportan los valores individuales, la mediana y el rango. No se calcula intervalo de confianza, porque con tres valores no es informativo.
- Los valores atípicos se identifican con el criterio IQR. Se reportan y **no se eliminan** sin una causa técnica documentada.
- Gráficos (matplotlib, siguiendo `analysis/estilo.py`, o gráficos de LibreOffice Calc):
  - Box‑plot de T_out por escenario y entorno.
  - Barras apiladas del desglose T_det/T_spf/T_fib.
  - Series temporales de goodput y cwnd en E1.

---

## 11. Análisis comparado y matriz de hallazgos

### 11.1 Clasificación de cada par (escenario × métrica)

| Clase | Criterio |
|---|---|
| **C — Coincidente** | Mismo comportamiento cualitativo (misma ruta alternativa, mismo puerto que asume el rol, mismo nuevo maestro) y \|Δ\| ≤ máx(20 %, 200 ms) (tolerancia provisional; se justifica en D‑08 a partir de la resolución de medida de cada entorno y de la variabilidad observada en E0) |
| **DQ — Divergencia cuantitativa** | Mismo comportamiento cualitativo, pero \|Δ\| fuera de la tolerancia |
| **DC — Divergencia cualitativa** | Distinta ruta, rol o estado final, o distinta secuencia de eventos |
| **NR — No reproducible** | El escenario o la métrica no puede ejecutarse u observarse en uno de los entornos |

Cada DQ/DC/NR DEBE tener una **causa atribuida**, de uno de estos tipos:
- (a) naturaleza de la técnica (modelo simplificado frente a NOS real);
- (b) limitación de implementación del entorno;
- (c) diferencia de protocolo (DV‑01/02);
- (d) error de método (en este caso se corrige y se repite).

### 11.2 Conclusión de aplicabilidad
La salida es una tabla «**¿basta la simulación?**» por tipo de ensayo, con tres veredictos posibles: *Sí*, *Solo cualitativamente* o *No — requiere emulación*. Tiene uso directo en la selección de herramienta y en el diseño de prácticas de laboratorio.

### 11.3 Matriz de hallazgos

| Campo | Descripción |
|---|---|
| ID | H‑nn |
| Hallazgo | Observación técnica sobre la resiliencia de la arquitectura modelada |
| Evidencia | Escenario(s), métrica y valor |
| Criticidad | **Alta**: corte > 1 s en tráfico de usuario, o camino/estado incorrecto persistente. **Media**: corte entre 200 ms y 1 s, o camino subóptimo. **Baja**: corte < 200 ms o efecto solo en eficiencia |
| Recomendación de diseño | Acción concreta (p. ej., alinear raíz RSTP y maestro FHRP; ajustar hello/dead OSPF o habilitar BFD; root guard en acceso; dimensionar el uplink según la sobresuscripción observada) |
| Validez | «Válido para la arquitectura de referencia». La aplicabilidad a la red institucional queda condicionada (§1.3) |

---

## 12. Estructura del repositorio y operación

### 12.1 Estructura

El repositorio vive en `~/TESIS/Desarrollo/`. La parte escrita (plantilla LaTeX oficial de la UTI, sin modificar su formato) vive aparte, en `~/TESIS/Escrito/`.

```
Desarrollo/
├── SPEC.md
├── README.md                     # inicio rápido
├── docs/
│   ├── arquitectura.md           # E3
│   ├── correspondencia.md        # §7
│   ├── parametrizacion.md        # E4
│   ├── escenarios/E0.md … E4b.md # E5 (procedimientos)
│   ├── manual-operacion.md       # E8
│   ├── decisiones.md             # registro §13 ampliado
│   └── informe/                  # fuentes del informe final
├── diagramas/*.drawio (+ .png exportados)
├── gns3/
│   ├── campus-referencia.gns3project
│   └── appliances/               # .gns3a usados (sin imágenes)
├── packet-tracer/campus-referencia.pkt
├── configs/
│   ├── frr/<nodo>/              # frr.conf, daemons, vtysh.conf, arranque.sh
│   ├── ovs/<nodo>.sh             # ovs-vsctl idempotente
│   ├── hosts/<nodo>.interfaces
│   └── pt/<nodo>.txt             # running-config exportada de PT
├── scripts/
│   ├── gns3api.py                # cliente mínimo de la API REST de GNS3 (urllib, stdlib)
│   ├── verificar.py              # checks RF-02…RF-07 → PASS/FAIL
│   ├── run_escenario.py          # orquestación: pre → tráfico → t0 → falla → post → restauración
│   ├── inyectar/                 # fallas F-P/F-S por escenario
│   └── contenedor/               # scripts sh que corren dentro de los hosts Docker (fping, iperf3, tcpdump)
├── analysis/
│   ├── parse_fping.py  parse_tshark.py  parse_frr_log.py  parse_pt_events.py
│   ├── consolidar.py   estadistica.py  graficos.py
│   └── filtros/*.txt
└── data/
    ├── raw/{gns3,pt}/…
    └── processed/resultados.csv
```

### 12.2 Automatización (GNS3)
- **Control de nodos, enlaces y capturas:** API REST de GNS3, invocada desde Python con `urllib` de la biblioteca estándar:
  - `links/{id}` con `suspend: true/false`;
  - `links/{id}/start_capture` y `stop_capture`;
  - `nodes/{id}/start` y `stop`.
- **Restauración de enlaces:** `scripts/restauracion.py` aplica el evento de portadora (R‑13) y vigila las tramas por segundo; `analysis/meta_filtro.py` excluye las fases de recuperación marcadas no válidas (EL‑14).
- **Arranque del modelo:** siempre con `scripts/arranque_por_etapas.py` (R‑12), que reconecta los Port‑Channel de distribución y los uplinks de acceso con evento de portadora. Cada router borra los `.pid` antiguos de FRRouting antes de arrancar, porque GNS3 reutiliza el contenedor, y el script comprueba que siga vivo.
- **Ajustes de los routers de distribución para VRRP:** `arp_ignore=1`, para que el respaldo no responda al ARP de la IP virtual, e `ignore_routes_with_linkdown=1`, para que el núcleo no use por ECMP la ruta de la interfaz virtual inactiva del respaldo.
- **Verificación:** `scripts/verificar.py` comprueba RF‑02, RF‑04, RF‑05, RF‑06 y RF‑07 y devuelve PASS o FAIL; RF‑03 requiere capturas.
- **Configuración de nodos:** las configuraciones de FRRouting, OVS y hosts se generan con `scripts/generar_configs.py` a partir del plan de §4 definido en `scripts/modelo.py`, se versionan como texto en `configs/` y se copian a los contenedores. Un nodo Docker se reinicia con *stop* + *start* desde la API, porque en GNS3 2.2.61 *reload* lo deja sin interfaces.
- **Comandos dentro de los nodos:** se ejecutan con `docker exec` sobre los contenedores (`scripts/construir.py`).
- **Flujo de `run_escenario.py <Exx> <perfil> <método> <n>`:**
  1. Restaurar el estado base.
  2. Ejecutar `verificar.py`; si falla, abortar.
  3. Iniciar las capturas y la sonda.
  4. Iniciar el tráfico de fondo.
  5. Esperar 10 s.
  6. Inyectar la falla y registrar t₀.
  7. Esperar 60 s.
  8. Recoger el estado posterior.
  9. Restaurar y esperar a que `verificar.py` dé verde, con un mínimo de 60 s (fase de recuperación, medida). En E3r la espera cuenta desde que D1A termina de arrancar.
  10. Detener las capturas y escribir `meta.json` (incluye la computadora y los desfases de anclaje).
- **En PT** la ejecución sigue un procedimiento en `docs/escenarios/Exx.md` (sección «Procedimiento PT»), de forma manual o automatizada mediante el motor de scripts de Packet Tracer (*Script Modules*). Los tiempos se toman siempre del *Event List* (§10.3).

### 12.3 Manual de operación (E8) — contenido mínimo
1. Requisitos e instalación de herramientas y versiones.
2. Obtención de las imágenes Docker de FRRouting y Open vSwitch y construcción de la imagen de hosts.
3. Importación del proyecto GNS3 y del `.pkt`.
4. Arranque en frío y verificación.
5. Ejecución de un escenario de principio a fin.
6. Regeneración de resultados y gráficos.
7. Problemas frecuentes.
8. Uso como práctica de laboratorio, con 2–3 guías sugeridas.

---

## 13. Registro de decisiones

| ID | Decisión | Estado | Alternativas | Fecha límite |
|---|---|---|---|---|
| D‑01 | Herramientas limitadas a las «Tecnologías sugeridas» de la propuesta. En GNS3: FRRouting + Open vSwitch + Docker/VPCS; sin imágenes de fabricante | **Aprobada**; actualizada por D‑14 (VyOS deja de usarse) | — | — |
| D‑02 | IGP: OSPFv2 en área única 0 | Propuesta. En GNS3, 18 adyacencias FULL y ECMP (evidencia de D‑09); en PT, OSPF y ECMP comprobados en la topología mínima de V‑03 | Multiárea (área por bloque); EIGRP (descartado) | Aprobación en H1 |
| D‑03 | FHRP: HSRPv2 en PT y VRRPv3 en GNS3, con temporizadores alineados | **Implementada en ambos.** PT: HSRPv2 (V‑03; PT 9.0.1 no implementa VRRP). GNS3: `vrrpd` de FRRouting sobre *macvlan* con la MAC virtual 00:00:5e:00:01:<VRID>, VRID = VLAN, prioridades 110/100, anuncio de 1 s y *preempt*; maestro caído a los 3,6 s; RF‑02 y RF‑07 en PASS (evidencia en `data/raw/gns3/D-03/`) | `keepalived` (no necesario; fuera de §5.1) | — |
| D‑04 | STP: RSTP; la raíz es la misma para todas las VLAN | Propuesta; implementada en GNS3 (raíz D1x, puertos alternativos en el acceso) tras D‑15 | MSTP (802.1s), fuera del alcance | Antes de H1 |
| D‑05 | Solo IPv4 en la línea base | Propuesta | Dual stack (extensión) | Aprobación en H1 |
| D‑06 | Factor de escala de capacidad **k = 1:1000**, cola `bfifo` de 100 ms y conformado de §8.2 | Propuesta tras la prueba de capacidad (26/11/2026); requiere aprobación del tutor | 1:100 (descartado: CPU > 85 % en E1a) | Semana 6 (prueba de capacidad) |
| D‑07 | Versiones exactas | **Resuelta (30/11/2026).** GNS3 2.2.61; Docker 29.10.0; FRRouting 10.7.1 (imagen oficial); Open vSwitch (imagen Docker de GNS3, versión 2.17); imagen propia de hosts sobre Alpine 3.24.4; Cisco Packet Tracer 9.0.1. Origen, *digest* y licencia en `gns3/imagenes.md`. Wireshark 4.6.4 y Python 3.14.3. tshark 4.6.4, pandas 2.3.3, matplotlib 3.10.7 y NumPy 2.3.5 instalados con apt el 30/11/2026 (`gns3/imagenes.md`) | — | Antes de H1 |
| D‑08 | Tolerancia de la clase «Coincidente» (§11.1) | Propuesta: máx(20 %, 200 ms) | Otra tolerancia justificada por la resolución de medida (±10 ms en GNS3; 1 ms más el intervalo de sonda en PT) y la variabilidad de E0 | Tras E0 |
| D‑09 | Máscara de los enlaces P2P: **/30 en ambos modelos** | **Cerrada por V‑03** (24/11/2026): PT 9.0.1 rechaza /31. Aplicada en GNS3 y verificada (18 adyacencias FULL, ECMP) | — | — |
| D‑10 | Fuente y fecha de entrega de los valores de goodput y retardo (§8.1) | **Provisional.** Valores de la campaña piloto del Tema 1 (24–27/11/2026), que ese trabajo no incluye en su línea base; se reemplazan con el mismo procedimiento cuando el Tema 1 entregue sus valores definitivos, y se repite E0. Falta acordar con el Tema 1 el destino interno de referencia y el estimador de J; pendiente de aprobación del tutor | Tema complementario; conjunto provisional de la literatura | Antes de la semana 6 |
| D‑11 | Ejecución de todas las mediciones (GNS3 y PT) en la única computadora identificada en §5.4, con GNS3 nativo | Propuesta, tras V‑04 superada salvo la RAM. Propietario, equipo y disponibilidad confirmados (§5.4). CPU con tráfico: máx. 69 % en E0 y E1a y 77 % en la piloto, por debajo del 85 % (R‑04). La RAM del equipo (6,9 GiB frente a 16 GB) se declara como límite (`data/raw/gns3/V-04/`) | Computadora del estudiante (solo para preparar); GNS3 VM sobre VirtualBox o VMware (innecesaria en Linux) | Antes de H1 |
| D‑12 | Uso de G como carga ofrecida por host (G/k) y no para dimensionar enlaces | Propuesta | — | Aprobación en H1 |
| D‑13 | Clasificación de las formas de inyección en GNS3: ninguna baja la portadora en el extremo remoto (V‑01). F‑P = interfaz o puerto *down* (portadora perdida solo en el extremo local); nodo detenido = el nodo desaparece y sus vecinos no pierden la portadora; F‑S = *suspend link*; la restauración de F‑S se hace con evento de portadora en ambos extremos, tanto en switches como en routers (R‑13, `scripts/restauracion.py`; el extremo y el tipo de nodo se registran en `meta.json`) | Propuesta tras V‑01; restauración validada el 25/11/2026; falta la confirmación de la detección con capturas | — | Antes de H1 |
| D‑14 | **Plataforma GNS3 con todos los nodos en contenedores Docker:** FRRouting sustituye a VyOS en el núcleo y en la función L3 de la distribución | **Propuesta; requiere aprobación del tutor** (§5.1). Motivo: la computadora de ejecución tiene 8 GB de RAM y los seis nodos VyOS necesitarían ≈ 6 GB; los 20 contenedores ocupan ≈ 278 MiB (V‑04). FRRouting es el motor de enrutamiento que VyOS integra, así que OSPF se ejecuta con el mismo software que en VyOS (VyOS implementa VRRP con `keepalived`; ver D‑03) | VyOS en QEMU/KVM (no cabe en 8 GB); otra computadora de 16 GB (no disponible) | Antes de H1 |
| D‑15 | Implementación L2 en GNS3 compatible con LACP y RSTP a la vez: *bonding* 802.3ad del núcleo Linux como puerto de Open vSwitch, con costes RSTP fijados (agregado 3, enlace 4) | **Resuelta en GNS3** (25/11/2026). Los *bonds* propios de OVS no participan en RSTP según su documentación (causa de las tormentas). Con la solución: raíces en D1x, puertos alternativos en el acceso, 6 *bonds* 802.3ad con 2/2 miembros y sin bucles (evidencia en `data/raw/gns3/D-15/`) | *Bridge* de Linux con `mstpd`: descartado (no disponible en Ubuntu 26.04 y fuera de §5.1) | — |
| D‑16 | Cuatro objetivos específicos (la construcción y la parametrización de los modelos se agrupan en OE2; §2) | Propuesta; pendiente de registrar la aprobación del tutor con fecha (`docs/paquete_decisiones_H1.md`) | Los cinco objetivos de la propuesta | — |
---

## 14. Cronograma e hitos

| Sem. | Fase | Actividades | Hito / criterio de salida |
|---|---|---|---|
| 1–2 | Planificación | Revisión bibliográfica, verificaciones V‑01…V‑04 (§5.5), acuerdo de uso de la computadora de ejecución, cierre de D‑01…D‑13, preparación del entorno, verificación de licencias, diagramas, `arquitectura.md` | **H1:** SPEC v1.0 congelado + arquitectura aprobada por el tutor |
| 3–4 | Modelo emulado | Topología GNS3, configs, `verificar.py` | `verificar.py` en verde (RF‑01…RF‑09) |
| 5 | Modelo simulado | Topología PT y matriz de correspondencia | **H2:** correspondencia firmada |
| 6 | Parametrización | Prueba de capacidad (D‑06), conformado (`tc` en FRRouting y colas de OVS) y filtros de enlace GNS3, E0 en ambos entornos | **H3:** E0 sostiene G_mod sin pérdida e informa RTT₅₀ y J frente a los del campus (GNS3; criterio revisado el 17/12/2026, pendiente de aprobación) |
| 7–8 | Ejecución | Automatización de `run_escenario.py`, ejecución de la matriz §9.4 (GNS3) y del checklist PT | **H4:** `resultados.csv` completo y datos crudos en el repositorio |
| 9 | Análisis | Estadística, clasificación C/DQ/DC/NR, matriz de hallazgos | Borrador del informe comparado |
| 10 | Cierre | Informe final, manual, empaquetado y presentación | **H5:** entrega |

**Ruta crítica:** H1 → construcción GNS3 → automatización → ejecución. La construcción PT (semana 5) puede adelantarse en paralelo si GNS3 se bloquea.

---

## 15. Entregables y criterios de aceptación

| ID | Entregable | Criterio de aceptación |
|---|---|---|
| E1 | Proyecto GNS3 portable | Importa y arranca en un equipo limpio siguiendo el manual; `verificar.py` en verde |
| E2 | Archivo Packet Tracer | Abre en la versión declarada; cumple la matriz de correspondencia |
| E3 | Documento de arquitectura | Contiene §4 completo, diagramas y la justificación de cada decisión D‑xx |
| E4 | Documento de parametrización | Valores de entrada, k, comandos y verificación E0 en ambos entornos |
| E5 | Catálogo de escenarios con resultados | Procedimiento por escenario, `resultados.csv` y datos crudos trazables a un commit |
| E6 | Informe de análisis comparado | Cada par clasificado C/DQ/DC/NR con su causa; tabla de aplicabilidad §11.2 |
| E7 | Matriz de hallazgos y recomendaciones | Cada hallazgo con evidencia, criticidad y recomendación |
| E8 | Manual de operación y reproducción | Un tercero reproduce al menos E2b en ambos entornos solo con el manual |
| — | Informe TFG | Incluye la declaración de validez §1.3 y las limitaciones (§7.1, §16) |

---

## 16. Riesgos

| ID | Riesgo | Prob. | Impacto | Mitigación |
|---|---|---|---|---|
| R‑01 | Recursos de la computadora insuficientes para todos los nodos | Baja | Alto | Todos los nodos en contenedores (D‑14): ≈ 278 MiB en reposo (V‑04); medir RAM y CPU con tráfico en la semana 6; si no alcanza, reducir el bloque B a un solo par |
| R‑02 | Cambios de comportamiento entre versiones de las imágenes de FRRouting u OVS | Media | Medio | Imágenes fijadas por *digest* en D‑07 y sin actualizar durante el proyecto |
| R‑03 | Valores de goodput/retardo del tema complementario no disponibles a tiempo | Media | Medio | Conjunto provisional declarado y sustitución posterior |
| R‑04 | Inestabilidad temporal de la emulación (CPU saturada) que distorsiona las mediciones | Media | Alto | Escalado k, monitorizar la CPU de la computadora durante cada ejecución (registrar en `meta.json`), descartar ejecuciones con CPU > 85 %. La CPU se registra por fase (antes, falla, recuperación) con marca de tiempo: si la fase de falla supera el 85 %, la ejecución se descarta; si solo la supera la recuperación (por ejemplo, el rearranque de D1A en E3, 88–90 %), se marca `recuperacion_valida: false` con el motivo «CPU» y solo se excluye esa fase |
| R‑05 | Packet Tracer no soporta algún protocolo o comportamiento | Alta | Bajo | Previsto: se registra como NR y es un resultado del análisis |
| R‑06 | El volumen de ejecuciones excede las semanas 7–8 | Media | Medio | Automatización y orden de recorte definido en §9.4 |
| R‑07 | Comportamiento RSTP/LACP de OVS distinto del de un switch físico | Media | Medio | Verificar el intercambio de BPDU y LACPDU con Wireshark frente a la norma; documentarlo como límite de la emulación |
| R‑08 | Pérdida de trabajo o configuraciones | Baja | Alto | Git con push diario a un remoto privado |
| R‑09 | Computadora de ejecución con disponibilidad limitada | Media | Alto | Acceso presencial y remoto; acuerdo de uso para las semanas 6–8 (D‑11); *push* al final de cada sesión; ejecución sin supervisión |
| R‑12 | Bucles de capa 2 durante el arranque del modelo GNS3 (ocurrió dos veces antes de cerrar D‑15) | Media | Alto | Arrancar siempre por etapas con `scripts/arranque_por_etapas.py`: routers, cada switch aislado, distribución y acceso de uno en uno, con un vigilante de tramas por segundo que corta los enlaces si se dispara |
| R‑13 | Bucle transitorio de capa 2 al conectar o restaurar enlaces entre switches (hasta 2 374 tramas/s). Causa: la suspensión de GNS3 no corta la portadora y OVS trataba esos puertos como de borde (*auto‑edge*), así que ambos extremos quedaban reenviando | Baja (mitigado) | Medio | *Auto‑edge* desactivado en los puertos entre switches; restauración de F‑S y reconexión en el arranque con un **evento de portadora** (bajar las interfaces en ambos extremos, y todos los miembros si es un *bond*, reactivar el enlace y subirlas). Validado el 25/11/2026: 0 bucles en 13 pruebas (`data/raw/gns3/portadora/`). Salvaguarda EL‑14: si un puerto supera 200 tramas/s durante la restauración, la fase de recuperación se marca no válida en `meta.json` y se excluye; el corte de seguridad a 2 000 tramas/s se mantiene |
| R‑14 | Caída de uBridge 1.0.1 (fallo de protección general en libc) al detener capturas largas de GNS3; ocurrió 2 veces el 25/11/2026 y deja sin respuesta al servidor GNS3. No se reprodujo de forma aislada | Media | Alto | Las campañas no usan la captura de GNS3: se captura con `tcpdump` en la red de cada nodo (§10.2) |
| R‑10 | Diferencias de hardware entre computadoras, si se usa más de una, que alteran los tiempos | Media | Medio | Una sola computadora por campaña; identificador en `meta.json` |
| R‑11 | Tramas del modelo filtradas a la red del laboratorio | Baja | Alto | Sin nodos *Cloud*/*NAT* puenteados; prueba de aislamiento en V‑04 (§5.4) |

---

## 17. Glosario

| Término | Definición |
|---|---|
| Emulación | Ejecución del software real del equipo sobre hardware virtualizado |
| Simulación | Reproducción del comportamiento mediante modelos internos simplificados |
| Goodput | Tasa de datos útiles de aplicación entregados, sin cabeceras ni retransmisiones |
| T_out | Duración del corte de servicio observado por la sonda |
| F‑P / F‑S | Falla con pérdida de portadora / falla silenciosa (sin pérdida de portadora) |
| P0 / P1 | Perfil de temporizadores por defecto / ajustado |
| Nodo lógico de distribución | En GNS3, el par Open vSwitch + FRRouting que representa un switch multicapa |
| FIB | Tabla de reenvío efectivamente usada por el plano de datos |

## 18. Referencias normativas
- IEEE 802.1Q (VLAN y puentes).
- IEEE 802.1D / 802.1w (STP / RSTP).
- IEEE 802.1AX (agregación de enlaces).
- IEEE 802.3.
- RFC 2328 (OSPFv2).
- RFC 9568 (VRRPv3; sustituye a RFC 5798 desde 2024 y denomina «activo» al antiguo «maestro»).
- RFC 5880 y RFC 5881 (BFD, solo como referencia).
- RFC 6412 y RFC 6413 (terminología y metodología de medición de la convergencia del plano de datos; fundamentan T_out, §10.1).
- RFC 2991 y RFC 2992 (ECMP y selección del siguiente salto por dispersión).
- RFC 2647 (definición de *goodput*).
- Diseño jerárquico de campus: P. Oppenheimer, *Top-Down Network Design*, 3.ª ed., Cisco Press, 2011.

## 19. Historial de cambios

### 19.1 Cambios de v0.3 respecto de v0.2

| Sección | Cambio | Motivo |
|---|---|---|
| §1.4 | Se añade el marco metodológico PPDIOO | La propuesta lo exige y v0.2 no lo mencionaba |
| §5.4, §5.5, D‑11 | Ejecución en computadoras del laboratorio, con requisitos, reglas de aislamiento y verificaciones previas V‑01…V‑04 | Decisión de ejecutar las mediciones en el laboratorio; la computadora del estudiante no cumple los requisitos |
| RNF‑04, §10.1, §10.2 | Los logs de FRRouting solo se usan para intervalos dentro de un nodo, anclados al reloj de la GNS3 VM | v0.2 restaba marcas de relojes distintos (VM VyOS frente a GNS3 VM) |
| §9.2, DV‑07, D‑13 | La clasificación F‑P / F‑S en GNS3 se determina empíricamente | v0.2 suponía que detener un nodo o desactivar una interfaz bajaba la portadora en el vecino |
| §9.2 E3 | La hipótesis incluye la convergencia L3 del camino de vuelta | Con ECMP en el núcleo, el tráfico servidor→usuario se pierde hasta que C1/C2 detectan la caída de D1A |
| §8.2, D‑12 | G se traslada como G/k y se usa como carga ofrecida; E0 valida RTT y J | v0.2 exigía reproducir el goodput real con enlaces escalados 1:100 |
| §8.2, §5.1 | `linux-htb` de una sola clase en OVS y `drop-tail` explícito en VyOS | El *policing* no encola y no reproduce el aumento de RTT de E1 |
| §9.2 E3r, §12.2 | La recuperación se mide hasta que `verificar.py` da verde | 60 s fijos no alcanzan para el arranque de VyOS |
| §9.2 E1b | Hash ECMP de capa 4 y pares host→servidor distintos | Con hash de capa 3 todos los flujos entre dos hosts siguen el mismo camino |
| §10.5, §11.1, D‑08 | Sin intervalo de confianza con n = 3; tolerancia «Coincidente» por justificar | Rigor estadístico |
| §4.3, §4.4, D‑09, V‑03 | Comprobación del soporte de PT (/31, LACP rápido, temporizadores HSRP) | Evitar suponer funciones que la versión instalada podría no tener |
| §8.1, D‑10 | La fuente y la fecha de los datos de entrada se acuerdan con el tutor | Dependencia externa de la parametrización (OE2) |
| §9.2, §9.4 | Escenarios clasificados en obligatorios (los cuatro de la propuesta, más E0: 115 ejecuciones) y opcionales (E1b, E2a, E3r, E4b: 70 ejecuciones) | Ajustar el alcance a la propuesta |
| §5.4, §10.2, R‑09 | Se retiran el SSD externo y la sincronización NTP | No los pide la propuesta |
| §2, §9.2 | Cuatro objetivos específicos: construcción y parametrización se agrupan en OE2; los antiguos OE4 y OE5 pasan a OE3 y OE4 | Coherencia con el Capítulo I del informe |
| §4.4, §18 | Referencias normativas completadas (RFC 9568, 5881, 6412, 6413, 2991, 2992, 2647) y bibliografía de diseño de campus | Revisión del tutor del 6/11/2026 (A4, M1) |
| Cabecera, §5.1, §5.2, §5.3, §5.4, §5.5, RNF‑04, §10, D‑07, D‑11, R‑01, R‑04, R‑09, R‑10, §14 | Ejecución en una computadora con Linux, con GNS3 nativo: sin GNS3 VM ni hipervisor de escritorio; los nodos VyOS se ejecutan con QEMU/KVM; el reloj de referencia es el de la computadora | La computadora de ejecución funciona con Linux (14/11/2026); coherencia con el Capítulo II
| V‑03, §10.3 | Resolución del *Event List* e intervalo mínimo del ping continuo; justificación de la equivalencia de los métodos de medición | Revisión del tutor del 6/11/2026 (A2)

### 19.2 Cambios de v0.4 respecto de v0.3

| Sección | Cambio | Motivo |
|---|---|---|
| Cabecera, §5.1, §5.2, §5.3, §8.2, §10, §12, §13 (D‑01, D‑14), §16, §17 | FRRouting en contenedores Docker sustituye a VyOS en QEMU/KVM; conformado con `tc`; hash ECMP del núcleo Linux | La computadora de ejecución tiene 8 GB de RAM (D‑14); revisión del tutor del 17/11/2026 (A2) |
| §5.4, D‑11 | Computadora de ejecución identificada; requisitos ajustados a contenedores (8 GB, sin VT‑x obligatorio); se retira la regla del software de congelamiento; Packet Tracer en la misma computadora, en campañas separadas | Revisión del tutor del 17/11/2026 (C2) |
| §4.1, §4.3, D‑09 | /30 en ambos modelos, con la tabla de asignación | V‑03: PT 9.0.1 rechaza /31 |
| §4.4, §7.1 (DV‑07, DV‑08, DV‑09), D‑03 | Resultados de V‑03 en PT: sin VRRP, sin `lacp rate fast` (LACPDU cada 1 s), temporizadores HSRP no persistentes | V‑03 |
| §5.5 | Columna de resultados de V‑01 a V‑04 | Revisión del tutor del 17/11/2026 (C1) |
| §9.2, D‑13 | Clasificación de las formas de inyección según V‑01; E3 en PT se inyecta apagando el equipo | V‑01 y ensayo de `shutdown` de la SVI en V‑03 |
| §9.3, §10.3, D‑08 | La sonda de PT es el PDU complejo periódico; resolución del *Event List* de 1 ms | V‑03: `ping -t` envía una sonda por segundo |
| RNF‑04, §10.2, V‑02 | Logs de FRRouting y capturas en el mismo reloj; el anclaje pasa a ser una comprobación | Los contenedores comparten el reloj de la computadora |
| §13 (D‑15), §16 (R‑12) | Nueva decisión pendiente sobre la implementación L2 en GNS3 | Tormenta de difusión: los *bonds* de OVS no participan en RSTP |
| §2, §13 (D‑16) | Se registra la aprobación de los cuatro objetivos específicos | Revisión del tutor del 17/11/2026 (A1) |
| §4.4, §5.5, §7.1 (DV‑08), §9.2, §12.1, §12.2, D‑02, D‑03, D‑07, D‑13 | Precisiones tras contrastar el SPEC con la evidencia del repositorio: periodo LACP de GNS3 por medir, comprobaciones de V‑03 pendientes, scripts y archivos reales, ejecución de PT manual o automatizada, versiones de Wireshark y Python | Revisión de la evidencia de V‑01, V‑03 y V‑04 (25/11/2026) |
| §4.4, §5.3, RF‑05, §12.2, D‑04, D‑15, R‑12 | LACP con el *bonding* del núcleo como puerto de OVS, imagen `campus-ovs`, costes RSTP 3/4 y arranque por etapas | Cierre de D‑15 (25/11/2026) |
| §4.4, §5.4, §12.2, D‑03, R‑13 | VRRPv3 con `vrrpd` y *macvlan*, ampliación de AppArmor, ajustes `arp_ignore` e `ignore_routes_with_linkdown`, `verificar.py` | Cierre de D‑03 (25/11/2026) |
| §9.2, §12.2, D‑13, R‑13 | Restauración de F‑S y reconexión en el arranque con evento de portadora, salvaguarda EL‑14 y segundo corte de recuperación por retorno RSTP | Validación del 25/11/2026 (`data/raw/gns3/portadora/`) |
| §4.4, §7.1 (DV‑08), §9.2, §10.1, §10.2, §10.4, RNF‑04, R‑14 | Periodo LACP medido en GNS3 (1 040 ms); captura con `tcpdump` en la red de cada nodo; t₀ de orden y de evidencia; T_out en la recuperación; hallazgo del corte de 2 s en E2b; almacenamiento de capturas en *releases* con manifiesto SHA‑256 | Pruebas del borrador de `run_escenario.py` (25/11/2026) |
| §9.2, §9.3, R‑04 | `fping -t 1000`, sonda por escenario con comprobación previa del camino, CPU por fase y recuperación no válida por CPU, hallazgos de E2c y E3 | Pruebas de E0, E2c y E3 (25/11/2026) |
| §4.4, §9.2, D‑13 | Hello de RSTP no configurable en OVS 2.17; predicción del corte de recuperación reformulada y confirmada; resultados de F‑S; efecto del ARP en E2c P0 F‑S; evento de portadora también en routers | Pruebas de P1 y F‑S (25–26/11/2026) |
| §8.2, §9.3, §5.5 (V‑02), D‑06 | k = 1:1000 y conformado con `bfifo` de 100 ms; T‑fondo repartido; V‑02 superada; efecto del ARP en E2c P0 F‑S con n = 3 y desglose L3 | Prueba de capacidad y confirmación de k (26/11/2026) |
| §8.1, D‑10 | Valores de goodput, retardo, variación y pérdida del Tema 1 | Datos recibidos el 26/11/2026 |
| §8.2, §9.2, §10.4 | RTT₅₀ y J base medidos y propuesta de E0; hallazgo y restauración por etapas de E4a; criterio de bucle por media móvil de 3 s; rearranque automático de `run_campana.py` | Pruebas del 26/11/2026 (`data/raw/gns3/parametrizacion/`) |
| §13 (D‑07, D‑11) | D‑07 resuelta con las versiones de tshark, pandas, matplotlib y NumPy; D‑11 con la CPU con tráfico medida en V‑04 | Quinta revisión del tutor (16/12/2026), observación C2 |
| §8.1, §8.2, D‑10 | Goodput (TCP individual, 108,1/74,7 Mbit/s; G/k 0,108/0,075), RTT, J y L de la versión 2 del Tema 1 hacia los DNS internos; RTT₅₀ y J base declarados como limitación; criterio de E0 sin J | Respuesta del Tema 1 (17/12/2026); quinta revisión del tutor, observación M1 |
| §7 (`docs/correspondencia.md`) | Matriz H2 releída con el modelo del 15/12/2026: ítem 5 con métrica 12 en los dos modelos y en los dos sentidos; notas de los ítems 2 y 3 corregidas | Quinta revisión del tutor (16/12/2026), observación C2 |
| §9.4 | Tiempo de máquina medido (≈ 10,8 h los obligatorios), plazo dentro de las semanas 7–8 y repeticiones de control del 17/12/2026 | Quinta revisión del tutor, punto 2 y A1 |
| §5.5 (V‑03), §10.3 | Respuestas de la sonda de PT a 10 ms en línea base y ventana previa sin pérdidas antes de cada falla | Sexta revisión del tutor (18/12/2026), observación A1 |
| §5.5 (V‑03) | Comprobaciones de interfaz de PT: resolución del *Event List*, *PDU Information* e intervalo mínimo del PDU complejo periódico | Quinta revisión del tutor (16/12/2026), observación C2 |
