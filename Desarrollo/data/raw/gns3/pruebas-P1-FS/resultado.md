# Pruebas de `run_escenario.py` con el perfil P1 y el método F‑S (26/11/2026, n = 1)

Son pruebas del script, no una campaña. El SPEC no se modificó.

- Arranque: `scripts/arranque_por_etapas.py` (`arranque/`, `arranque.log`). Sin bucles; pico del vigilante de 11,8 tramas/s.
- `verificar.py`: PASS antes (`verificacion-inicial/`) y al final (`verificacion-final/`).
- Temporizadores leídos en P0 al final, sin discrepancias (`temporizadores-final/`).
- Modelo detenido al terminar.
- Registros de las ejecuciones: `E2b-P1-F-P.log`, `E2b-P0-F-S.log` y `E2c-P1-F-S.log`.

## Qué se añadió a `run_escenario.py`

**Perfil P1 (§4.4).**
- Se aplica a los seis routers a la vez antes de las ejecuciones:
  - `ip ospf hello-interval 1` e `ip ospf dead-interval 4` en las interfaces P2P;
  - `timers throttle spf 0 50 1000`.
- Se espera el *dead* del perfil + 5 s y luego 18 adyacencias Full en 10 lecturas seguidas. Al cambiar hello/dead, FRR reinicia las adyacencias: justo después de aplicar aún se ven las 18 antiguas en Full, por eso no basta con esperar «18 Full».
- Al terminar, o si la ejecución se aborta, vuelve a P0 (`no ip ospf hello-interval`, `no ip ospf dead-interval`, `no timers throttle spf`) y lo lee de vuelta. La vuelta queda en el `meta.json` de la última ejecución (`retorno_a_P0`).

**Lectura de vuelta en cada nodo.**
- Se lee antes de inyectar (`temporizadores-pre/`, que aborta si no coincide con el perfil) y al final (`temporizadores-fin/`).
- Fuentes: `show ip ospf interface` y `show ip ospf` (los 6 routers), `show vrrp` (los 4 de distribución), `/proc/net/bonding/*` (*rate* del actor y bit de *timeout* corto del actor y del socio en cada miembro) y `ovs-appctl rstp/show br0` (los 8 OVS).
- Los valores se guardan en `meta.json` → `temporizadores` y `temporizadores_fin`.
- En las tres ejecuciones con P1 no hubo discrepancias, ni en la entrada, ni al final, ni en la vuelta a P0.

**F‑S.**
- Inyección: *suspend link* (API GNS3).
- Restauración: `restauracion.restaurar_con_portadora`.
- Se mantienen la comprobación del camino, la CPU por fases y el vigía de bucles.
- En F‑S, `meta.json` ya no da un «extremo de inyección»: el *suspend* actúa sobre el enlace.

**E3 con P1 (sin probar).** `restaurar_nodos` reaplica el perfil al router que rearranca, porque `aplicar_frr` carga `configs/frr`, que está en P0.

## Temporizadores de §4.4 que no se pueden aplicar o no cambian

| Parámetro | P1 según §4.4 | GNS3 | Leído |
|---|---|---|---|
| OSPF hello/dead | 1 s / 4 s | Aplicado | 1000 ms / 4 s en las 18 interfaces P2P |
| SPF throttle | 0 50 1000 | Aplicado | 0/50/1000 ms (P0: 0/50/5000, el valor por defecto de FRR 10.7.1) |
| VRRP | 1 s, preempt con retardo 0 | Igual que P0, no se cambia | 1000 ms, preempt sí. **`vrrpd` no tiene retardo de preempt configurable**: es inmediato, lo que equivale a 0 s |
| LACP | fast | Igual que P0. Se fija al crear el *bond* (`campus-bonds.sh`); el núcleo no deja cambiar `lacp_rate` con el *bond* activo | fast; *timeout* corto en el actor y en el socio de todos los miembros |
| RSTP | por defecto (hello 2 s) | Igual que P0. **OVS 2.17.12 no admite cambiar el hello**: entre las claves `rstp-*` de `other_config` no hay ninguna de hello (sí `rstp-max-age`, `rstp-forward-delay`, …) | `stp-hello-time 2s` en los 8 OVS |

## Resultados (T_out en ms, sonda de 10 ms)

