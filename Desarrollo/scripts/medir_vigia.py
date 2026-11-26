"""CPU del vigía de bucles según el método de lectura y el periodo (D-06, decisión 4 del 26/11/2026).

Uso (desde Desarrollo/, con el campus en marcha y sin tráfico de prueba):
    python3 scripts/medir_vigia.py <salida> [segundos]
Variantes, en este orden y SEGUNDOS cada una (60 por defecto): sin vigía · docker exec cada 0,5 s (método anterior) ·
docker exec cada 1 s · /proc/<pid>/net/dev cada 0,5 s (método nuevo) · /proc cada 1 s. CPU = us + sy de vmstat 1 s.
"""
import json
import os
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import arranque_por_etapas as a  # noqa: E402
import restauracion as rst  # noqa: E402
from run_escenario import cpu  # noqa: E402

salida = sys.argv[1]
seg = int(sys.argv[2]) if len(sys.argv) > 2 else 60
os.makedirs(salida, exist_ok=True)
pid = a.proyecto()
V = type("V", (), {"pid": pid})()
variantes = [("sin vigía", None, None), ("docker exec, 0,5 s", a.Vigilante.rx_docker, 0.5),
             ("docker exec, 1 s", a.Vigilante.rx_docker, 1.0), ("/proc, 0,5 s", a.Vigilante.rx, 0.5),
             ("/proc, 1 s", a.Vigilante.rx, 1.0)]
f = open(os.path.join(salida, "cpu.log"), "w")
vm = subprocess.Popen(["vmstat", "-n", "-t", "1"], stdout=f)
fases, rondas = {}, {}
time.sleep(3)
for nombre, leer, per in variantes:
    v = rst.Vigia(lambda leer=leer: leer(V), periodo=per, umbral=float("inf")) if leer else None
    if v:
        v.start()
    t0 = time.time()
    time.sleep(seg)
    t1 = time.time()
    if v:
        rondas[nombre] = round(len(v.parar()and v.muestras) / (t1 - t0), 2)
    fases[nombre] = (t0 + 2, t1 - 1)
    time.sleep(3)
vm.kill()
f.close()
res = cpu(os.path.join(salida, "cpu.log"), fases)
out = {"segundos": seg, "rondas_por_s": rondas,
       "cpu": {k: res[k] for k in fases},
       "ahorro_pts_media": {k: round(res["docker exec, 0,5 s"]["media_%"] - res[k]["media_%"], 1) for k in fases}}
json.dump(out, open(os.path.join(salida, "resultado.json"), "w"), indent=1, ensure_ascii=False)
print(json.dumps(out, indent=1, ensure_ascii=False))
