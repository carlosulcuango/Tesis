# SPEC.md — Evaluación comparada de convergencia L2/L3 y congestión en una red de campus jerárquica (GNS3 vs. Cisco Packet Tracer)

| Campo | Valor |
|---|---|
| Proyecto | TFG · Tema 2 · ITI (Ingeniería en Tecnologías de la Información) |
| Período / sede | B26 · Quito |
| Duración | 10 semanas |
| Ejecutor | 1 estudiante · Tutor: 1 docente |
| Estado del documento | Borrador v0.3 — se congela al cierre de la semana 2 (hito H1). Cambios respecto de v0.2 en §19 |
| Fuente | Propuesta de TFG «Tema 2 — Emulación GNS3 y Simulación Packet Tracer» |
| Plataforma de ejecución | Computadoras del laboratorio de la carrera (§5.4, D‑11) |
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

Los objetivos coinciden con los cuatro objetivos específicos del Capítulo I del informe. Respecto de la propuesta, que enunciaba cinco, la construcción y la parametrización de los modelos se agrupan en OE2.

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
                         ┌───────────┐   L3 /31   ┌───────────┐
                         │    C1     │────────────│    C2     │      NÚCLEO
                         └─┬───────┬─┘            └─┬───────┬─┘   (OSPF área 0)
              L3 /31 ┌─────┘       └──────┐  ┌──────┘       └─────┐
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

- **Núcleo:** C1 y C2, routers L3 con enlaces punto a punto /31 entre sí y hacia cada nodo de distribución (malla completa C↔D).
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
| Enlaces P2P núcleo/distribución | 10.255.0.0/24 en /31 | En orden: C1‑C2, C1‑D1A, C1‑D2A, C1‑D1B, C1‑D2B, C2‑D1A, … (tabla completa en `docs/arquitectura.md`) |
| Gestión de nodos del modelo | 10.99.0.0/24 | .11–.99 |

Si la versión instalada de Packet Tracer no admite máscaras /31 en enlaces enrutados (verificación V‑03), **ambos** modelos pasan a /30 dentro del mismo rango para conservar la equivalencia (D‑09).

### 4.4 Selección de protocolos

| Función | Estándar | GNS3 (VyOS/FRRouting + Open vSwitch) | Packet Tracer | Justificación |
|---|---|---|---|---|
| Segmentación | IEEE 802.1Q | Open vSwitch (OVS) | Catalyst 2960/3560/3650 | Soporte nativo en ambos |
| Agregación | IEEE 802.1AX (LACP) | OVS `bond_mode=balance-tcp`, `lacp=active`, `lacp-time=fast` | `channel-group N mode active` | LACP en ambos; PAgP descartado por ser propietario |
| Árbol de expansión | IEEE 802.1w | OVS RSTP (instancia única) | `spanning-tree mode rapid-pvst` | Ver divergencia DV‑01 |
| IGP | OSPFv2, área única 0 | VyOS (FRRouting) | IOS (routers / 3560) | Común a ambos entornos y abierto; EIGRP descartado (no está en VyOS) |
| FHRP | RFC 9568 (VRRPv3) | VyOS VRRP | **HSRPv2** | Packet Tracer no implementa VRRP (verificar en la versión instalada). Ver DV‑02 |
| Detección rápida | BFD (RFC 5880) | Solo extensión opcional | No soportado | Excluido de la comparación |

**Temporizadores de línea base (idénticos en ambos entornos cuando la plataforma lo permite):**

| Parámetro | Perfil P0 «por defecto» | Perfil P1 «ajustado» |
|---|---|---|
| OSPF hello / dead | 10 s / 40 s | 1 s / 4 s |
| OSPF SPF throttle (FRR) | por defecto | `timers throttle spf 0 50 1000` (si es aplicable) |
| VRRP advert / HSRP hello‑hold | 1 s / (≈3,6 s master‑down) · HSRP 3 s / 10 s | VRRP 1 s · HSRP 1 s / 3 s |
| Preempt FHRP | activado, retardo 0 s | activado, retardo 0 s |
| LACP rate | fast (1 s) | fast (1 s) |
| RSTP | por defecto (hello 2 s) | por defecto |

Los valores de Packet Tracer de esta tabla (`lacp rate fast`, temporizadores HSRP de 1 s / 3 s, *hello/dead* OSPF) se confirman en la verificación V‑03. Lo que la versión instalada no admita se registra como divergencia en §7.1, no se aproxima.

