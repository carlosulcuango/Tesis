# Ráfaga al reconectar switches de acceso: bucle transitorio por *auto-edge* de RSTP (25/11/2026)

Pregunta: ¿el pico de 1200 tramas/s al conectar el tercer enlace de AA1 (D‑03) es un bucle transitorio de RSTP o un problema de la configuración?

**Respuesta: es un bucle transitorio real.** Lo provoca la combinación de tres cosas:
1. **GNS3 suspende un enlace sin quitar la portadora** (V‑01). Los puertos no pasan por *link down* / *link up*.
2. **OVS activa por defecto `rstp-port-auto-edge`** (detección de *bridge*, 802.1D‑2004). Un puerto que deja de recibir BPDU acaba tratado como *edge*, en **Designated Forwarding**.
3. **La configuración no desactiva el *auto-edge*** en los puertos entre switches.

Al reactivar el enlace, **los dos extremos reenvían** hasta que llega la primera BPDU y RSTP bloquea uno. En ese intervalo la difusión circula en bucle. La amplitud depende del tráfico de difusión o multicast que haya en ese momento.

## 1. En el campus (sin repetir la etapa)

Antes de poder repetir la conexión de AA1, el propio arranque por etapas reprodujo el fenómeno (`arranque-disparo-vigilante/`). Al conectar **AA2**, que tiene un uplink a D1A y otro a D2A y llevaba minutos con sus enlaces suspendidos, el vigilante midió **2373,7 tramas/s** en `AA1.eth0` (10:51:20), **superó el umbral de 2000** y cortó la red. El campus se dejó detenido.

Los picos de los arranques anteriores al conectar el acceso fueron 228 (D‑15), 263 y 1200 tramas/s (D‑03). Desde D‑03 hay más multicast en el bloque A, con anuncios VRRP cada segundo en 4 VLAN, y los picos crecieron.

No se repitió la etapa en el campus: cada intento repite el bucle y uno ya superó el umbral. La causa se aisló en el banco de dos switches de D‑15, con el mismo OVS 2.17.12 y la misma topología de bucle (bond ∥ enlace).

## 2. Banco de dos switches (`scripts/rafaga_banco.py`)

Proyecto `D-15-prueba`: SW1 (raíz, 4096) y SW2 (8192), bond 802.3ad del núcleo (m1, m2) y un enlace paralelo (`bucle`). En cada repetición:
1. Los 3 enlaces se suspenden **15 s**.
2. Se anota RSTP.
3. Se captura en los 3 enlaces (uBridge) mientras **H1 emite peticiones ARP de difusión** (~5/s).
4. Se reactivan m1 y m2, y **3 s después** el enlace paralelo, como hace el arranque.

Vigilante con umbral de 2000 tramas/s, que suspende el enlace paralelo si se supera.

| Serie | Rep. | Estado de SW2 antes de reactivar | Pico (muestreo 0,5 s) | Copias de una misma trama (máx.) | Corte |
|---|---|---|---|---|---|
| **Base** (auto‑edge por defecto) | 1 | bond0 **Designated Forwarding**, eth3 **Designated Forwarding** | 2656,7 tramas/s a +0,52 s | 1377 (ARP) | sí |
| | 2 | igual | 726,3 a +0,44 s | 398 (ARP) | no |
| | 3 | igual | 24,5 a +0,50 s | 107 | no |
| | 4 | igual | 2357,3 a +0,49 s | 1049 (ARP) | sí |
| | 5 | igual | **24754,7** a +0,58 s | **19374** (ARP) | sí |
| **Control** (`rstp-port-auto-edge=false` en bond0 y eth3) | 1 | bond0 Designated Discarding, **eth3 Designated Discarding** | 21,3 | 91 | no |
| | 2 | bond0 Designated Forwarding, **eth3 Designated Discarding** | 22,9 | 103 | no |
| | 3 | igual | 21,3 | 97 | no |

«Copias de una misma trama» cuenta las tramas idénticas byte a byte en una captura. El nivel normal es de ~100: las peticiones ARP repetidas del generador (60 en la ventana, vistas en varios enlaces) y las BPDU periódicas. En la serie base, **4 de 5 repeticiones** muestran un bucle, con cientos o miles de copias de la misma petición ARP en menos de 1 s tras reactivar el enlace paralelo. En la repetición 3 la primera BPDU llegó a tiempo. Con el *auto-edge* desactivado, el enlace paralelo sigue en Discarding hasta el intercambio de BPDU y **no hay bucle en ninguna repetición**. Al terminar el control se borró la clave y quedó la configuración original.

Archivos: `banco-base.json`, `banco-sin-autoedge.json` (estados RSTP antes y después, muestreo de 0,5 s y análisis), `resumen-banco.txt` y `capturas/*.pcap` (3,1 MB, solo tráfico del banco).

## 3. Lectura

- No es un fallo de los bonds del núcleo (D‑15) ni de los costes 3/4: el árbol final es correcto en todos los casos.
- Es el **comportamiento estándar del *auto-edge*** combinado con la **suspensión de enlaces de GNS3**, que no genera eventos de portadora. En un switch real, o en PT, el enlace que vuelve pasa por *link up* y el puerto arranca en Discarding.
- Los Catalyst de PT usan por defecto puertos no *edge* (sin *portfast*). Desactivar el *auto-edge* en los puertos entre switches de OVS acercaría el modelo GNS3 al comportamiento de PT.

## 4. Consecuencias y propuestas (no aplicadas: decisión del usuario)

1. **`arranque_por_etapas.py`:** cada vez que se reconecta un acceso con dos caminos puede formarse este bucle. Ya superó el umbral una vez (AA2).
2. **Escenarios:** D‑13 clasifica *suspend link* como forma de inyección F‑S. **Restaurar** un enlace suspendido (fase de recuperación de E2) puede provocar el mismo bucle y contaminar la medición.
3. **Propuesta** (para decidir y llevar al SPEC):
   - `other_config:rstp-port-auto-edge=false` en todos los puertos **entre switches** (bonds y troncales);
   - `rstp-port-admin-edge=true` en el troncal interno Dx‑SW → Dx‑R, porque el router FRR no es un *bridge* y, sin *auto-edge*, ese puerto tardaría 2 × *forward-delay* (30 s) en reenviar;
   - mantener `admin-edge=true` en los puertos de host.

   Después, validarlo repitiendo en el campus la conexión del acceso con capturas.
