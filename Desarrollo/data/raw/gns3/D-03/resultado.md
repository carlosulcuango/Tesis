# D‑03 — VRRPv3 en GNS3 con `vrrpd` de FRRouting (25/11/2026)

Campus `campus-referencia` arrancado siempre con `scripts/arranque_por_etapas.py`: configuraciones copiadas desde `configs/` y vigilante de tramas/s activo. Verificación con `scripts/verificar.py`. **Resultado final: RF‑02, RF‑04, RF‑05, RF‑06 y RF‑07 en PASS** (`verificacion.json`, `resumen.txt`). Al terminar, el campus quedó detenido.

## Configuración

Definida en `scripts/modelo.py` y generada en `configs/frr/D*/`:

| Parámetro | Valor | Origen |
|---|---|---|
| Protocolo | VRRPv3 (`vrrp <VRID> version 3`), `vrrpd` de FRRouting 10.7.1 | D‑03, §5.1 |
| IP virtual | .1 de cada VLAN (10.10.10.1, 10.10.20.1, 10.10.30.1, 10.10.40.1, 10.20.100.1) | §4.2 |
| Prioridad | D1x **110** (maestro), D2x **100** | §4.4 |
| Preempt | activado (`vrrp <VRID> preempt`), sin retardo | §4.4 |
| Anuncio | **1000 ms** (`advertisement-interval 1000`). Medido en el Backup: `skewTime` 600 ms y `masterDownInterval` 3600 ms (≈ 3,6 s) | §4.4 |
| VRID | = número de VLAN (10, 20, 30, 40, 100). MAC virtual `00:00:5e:00:01:<VRID>` | EL‑10 |
| macvlan | `vrrp4-<VLAN>` en modo `bridge` sobre `eth0.<VLAN>`, con la IP virtual. `addrgenmode random` se aplica **tras** crearla (al crearla, el núcleo responde «Address family not supported by protocol») | EL‑10; documentación de `vrrpd` |
| `arp_ignore=1` | El Backup no responde el ARP de la .1 por `eth0.<VLAN>` | EL‑11 |
| `ignore_routes_with_linkdown=1` | El Backup no usa la ruta conectada de su macvlan en `protodown` | EL‑12 (ver abajo) |
| `vrrpd=yes` | Solo en los cuatro routers de distribución | — |

Los contenedores de GNS3 **sí pueden** crear macvlan, cambiar su MAC y ponerlas en `protodown`: se probó con la imagen FRR en un contenedor privilegiado y lo confirma el funcionamiento en el campus. El núcleo cargó el módulo `macvlan` automáticamente.

## Problemas encontrados y resueltos (en orden)

1. **C1 terminó solo** (exit 0) ~1 s después de arrancar (`arranque-fallo-C1/`). Sin `kill` externo en `docker events`; `watchfrr` registró «Terminating on signal». Hipótesis, no reproducida a voluntad: archivos `.pid` antiguos en `/var/run/frr`, que no es tmpfs y que GNS3 conserva porque reutiliza el contenedor; `daemon_stop` de `frrcommon.sh` envía la señal al PID del archivo si ese número existe. Medidas: `arranque.sh` borra `/var/run/frr/*.pid`, y `arranque_por_etapas.py` comprueba que cada router siga vivo y que `vtysh` responda, con un reintento. En los dos arranques posteriores no hizo falta ningún reintento.
2. **`vrrpd` bloqueado por AppArmor de la computadora** (`apparmor-vrrpd.txt`, `verificacion-antes-apparmor.json`). El perfil `/etc/apparmor.d/vrrpd` del paquete `apparmor` de Ubuntu 26.04 se asocia por ruta también al `/usr/lib/frr/vrrpd` de los contenedores y no concede `capability net_raw`, que es la única que pide `vrrpd`. Síntomas: «Can't create VRRP Rx socket» y todos los VRID en `Initialize`. **Solución del usuario**: `/etc/apparmor.d/local/vrrpd` con `capability net_raw,` y `sudo apparmor_parser -r /etc/apparmor.d/vrrpd`. En el arranque final no hubo ninguna denegación.
3. **Tráfico entre bloques perdido con VRRP ya funcionando** (`sin-linkdown/`). En el Backup, la ruta conectada de la macvlan en `protodown` queda `linkdown`, pero el núcleo la sigue eligiendo (`ip route get 10.10.10.11` → `dev vrrp4-10`). Como C1 y C2 reparten por ECMP hacia D1x y D2x, la parte del tráfico que llegaba al Backup se descartaba: RF‑02 FAIL en las 8 rutas host → servidor. Solución: `net.ipv4.conf.all.ignore_routes_with_linkdown=1`. Probado primero en caliente (5/5) y luego en un arranque limpio.

## Resultado final (`verificacion.json`, `resumen.txt`)

- **RF‑07:** D1A‑R y D1B‑R son **Master** en sus 5 VRID; D2A‑R y D2B‑R son **Backup**. Prioridades 110/100, anuncio de 1000 ms y preempt activado en todos. Las macvlan de los Backup están en `protodown on` (DOWN) y las de los Master UP. Los 6 hosts aprenden su .1 con la **MAC virtual** correcta.
- **RF‑02:** los 6 hosts llegan a su puerta de enlace .1 y a los dos servidores (o al otro servidor), con **0 % de pérdida** en las 16 combinaciones.
- **RF‑04, RF‑05, RF‑06:** PASS. RSTP con D1x raíz, LACP 2/2 en los seis bonds, OSPF 18/18 y ECMP de 2 caminos desde cada Dx‑R.
- **Arranque:** sin reintentos de router. Vigilante: 246 muestras; pico de **1200,8 tramas/s en una sola muestra** (10:36:53, `AA1.eth0`), justo al reactivar el tercer enlace de AA1 (`eth2`); en la muestra siguiente, 8,1, y la carga no varió (2,0). En régimen estable, ≤ 6,8 tramas/s. Por debajo del umbral (2000), pero mayor que en los arranques de D‑15 (228 y 263): **causa sin determinar** (¿bucle momentáneo durante la convergencia RSTP al unirse AA1?).
- **Transiciones al arrancar:** en la etapa 1 los routers arrancan sin la distribución L2, así que D1x y D2x no se ven y los dos son Master (D2A‑R envió 135 anuncios). Al activarse el Po en la etapa 2, D2x pasa a Backup. Es esperado.

## Pendiente (no se tocó el SPEC ni los capítulos)

- Llevar al SPEC (§4.4, §5.4, D‑03): VRRPv3 con `vrrpd` y macvlan; la ampliación de AppArmor en la computadora; `arp_ignore` e `ignore_routes_with_linkdown`; VRID = VLAN.
- Investigar la ráfaga de ~1 s al unirse AA1 antes de medir E2/E4.
- Medir T_FHRP (E3) y la recuperación por preempt (E3r).
- El VRRP de IPv6 no está configurado («No VRRP interface»), porque el modelo es solo IPv4 (D‑05).