**Alineación de roles (línea base):** D1x es **raíz RSTP** (prioridad 4096) y **maestro FHRP** (prioridad 110) de todas las VLAN de su bloque. D2x es raíz secundaria (8192) y respaldo FHRP (100). El escenario E4 rompe deliberadamente esta alineación.

---

## 5. Plataforma e inventario de nodos

### 5.1 Herramientas del proyecto (lista cerrada)

El proyecto usa **solo** las herramientas enumeradas en la propuesta. Para incorporar cualquier otra, primero hay que registrar una decisión en §13 con la aprobación del tutor.

| Herramienta (según propuesta) | Uso en el proyecto |
|---|---|
| **GNS3 + GNS3 VM** | Emulación. También se usan sus funciones integradas: captura de enlaces, filtros de enlace (retardo, *jitter*, pérdida), suspensión de enlaces y API REST |
| **Cisco Packet Tracer** (cuenta en Cisco Networking Academy) | Simulación, incluidos el modo simulación (*Event List*) y el *Traffic Generator* |
| **Oracle VirtualBox o VMware Workstation Pro** | Hipervisor de la GNS3 VM |
| **VyOS** (con FRRouting integrado) | Núcleo y función L3 de la distribución: OSPF, VRRP, conformado de tráfico (`shaper` con `queue-type drop-tail`, §8.2) |
| **FRRouting** | Motor de enrutamiento de VyOS. Sus logs con marca temporal en milisegundos sirven para medir intervalos **dentro de cada nodo** (T_spf, instalación en la FIB), anclados a t₀ según §10.2 |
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
| Núcleo | C1, C2 | VyOS |
| Distribución | D1A, D2A, D1B, D2B | **Nodo lógico** = Open vSwitch (L2: RSTP, LACP, troncales) + VyOS (L3: VIF 802.1Q, VRRP, OSPF), unidos por un troncal 802.1Q interno |
| Acceso | AA1–AA3, AB1 | Open vSwitch |
| Hosts y servidores | — | Contenedores Docker + VPCS |

Un «nodo de distribución» consta de dos nodos GNS3 (`D1A‑SW` + `D1A‑R`). En el escenario E3 se detienen ambos simultáneamente con el mismo script.

### 5.3 Inventario

| Rol | Cant. | Imagen | RAM aprox. |
|---|---|---|---|
| Núcleo C1, C2 | 2 | VyOS (rolling/Stream gratuita, versión exacta `⟨TBD⟩`) | 2 × 1 GB |
| Distribución L3 (Dx‑R) | 4 | VyOS | 4 × 1 GB |
| Distribución L2 (Dx‑SW) | 4 | Open vSwitch (appliance Docker de GNS3) | 4 × 128 MB |
| Acceso | 4 | Open vSwitch (Docker) | 4 × 128 MB |
| Hosts de usuario | 4–8 | Docker Alpine + iperf3, fping, mtr, tcpdump | 8 × 64 MB |
| Servidores | 2 | Docker Alpine + iperf3 (servidor) | 2 × 64 MB |
| VPCS | 2–4 | integrado | despreciable |
| **Total estimado** | | | **≈ 8 GB para la GNS3 VM** |

### 5.4 Equipos de ejecución
Las mediciones de los escenarios (E0–E4) se ejecutan en **computadoras del laboratorio de la carrera**, como prevé la propuesta en «Recursos institucionales» (D‑11). La computadora del estudiante se usa para preparar configuraciones, scripts y el modelo PT. Sus resultados no entran en el análisis, porque no cumple los requisitos de esta sección.

**Requisitos de la computadora del laboratorio** (se comprueban en V‑04):
- **CPU** de 4 núcleos o más con VT‑x/AMD‑V **habilitado en la BIOS** (se recomiendan 8 hilos).
- **RAM** mínima de 16 GB (se recomiendan 32 GB). Al menos 10 GB asignados a la GNS3 VM.
- **Disco** con al menos 40 GB libres en SSD.
- **Permisos** de administrador para instalar el software, o instalación previa por parte del área de TI.
- **En Windows:** Hyper‑V, la seguridad basada en virtualización (VBS) o WSL2 pueden obligar al hipervisor a un modo compatible más lento. Se DEBE verificar que VirtualBox o VMware usan VT‑x directamente; si no, los tiempos medidos quedan distorsionados.
- **Software de congelamiento** (tipo Deep Freeze): si existe, lo instalado y los datos se pierden al reiniciar. Se DEBE pedir al laboratorio una excepción para la computadora asignada y hacer *push* a Git al final de cada sesión.
- **Internet** para iniciar sesión en Packet Tracer (Cisco Networking Academy) y para el *push* a Git.
- **Software** (versiones exactas fijadas en D‑07):
  - GNS3 y GNS3 VM de la misma versión.
  - VirtualBox o VMware Workstation Pro.
  - Cisco Packet Tracer.
  - Wireshark (con tshark).
  - Python 3 con pandas y matplotlib, o LibreOffice Calc.
  - Git.
  - draw.io.

