# Costes OSPF explícitos y `auto-cost reference-bandwidth 1000` en GNS3 (15/12/2026)

**Commit probado:** `889e398`. Cambian `scripts/generar_configs.py` y los 6 `configs/frr/*/frr.conf`.

**Motivo:** FRR toma las veth como 10 Mbit/s, así que los costes OSPF no coincidían con los de Packet Tracer.

El SPEC no se modificó.

**Modelo:**
- arranque: `scripts/arranque_por_etapas.py`, que copia `configs/frr` a los routers (`arranque/`, `arranque.log`);
- perfil P0, sin conformado ni fondo.

## Qué se comprobó

1. **Diff** (`git diff 889e398~1 889e398 -- Desarrollo/configs/frr`): solo se añaden 34 líneas en 6 archivos, y no se quita ninguna.
   - 6 × `auto-cost reference-bandwidth 1000`, en `router ospf`;
   - 18 × `ip ospf cost 1`, en los enlaces punto a punto /30: eth0–eth4 de C1 y C2; eth1 y eth2 de cada Dx‑R;
   - 10 × `ip ospf cost 10`, en las interfaces de VLAN: eth0.10/20/30/40 de D1A‑R y D2A‑R; eth0.100 de D1B‑R y D2B‑R.
2. **Arranque por etapas:** sin bucles.
3. **`vtysh -c "show ip ospf interface"`** en C1, C2, D1A‑R, D2A‑R, D1B‑R y D2B‑R (`paso3.txt`).
4. **`vtysh -c "show ip route ospf"` y `vtysh -c "show ip ospf neighbor"`** en los mismos 6 routers (`paso4.txt`).
5. **`scripts/verificar.py`** (`paso5.txt`, `verificacion/verificacion.json`).

## Resultado

| Comprobación | Resultado |
|---|---|
| Diff de `configs/frr` | **34 líneas añadidas**, solo las previstas |
| Arranque por etapas | **OSPF Full 18/18** en la etapa 1. Sin bucles; **pico de 10 tramas/s** (vigilante no disparado) |
| Coste en los /30 | **1** en todas las interfaces POINTOPOINT de los 6 routers |
| Coste en las eth0.X | **10** en eth0.10/20/30/40 (D1A‑R y D2A‑R) y eth0.100 (D1B‑R y D2B‑R) |
| ECMP desde cada Dx‑R | **2 caminos**, por C1 (eth1) y por C2 (eth2), hacia el otro bloque, con **métrica 12** (1 + 1 + 10): bloque A → 10.20.100.0/24 `[110/12]`; bloque B → 10.10.10.0/24, 10.10.20.0/24, 10.10.30.0/23 y 10.10.40.0/24 `[110/12]` |
| Adyacencias | **18, todas `Full/-`**: C1 y C2 con 5 vecinos cada uno; cada Dx‑R con 2 (C1 y C2) |
| `verificar.py` | **RF‑02, RF‑04, RF‑05, RF‑06 y RF‑07 PASS; código de salida 0** |

Otras métricas de `paso4.txt`: núcleo → VLAN `[110/11]` (1 + 10); /30 vecino `[110/2]`; loopback del router contiguo `[110/1]`.

Al terminar, el modelo y el servidor GNS3 se detuvieron. No se lanzó ninguna campaña.
