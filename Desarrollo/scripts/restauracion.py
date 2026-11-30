"""Restauración de enlaces suspendidos con evento de portadora y vigilancia de bucles (25/11/2026).

En GNS3, suspender un enlace no quita la portadora (V-01): para RSTP el enlace queda «mudo» y los dos extremos
pueden acabar en Forwarding; al reactivarlo se forma un bucle transitorio (< 1 s) hasta el intercambio de BPDU
(data/raw/gns3/bordes-rstp/). Decisión del usuario (25/11/2026):
  (a)/(c) restaurar con un evento de portadora: bajar las interfaces de los dos extremos, reactivar el enlace y
          volver a subirlas, para que RSTP vea la subida del enlace y el puerto arranque en Discarding;
  (b)     si aun así se detecta un bucle al restaurar, la ejecución se marca en meta.json y su fase de recuperación
          no se usa en el análisis (analysis/meta_filtro.py).
Si un extremo es miembro de un bond, se bajan TODOS los miembros de ese bond en ese switch: mientras quede uno
activo, el bond conserva la portadora y RSTP no reinicia el puerto.
Decisión del usuario (26/11/2026): en la restauración de F-S los extremos router (FRR) también hacen el evento de
portadora (ip link set <if> down/up en ambos extremos), si quien llama pasa es_router; los hosts no se tocan.
El módulo es independiente del proyecto: recibe funciones para suspender enlaces, ejecutar órdenes y leer contadores.
"""
import json
import os
import threading
import time

UMBRAL_BUCLE = 200      # tramas/s por puerto: base <= 15, bucles residuales medidos 688-24755
# Criterio de cada etapa de reconexión (decisiones del usuario, 26 y 27/11/2026): bucle solo si la media móvil de 3 s
# de las tramas/s de un puerto supera 500. Con tráfico de fondo, el vaciado de las tablas MAC al reconectar inunda
# 343-490 tramas/s en muestras sueltas y decae solo (E4a run-04 a 07, falso positivo con el umbral de 200). El criterio
# anterior («500 tramas/s durante 3 s seguidos», 26/11) no detectaba un bucle real que circula a pulsos
# (vigia-sostenido/: tramo continuo más largo de 2,51 s con picos de 1 990 tramas/s).
UMBRAL_BUCLE_ETAPA = 500
MEDIA_MOVIL_ETAPA_S = 3.0
# R-13, vigía de la fase de recuperación (decisión del usuario, 30/11/2026): mismo umbral UMBRAL_BUCLE (200 tramas/s
# sobre la base del puerto), aplicado a la media móvil de 3 s en vez de a cada muestra de 0,5 s. Un pico suelto de
# 0,5 s (E3 P1 F-P run-01 de la piloto-matriz: 246,8 tramas/s en D2A-SW eth1) ya no invalida la recuperación
MEDIA_MOVIL_RECUPERACION_S = 3.0
SEGUNDOS_BAJADO = 1.0   # tiempo con las interfaces abajo antes de reactivar el enlace


def extremos(lks, bonds_de):
    """{switch: {interfaces}} a bajar/subir, con los bonds completos. lks: [(a, ia, b, ib)]."""
    out = {}
    for a, ia, b, ib in lks:
        for n, i in ((a, ia), (b, ib)):
            eth = "eth%d" % i
            bonds = bonds_de(n)
            miembros = next(([("eth%d" % x) for x in mi] for mi in bonds.values() if i in mi), [eth])
            out.setdefault(n, set()).update(miembros)
    return out


def grupos(lks, bonds_de):
    """Agrupa los enlaces por puerto RSTP: los miembros de un mismo bond se restauran juntos."""
    gs, vistos = [], set()
    for lk in lks:
        if lk in vistos:
            continue
        a, ia, b, ib = lk
        mi = next((m for m in bonds_de(a).values() if ia in m), None)
        g = [x for x in lks if x[0] == a and x[2] == b and mi and x[1] in mi] if mi else [lk]
        vistos.update(g)
        gs.append(g)
    return gs