**Reglas de ejecución en el laboratorio:**
- **Aislamiento.** El proyecto GNS3 NO DEBE contener nodos *Cloud* o *NAT* puenteados a la tarjeta de red física de la computadora. Si las BPDU, los mensajes OSPF, VRRP o las LACPDU del modelo salieran a la red de la universidad, sería una intervención sobre la infraestructura y violaría §1.2. Se comprueba capturando en la tarjeta física durante E0: no DEBE aparecer ninguna trama del modelo.
- **Una sola computadora por campaña.** Toda la matriz GNS3 de §9.4 se ejecuta en la misma computadora (o en equipos idénticos con las mismas versiones), y su identificador se registra en `meta.json`. Mezclar equipos añade una variación que no se debe a la técnica. Packet Tracer, al medirse por eventos (§10.3), puede ejecutarse en cualquier computadora.
- **Tiempo de máquina.** Los escenarios obligatorios requieren del orden de 7–10 h de ejecución automatizada (10–15 h con los opcionales, §9.4). Se acuerda con el laboratorio dejar la computadora ejecutando sin supervisión (R‑09).
- **Respaldo.** *Push* a Git de `data/raw` al final de cada sesión (R‑08).

### 5.5 Verificaciones previas (semana 1)
Estas pruebas se hacen antes de congelar el SPEC, porque sus resultados cambian decisiones de §13:

| ID | Verificación | Método | Decide |
|---|---|---|---|
| V‑01 | Propagación de la pérdida de portadora en GNS3 | Para cada tipo de nodo (VyOS en QEMU, OVS y hosts en Docker) y cada forma de inyección (desactivar interfaz, puerto *down* en OVS, suspender enlace, detener nodo), observar con Wireshark y con el estado de interfaz **en ambos extremos** si el extremo remoto detecta la caída | D‑13, §9.2 |
| V‑02 | Anclaje temporal | Comprobar que el evento ancla de cada nodo (§10.2) aparece en el log de FRRouting y en la captura, y medir su desfase | §10.2 |
| V‑03 | Soporte en Packet Tracer | Máscaras /31, `lacp rate fast`, temporizadores HSRP 1 s / 3 s, ausencia o presencia de VRRP, ECMP en OSPF | D‑03, D‑09, §4.4 |
| V‑04 | Computadora del laboratorio | Requisitos de §5.4, rendimiento de la GNS3 VM con el inventario de §5.3 y prueba de aislamiento | D‑11, D‑06 |

---

## 6. Requisitos funcionales de los modelos

| ID | Requisito | Verificación |
|---|---|---|
| RF‑01 | Ambos modelos DEBEN implementar la topología y el plan de §4 sin desviaciones no documentadas | Revisión de diagramas y configuraciones |
| RF‑02 | Todos los hosts DEBEN alcanzar todos los servidores y los gateways de su VLAN | Matriz de ping completa (pérdida 0 %) |
| RF‑03 | El aislamiento entre VLAN en L2 DEBE ser efectivo; el tráfico inter‑VLAN solo DEBE pasar por L3 | Captura con Wireshark y verificación de etiquetas |
| RF‑04 | RSTP DEBE converger con D1x como raíz y sin bucles | `show spanning-tree` / `ovs-appctl rstp/show` |
| RF‑05 | Los Port‑Channel DEBEN negociarse vía LACP con todos los miembros activos | `show etherchannel summary` / `ovs-appctl bond/show`, `lacp/show` |
| RF‑06 | OSPF DEBE formar adyacencias FULL en todos los enlaces P2P y la FIB DEBE contener rutas ECMP núcleo‑distribución | `show ip ospf neighbor`, `show ip route` |
| RF‑07 | El FHRP DEBE presentar a D1x como maestro y a D2x como respaldo en todas las VLAN | `show vrrp` / `show standby brief` |
| RF‑08 | Los modelos DEBEN arrancar a un estado operativo reproducible solo con los archivos del repositorio | Procedimiento de arranque en frío (§12) |
| RF‑09 | El modelo GNS3 DEBE exportarse como proyecto portable (`.gns3project`). Las imágenes VyOS, OVS y Docker se referencian mediante sus appliances `.gns3a`, con versión y hash registrados | Importación en un equipo limpio |

