# D‑06: prueba de capacidad del plano de datos GNS3 y conformado tc (26/11/2026)

Prueba de §8.2. El SPEC no se modificó.

- Arranque: `scripts/arranque_por_etapas.py` (`arranque/`, `arranque.log`). Sin bucles; pico de 11,1 tramas/s.
- `verificar.py`: PASS antes (`verificacion-inicial/`) y al final (`verificacion-final/`).
- Al terminar, D1A‑R eth1 volvió a su cola por defecto, `fq_codel` (`tc-final-D1A-R-eth1.txt`), y no quedaron contenedores auxiliares.
- Modelo detenido.
- Script: `scripts/prueba_capacidad.py`.
- Datos:
  - `capacidad/`: primera pasada, válida solo en parte (ver `capacidad/LEEME.txt`).
  - `capacidad-2/`: acceso‑distribución, repetido con el barrido a tasas bajas.
  - `capacidad-3/`: barrido a tasas bajas de los otros dos tramos y conformado.
  - En cada carpeta: `iperf3/*.json`, `cpu.log`, `top/*.txt` (procesos a mitad de cada prueba) y `tc/*.txt`.
- Computadora: Intel Core i5‑3330 (4 núcleos, 3,0 GHz), 6 GB. iperf3 3.20, un flujo, 30 s; 15 s en el barrido a tasas bajas. CPU = us + sy de `vmstat` 1 s sobre el total de los 4 núcleos. En reposo, con el modelo en marcha, fue del 3–5 %.

## Cómo es el plano de datos

- **Enlaces:** cada enlace Docker de GNS3 es un *tap* en el contenedor y un túnel UDP local de **uBridge**, en espacio de usuario.
- **Switches:** los OVS usan **`datapath_type=netdev`**, también en espacio de usuario (`ovs-dpctl show` no muestra ningún *datapath* del núcleo).
- **Coste:** cada paquete cruza uBridge una vez por enlace y un `ovs-vswitchd` por switch, así que el coste crece con el número de enlaces y de switches del camino.
- **Qué consume la CPU** (fotos de `top`):
  - En el uplink a 300 Mbit/s TCP, los dos OVS (AA2 y D1A‑SW) van al 95 % y al 80 % de un núcleo, y cuatro uBridge al 26–47 %.
  - En el P2P sin OVS, solo los dos uBridge.
- **No es la vía lenta de OVS:** en la prueba de 10 Mbit/s, el 99 % de los paquetes acierta en la caché EMC (`dpif-netdev/pmd-stats-show`).

## Capacidad sin conformado

| Tramo (cliente → servidor) | Enlaces / OVS en el camino | TCP (Mbit/s; CPU máx.) | UDP sin pérdida (≤ 0,1 %) | UDP con pérdida |
|---|---|---|---|---|
| **Acceso‑distribución**: H20 → D1A‑R (`capacidad-2`) | 3 / 2 (H20–AA2, **AA2–D1A‑SW**, D1A‑SW–D1A‑R) | **300** (89 %) | **100** (CPU 69 %, máx. 72 %) | 200: 0,12 % (CPU máx. 87 %) · 500: 22 % |
| **Distribución‑núcleo**: D1A‑R → C1 | 1 / 0 (**D1A‑R–C1**) | **1 380** (84–86 %) | **500** (0,006 %; CPU 39 %) | 1000: 0,31 % (CPU 50 %) · 2000: 25 % |
| Extremo a extremo: H20 → SRV1 (camino real de las sondas) | 8 / 4, más 3 routers | **87** (95 %) | 100 (0,04 %, pero CPU 97 %) | 200: 26 % |

**Máximo estable** (ELECCIÓN pendiente de confirmar: sin error, recibido ≥ 95 % de lo ofrecido, pérdida ≤ 0,1 % y CPU máx. ≤ 85 %):

| Tramo | Máximo estable |
|---|---|
| Acceso‑distribución | 100 Mbit/s |
| Distribución‑núcleo | 500 Mbit/s |
| Extremo a extremo | 30 Mbit/s en el barrido de 15 s (pérdida 0, CPU máx. 98 %), así que no se cumple; con CPU ≤ 85 %, solo hasta ≈ 10 Mbit/s (CPU máx. 65–77 %) |

## CPU frente a tasa (UDP; media / máx. en %)

