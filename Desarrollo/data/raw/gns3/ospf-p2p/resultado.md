# OSPF point-to-point en los enlaces /30, manifiesto al final de la campaña y exceso máximo del vigía R‑13 (27/11/2026)

El SPEC no se modificó y no se publicó ninguna release.

- Arranque: `scripts/arranque_por_etapas.py` (`arranque/`, `arranque.log`), con las configuraciones nuevas. Sin bucles; pico de 13,9 tramas/s.
- `verificar.py`: PASS al principio (`verificacion-inicial/`) y al final (`verificacion-final/`).
- Modelo detenido.

## 1. Propuestas aprobadas de la piloto

**a) `run_campana.py` regenera el manifiesto de capturas al terminar.**
- Funcionamiento:
  - al terminar, o al detenerse por dos fallos de `verificar.py`, ejecuta `manifiesto_capturas.py`;
  - después comprueba que cada `.pcap` de sus ejecuciones está en `data/raw/manifiesto_capturas.sha256` con el mismo SHA‑256;
  - deja el resultado en `estado.json` → `manifiesto` y en una línea de `campana.log`.
- Prueba sobre `campanas/piloto-e2c-p2p`: manifiesto regenerado, 407 capturas (1 272,7 MB); las 5 de la campaña están dentro, ninguna falta y ninguna tiene un SHA‑256 distinto.
- La campaña acabó con Ctrl+C, así que la regeneración se lanzó llamando directamente a `Campana.manifiesto()`. **Al interrumpirla con Ctrl+C no se regenera**; habría que hacerlo a mano o al relanzarla.

**b) `meta.json` guarda el exceso máximo del vigía R‑13.**
- `restauracion.Vigia` registra `exceso_max`: puerto, exceso sobre la base, tramas/s, base y fracción del umbral. `run_escenario.py` lo guarda en `restauracion.vigilancia.exceso_max`.
- `resumen_campana.py` lo muestra.
- Prueba sintética: un exceso de 250 sobre una base de 50 marca bucle, con `fraccion_umbral` 1,25.
- En run‑10: exceso máximo de 3,9 tramas/s (AB1 eth2, 2 % del umbral).

## 2. OSPF point-to-point (EL‑02, decisión del usuario, para alinear con PT)

- `generar_configs.py` añade `ip ospf network point-to-point` en las 18 interfaces de los 9 enlaces /30 de C1, C2 y los 4 Dx‑R. Las configuraciones se regeneraron: solo cambian los 6 `frr.conf`, con 18 líneas añadidas.
- `verificar.py` (RF‑06) exige ahora:
  - 18 vecinos Full, todos «Full/-»;
  - ningún vecino DR, Backup ni DROther;
  - las 18 interfaces de tipo `POINTOPOINT` (`show ip ospf interface json`);
  - y, como antes, ECMP con 2 caminos.
- **Resultado:** PASS, con 18 Full/-, 0 con DR/BDR y 18 interfaces POINTOPOINT. El ECMP sigue con 2 caminos desde cada Dx‑R.
- `gns3/divergencias-pendientes.md`: EL‑02 actualizado.

## 3. Piloto de E2c (P0 F‑P, n = 3, k = 1:1000, fondo G/k): **el resultado cambia y se detuvo**

`scripts/campanas/piloto-e2c-p2p.txt`, en tmux, desde las 08:31:13.

| | Piloto del 27/11, broadcast (run‑07, 08, 09) | **Point-to-point (run‑10)** |
|---|---|---|
| T_out en la falla, H10→SRV1 (sonda de cruce) | 0 / 0 / 0 ms | **40 ms** (4 sondas perdidas en un solo tramo) |
| T_out en la falla, H20→SRV1 y H20→.1 | 0 | 0 |
| T_out en la recuperación | 0 | 0 |
| D1A‑R: detección / FIB | portadora 1–9 ms / 12–19 ms | portadora 6 ms / 17 ms |
| C1: ruta cambiada (LSU de D1A‑R) / *dead* | +23–33 ms / 32,2–34,0 s | +28 ms / 33,6 s |
| CPU máx. antes / falla / recuperación | 61–65 / 74–77 / 74–75 % | 59 / 75 / 74 % |
| Válida | sí | sí |

Al ver el cambio en run‑10, la campaña se interrumpió con Ctrl+C a las 08:36:29.
- run‑11 estaba en la verificación previa, antes de inyectar. Queda con `INTERRUMPIDA.txt` y sin datos.
- Limpieza: conformado retirado y ningún contenedor auxiliar.

**Causa: cambió el camino de vuelta de la sonda, no la convergencia** (`cruce_de_la_falla` de `meta.json`):

| | Ida H10→SRV1 | Vuelta SRV1→H10 |
|---|---|---|
| run‑07 a run‑09 | D1A‑R eth1 → **C1** eth3 → D1B‑R | D1B‑R eth1 → C1 **eth2 → D2A‑R** |
| run‑10 | D1A‑R eth1 → **C1** eth3 → D1B‑R | D1B‑R eth1 → C1 **eth1 → D1A‑R** (el enlace que falla) |

- **Ida:** D1A‑R detecta por portadora y conmuta en ~17 ms, igual que antes. La ida no pierde sondas.
- **Vuelta:** en run‑10, C1 manda las respuestas hacia 10.10.10.0/24 por el enlace caído.
  - C1 no ve la portadora: detecta por *dead* a los 33,6 s.
  - Cambia la ruta a +28 ms, al recibir el LSU de D1A‑R.
  - En ese hueco se pierden 4 respuestas: 40 ms con sondas cada 10 ms.
  - En la piloto anterior, la vuelta usaba el otro miembro ECMP de C1 (D2A‑R) y no cruzaba la falla.
- La descomposición V‑02 (T_det, T_spf, T_fib y el cambio de ruta) coincide con la de antes. **OSPF point-to-point no cambia los tiempos de convergencia medidos.**
- Sí cambia el reparto ECMP de la vuelta. Es el mismo hallazgo del 26/11 (el miembro ECMP depende del orden de arranque), ahora en C1. Con una sola ejecución no se puede saber si se debe a point-to-point (las adyacencias se forman sin esperar la elección de DR, en otro orden) o solo al rearranque.

## A decidir (no aplicado)

1. **Sonda de E2c:** la comprobación previa solo exige que la **ida** cruce D1A‑R↔C1. Para que el T_out sea comparable entre ejecuciones y con PT, hay que fijar también la vuelta. Opciones:
   - (a) exigir la vuelta por C1→D1A‑R (las dos direcciones cruzan; T_out ≈ el cambio de ruta en C1);
   - (b) exigir la vuelta por un camino que no cruce (T_out ≈ 0, como en la piloto);
   - (c) registrar la vuelta como covariable y separar las ejecuciones por camino.

   Para comparar con PT conviene comprobar allí qué camino de vuelta toma.
2. **Relanzar la piloto de E2c** cuando se decida el punto 1. Por ahora solo hay 1 ejecución con point-to-point.
3. **Manifiesto tras Ctrl+C:** regenerarlo también al interrumpir la campaña o al relanzarla.