### 6.1 Requisitos no funcionales

| ID | Requisito |
|---|---|
| RNF‑01 | **Reproducibilidad.** Configuraciones, scripts y datos crudos versionados en Git. Cada ejecución queda identificada por su commit. |
| RNF‑02 | **Herramientas.** Solo se usan las de §5.1, todas gratuitas o de código abierto. No se usan imágenes propietarias de fabricante en GNS3. |
| RNF‑03 | **Resolución temporal.** La medición de convergencia en GNS3 DEBE tener una resolución ≤ 10 ms. |
| RNF‑04 | **Coherencia temporal.** Nunca se restan marcas de relojes distintos. Las capturas pcap (uBridge) y `fping` en los contenedores usan el reloj de la GNS3 VM, y con ellas se fijan t₀ y T_out. Los logs de FRRouting usan el reloj de cada VM VyOS: solo sirven para intervalos dentro del mismo nodo y se anclan a t₀ como indica §10.2. |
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
| DV‑03 | PT no ejecuta un reloj real: el modo realtime no es fiable en milisegundos | Medición en modo simulación por eventos (§10.3) |
| DV‑04 | PT no modela colas, buffers ni TCP de forma fiel | E1 en PT se limita a lo observable; la diferencia es un resultado (§11) |
| DV‑05 | PT no permite inyectar retardo ni limitar ancho de banda arbitrarios | La parametrización en PT se limita a velocidades de interfaz (§8.3) |
| DV‑06 | En GNS3 el nodo de distribución son 2 nodos (OVS + VyOS); en PT es un único switch multicapa | El escenario E3 los detiene de forma atómica (script único) |
| DV‑07 | En GNS3, detener un nodo o desactivar una interfaz puede no hacer caer la portadora en el extremo remoto; en PT sí cae (pendiente de V‑01) | Si V‑01 lo confirma, los vecinos de un nodo detenido en GNS3 solo detectan la falla por temporizadores. La diferencia resultante en E2/E3 se atribuye a la causa (b), limitación del entorno, y no a la naturaleza de la técnica |

---

## 8. Parametrización

### 8.1 Variables de entrada (aportadas por el tema complementario)

| Variable | Símbolo | Unidad | Valor | Fuente |
|---|---|---|---|---|
| Goodput de bajada (mediana) | G_down | Mbit/s | `⟨TBD⟩` | Medición extremo cliente |
| Goodput de subida (mediana) | G_up | Mbit/s | `⟨TBD⟩` | idem |
| RTT p50 / p95 | RTT₅₀ / RTT₉₅ | ms | `⟨TBD⟩` | idem |
| Variación del retardo | J | ms | `⟨TBD⟩` | idem |
| Pérdida | L | % | `⟨TBD⟩` | idem |
| Ventana y condiciones de medición | — | — | `⟨TBD⟩` | idem |

Quién aporta estos valores y en qué fecha se acuerda con el tutor en la semana 1 (D‑10). Si los valores no están disponibles al inicio de la semana 6, se usa un **conjunto provisional** declarado como tal (por ejemplo, valores típicos de la literatura) y se reemplaza al recibir los datos. El riesgo correspondiente es R‑03.

### 8.2 Traslación al modelo GNS3

1. **Escalado de capacidad (D‑06).** El plano de datos emulado no sostiene tasas de gigabit de forma estable. Por eso se aplica un **factor de escala k = 1:100**, `⟨TBD⟩` tras la prueba de capacidad de la semana 6:
   - Acceso‑distribución: 1 Gbit/s → 10 Mbit/s.
   - Distribución‑núcleo: 10 Gbit/s → 100 Mbit/s.
   - Se **preserva la relación de sobresuscripción** entre capas, que es la magnitud relevante para la congestión.
   - Toda magnitud de **capacidad o tasa** medida se traslada al modelo dividida por k: G_mod = G / k. Las magnitudes **temporales** (RTT, J) no se escalan.
