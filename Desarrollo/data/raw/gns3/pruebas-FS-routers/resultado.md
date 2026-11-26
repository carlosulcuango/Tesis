# Evento de portadora en los routers al restaurar F‑S; pruebas de E2c F‑S y E3 P1 (26/11/2026, n = 1)

Son pruebas del script, no una campaña. El SPEC no se modificó.

- Arranque: `scripts/arranque_por_etapas.py` (`arranque/`, `arranque.log`). Sin bucles; pico de 10,3 tramas/s.
- `verificar.py`: PASS antes (`verificacion-inicial/`) y al final (`verificacion-final/`).
- Temporizadores en P0 al final, sin discrepancias (`temporizadores-final/`).
- Modelo detenido al terminar.
- Registros de las ejecuciones: `E2c-P1-F-S.log`, `E2c-P0-F-S.log` y `E3-P1-F-P.log`.

## Cambio

Decisión del usuario (26/11/2026): en la restauración de F‑S, los routers también hacen el evento de portadora.

- `restauracion.restaurar_con_portadora` tiene un parámetro opcional nuevo, `es_router`. Con él, también se bajan las interfaces de los extremos FRR, se reactiva el enlace y se suben (`ip link set <if> down/up`).
- Sin `es_router`, el comportamiento es el de antes. Así siguen `arranque_por_etapas.py` y `rafaga_banco.py`, que solo reconectan enlaces entre switches.
- `run_escenario.py` lo pasa en F‑S. `meta.json` lo registra en:
  - `restauracion.metodo`: «evento de portadora (… ambos extremos: router)»;
  - `restauracion.detalle.interfaces`: `{"C1": ["eth1"], "D1A-R": ["eth1"]}`;
  - `restauracion.detalle.tipo_extremo`: `router` en los dos;
  - `restauracion.detalle.t`: marcas de tiempo; las interfaces estuvieron abajo 1,77 s.

## Resultados (T_out en ms, sonda de 10 ms)

| Ejecución | Sonda | Falla | Recuperación (tramo más largo / total de sondas perdidas) | CPU máx. falla / recuperación | Recuperación válida |
|---|---|---|---|---|---|
| **E2c P1 F‑S run‑02** (portadora en los routers) | H10→SRV1 | **3850** | 0 / 0 | 71 / 72 | sí |
| E2c P1 F‑S run‑01 (sin portadora en los routers, `../pruebas-P1-FS/`) | H10→SRV1 | 2990 | 0 / 0 | 71 / 76 | sí |
| **E2c P0 F‑S run‑01** | H10→SRV1 | **20280** | 0 / 0 | 75 / 70 | sí |
| E2c P0 F‑P run‑02 (referencia) | H10→SRV1 | 0 | 0 | 76 / 76 | sí |
| **E3 P1 F‑P run‑01** | H20→SRV1 | **3520** | 1980 / 198 (a +43,1 s de la restauración) | 62 / 83 | sí |
| | H20→.1 | 3500 | 10 / 1 | | |
| E3 P0 F‑P run‑01/02/03 (referencia) | H20→SRV1 | 3680 / 5060 / 4220 | 990 / 980 / 1980 | | |

Comprobaciones comunes a las tres ejecuciones nuevas:
- En E2c, las sondas de H20 no pierden nada.
- La sonda cruzó la falla, no hubo bucles y los temporizadores no tuvieron discrepancias, ni al empezar, ni al final, ni en la vuelta a P0.
- En E3 P1, `restaurar_nodos` volvió a aplicar P1 a D1A‑R tras rearrancarlo. La lectura final de D1A‑R da 1 s / 4 s y SPF 0/50/1000.
- Latencia de la orden: 16 ms (E2c P1), 19 ms (E2c P0) y 264 ms (E3, *stop* de los dos nodos).

## Interpretación

**E2c P1 F‑S.** Con o sin evento de portadora en la restauración, el corte de la falla (2990 y 3850 ms) cae en la ventana de 3 a 4 s que da el *dead* de 4 s: la detección depende de la fase del último hello. La restauración no corta en ninguno de los dos casos. El evento de portadora no cambia la fase de falla, porque solo actúa al restaurar.

**E2c P0 F‑S: el corte no lo termina OSPF.** Según las capturas (`analisis-E2c-P0-F-S.txt`, tiempos respecto de t0_evidencia):
- A **+20,48 s**, los ecos H10→SRV1 empiezan a salir de D1A‑R por eth2, hacia C2, y vuelven las respuestas. El camino de vuelta nunca usó el enlace caído: va de C1 a D2A‑R.
- El primer LSU no llega hasta **+39,0 s** (C1, y D1A‑R a +39,02 s). Esa es la detección por *dead* (40 s, con la fase del hello).
- Es decir, D1A‑R cambió de siguiente salto unos 18,5 s antes de que OSPF retirara la ruta.

**Causa probable: no está aislada.**
- FRR instala la ruta ECMP como grupo de *nexthops* del núcleo: `10.20.100.0/24 nhid 64`, grupo 62/63 (`D1A-R-nexthop-y-vecinos.txt`).
- Con grupos de *nexthops*, Linux descarta al elegir el camino un siguiente salto cuyo vecino ARP no es válido, aunque `fib_multipath_use_neigh` = 0 (el valor leído).
- El vecino 10.255.0.5 (C1) pasa a FAILED cuando caduca su *reachable time*:
  - *reachable time* aleatorio de 15 a 45 s (`base_reachable_time_ms` = 30000);
  - después, 5 s de *delay*;
  - después, 3 sondas ARP de 1 s.
  - 20,5 s cabe en esa ventana.
- Consecuencias:
  - En P0 F‑S sobre enlaces entre routers, el corte lo marca el ARP del núcleo, no OSPF: una cifra aleatoria entre unos 8 s y el *dead*.
  - En P1, el *dead* de 4 s llega antes, así que no influye.
  - En PT (IOS) no existe un mecanismo equivalente.

**E3 P1 F‑P.** El corte de 3520 ms está dentro del rango de P0 (3680–5060 ms con n = 3), algo por debajo. Con n = 1 no se puede atribuir la diferencia a P1. Según §9.2, el corte de E3 termina cuando el puerto alternativo de AA2 pasa a raíz por caducidad de las BPDU, y eso no depende de OSPF. La recuperación (1980 ms, durante el arranque por etapas de D1A) coincide con el corte de 1,99 s observado en E2b.

## Pendiente o a decidir

- **ARP del núcleo en E2c P0 F‑S.** Decidir si se registra como hallazgo de GNS3 o se neutraliza. Neutralizarlo significaría, por ejemplo, no usar grupos de *nexthops* en zebra o fijar los temporizadores de vecinos; eso cambiaría el modelo. Antes de la campaña conviene repetir n > 1 para ver la dispersión.
- **T_det y T_fib.** Siguen sin medirse desde los logs: no hay `debug ospf event` ni `debug zebra rib` (§10.2).
