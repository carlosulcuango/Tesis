# Procedimientos de escenarios (E5, SPEC §9, §12.1)

Aquí va un archivo por escenario (`E0.md` … `E4b.md`, §12.1). Cada uno tiene el procedimiento GNS3 (`scripts/run_escenario.py`) y la sección «Procedimiento PT» (§12.2).

Si en Packet Tracer un escenario se ejecuta o registra de forma automática, el procedimiento lo describe como **automatización mediante el motor de scripts (*Script Modules*) de Packet Tracer**. Los tiempos siguen saliendo de la columna *Time (sec)* del *Event List* en modo simulación (§10.3).

Regla de ejecución: Packet Tracer cerrado mientras se mide en GNS3.

## Restauración de fallas F‑S en GNS3 (decisión del usuario, 25/11/2026)

En GNS3, suspender un enlace (forma F‑S, D‑13) no quita la portadora. Al reactivarlo podía formarse un bucle transitorio de menos de 1 s (`data/raw/gns3/bordes-rstp/`). Por eso:

1. **Restauración con evento de portadora** (`scripts/restauracion.py`, `restaurar_con_portadora`): se bajan las interfaces de los dos extremos (si un extremo es miembro de un bond, **todos** los miembros de ese bond), se reactiva el enlace y se vuelven a subir. El arranque del campus (`scripts/arranque_por_etapas.py`) reconecta el acceso de la misma forma.
2. **Seguridad:** durante la restauración, `Vigia` mide las tramas/s por puerto. Si alguno supera **200 tramas/s** (umbral de bucle; el nivel normal es ≤ 15), la ejecución queda marcada en su `meta.json` (`"bucle_en_restauracion": true`, `"fase_recuperacion_valida": false`) y su **fase de recuperación no se usa en el análisis** (`analysis/meta_filtro.py`). Las métricas de la falla (T_out, T_L2, T_L3…) siguen siendo válidas. El corte de seguridad del vigilante, a 2000 tramas/s, se mantiene aparte.