2. **Supuesto de traslación (D‑12).** El goodput medido desde el extremo cliente refleja el cuello de botella de todo el camino (que puede ser el acceso inalámbrico o el proveedor de internet), no la capacidad de los enlaces del campus. Por eso G **no** se usa para dimensionar enlaces, que salen de las capacidades nominales escaladas, sino como **carga ofrecida por host** (G_mod) en el tráfico de fondo T‑fondo y en E0. Este supuesto DEBE declararse en `docs/parametrizacion.md` y en el informe.
3. **Conformado de enlaces.**
   - En los enlaces con extremo VyOS se usa el *shaper* de VyOS (`qos policy shaper`) en la salida, con `queue-type drop-tail` fijado de forma explícita para no depender de la cola por defecto de la versión.
   - En los enlaces entre switches se usa una cola de salida `linux-htb` de **una sola clase** en Open vSwitch (`max-rate` = capacidad escalada), y **no** `ingress_policing`. El *policing* descarta sin encolar, así que no reproduciría el crecimiento de la cola ni el aumento del RTT que mide E1.
   - Una cola FIFO de una sola clase no es una disciplina avanzada de gestión de colas, por lo que se respeta la exclusión §3.2.
   - El mecanismo de cada enlace se documenta con su ráfaga o búfer.
4. **Retardo y pérdida.** Se usan los **filtros de enlace integrados en GNS3** (*delay*, *jitter*, *packet loss*) en el enlace núcleo→bloque B, de modo que el RTT host→servidor reproduzca RTT₅₀ y J. La pérdida L solo se aplica en E0 de validación, no en los escenarios de convergencia, para no contaminar la medición.
5. **Verificación.** Tras parametrizar, una ejecución E0 con iperf3 y fping DEBE reproducir RTT₅₀ y J con un error ≤ 10 % y sostener G_mod por host sin pérdida.

### 8.3 Traslación al modelo PT
- La velocidad de las interfaces se fija con `speed 10/100` para reproducir la **misma relación de sobresuscripción** que en GNS3.
- El comando `bandwidth` se ajusta para que el coste OSPF coincida con el del modelo GNS3: se usa el mismo `auto-cost reference-bandwidth` en ambos.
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
| **E1b** | Saturación de enlace distribución‑núcleo | — (amplía E1a al enlace distribución‑núcleo) | Opcional | Agregado de varios **pares host→servidor distintos** que supera la capacidad de D1A→C1. ECMP con hash de capa 4 en VyOS (`set system ip multipath layer4-hashing`). Se observa el reparto ECMP | ECMP reparte por flujo; el punto de concentración depende del hash. En PT el reparto depende de su implementación y se documenta |
| **E2a** | Caída de un miembro del bundle LACP (AA1↔D1A) | — (amplía a la agregación de enlaces) | Opcional | Desactivar un miembro | Sin cambio en la topología RSTP; rehash del bundle; pérdida ≈ 0 o sub‑segundo |
| **E2b** | Caída de uplink de acceso (AA2↔D1A) | Caída de enlace de distribución (lado de capa 2) | Obligatorio | Desactivar el uplink hacia la raíz | El puerto alternate pasa a root (RSTP); T_L2 sub‑segundo con detección por portadora |
| **E2c** | Caída de enlace L3 de distribución (D1A↔C1) | Caída de enlace de distribución (lado de capa 3) | Obligatorio | Desactivar el P2P | OSPF retira la ruta y se mantiene el camino por C2; T_L3 dominado por la detección |
| **E3** | Pérdida de nodo de distribución (D1A completo) | Pérdida de nodo de distribución | Obligatorio | Detener D1A (raíz + maestro FHRP) | Reelección de raíz en D2A, conmutación FHRP y reconvergencia OSPF. T_total = máx(T_L2, T_FHRP, T_L3 del camino de vuelta), porque C1 y C2 siguen enviando por ECMP hacia D1A el tráfico servidor→usuario hasta detectar su caída. La sonda de ida y vuelta (`fping`) ya refleja esa pérdida en el camino de vuelta |
| **E3r** | Recuperación de D1A | — (recuperación tras E3) | Opcional | Arrancar D1A | Preempt FHRP y retorno de la raíz; posible segundo corte (impacto de la recuperación). La ventana de medición empieza cuando D1A termina de arrancar y termina cuando `verificar.py` da verde |
| **E4a** | Desalineación raíz/FHRP | Alteración de la topología redundante con desplazamiento del puente raíz | Obligatorio | La raíz pasa a D2A (prioridad) y el maestro FHRP permanece en D1A | Camino subóptimo: tráfico de AA2 → D2A → enlace D1A‑D2A → D1A; aumenta la carga del inter‑switch |
| **E4b** | Raíz no deseada en la capa de acceso | — (variante de E4a con la raíz en el acceso) | Opcional | AA3 con prioridad 0 | El árbol se recalcula con raíz en el acceso; caminos degradados y posible bloqueo de uplinks; se mide el corte transitorio |