def restaurar_con_portadora(lks, suspender, sh, bonds_de, es_switch, es_router=None):
    """Opción (a): interfaces abajo en ambos extremos -> reactivar enlaces -> interfaces arriba.

    suspender(lk, bool); sh(nodo, orden) -> str; bonds_de(nodo) -> {bond: [adaptadores]};
    es_switch(nodo) -> bool; es_router(nodo) -> bool (opcional). Se tocan las interfaces de los switches y, si se
    pasa es_router, también las de los routers (decisión del 26/11/2026); los hosts nunca.
    Devuelve el registro de lo hecho, con marcas de tiempo; «tipo_extremo» dice si cada nodo tocado es switch o router.
    """
    es_router = es_router or (lambda n: False)
    ext = {n: sorted(i) for n, i in extremos(lks, bonds_de).items() if es_switch(n) or es_router(n)}
    reg = {"enlaces": ["%s%d-%s%d" % lk for lk in lks], "interfaces": ext,
           "tipo_extremo": {n: "switch" if es_switch(n) else "router" for n in ext}, "t": {}}
    reg["t"]["abajo"] = time.time()
    for n, ifs in ext.items():
        sh(n, "; ".join("ip link set %s down" % i for i in ifs))
    time.sleep(SEGUNDOS_BAJADO)
    reg["t"]["reactivar"] = time.time()
    for lk in lks:
        suspender(lk, False)
    time.sleep(0.5)
    reg["t"]["arriba"] = time.time()
    for n, ifs in ext.items():
        sh(n, "; ".join("ip link set %s up" % i for i in ifs))
    return reg


