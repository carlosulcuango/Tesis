# Corte de 1,99 s hacia SRV1 en la recuperación de E2b (25/11/2026)

**Ejecución:** `run-01`, E2b P0 F‑P.

**Monitor (`--monitor-l2`, `scripts/monitor_l2.py`):** cada 0,1 s se registró en AA2, D1A‑SW y D2A‑SW el rol y el estado RSTP de cada puerto (`ovs-appctl rstp/show`) y la tabla MAC (`ovs-appctl fdb/show`). Se hicieron unas 9,4 lecturas por segundo en cada switch.

**MAC registradas:**
- H20;
- SRV1;
- la MAC virtual VRRP de la VLAN 20 (00:00:5e:00:01:14);
- las MAC reales de D1A‑R y D2A‑R (`eth0`, compartida por sus subinterfaces).

**Sobre SRV1:** su MAC **no aparece nunca** en los switches del bloque A, porque SRV1 está en el bloque B, detrás de AB1. En la VLAN 20, sus respuestas llegan con la MAC del router que las enruta.

**Otros datos:**
- El monitor añade carga; la CPU llegó a un máximo de 68 % (60 % sin monitor). Por eso esta ejecución está fuera de `P0-F-P/`.
- Evidencias en esta carpeta:
  - `monitor-l2.json`: los cambios, con marca de hora de llegada al equipo;
  - `bpdu-tc.txt`: las BPDU de las capturas.

## Secuencia (ms respecto a la restauración, `mod-port eth0 up` en AA2)

| ms | Evento | Fuente |
|---|---|---|
| +68 | AA2 `eth0` envía una propuesta RSTP a D1A‑SW | captura D1A‑SW5‑AA20 |
| +116 … +332 | AA2: `eth0` pasa de Designated Discarding a **Root Forwarding** y `eth1` de Root Forwarding a **Alternate Discarding**. AA2 vacía su tabla MAC | monitor (lecturas de +116 y +332) |
| +292 | **Primera sonda perdida hacia SRV1** | fping |
| +295 | AA2 `eth0` envía el acuerdo y una BPDU con TC | captura D1A‑SW5‑AA20 |
| +296 | D1A‑SW envía un TC a D2A‑SW por el Po | captura D1A‑SW1‑D2A‑SW1 |
| +296,0 | **Última trama de H20 que entra en D2A‑SW por `eth4`**, el puerto hacia AA2 `eth1`, ya Alternate | captura D2A‑SW4‑AA21 |
| +297 | D2A‑SW propaga el TC hacia AA2: lo ha procesado | captura D2A‑SW4‑AA21 |
| +297 … +2315 | **D2A‑SW mantiene H20 en `eth4`** (ningún cambio en su tabla) | monitor |
| +2282 | Última sonda perdida (199 sondas, 1990 ms) | fping |
| +2299 | **Segundo TC** de D1A‑SW a D2A‑SW, 2 s después, en el siguiente *hello* | captura D1A‑SW1‑D2A‑SW1 |
| +2315 | D2A‑SW ya no tiene H20 en su tabla: la entrada se borró | monitor |
| +2327 / +2357 | La MAC de D2A‑R aparece en D1A‑SW y en AA2: el tráfico de D2A‑R hacia H20 vuelve a llegar, por inundación | monitor |
| +8259 | D2A‑SW aprende H20 en `po1` | monitor |

## Las cuatro ejecuciones (`bpdu-tc.txt`)

| Ejecución | Tramo de pérdidas hacia SRV1 | TC de D1A‑SW a D2A‑SW |
|---|---|---|
| corte‑recuperacion/run‑01 | +292 … +2282 ms | +296, +2299 ms |
| P0‑F‑P/run‑01 | +671 … +2661 ms | +675, +2681 ms |
| P0‑F‑P/run‑02 | +1013 … +3003 ms | +1022, +3020 ms |
| prueba3‑ubridge/run‑01 | +955 … +2945 ms | +963, +2961 ms |

En las cuatro ejecuciones:
- el tramo empieza 4–9 ms antes del primer TC, es decir, cuando vuelve el puerto raíz de AA2;
- termina 17–20 ms antes del segundo TC. Se pierden las sondas cuya respuesta llega a D2A‑SW antes de ese segundo TC.
- La separación entre los dos TC es de 2,0 s, el *hello time* de RSTP. Por eso la duración es siempre 1990 ms, aunque el inicio varía.

## Conclusión

**Sí coincide con el retorno del puerto raíz**, pero el retorno solo explica el **inicio** del corte. La **duración** la fija D2A‑SW:

1. Al volver el puerto raíz de AA2 a `eth0`, `eth1` pasa a Alternate Discarding.
2. D2A‑SW sigue enviando a H20 por `eth4`, que va a ese puerto ya bloqueado, hasta que borra la entrada con el **segundo** TC, 2 s después.
3. Solo se cortan las respuestas de SRV1. Llegan al bloque A por **D2A‑R**: la MAC de D2A‑R aparece en AA2 justo al terminar el corte. D2A‑R las entrega a D2A‑SW.
4. El camino hacia la .1 (D1A‑R, Master VRRP) pasa por D1A‑SW. D1A‑SW reaprende H20 en `eth5` a +297 ms, así que ese camino no se corta (0–10 ms).

**Hipótesis, no comprobada:** por qué el primer TC no deja la entrada borrada. D2A‑SW procesó el TC a +296–297 ms y la última trama de H20 entró por `eth4` a +296,0 ms. Con la resolución de las capturas no se puede ordenar con certeza. La explicación más probable es una carrera: D2A‑SW vacía su tabla con el primer TC, vuelve a aprender H20 en `eth4` con una trama que AA2 aún reenviaba por `eth1` antes de bloquearlo, y esa entrada caduca solo con el TC siguiente, a los 2 s. Para confirmarlo haría falta una marca dentro de OVS (`ovs-appctl vlog`, módulo `mac_learning`), que no se ha activado.

No se modificó el SPEC. Este comportamiento es propio de RSTP en OVS con *hello* de 2 s. Que deba anotarse como hallazgo o divergencia frente a Packet Tracer lo decide el usuario.