**Dos métodos de inyección de falla (por cada E2/E3).** En GNS3 la clasificación de cada forma de inyección **no se supone**: se determina en V‑01 (§5.5) observando si el extremo remoto detecta la pérdida de portadora, y se registra en D‑13. La tabla muestra los candidatos:

| Método | GNS3 (candidatos, a confirmar en V‑01) | PT | Qué se observa |
|---|---|---|---|
| **F‑P (con pérdida de portadora)** | VyOS: `set interfaces ethernet ethX disable`. OVS: `ovs-ofctl mod-port <br> <puerto> down`. O detener el nodo desde la API de GNS3 | `shutdown` o eliminar el cable | Detección inmediata por portadora en el extremo que la pierde |
| **F‑S (silenciosa)** | *Suspend link* de GNS3 (API REST) | No reproducible → se registra como «NR» | Detección solo por temporizadores (hello/dead, RSTP hello×3, FHRP) |

Si V‑01 muestra que una forma de inyección baja la portadora solo en el extremo local, el escenario se describe como lo que realmente es (falla con portadora local y silenciosa para el vecino), y la diferencia con PT se trata según DV‑07.

Cada escenario de falla se ejecuta en **P0 y P1** (perfiles de temporizadores) × **F‑P y F‑S**, siempre que el entorno lo permita.

### 9.3 Perfiles de tráfico sintético

| ID | Uso | GNS3 | PT |
|---|---|---|---|
| T‑sonda | Medición de corte | `fping -l -p 10 -D` (100 pps) desde 1 host por VLAN hacia SRV1 y hacia el gateway virtual | Ping continuo / PDU complejo con intervalo mínimo |
| T‑fondo | Carga moderada | iperf3 TCP, 1 flujo por host, 30 % de la capacidad escalada | Traffic Generator, PDUs periódicos |
| T‑sat | Saturación (E1) | iperf3 UDP `-b` = 1,2 × capacidad + 2 × iperf3 TCP `-t 60` | Traffic Generator a la tasa máxima permitida |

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

Cada ejecución DEBE estar automatizada (§12.2) para que el volumen sea viable en las semanas 7–8. Los escenarios opcionales solo se ejecutan cuando los obligatorios están completos. Si el tiempo no alcanza ni para los obligatorios, sus repeticiones se reducen de 10 a 5.

---

## 10. Métricas y método de medición

### 10.1 Definición de métricas

| Métrica | Definición operativa | Unidad |
|---|---|---|
| **T_out** (corte de servicio) | (nº de sondas perdidas consecutivas) × intervalo de sonda, o t(primera respuesta tras la falla) − t(última respuesta antes de la falla) | ms |
| **T_L2** | t(primera trama de datos reenviada por el nuevo puerto root/designated) − t₀ | ms |
| **T_det** | t(evento de pérdida de vecino: portadora, dead‑interval, master‑down) − t₀, con t(evento) llevado al reloj de la GNS3 VM mediante el anclaje de §10.2 | ms |
| **T_spf** | t(cálculo SPF completado) − t(detección), ambas marcas del log de FRRouting **del mismo nodo** | ms |
| **T_fib** | T_det + [t(ruta alternativa instalada, log de *zebra* con `debug zebra rib`) − t(detección)], con el intervalo tomado del log del mismo nodo | ms |
| **T_L3** | T_fib (desglosado en T_det + T_spf + resto) | ms |
| **T_FHRP** | t(primer advertisement/hello del nuevo maestro + GARP) − t₀ | ms |
| Ruta alternativa | Entrada FIB instalada (`show ip route`: siguiente salto e interfaz) + `mtr --report` | texto |
| Distribución de tráfico | Bytes por enlace durante la falla: contadores `show interfaces` (VyOS) y `ovs-ofctl dump-ports` (OVS), antes y después | % |
| Goodput TCP | iperf3 `-J` (intervalos de 0,5–1 s) | Mbit/s |
| Retransmisiones / cwnd / RTT TCP | iperf3 `-J`: `retransmits`, `snd_cwnd` y `rtt` por intervalo | n / bytes / µs |
| RTT bajo carga | fping durante T‑sat | ms |
| Pérdida en cola | Contadores de descarte de la interfaz saturada (`show interfaces` en VyOS, `ovs-ofctl dump-ports` en OVS) | paquetes |

