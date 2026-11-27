"""Campañas GNS3 (SPEC §9.4, §12.2): ejecuta una lista de combinaciones con run_escenario.py, se puede reanudar y
registra el avance (26/11/2026).

Uso (desde Desarrollo/, con el campus arrancado por etapas y verificado):
    tmux new -d -s campana 'python3 scripts/run_campana.py <archivo>'
    (seguir el avance: tail -f data/raw/gns3/campanas/<nombre>/campana.log · entrar: tmux attach -t campana)
<archivo>: una combinación por línea, «escenario perfil método n [opciones de run_escenario.py]»; # comenta. Ej.:
    E2b P0 F-P 10 --k 1000 --fondo
    E0  P0 -   5  --k 1000 --fondo
Cada ejecución es un «python3 scripts/run_escenario.py <esc> <perfil> <método> 1 <opciones>» (perfil, conformado y
fondo se aplican y retiran en cada una). Estado en data/raw/gns3/campanas/<nombre>/:
    estado.json   ejecuciones terminadas (combinación, hueco i de n, intento, run, válida, motivos, CPU máxima)
    campana.log   una línea por ejecución: hora | combinación | hueco | intento | run | válida o no | CPU máx.
Reanudación: al relanzarla con el mismo archivo, se salta lo terminado y sigue por la primera ejecución sin terminar.
Una ejecución interrumpida (Ctrl+C, corte) se anota como «interrumpida», su carpeta run-NN se deja como está (con
INTERRUMPIDA.txt) y se vuelve a lanzar desde cero.
Validez (para repetir): la ejecución es válida si run_escenario.py termina bien, no se aborta, la verificación final
da PASS, la CPU de la fase de falla (carga o ventana en E1a y E0) no supera el 85 % (R-04) y, en los escenarios con
recuperación, recuperacion_valida es true (sin bucle ni CPU > 85 %). Si no es válida, se repite UNA vez y se sigue.
Relanzamiento (decisión del usuario, 26/11/2026): si la campaña ya tenía ejecuciones, antes de seguir se ejecuta
verificar.py; si falla (p. ej. D1A detenido tras cortar una E3), se rearranca el modelo con arranque_por_etapas.py
(<estado>/arranque-<fecha>/) y se vuelve a verificar. Si sigue fallando, la campaña se detiene.
E4a: si meta.json dice recuperacion_analizada = false, recuperacion_valida no cuenta para la validez.
Parada: si verificar.py falla en dos ejecuciones seguidas (antes de inyectar o en la recuperación), la campaña se
detiene y lo deja escrito en campana.log y estado.json.
Manifiesto (decisiones del usuario, 27/11/2026): al terminar, al detenerse, al interrumpirla con Ctrl+C y al
relanzarla, regenera data/raw/manifiesto_capturas.sha256 (manifiesto_capturas.py) y comprueba las capturas de sus
ejecuciones contra él (estado.json → «manifiesto»).
"""
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
DESARROLLO = os.path.dirname(AQUI)
RAIZ = os.path.join(DESARROLLO, "data", "raw", "gns3")
CPU_MAX = 85


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def leer_combinaciones(ruta):
    out = []
    for i, linea in enumerate(open(ruta), 1):
        linea = linea.split("#", 1)[0].strip()
        if not linea:
            continue
        c = linea.split()
        if len(c) < 4 or not c[3].isdigit():
            raise SystemExit("%s:%d: se esperaba «escenario perfil método n [opciones]»: %s" % (ruta, i, linea))
        out.append({"escenario": c[0], "perfil": c[1], "metodo": c[2], "n": int(c[3]), "opciones": c[4:],
                    "clave": " ".join(c[:3] + c[4:])})
    return out


def hora():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