| Mbit/s | Acceso‑distribución | Distribución‑núcleo | Extremo a extremo |
|---|---|---|---|
| 0,3 | 7 / 10 | 4 / 5 | 8 / 10 |
| 1 | 12 / 35 | 4 / 5 | 16 / 16 |
| 3 | 19 / 21 | 5 / 6 | 33 / 35 |
| 10 | 32 / 34 | 7 / 9 | **63 / 65** |
| 30 | 58 / 59 | 9 / 10 | **96 / 98** |
| 100 | 69 / 72 | 18 / 19 | 97 / 98 |

- **La CPU no escala con la tasa:** con pocos paquetes por segundo domina el coste de despertar uBridge y OVS en cada salto; con muchos, se agrupan y el coste por paquete baja.
- El camino extremo a extremo transporta hasta unos 100 Mbit/s, pero **pasa del 85 % de CPU a partir de unos 10–30 Mbit/s**.
- El P2P entre routers, sin OVS, es barato.

## Propuesta para k

**Referencia: lo que ya consume la instrumentación de los escenarios, sin tráfico de fondo.** Medido en las ejecuciones del 25–26/11, con 2–3 `fping` a 100 paq/s, 5–6 capturas `tcpdump`, el vigía de bucles (`docker exec` en 8 OVS cada 0,5 s) y la depuración de FRR:
- fase previa: 45–59 % de media (máx. 50–72 %);
- fase de falla: máx. 62–77 %.

Quedan, por tanto, unos 10–25 puntos hasta el 85 %.

**k = 1:100 (10 / 100 Mbit/s): no es viable con CPU < 85 %.**
- E1a ofrece 12 Mbit/s UDP más 2 flujos TCP por el uplink de AA2, que limita el conformado a 10 Mbit/s. Solo eso, de extremo a extremo, ya cuesta un 63–65 % sin instrumentación.
- E1b necesita más de 100 Mbit/s agregados hacia el núcleo: CPU del 97 % o más.
- El tráfico de fondo (30 % de 10 Mbit/s = 3 Mbit/s por host) añade un 33 % con un solo host.
- La prueba del conformado a 100 Mbit/s con tráfico reenviado llevó la CPU al 76–92 %.

**k = 1:10: descartado.** Pide entre 10 y 100 veces más.

**k = 1:1000 (1 Mbit/s acceso‑distribución, 10 Mbit/s distribución‑núcleo): propuesta, pendiente de validar.**
- E1a (≈ 1,2 Mbit/s más TCP limitado a 1 Mbit/s) cuesta un 16 % de extremo a extremo.
- El tráfico de fondo de 0,3 Mbit/s por host, con 4 hosts (≈ 1,2 Mbit/s), está en el mismo orden.
- Con la instrumentación debería quedar por debajo del 85 %, pero la CPU no se suma de forma lineal. **Hay que confirmarlo con una ejecución de E0 y otra de E1a con toda la instrumentación** antes de fijar D‑06.
- **E1b (opcional) no es viable ni con 1:1000:** 12 Mbit/s agregados de extremo a extremo llevan la CPU al 63 % solo con el tráfico.

**Efectos de k = 1:1000 que hay que tener en cuenta:**
- **Serialización:** a 1 Mbit/s, una trama de 1 500 B tarda 12 ms en salir y una sonda ICMP de 84 B, 0,7 ms. A 10 Mbit/s, 1,2 ms y 0,07 ms. Esto entra en el RTT que E0 debe reproducir con un error ≤ 10 % (H3), porque las magnitudes temporales no se escalan (§8.2).
- **Peso de las sondas:** las dos sondas `fping` de H20 (100 paq/s × 84 B ≈ 67 kbit/s cada una) ocupan un 13 % del uplink de 1 Mbit/s. En E1a compiten en la cola, cosa que se busca para medir el RTT bajo carga, pero en E0 forman parte de la carga ofrecida.

**Para recuperar margen, pendiente de decisión:**
- Reducir la carga del vigía: un `docker exec` por OVS cada 0,5 s.
- Pasar OVS al *datapath* del núcleo. Cambia el modelo (D‑15), así que no se ha probado.

## Conformado tc HTB + FIFO drop‑tail (§8.2), en D1A‑R eth1 (salida hacia C1), 100 Mbit/s

```
tc qdisc replace dev eth1 root handle 1: htb default 10
tc class add dev eth1 parent 1: classid 1:10 htb rate 100mbit ceil 100mbit quantum 1514
tc qdisc add dev eth1 parent 1:10 handle 10: pfifo limit 100
```