t₀ = instante de la inyección. En GNS3 se registra como la marca temporal en la que el script ejecuta la acción y se valida con la primera evidencia en la captura (por ejemplo, la última trama atravesando el enlace).

### 10.2 Medición en GNS3
- **Fuente de verdad temporal:** capturas pcap en los enlaces relevantes, tomadas desde el servidor GNS3 (uBridge), más `fping -D` en un único host de medición. Todas las marcas provienen del mismo reloj de la GNS3 VM (RNF‑04).
- **Evidencias de protocolo:**
  - BPDU RSTP (flags proposal/agreement, TC).
  - OSPF Hello/LSU/LSAck.
  - VRRP advertisements y GARP.
  - LACPDU.
  - Filtros Wireshark guardados en `analysis/filtros/`. tshark exporta los campos relevantes (marca temporal, tipo, flags) a CSV para procesarlos con pandas.
- **Logs:** FRRouting con `log timestamp precision 3`, `debug ospf event` y `debug zebra rib` acotados a la ventana de la falla, para obtener T_det, T_spf y T_fib.
- **Anclaje temporal (RNF‑04).** Las marcas de un log solo se restan entre sí dentro del mismo nodo. Para llevarlas al reloj de la GNS3 VM se usa un **evento ancla** que aparece a la vez en el log y en la captura; por ejemplo, el LSU que el nodo emite tras detectar la falla. El desfase de ese nodo en esa ejecución es t_ancla(captura) − t_ancla(log), y se registra en `meta.json`.
- **Resolución:** sonda de 10 ms ⇒ error de ±10 ms en T_out.

### 10.3 Medición en Packet Tracer
- Se usa el **modo simulación** con filtros de eventos (STP, OSPF, HSRP, ICMP, LACP). El tiempo se toma de la columna *Time (sec)* del *Event List*: t₀ es el evento de caída y t₁ el primer ICMP entregado por el camino nuevo.
- **Complementariamente**, en modo realtime se usa el ping continuo para contar las pérdidas. Este valor se reporta **solo como indicativo** (DV‑03).
- Se registran los estados de puerto (`show spanning-tree`), la FIB (`show ip route`) y el FHRP (`show standby`) antes y después de cada ejecución.
- **Repeticiones:** n = 3. Se espera alta determinación; la varianza observada se reporta.

### 10.4 Registro de datos
Cada ejecución produce un directorio `data/raw/<entorno>/<escenario>/<perfil>-<metodo>/run-NN/` con:

