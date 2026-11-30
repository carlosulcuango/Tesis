# V‑01 — Propagación de la pérdida de portadora en GNS3 con nodos Docker (24/11/2026)

Script: `scripts/v01_portadora.py`. Datos: `resultados.csv` (25 filas) y `log.txt`. Ventana: 08:20:33–08:23:46 (−05:00).
Plataforma: GNS3 2.2.61 nativo, uBridge 1.0.1, Docker 29.10.0. Nodos FRR 10.7.1, OVS 2.17.12 y campus‑host 1.0, todos en Docker (no hay nodos QEMU).

## Método

La inyección se hace siempre en el extremo A del enlace. En **ambos extremos** se lee `/sys/class/net/ethX/{operstate,carrier}` y los flags de `ip link`, antes de la inyección y 3 s después. Luego se restaura y se espera 3 s.

Formas de inyección (§5.5):
1. `ip link set ethX down` dentro del nodo A.
2. Solo en OVS: `ovs-ofctl mod-port br0 ethX down`.
3. Suspender el enlace por la API de GNS3 (`suspend: true`).
4. Detener el nodo A por la API de GNS3.

## Resultado

| Enlace (A → B) | Tipos | ip link down | puerto down OVS | suspender enlace | detener nodo A |
|---|---|---|---|---|---|
| C1 eth0 → C2 eth0 | FRR → FRR | B conserva portadora | — | B conserva portadora | B conserva portadora |
| D1A‑R eth0 → D1A‑SW eth0 | FRR → OVS | B conserva | — | B conserva | B conserva |
| D1A‑SW eth0 → D1A‑R eth0 | OVS → FRR | B conserva | B conserva | B conserva | B conserva |
| D1A‑SW eth5 → AA2 eth0 | OVS → OVS (troncal) | B conserva | B conserva | B conserva | B conserva |
| D1A‑SW eth3 → AA1 eth0 | OVS → OVS (miembro LACP) | B conserva | B conserva | B conserva | B conserva |
| AA2 eth2 → H20 eth0 | OVS → host | B conserva | B conserva | B conserva | B conserva |
| H20 eth0 → AA2 eth2 | host → OVS | B conserva | — | B conserva | B conserva |

En las **25** combinaciones, el extremo B quedó con `operstate=unknown`, `carrier=1` y el flag `LOWER_UP` 3 s después de la inyección, igual que antes. El extremo A, en cambio, sí ve su propia interfaz `down` con `ip link down` y con `mod-port down`.

Observación: con `ip link down` en C1, C2 seguía viendo a C1 en `Full` 3 s después. La columna OSPF de las filas siguientes no vale, porque 3 s de restauración no bastan para que OSPF vuelva a converger: la fila de «suspender» muestra `Init` por la prueba anterior.

## Lectura (para D‑13, sin decidir)

Con nodos Docker en GNS3 2.2.61, **ninguna** de las cuatro formas de inyección hace caer la portadora en el extremo remoto. Es lo previsto por DV‑07: el remoto solo detectaría la falla por temporizadores (OSPF dead, LACP, RSTP, VRRP). La clasificación F‑P / F‑S de D‑13 la decide el usuario.

## Pendiente

- La observación con **Wireshark o capturas** que pide §5.5 (`tshark` no está instalado, DP‑11) y el **tiempo** que tarda cada protocolo en detectar la falla por temporizadores.
- **Validez:** al terminar V‑01 apareció una **tormenta de difusión** en el bloque A, causada por los bonds fuera de RSTP (DP‑02). A las 08:24:43 el log de OVS ya mostraba unos 9 MB por miembro de `po1` en D1A‑SW, y a las 08:25:28 la carga era de 20 (`tormenta-082528.txt`). Se detuvo todo el modelo a las 08:26. No se sabe en qué momento empezó: pudo coincidir con las últimas pruebas (D1A‑SW y AA2 se detuvieron y arrancaron durante V‑01). El estado de portadora es un flag del núcleo y no debería depender de la carga, pero **conviene repetir V‑01 cuando DP‑02 esté resuelto**.
- V‑01 no cubre VyOS en QEMU, porque la plataforma ya no lo usa.

---

# Repetición del 30/11/2026: con capturas y tras D‑15

Se repite la prueba tras resolver D‑15 (bonds 802.3ad del núcleo como puerto de OVS, sin tormentas). El modelo está arrancado por etapas y `verificar.py` da PASS, con P0 y OSPF *point-to-point*.

**Script:** `scripts/v01_capturas.py` (nuevo). Usa los mismos 7 enlaces y las mismas 4 formas de inyección que el 24/11.