class Vigia(threading.Thread):
    """Opción (b): mide tramas/s por puerto durante la ventana de restauración."""

    def __init__(self, leer_rx, periodo=0.5, umbral=UMBRAL_BUCLE, base=None, media_movil_s=None):
        """base: {puerto: tramas/s normales} medidas antes (p. ej. con tráfico de sonda); el bucle se marca si
        un puerto supera su base en más de «umbral». Sin base, el umbral es absoluto.
        media_movil_s: el criterio se aplica a la media móvil de las tramas/s de cada puerto en los últimos
        media_movil_s segundos (criterio de las etapas de reconexión), no a cada muestra. La media es exacta
        (diferencia de contadores sobre la ventana) y solo se evalúa con la ventana completa. Se registran además
        los tramos de muestras por encima del umbral (inicio, duración, pico) y la media móvil máxima por puerto."""
        super().__init__(daemon=True)
        self.leer_rx, self.periodo, self.umbral, self.base = leer_rx, periodo, umbral, base or {}
        self.media_movil_s = media_movil_s
        self.alto, self.muestras, self.bucle, self.maximos = False, [], None, {}
        self.encima, self.tramos = {}, []      # puerto -> [inicio, pico]; tramos cerrados por encima del umbral
        self.historia = []                     # [(t, contadores)] de la ventana de la media móvil
        self.media_max = {}                    # puerto -> [media móvil máxima, t]
        self.medias = []                       # [t, media móvil máxima entre puertos, puerto]
        self.exceso_max = None                 # mayor exceso de una muestra sobre la base de su puerto (27/11/2026)
        self.exceso_media_max = None           # mayor exceso de la media móvil sobre la base (R-13, 30/11/2026)

    def _medias(self, y, ty):
        """Media móvil por puerto sobre la ventana: (rx(ty) − rx(t_ref)) / (ty − t_ref), con t_ref la muestra más
        reciente al menos media_movil_s antes (tolerancia de 50 ms). None mientras la ventana no esté completa."""
        self.historia.append((ty, y))
        ref = None
        for t_, c_ in self.historia:
            if ty - t_ >= self.media_movil_s - 0.05:
                ref = (t_, c_)
            else:
                break
        if ref is None:
            return None, None
        while self.historia and self.historia[0][0] < ref[0]:
            self.historia.pop(0)
        span = ty - ref[0]
        return {k: (y[k] - ref[1][k]) / span for k in y if k in ref[1]}, span

    def run(self):
        x, tx = self.leer_rx(), time.time()
        if self.media_movil_s:
            self.historia.append((tx, x))
        while not self.alto:
            time.sleep(self.periodo)
            try:
                y, ty = self.leer_rx(), time.time()
            except Exception:
                continue
            tasas = {k: (y[k] - x[k]) / (ty - tx) for k in y if k in x}
            if tasas:
                for k_, v_ in tasas.items():
                    self.maximos[k_] = max(self.maximos.get(k_, 0.0), v_)
                exceso = {k_: v_ - self.base.get(k_, 0.0) for k_, v_ in tasas.items()}
                k = max(exceso, key=exceso.get)
                self.muestras.append([round(ty, 2), round(tasas[k], 1), k])
                if self.exceso_max is None or exceso[k] > self.exceso_max["exceso_tramas_s"]:
                    self.exceso_max = {"t": round(ty, 2), "puerto": k, "exceso_tramas_s": round(exceso[k], 1),
                                       "tramas_s": round(tasas[k], 1), "base_tramas_s": round(self.base.get(k, 0.0), 1),
                                       "fraccion_umbral": round(exceso[k] / self.umbral, 3)
                                       if self.umbral not in (0, float("inf")) else None}
                for p_, e_ in exceso.items():
                    if e_ > self.umbral:
                        tr = self.encima.setdefault(p_, [tx, 0.0])
                        tr[1] = max(tr[1], tasas[p_])
                        if self.bucle is None and not self.media_movil_s:
                            self.bucle = {"t": round(ty, 2), "tramas_s": round(tasas[p_], 1), "puerto": p_,
                                          "base_tramas_s": round(self.base.get(p_, 0.0), 1)}
                    elif p_ in self.encima:
                        ini, pico = self.encima.pop(p_)
                        self.tramos.append({"puerto": p_, "inicio": round(ini, 2), "duracion_s": round(tx - ini, 2),
                                            "pico_tramas_s": round(pico, 1)})
            if self.media_movil_s:
                medias, span = self._medias(y, ty)
                if medias:
                    for p_, v_ in medias.items():
                        if v_ > self.media_max.get(p_, [-1.0])[0]:
                            self.media_max[p_] = [v_, ty]
                    k = max(medias, key=lambda p_: medias[p_] - self.base.get(p_, 0.0))
                    self.medias.append([round(ty, 2), round(medias[k], 1), k])
                    em = medias[k] - self.base.get(k, 0.0)
                    if self.exceso_media_max is None or em > self.exceso_media_max["exceso_tramas_s"]:
                        self.exceso_media_max = {"t": round(ty, 2), "puerto": k, "exceso_tramas_s": round(em, 1),
                                                 "media_movil_tramas_s": round(medias[k], 1),
                                                 "base_tramas_s": round(self.base.get(k, 0.0), 1),
                                                 "fraccion_umbral": round(em / self.umbral, 3)
                                                 if self.umbral not in (0, float("inf")) else None}
                    if self.bucle is None and medias[k] - self.base.get(k, 0.0) > self.umbral:
                        self.bucle = {"t": round(ty, 2), "media_movil_tramas_s": round(medias[k], 1), "puerto": k,
                                      "base_tramas_s": round(self.base.get(k, 0.0), 1),
                                      "ventana_s": round(span, 2), "tramas_s_ultima_muestra": round(tasas.get(k, 0), 1)}
            x, tx = y, ty

    def parar(self):
        self.alto = True
        self.join(timeout=5)
        pico = max(self.muestras, key=lambda m: m[1]) if self.muestras else None
        ahora = time.time()
        tramos = self.tramos + [{"puerto": p_, "inicio": round(i_, 2), "duracion_s": round(ahora - i_, 2),
                                 "pico_tramas_s": round(pk, 1), "abierto": True} for p_, (i_, pk) in self.encima.items()]
        r = {"umbral_bucle_tramas_s": self.umbral, "umbral_sobre_base": bool(self.base),
             "media_movil_s": self.media_movil_s, "tramos_sobre_umbral": tramos,
             "mayor_tramo_s": max((t["duracion_s"] for t in tramos), default=0.0),
             "bucle_detectado": self.bucle is not None,
             "primer_exceso": self.bucle, "pico": pico, "exceso_max": self.exceso_max, "muestras": len(self.muestras)}
        if self.media_movil_s:
            mx = max(self.media_max.items(), key=lambda kv: kv[1][0]) if self.media_max else None
            r["media_movil_max"] = ({"puerto": mx[0], "tramas_s": round(mx[1][0], 1), "t": round(mx[1][1], 2)}
                                    if mx else None)
            r["exceso_media_movil_max"] = self.exceso_media_max
            r["media_movil_max_por_puerto"] = {p_: round(v_[0], 1) for p_, v_ in sorted(
                self.media_max.items(), key=lambda kv: -kv[1][0])[:10]}
        return r


def marcar_meta(ruta_meta, vigilancia, restauracion=None,
                metodo="evento de portadora (ip link down/up en ambos extremos)"):
    """Escribe/actualiza meta.json: con bucle detectado, la fase de recuperación queda marcada como no válida."""
    meta = {}
    if os.path.exists(ruta_meta):
        with open(ruta_meta) as f:
            meta = json.load(f)
    meta["restauracion"] = {"metodo": metodo,
                            "detalle": restauracion, "vigilancia": vigilancia}
    meta["bucle_en_restauracion"] = vigilancia["bucle_detectado"]
    meta["fase_recuperacion_valida"] = not vigilancia["bucle_detectado"]
    os.makedirs(os.path.dirname(os.path.abspath(ruta_meta)), exist_ok=True)
    with open(ruta_meta, "w") as f:
        json.dump(meta, f, indent=1, ensure_ascii=False)
    return meta