class Campana:
    def __init__(self, archivo):
        self.archivo = os.path.abspath(archivo)
        self.nombre = os.path.splitext(os.path.basename(archivo))[0]
        self.dir = os.path.join(RAIZ, "campanas", self.nombre)
        os.makedirs(self.dir, exist_ok=True)
        self.ruta_estado = os.path.join(self.dir, "estado.json")
        self.relanzada = os.path.exists(self.ruta_estado)
        self.estado = json.load(open(self.ruta_estado)) if os.path.exists(self.ruta_estado) else {
            "archivo": self.archivo, "inicio": hora(), "ejecuciones": [], "en_curso": None, "detenida": None}
        self.log = open(os.path.join(self.dir, "campana.log"), "a", buffering=1)
        self.hijo = None

    def guardar(self):
        tmp = self.ruta_estado + ".tmp"
        json.dump(self.estado, open(tmp, "w"), indent=1, ensure_ascii=False)
        os.replace(tmp, self.ruta_estado)

    def escribir(self, texto):
        self.log.write("%s | %s\n" % (hora(), texto))
        print(texto, flush=True)

    def hechas(self, clave, hueco):
        return [e for e in self.estado["ejecuciones"] if e["clave"] == clave and e["hueco"] == hueco
                and e["estado"] != "interrumpida"]

    def ejecutar(self, comb, hueco, intento):
        """Una ejecución de run_escenario.py; devuelve el registro para estado.json."""
        cmd = [sys.executable, os.path.join(AQUI, "run_escenario.py"), comb["escenario"], comb["perfil"],
               comb["metodo"], "1"] + comb["opciones"]
        reg = {"clave": comb["clave"], "hueco": hueco, "intento": intento, "inicio": hora(), "orden": " ".join(cmd[1:])}
        self.estado["en_curso"] = reg
        self.guardar()
        salida = os.path.join(self.dir, "salida-%s-h%d-i%d-%d.log" % (
            re.sub(r"[^\w.-]+", "_", comb["clave"]), hueco, intento, int(time.time())))
        with open(salida, "w") as f:
            self.hijo = subprocess.Popen(cmd, cwd=DESARROLLO, stdout=f, stderr=subprocess.STDOUT)
            codigo = self.hijo.wait()
        self.hijo = None
        texto = open(salida, errors="replace").read()
        reg.update({"fin": hora(), "codigo_salida": codigo, "salida": os.path.relpath(salida, DESARROLLO)})
        runs = re.findall(r"^([^\s:]+/run-\d+): ", texto, re.M)
        abortada = re.findall(r"data/raw/gns3/(\S+?/run-\d+): .*abortada", texto)
        run = runs[-1] if runs else (abortada[-1] if abortada else None)
        if run and "data/raw/gns3/" in run:
            run = run.split("data/raw/gns3/", 1)[1]
        reg["run"] = run
        motivos, cpu_max, verif_ok = [], None, True
        meta = None
        if run and os.path.exists(os.path.join(RAIZ, run, "meta.json")):
            meta = json.load(open(os.path.join(RAIZ, run, "meta.json")))
        if codigo != 0:
            motivos.append("run_escenario.py salió con %d" % codigo)
        if "verificar.py FAIL" in texto or (meta and meta.get("abortada", "").startswith("verificar.py FAIL")):
            verif_ok = False
            motivos.append("verificar.py FAIL antes de inyectar")
        if meta:
            if meta.get("abortada"):
                motivos.append("abortada: %s" % meta["abortada"][:120])
            c = meta.get("cpu", {})
            fase = next((k for k in ("falla", "carga", "ventana") if k in c), None)
            cpu_max = c.get("max_%")
            reg["cpu_fases_max"] = {k: v["max_%"] for k, v in c.items() if isinstance(v, dict)}
            if fase and (c[fase]["max_%"] or 0) > CPU_MAX:
                motivos.append("CPU de la fase %s %d %% > %d %%" % (fase, c[fase]["max_%"], CPU_MAX))
            vf = meta.get("verificacion_recuperacion") or meta.get("verificacion_final")
            if vf is not None and not vf.get("pass"):
                verif_ok = False
                motivos.append("verificar.py FAIL al final")
            if meta.get("recuperacion_valida") is False and meta.get("recuperacion_analizada", True):
                motivos.append("recuperación no válida: %s" % ", ".join(meta.get("recuperacion_no_valida_motivos", [])))
        elif codigo == 0:
            motivos.append("sin meta.json")
        reg.update({"valida": not motivos, "motivos": motivos, "cpu_max_%": cpu_max, "verificar_ok": verif_ok,
                    "estado": "valida" if not motivos else "no valida"})
        return reg

    def interrumpida(self):
        reg = self.estado.get("en_curso")
        if not reg:
            return
        reg = dict(reg, estado="interrumpida", fin=hora())
        # la carpeta run-NN más reciente de la combinación, si se creó después de empezar la ejecución
        self.estado["ejecuciones"].append(reg)
        self.estado["en_curso"] = None
        self.guardar()
        self.escribir("%s | hueco %d | intento %d | INTERRUMPIDA (se repetirá desde cero)" % (
            reg["clave"], reg["hueco"], reg["intento"]))

    def marcar_carpeta_interrumpida(self, reg, comb):
        """Deja INTERRUMPIDA.txt en las run-NN creadas durante la ejecución interrumpida."""
        t_ini = time.mktime(time.strptime(reg["inicio"], "%Y-%m-%dT%H:%M:%S"))
        import glob
        marcadas = []
        for ruta in glob.glob(os.path.join(RAIZ, comb["escenario"], "*", "run-*")):
            # creada durante la ejecución interrumpida (el nombre de la carpeta lo elige run_escenario.py)
            if os.path.isdir(ruta) and os.stat(ruta).st_ctime >= t_ini - 1:
                with open(os.path.join(ruta, "INTERRUMPIDA.txt"), "w") as f:
                    f.write("Ejecución interrumpida (%s, campaña %s). No válida: se repitió desde cero.\n"
                            % (reg["inicio"], self.nombre))
                marcadas.append(os.path.relpath(ruta, RAIZ))
        return marcadas

    def verificar(self, nombre):
        d = os.path.join(self.dir, "%s-%s" % (nombre, time.strftime("%Y%m%d-%H%M%S")))
        r = subprocess.run([sys.executable, os.path.join(AQUI, "verificar.py"), d], cwd=DESARROLLO,
                           capture_output=True, text=True)
        return r.returncode == 0, os.path.relpath(d, DESARROLLO), " ".join(r.stdout.split())

    def modelo_listo(self):
        """Decisión del usuario (26/11/2026): al relanzar, si verificar.py falla, se rearranca el modelo con
        arranque_por_etapas.py y se vuelve a verificar; si sigue fallando, la campaña se detiene."""
        ok, d, txt = self.verificar("verificacion-al-relanzar")
        self.escribir("relanzamiento: verificar.py %s (%s) [%s]" % ("PASS" if ok else "FAIL", d, txt))
        if ok:
            return True
        d_arr = os.path.join(self.dir, "arranque-%s" % time.strftime("%Y%m%d-%H%M%S"))
        self.escribir("rearranque del modelo con arranque_por_etapas.py (%s)" % os.path.relpath(d_arr, DESARROLLO))
        with open(d_arr + ".log", "w") as f:
            r = subprocess.run([sys.executable, os.path.join(AQUI, "arranque_por_etapas.py"), d_arr], cwd=DESARROLLO,
                               stdout=f, stderr=subprocess.STDOUT)
        ok, d, txt = self.verificar("verificacion-tras-rearranque")
        self.escribir("rearranque terminado (código %d); verificar.py %s (%s) [%s]" % (
            r.returncode, "PASS" if ok else "FAIL", d, txt))
        self.estado.setdefault("rearranques", []).append({"hora": hora(), "arranque": os.path.relpath(d_arr, DESARROLLO),
                                                         "codigo": r.returncode, "verificar_tras": ok})
        if not ok:
            self.estado["detenida"] = "%s: verificar.py FAIL también tras rearrancar el modelo" % hora()
            self.guardar()
            self.escribir("CAMPAÑA DETENIDA: verificar.py falla también tras rearrancar el modelo")
        self.guardar()
        return ok

    def correr(self):
        combs = leer_combinaciones(self.archivo)
        if self.estado.get("detenida"):
            self.escribir("campaña detenida antes (%s): bórrese «detenida» de estado.json para seguir"
                          % self.estado["detenida"])
            return 2
        if self.estado.get("en_curso"):
            reg = self.estado["en_curso"]
            comb = next((c for c in combs if c["clave"] == reg["clave"]), None)
            reg["carpetas_marcadas"] = self.marcar_carpeta_interrumpida(reg, comb) if comb else []
            self.interrumpida()
        if self.relanzada:
            # relanzamiento: el manifiesto recoge las capturas de lo hecho antes (decisión del usuario, 27/11/2026)
            self.manifiesto()
            # el modelo puede haber quedado a medias (p. ej. D1A detenido tras cortar una E3)
            if not self.modelo_listo():
                return 3
        total = sum(c["n"] for c in combs)
        self.escribir("inicio o reanudación: %s (%d combinaciones, %d ejecuciones)" % (self.archivo, len(combs), total))
        fallos_verif = 0
        for comb in combs:
            for hueco in range(1, comb["n"] + 1):
                previas = self.hechas(comb["clave"], hueco)
                if any(e["valida"] for e in previas) or len(previas) >= 2:
                    continue
                for intento in range(len(previas) + 1, 3):
                    reg = self.ejecutar(comb, hueco, intento)
                    self.estado["ejecuciones"].append(reg)
                    self.estado["en_curso"] = None
                    self.guardar()
                    self.escribir("%s | %d/%d | intento %d | %s | %s | CPU máx %s %%%s" % (
                        comb["clave"], hueco, comb["n"], intento, reg["run"], "VÁLIDA" if reg["valida"] else "NO VÁLIDA",
                        reg["cpu_max_%"], (" | " + "; ".join(reg["motivos"])) if reg["motivos"] else ""))
                    fallos_verif = 0 if reg["verificar_ok"] else fallos_verif + 1
                    if fallos_verif >= 2:
                        self.estado["detenida"] = "%s: verificar.py falló en dos ejecuciones seguidas" % hora()
                        self.guardar()
                        self.escribir("CAMPAÑA DETENIDA: verificar.py falló en dos ejecuciones seguidas")
                        self.manifiesto()
                        return 3
                    if reg["valida"]:
                        break
        self.estado["fin"] = hora()
        self.guardar()
        hechas = [e for e in self.estado["ejecuciones"] if e["estado"] != "interrumpida"]
        self.escribir("campaña terminada: %d ejecuciones (%d válidas, %d no válidas, %d interrumpidas)" % (
            len(hechas), sum(e["valida"] for e in hechas), sum(not e["valida"] for e in hechas),
            sum(e["estado"] == "interrumpida" for e in self.estado["ejecuciones"])))
        self.manifiesto()
        return 0

    def manifiesto(self):
        """Al terminar (o detenerse) la campaña: regenera data/raw/manifiesto_capturas.sha256 con
        manifiesto_capturas.py (decisión del usuario, 27/11/2026) y comprueba que cada .pcap de las ejecuciones de la
        campaña está en él con el mismo SHA-256. Resultado en estado.json → «manifiesto» y en campana.log."""
        cmd = [sys.executable, "-I", os.path.join(AQUI, "manifiesto_capturas.py")]
        p = subprocess.run(cmd, cwd=DESARROLLO, capture_output=True, text=True)
        reg = {"hora": hora(), "codigo_salida": p.returncode, "salida": (p.stdout + p.stderr).strip()[-300:]}
        ruta_m = os.path.join(DESARROLLO, "data", "raw", "manifiesto_capturas.sha256")
        manif = {}
        if p.returncode == 0 and os.path.exists(ruta_m):
            for linea in open(ruta_m):
                if "  " in linea:
                    h, r = linea.rstrip("\n").split("  ", 1)
                    manif[r] = h
        n, faltan, distintas = 0, [], []
        for e in self.estado["ejecuciones"]:
            d = os.path.join(RAIZ, e["run"], "capturas") if e.get("run") else None
            if not d or not os.path.isdir(d):
                continue
            for a in sorted(os.listdir(d)):
                if a.endswith((".pcap", ".pcapng")):
                    n += 1
                    rel = os.path.relpath(os.path.join(d, a), DESARROLLO)
                    if rel not in manif:
                        faltan.append(rel)
                    elif sha256(os.path.join(d, a)) != manif[rel]:
                        distintas.append(rel)
        reg.update({"capturas_campana": n, "faltan": faltan, "sha256_distinto": distintas,
                    "ok": p.returncode == 0 and not faltan and not distintas})
        self.estado["manifiesto"] = reg
        self.guardar()
        self.escribir("manifiesto de capturas %s: %s; %d capturas de la campaña, %d fuera, %d con SHA-256 distinto" % (
            "regenerado" if p.returncode == 0 else "NO regenerado (código %d)" % p.returncode,
            reg["salida"].splitlines()[-1] if reg["salida"] else "", n, len(faltan), len(distintas)))
        return reg


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    c = Campana(sys.argv[1])
    try:
        sys.exit(c.correr())
    except KeyboardInterrupt:
        # Ctrl+C llega también a run_escenario.py (mismo grupo de procesos): se espera a que haga su limpieza
        # (sondas, capturas, conformado, perfil) antes de salir
        if c.hijo:
            try:
                c.hijo.wait(timeout=180)
            except subprocess.TimeoutExpired:
                c.hijo.send_signal(signal.SIGTERM)
                c.hijo.wait(timeout=60)
        c.escribir("Ctrl+C: campaña interrumpida; al relanzarla sigue desde la última ejecución terminada")
        try:
            c.manifiesto()       # también al interrumpir (decisión del usuario, 27/11/2026)
        except BaseException as e:
            c.escribir("manifiesto NO regenerado tras Ctrl+C: %r (se regenera al relanzar)" % (e,))
        sys.exit(130)


if __name__ == "__main__":
    main()