Parámetros:
- **Ráfaga:** la calculada por tc, `burst 1600b cburst 1600b` (`capacidad-3/tc/aplicado.txt`).
- **`quantum 1514`:** con una sola clase no reparte nada; se fija para evitar el aviso «quantum … is big».
- **ELECCIÓN pendiente de decisión:** `pfifo limit 100` paquetes.
- **Cola por defecto:** las interfaces de FRR traen **`fq_codel`**, no FIFO, así que la FIFO explícita de §8.2 es necesaria.

| Prueba (30 s) | Ofrecido | Recibido | Pérdida | Descartes en la pfifo | CPU media / máx. |
|---|---|---|---|---|---|
| TCP con origen en D1A‑R → C1 | — | 95,6 Mbit/s (0 retransmisiones) | — | 0 | 14 / 15 % |
| UDP con origen en D1A‑R → C1 | 120 Mbit/s | 97,2 (envío frenado a 97,2) | 0 % | 0 | 15 / 18 % |
| **TCP reenviado** H10 → loopback de C1 | — | **95,6 Mbit/s** (71 retransmisiones) | — | **59 085 en total** (TCP + UDP) | 89 / 92 % |
| **UDP reenviado** H10 → loopback de C1 | 120 Mbit/s | **97,2 Mbit/s** | **18,99 %** (59 014) | | 76 / 79 % |

**El conformado limita a la tasa fijada.**
- 97,2 Mbit/s de carga útil UDP (1 448 B) son 100,0 Mbit/s en tramas Ethernet de 1 490 B.
- 95,6 Mbit/s de carga útil TCP son 99,96 Mbit/s en tramas de 1 514 B.
- Toda la pérdida es descarte por cola llena en la pfifo: 59 014 datagramas UDP perdidos más 71 retransmisiones TCP suman exactamente los 59 085 descartes de `tc -s`.
- Con origen en el propio router no hay descartes: la cola frena el *socket* del emisor. Por eso E1 debe usar tráfico reenviado, como aquí.
- El tráfico reenviado se probó hacia la loopback de C1 (10.0.0.1), que desde D1A‑R tiene un único camino, por eth1. Hacia SRV1 hay ECMP, y en la primera pasada el flujo salió por eth2, sin pasar por el conformado.

## Pendiente o a decidir

- **k (D‑06):** propongo 1:1000. Hay que validarlo con E0 y E1a con toda la instrumentación; E1b no es viable en esta computadora con ningún k.
- **Valores de conformado:** confirmar `pfifo limit` (100 paquetes) y el criterio de «máximo estable».
- **Colas en OVS:** queda sin probar el conformado de los enlaces entre switches (cola `linux-htb` de OVS, §8.2).
- **Detalle de iperf3 en los routers:** el servidor necesita `-B <IP>`. Sin él, el servidor UDP responde con otro origen: en D1A‑R, la IP virtual de la macvlan VRRP. Ya está resuelto en el script.

## Actualización del 26/11/2026: supuestos del conformado (decisiones del usuario)

Detalle y validación en `validacion.md` y en `confirmacion/resultado.md`.

- **k = 1:1000, provisional:**
  - acceso‑distribución: 1 Mbit/s (el bond de 2 miembros de AA1, 2 Mbit/s);
  - distribución‑núcleo: 10 Mbit/s;
  - **C1–C2 y los Po entre distribuciones: 10 Mbit/s** (el Po entero).
- **Cola:** FIFO de descarte por cola (*drop‑tail*) **`bfifo` de 100 ms en bytes**: 12 500 B a 1 Mbit/s, 25 000 B a 2 Mbit/s y 125 000 B a 10 Mbit/s.
- **SUPUESTO:** el **troncal interno Dx‑SW–Dx‑R** (el interior de un mismo nodo de distribución) y los **puertos de host** quedan **sin conformar**.
- **T‑fondo:** el total es como mucho el 30 % del enlace más cargado por el fondo (la bajada a AB1, 0,3 Mbit/s) y se reparte entre H10, H20, H30 y H40 hacia SRV2. **Provisional:** se reemplazará por G/k por host cuando lleguen los datos del Tema 1.
- **Máximo estable:** se acepta el criterio de pérdida ≤ 0,1 %, ≥ 95 % de lo ofrecido recibido y CPU ≤ 85 %.
