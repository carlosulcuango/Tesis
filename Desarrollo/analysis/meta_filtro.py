"""Filtro de ejecuciones para el análisis (regla del usuario, 25/11/2026).

Si el vigilante detectó un bucle al restaurar una falla F-S, la ejecución queda marcada en su meta.json
(«fase_recuperacion_valida»: false) y su FASE DE RECUPERACIÓN no se usa en el análisis. Las métricas de la
falla en sí (T_out, T_L2, T_L3...) siguen siendo válidas. Solo biblioteca estándar.

Uso como módulo:   from meta_filtro import fase_recuperacion_valida
Uso en terminal:   python3 -I analysis/meta_filtro.py data/raw/gns3   -> lista de ejecuciones excluidas
"""
import json
import os
import sys


def fase_recuperacion_valida(meta):
    """True salvo que meta.json marque bucle en la restauración. Sin la clave (ejecución sin F-S), True."""
    return bool(meta.get("fase_recuperacion_valida", True))


def leer_meta(dir_ejecucion):
    ruta = os.path.join(dir_ejecucion, "meta.json")
    with open(ruta) as f:
        return json.load(f)


def excluidas(raiz):
    """Directorios bajo raiz con meta.json cuya fase de recuperación no es válida."""
    out = []
    for d, _, archivos in os.walk(raiz):
        if "meta.json" in archivos:
            meta = leer_meta(d)
            if not fase_recuperacion_valida(meta):
                out.append((d, meta.get("restauracion", {}).get("vigilancia", {}).get("primer_exceso")))
    return sorted(out)


if __name__ == "__main__":
    for d, exceso in excluidas(sys.argv[1] if len(sys.argv) > 1 else "data/raw"):
        print("fase de recuperación excluida:", d, exceso)
