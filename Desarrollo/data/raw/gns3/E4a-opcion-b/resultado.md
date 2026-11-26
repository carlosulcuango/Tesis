# E4a con la restauración en tres pasos (opción b) y `run_campana.py` (26/11/2026)

El SPEC no se modificó.

- Arranque: `scripts/arranque_por_etapas.py` (`arranque/`, `arranque.log`). Sin bucles; pico de 12,0 tramas/s.
- `verificar.py`: PASS antes (`verificacion-inicial/`) y al final (`verificacion-final/`).
- Prioridades al final: D1A‑SW 4096 y D2A‑SW 8192.
- Modelo detenido.

## 1. E4a con la opción b (`E4a/P0-F-P-k1000/run-02` y `run-03`; k = 1:1000, T‑fondo, `--monitor-l2`)

**Restauración (decisión del usuario).** En tres pasos, con 6 s entre ellos:
1. D1A‑SW pasa a 0, mejor que D2A‑SW, y vuelve a ser raíz.
2. D2A‑SW vuelve a 8192.
3. D1A‑SW vuelve a su prioridad base, 4096.

**Cambio necesario en la inyección (ELECCIÓN).** D2A‑SW pasa a **4096**, no a 0.
- Con D2A‑SW en 0 no existe una prioridad mejor para D1A‑SW: la prioridad va en múltiplos de 4096 y 0 es la mínima.
- En el empate a 0 gana D2A‑SW, porque su MAC es menor: 96:f2:f0:fc:e8:4d frente a f2:ef:36:93:03:42.
- Con 4096, D2A‑SW empata con D1A‑SW, gana por MAC y es raíz igualmente.

| Medida | run‑02 | run‑03 |
|---|---|---|
| Raíz y puertos raíz en la falla | D2A‑SW; AA1 eth2, AA2 eth1, AA3 eth1 (hacia D2A‑SW) | igual |
| Carga del Po en la falla, D2A‑SW→D1A‑SW / D1A‑SW→D2A‑SW | 0,470 / 0,083 Mbit/s | 0,473 / 0,083 Mbit/s |
| **Corte al mover la raíz** | **0 ms** (SRV1 y .1) | **0 ms** |
| Pasos 1 y 2 de la restauración | sin corte (1 sonda a +0,5 s) | sin corte (1 sonda a +0,3 s) |
| **Corte tras el paso 3** (respecto del paso 1) | 510 ms a +15,5 s y 1 010 ms a +21,5 s; tramo más largo 1 010 ms | 390 ms a +15,7 s y 1 000 ms a +16,7 s |
| Bucle (vigía) | **sí**: +22,1 s, pico de 1 742 tramas/s en AA1 eth0; 144 descartes en D1B‑SW eth3 | no (pico de 215 tramas/s) |
| CPU máx. antes / falla / recuperación | 49 / 66 / 61 % | 49 / 65 / 56 % |
| Recuperación válida | **no (bucle)** | **sí** |

**La opción b reduce mucho el problema, pero no lo elimina.** El corte de la recuperación baja de 26,4 s (run‑01) a ~1 s.
- Los pasos 1 y 2 son seguros. En el 1 la raíz mejora; en el 2 empeora un puente que ya no es raíz.
- El **paso 3 vuelve a empeorar la prioridad de la raíz en funciones** (D1A‑SW de 0 a 4096). Los BPDU de AA2 eth0 muestran el mismo conteo a infinito:
  - la información obsoleta «0/…03:42» circula con coste creciente;
  - en **run‑02** llega a coste 64 y dura hasta +12,9 s desde el paso 3, con bucle;
  - en **run‑03** se resuelve en +6,2 s con coste 11, sin bucle.
- Mientras la prioridad base de la raíz (4096) sea peor que la que tiene en el estado de falla (0), cualquier vuelta a la configuración base pasa por empeorar la raíz.

**Opciones para decidir:**
- (a) Hacer el paso 3 con evento de portadora en los puertos entre switches de D1A‑SW (R‑13). Así se borra la información guardada, a cambio de un corte de reconexión controlado.
- (b′) Reducir `rstp-max-age` en OVS para acortar el conteo a infinito. Cambia un parámetro del modelo frente a PT (20 s).
- (c) Dejar la recuperación de E4a marcada como no válida cuando haya bucle, como hallazgo (EL‑14), y usar solo la fase de falla.

## 2. `scripts/run_campana.py`

**Entrada:** un archivo con una combinación por línea, «escenario perfil método n [opciones]». Por ejemplo, `scripts/campanas/prueba-reanudacion.txt`.