**Medición:**
- estado de la interfaz en **ambos extremos** (`operstate`, `carrier` y flags) antes de inyectar y 3 s después;
- **captura** con `tcpdump` en el espacio de red del extremo remoto B, de 2 s antes a 3 s después de la inyección (`captura_ns.py`);
- las capturas se analizan con **tshark** 4.6.4 (`analisis-tshark-30-11.txt`).
  - El perfil AppArmor de `tshark` en Ubuntu 26.04 no le deja abrir archivos de esta ruta («You don't have permission»). Se leen por la entrada estándar (`tshark -r - < archivo`).

**Restauración segura:**
- `ip link`, puerto OVS y suspender: se deshace la inyección y se da un evento de portadora en los extremos de switch y de router;
- detener nodo: arranque por etapas del nodo, con el Vigilante (`run_escenario.restaurar_nodos`); si es un host, arranque con su configuración;
- después de cada enlace, `verificar.py`. Dio PASS en todos, salvo el incidente que se describe abajo.

**Datos:**
- `capturas-30-11/`: 6 enlaces, 22 combinaciones;
- `capturas-30-11-host/`: H20 → AA2, 3 combinaciones;
- `capturas-30-11-frr/`: C1 → C2 con ventanas de 12 s antes y 12 s después, porque los hellos OSPF van cada 10 s y en la ventana corta no aparecía ninguna trama de C1;
- cada carpeta: `resultados.csv`/`.json`, `capturas/*.pcap` y `verificacion-*/`.

## Resultado

| Enlace (A → B) | ip link down | puerto down OVS | suspender enlace | detener nodo A | Tramas de A en B tras t0 |
|---|---|---|---|---|---|
| C1 eth0 → C2 eth0 (FRR → FRR) | B conserva | — | B conserva | B conserva | 0 · 0 · 4 OSPF hasta +405 ms (cierre de ospfd, dentro de los 725 ms de la orden) |
| D1A‑R eth0 → D1A‑SW eth0 (FRR → OVS) | B conserva | — | B conserva | B conserva | 0 · 0 · 0. VRRP desde las MAC virtuales: 8 antes, 0 después |
| D1A‑SW eth0 → D1A‑R eth0 (OVS → FRR) | B conserva | B conserva | B conserva | B conserva | 0 en las 4 (antes: BPDU) |
| D1A‑SW eth5 → AA2 eth0 (troncal) | B conserva | B conserva | B conserva | B conserva | 0 en las 4 |
| D1A‑SW eth3 → AA1 eth0 (miembro LACP de po2) | B conserva | **no aplica**: `ovs-ofctl: br0: couldn't find port 'eth3'` | B conserva | B conserva | 0 · *3 LACP + 1 BPDU* (el enlace sigue activo) · 0 · 1 LACPDU a +197 ms (dentro de los 5,98 s de la orden) |
| AA2 eth2 → H20 eth0 (OVS → host) | B conserva | B conserva | B conserva | B conserva | 0 en las 4 |
| H20 eth0 → AA2 eth2 (host → OVS) | B conserva | — | B conserva | B conserva | 0 en las 3 |

«B conserva» significa que, 3 s después de la inyección, B sigue con `operstate=unknown`, `carrier=1` y `LOWER_UP`, igual que antes. Vale para las **25 combinaciones** (26 con la que no aplica).

**Conclusiones:**
- **Se confirma el resultado del 24/11, ahora con capturas y con el modelo de D‑15:** en GNS3 con nodos Docker, ninguna de las 4 formas de inyección hace caer la portadora en el extremo remoto (DV‑07). La captura en B muestra además que **las tramas de A dejan de llegar en el instante de la inyección**.
- Con «detener nodo», el nodo aún envía alguna trama de cierre mientras se ejecuta la orden: LSU y LSAck de ospfd en C1, y una LACPDU en D1A‑SW.
- El extremo A sí ve su interfaz caída con `ip link down` y con `mod-port down`, como el 24/11.
- **Novedad tras D‑15:** `ovs-ofctl mod-port` ya no se puede aplicar a un miembro de un bond. Los miembros son interfaces del bond del núcleo, y el puerto de `br0` es `po2`. Para inyectar en un miembro se usa `ip link set ethX down`.
- Los tiempos de detección por temporizadores ya están medidos en las pilotos. Con F‑S, donde ningún extremo ve la caída:
  - E2b F‑S: corte de 4,1–5,0 s (RSTP);
  - E2c F‑S: 30,3–31,0 s (OSPF *dead* o fallo de ARP);
  - consultar `../campanas/piloto-matriz/resultado.md`.

## Incidente durante la prueba (corregido)

Tras el enlace AA2 → H20, `verificar.py` falló en RF‑02: H20 alcanzaba su puerta de enlace, pero no los servidores (*Network unreachable*).

- **Causa:** la restauración del script daba también el evento de portadora en el host (`ip link set eth0 down/up`). Eso borra la ruta por defecto estática de H20, que solo se instala al arrancar.
- **No afecta a las observaciones**, que se toman antes de restaurar.
- **Corrección:**
  - se repuso la ruta (`ip route add default via 10.10.20.1`) y `verificar.py` volvió a PASS;
  - el script ya no da el evento de portadora a los hosts;
  - el enlace que faltaba (H20 → AA2) se ejecutó aparte (`capturas-30-11-host/`).

## Estado de V‑01

**Cerrada.** Están hechas la observación con capturas y la repetición tras D‑15. El resultado no cambia: el extremo remoto no pierde la portadora en ninguna forma de inyección.