| Ejecución | Sonda | Falla | Recuperación (tramo más largo / total de sondas perdidas) | CPU máx. falla / recuperación | Recuperación válida |
|---|---|---|---|---|---|
| E2b P0 F‑P run‑02 (referencia) | H20→SRV1 | 10 | 1990 / 210 | — / — (máx. 60) | — |
| E2b P1 F‑P run‑01 | H20→SRV1 | 10 | 1980 / 198 | 67 / **97** | **no (CPU)**, ver nota |
| **E2b P1 F‑P run‑02** | H20→SRV1 | 10 | **1990** / 199 (a +120 ms de la restauración) | 66 / 64 | sí |
| | H20→.1 | 0 | 10 / 1 | | |
| **E2b P0 F‑S run‑01** | H20→SRV1 | **5830** | 1990 / 199 (a +3410 ms) | 69 / 77 | sí; sin bucle (pico de 238 tramas/s, base de la sonda ≈ 200) |
| | H20→.1 | 5830 | 10 / 1 | | |
| E2c P0 F‑P run‑02 (referencia) | H10→SRV1 | 0 | 0 | 76 / 76 | sí |
| **E2c P1 F‑S run‑01** | H10→SRV1 (cruza D1A‑R↔C1) | **2990** | 0 | 71 / 76 | sí |
| | H20→SRV1 y H20→.1 | 0 | 0 | | |

- La sonda cruzó la falla en todas las ejecuciones (`cruce_de_la_falla`).
- La latencia de la orden fue de 48–53 ms con F‑P y de 16–18 ms con F‑S.

**Nota sobre E2b P1 F‑P run‑01.** El 97 % de CPU lo causó el propio script. La lectura final de temporizadores (14 nodos en paralelo, de 21:03:23,6 a 21:03:25,9) empezó al terminar el verde y cayó en la muestra de `vmstat` de las 21:03:24, que el criterio de fases solapa con la recuperación. Antes de esa lectura, la recuperación no pasó del 67 %. La lectura se movió después de parar `vmstat` y la ejecución se repitió (run‑02). En `run-01/meta.json` se añadió `nota_revision` sin cambiar los valores.

## Interpretación

**E2b P1 F‑P.** El corte de la recuperación no cambia: 1990 ms, frente a 1990 ms en P0. La predicción de §9.2 («con P1 el corte escala con el hello de RSTP») no se puede comprobar con P1 tal como lo define §4.4, por dos razones:
1. §4.4 deja RSTP «por defecto» en P1.
2. OVS no permite cambiar el hello.

El hello leído en P1 es de 2 s en los 8 switches. P1 solo cambia OSPF, que no interviene en E2b. El resultado es coherente con la causa descrita en §9.2: el corte termina con el segundo TC, un hello (2 s) después.

**Decisión del usuario (26/11/2026).** El corte de la recuperación de E2b no varía entre P0 y P1 porque RSTP usa el mismo hello en los dos perfiles: 2 s, que no es configurable en OVS 2.17. El usuario reformula la predicción de §9.2 en el SPEC.

**E2b P0 F‑S.** El corte es de 5830 ms, frente a 10 ms con F‑P. Sin pérdida de portadora, AA2 solo detecta la falla cuando caducan las BPDU (3 × hello = 6 s, menos la fase del último hello recibido). Después pasa el puerto alternativo a raíz. La recuperación vuelve a dar 1990 ms. Empieza a +3,4 s de la orden de restauración, porque el evento de portadora mantiene las interfaces 1 s abajo y 0,5 s más antes de subirlas, y después hay que esperar a que el puerto vuelva a ser raíz.

**E2c P1 F‑S.** El corte es de 2990 ms en H10→SRV1, frente a 0 ms con P0 F‑P. Ahí D1A‑R pierde la portadora local; aquí no la pierde ningún extremo. El valor es coherente con un *dead* de 4 s: la detección cae entre 3 y 4 s después de t₀, según la fase del último hello. No se midió T_det, porque los logs no tienen `debug ospf event`. La recuperación no corta.

## Pendiente o a decidir

- **Predicción de §9.2 sobre el hello de RSTP.** Resuelto: se reformula en el SPEC (ver la decisión del usuario más arriba).
- **E2c F‑S.** En esta prueba `restauracion.py` solo bajaba y subía las interfaces de switches, así que en el enlace entre routers la restauración se redujo a reactivar el enlace (`restauracion.detalle.nota` en `E2c/P1-F-S/run-01`). Resuelto por decisión del usuario (26/11/2026): los routers también hacen el evento de portadora. La ejecución se repitió en `../pruebas-FS-routers/`.
- **Escenarios no probados aquí.** E3 con P1 y E2c P0 F‑S: se probaron en `../pruebas-FS-routers/`.