**Ejecución:** cada ejecución es un `run_escenario.py … 1 <opciones>`, así que perfil, conformado y fondo se aplican y se retiran en cada una.

**Estado:** en `data/raw/gns3/campanas/<nombre>/`:
- `estado.json`: hueco, intento, *run*, válida, motivos y CPU por fase;
- `campana.log`: hora | combinación | hueco/n | intento | *run* | VÁLIDA o NO VÁLIDA | CPU máx. | motivos;
- la salida de cada ejecución.

**Validez:** una ejecución es válida si:
- `run_escenario.py` termina sin error y no se aborta;
- la verificación final da PASS;
- la CPU de la fase de falla (o de carga o ventana) es ≤ 85 %;
- `recuperacion_valida` es true.

Si no es válida, se repite una vez y se sigue.

**Parada:** si `verificar.py` falla en dos ejecuciones seguidas, la campaña se detiene y lo deja escrito en `campana.log` y en `estado.json` (`detenida`).

**Interrupción:**
- Con Ctrl+C, la campaña espera a que `run_escenario.py`, que recibe la misma señal, haga su limpieza.
- Al relanzarla, la ejecución en curso se anota como `interrumpida`, su carpeta recibe `INTERRUMPIDA.txt` y se repite desde cero.

**Lanzamiento:** `tmux new -d -s campana 'python3 scripts/run_campana.py <archivo>'`. **tmux no está instalado en la computadora** y no se pudo instalar, porque `sudo` pide contraseña (`sudo apt install tmux`). La prueba se lanzó con `setsid`, que da a la campaña su propia sesión y su propio grupo de procesos, como un panel de tmux. La interrupción se hizo con `kill -INT -<pgid>`, la misma señal que manda Ctrl+C al grupo en primer plano.

**Prueba** (`campanas/prueba-reanudacion/`; E2b P0 F‑P n = 2 y E2c P0 F‑P n = 2, `--k 1000 --fondo`):

| Hora | Suceso |
|---|---|
| 13:01:29 | E2b 1/2: run‑02 VÁLIDA (CPU máx. 58 %) |
| 13:03:02 | SIGINT al grupo a mitad de E2b 2/2, en la ventana de falla. La campaña sale en 6 s. Limpieza: sin contenedores auxiliares, sin conformado y sin sondas. Solo queda AA2 eth0 en PORT_DOWN (la falla inyectada) |
| 13:03:32 | Relanzada: E2b 2/2 anotada como INTERRUMPIDA (`E2b/P0-F-P-k1000/run-03/INTERRUMPIDA.txt`); el `estado_base` de la siguiente ejecución sube AA2 eth0 |
| 13:08:20 | E2b 2/2: run‑04 VÁLIDA (CPU máx. 59 %) |
| 13:09–13:13 | E2c 1/2 y 2/2: abortadas en la comprobación del camino («H10: P2P D1A‑R‑C1 en el camino L3: False»). Cada una se repitió una vez y la campaña siguió, como debe |

**Hallazgo: el camino ECMP depende del orden de arranque.** El grupo de *nexthops* de D1A‑R hacia 10.20.100.0/24 era `62/63` (C1 primero) en los arranques anteriores y `60/64` (C2 primero) en este. El reparto por hash asigna el mismo flujo H10→SRV1 a otro miembro según el orden en que subieron las adyacencias.

Corrección en `run_escenario.py`: la sonda de E2c tiene `candidatos` (H10, H30, H40) y se usa la primera cuyo camino cruce D1A‑R↔C1. El host elegido y los probados quedan en `meta.json` (`cruce_de_la_falla.candidatos_probados`, `parametros.sondas`).

Comprobación: `campanas/prueba-e2c/`, E2c n = 1, `E2c/P0-F-P-k1000/run-06`.
- Candidatos: H10 no cruza, H30 no cruza, **H40 sí**.
- **VÁLIDA**: T_out 0/0, CPU máx. 68 / 75 / 68 %.
- V‑02: D1A‑R detecta a 5 ms (portadora) y C1 a 34 597 ms (*dead*). Anclaje de 3,9 ms.

## Pendiente

- **Restauración de E4a:** decidir entre (a), (b′) o (c).
- **tmux:** instalarlo con `sudo apt install tmux`.
- **E3 interrumpida:** si se interrumpe a mitad, D1A puede quedar detenida y la siguiente ejecución se aborta. Hay que rearrancar el modelo con `arranque_por_etapas.py` antes de relanzar. Dos fallos de `verificar.py` seguidos detienen la campaña.