```
meta.json         # commit, fecha, computadora, versión de herramientas, t0, desfases de anclaje, parámetros, CPU de la GNS3 VM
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
│   ├── vyos/<nodo>.conf
│   ├── ovs/<nodo>.sh             # ovs-vsctl idempotente
│   ├── hosts/<nodo>.sh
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
- **Configuración de nodos:** las configuraciones de VyOS y OVS quedan guardadas en el propio proyecto GNS3. Además se versionan como texto en `configs/`, para documentarlas y poder reaplicarlas desde la consola.
- **Comandos dentro de los nodos:** se envían por la consola telnet que expone GNS3, usando un socket de la biblioteca estándar de Python.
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
- **En PT** la ejecución es manual y sigue un checklist en `docs/escenarios/Exx.md` (sección «Procedimiento PT»).

### 12.3 Manual de operación (E8) — contenido mínimo
1. Requisitos e instalación de herramientas y versiones.
2. Obtención de las imágenes VyOS, del appliance Open vSwitch y de los contenedores Docker.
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
| D‑01 | Herramientas limitadas a las «Tecnologías sugeridas» de la propuesta. En GNS3: VyOS/FRRouting + Open vSwitch + Docker/VPCS; sin imágenes de fabricante | **Aprobada** | — | — |
| D‑02 | IGP: OSPFv2 en área única 0 | Propuesta | Multiárea (área por bloque); EIGRP (descartado) | Semana 1 |
| D‑03 | FHRP: VRRPv3 en GNS3 (VyOS) y HSRPv2 en PT, con temporizadores alineados | Propuesta | VRRP en PT, si la versión instalada lo soporta | Semana 2 |
| D‑04 | STP: RSTP; la raíz es la misma para todas las VLAN | Propuesta | MSTP (802.1s), fuera del alcance | Semana 2 |
| D‑05 | Solo IPv4 en la línea base | Propuesta | Dual stack (extensión) | Semana 2 |
| D‑06 | Factor de escala de capacidad k = 1:100 | Provisional | 1:10 si el anfitrión lo soporta | Semana 6 (prueba de capacidad) |
| D‑07 | Versiones exactas de GNS3, GNS3 VM, PT, VyOS, OVS, hipervisor, Wireshark y Python/pandas/matplotlib | Pendiente | — | Semana 1 |
| D‑08 | Tolerancia de la clase «Coincidente» (§11.1) | Propuesta: máx(20 %, 200 ms) | Otra tolerancia justificada por la resolución de medida y la variabilidad de E0 | Semana 2 |
| D‑09 | Máscara de los enlaces P2P | Pendiente de V‑03 | /31 si PT lo admite; /30 en ambos modelos si no | Semana 1 |
| D‑10 | Fuente y fecha de entrega de los valores de goodput y retardo (§8.1) | Pendiente (acordar con el tutor) | Tema complementario; conjunto provisional de la literatura | Semana 1 |
| D‑11 | Ejecución de las mediciones en computadoras del laboratorio de la carrera | Propuesta | Computadora del estudiante (descartada para medir: no cumple §5.4) | Semana 1 (tras V‑04) |
| D‑12 | Uso de G como carga ofrecida por host (G/k) y no para dimensionar enlaces | Propuesta | — | Semana 2 |
| D‑13 | Clasificación F‑P / F‑S de cada forma de inyección en GNS3 | Pendiente de V‑01 | — | Semana 1 |

---

## 14. Cronograma e hitos

| Sem. | Fase | Actividades | Hito / criterio de salida |
|---|---|---|---|
| 1–2 | Planificación | Revisión bibliográfica, verificaciones V‑01…V‑04 (§5.5), acuerdo de uso del laboratorio, cierre de D‑01…D‑13, preparación del entorno, verificación de licencias, diagramas, `arquitectura.md` | **H1:** SPEC v1.0 congelado + arquitectura aprobada por el tutor |
| 3–4 | Modelo emulado | Topología GNS3, configs, `verificar.py` | `verificar.py` en verde (RF‑01…RF‑09) |
| 5 | Modelo simulado | Topología PT y matriz de correspondencia | **H2:** correspondencia firmada |
| 6 | Parametrización | Prueba de capacidad (D‑06), conformado (VyOS/OVS) y filtros de enlace GNS3, E0 en ambos entornos | **H3:** E0 reproduce RTT₅₀ y J con error ≤ 10 % y sostiene G_mod (GNS3) |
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
| R‑01 | Recursos del anfitrión insuficientes para todos los nodos | Media | Alto | Ejecución en el laboratorio (D‑11); contenedores ligeros (OVS y hosts en Docker); reducir el bloque B a un solo par |
| R‑02 | Cambios de comportamiento entre versiones *rolling* de VyOS u OVS | Media | Medio | Fijar la versión y el hash de la imagen en D‑07 y no actualizar durante el proyecto |
| R‑03 | Valores de goodput/retardo del tema complementario no disponibles a tiempo | Media | Medio | Conjunto provisional declarado y sustitución posterior |
| R‑04 | Inestabilidad temporal de la emulación (CPU saturada) que distorsiona las mediciones | Media | Alto | Escalado k, monitorizar la CPU de la GNS3 VM durante cada ejecución (registrar en `meta.json`), descartar ejecuciones con CPU > 85 % |
| R‑05 | Packet Tracer no soporta algún protocolo o comportamiento | Alta | Bajo | Previsto: se registra como NR y es un resultado del análisis |
| R‑06 | El volumen de ejecuciones excede las semanas 7–8 | Media | Medio | Automatización y orden de recorte definido en §9.4 |
| R‑07 | Comportamiento RSTP/LACP de OVS distinto del de un switch físico | Media | Medio | Verificar el intercambio de BPDU y LACPDU con Wireshark frente a la norma; documentarlo como límite de la emulación |
| R‑08 | Pérdida de trabajo o configuraciones | Baja | Alto | Git con push diario a un remoto privado |
| R‑09 | Laboratorio con disponibilidad limitada, software de congelamiento o VT‑x deshabilitado | Media | Alto | V‑04 en la semana 1; acuerdo de uso con el laboratorio; *push* al final de cada sesión; ejecución sin supervisión si se permite |
| R‑10 | Diferencias de hardware entre computadoras del laboratorio que alteran los tiempos | Media | Medio | Una sola computadora por campaña; identificador en `meta.json` |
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
| Nodo lógico de distribución | En GNS3, el par Open vSwitch + VyOS que representa un switch multicapa |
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

## 19. Cambios respecto de v0.2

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
