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
