# V‑03 — Revisión manual en Packet Tracer 9.0.1: *Event List* e intervalo mínimo del ping

Lo hace el usuario en la interfaz. Sirve para responder dos preguntas de §5.5 / §10.3:
(a) ¿qué resolución tiene la columna *Time (sec)* del *Event List*?
(b) ¿cuál es el intervalo mínimo entre sondas de un ping continuo (o de un PDU periódico)?

Hay que anotar **lo que se ve**, no lo que se espera. Las capturas van en `data/raw/pt/V-03/manual/` (crear la carpeta).

## 0. Preparación
1. Cierra cualquier medición de GNS3: el modelo GNS3 debe estar detenido (regla del proyecto).
2. En Packet Tracer abre `~/TESIS/Desarrollo/data/raw/pt/V-03/V-03-topologia-minima.pkt` (*File → Open*).
3. Anota la versión que aparece en *Help → About* (debe decir 9.0.1).

## 1. Entrar en modo simulación
1. Abajo a la derecha, pulsa la pestaña **Simulation**, junto a *Realtime* (atajo Shift+S). Se abre el *Simulation Panel* con el **Event List**.
2. En *Event List Filters* pulsa **Edit Filters** y deja marcados solo **ICMP, HSRP, OSPF, STP y LACP**. Cierra el diálogo.
3. Captura 1: el panel con los filtros visibles.

## 2. Resolución de la columna *Time (sec)* — pregunta (a)
1. Pulsa **Play** (▶) o avanza con **Capture/Forward** (▶|) unas 20–30 veces.
2. Mira la columna **Time(sec)** de la lista de eventos y anota:
   - cuántos **decimales** muestra (por ejemplo `12.345` son 3 decimales, es decir 1 ms);
   - si hay eventos **distintos con el mismo tiempo** exacto;
   - la **menor diferencia distinta de cero** que veas entre dos eventos consecutivos.
3. Haz clic en un evento, por ejemplo un HSRP de D1: se abre el *PDU Information*. Anota si ahí aparece un tiempo con más precisión que en la lista.
4. Captura 2: la lista con varios eventos y sus tiempos.

## 3. Comprobar los temporizadores ya configurados (validación cruzada)
En la misma lista, con los filtros del paso 1:
1. **HSRP de D1** (hello de 1 s configurado): anota los *Time(sec)* de 3 o 4 hellos consecutivos de D1. ¿Se separan unos 1.000 s?
2. **OSPF hello en C1–D1** (1 s, P1) frente a **D1–C2** (10 s, P0): anota los tiempos de hellos consecutivos en cada enlace.
3. Captura 3.

## 4. Periodo de LACPDU (dato que la CLI no da)
1. Mira los eventos **LACP** entre D1 y D2 (Gi1/0/3–4) y anota los *Time(sec)* de varios consecutivos en el mismo puerto.
2. ¿Se separan unos 1 s (rate fast) o unos 30 s (rate slow)? Si en 60 s de simulación no aparece ninguno, anótalo también.

## 5. Intervalo mínimo del ping continuo — pregunta (b)
1. Vuelve a **Realtime**. Haz clic en **PC1 → Desktop → Command Prompt**.
2. Escribe `ping ?` y luego `ping` sin argumentos. Anota **qué opciones admite** (`-t`, `-n`, `-l`, ¿hay alguna de intervalo?). Captura 4.
3. Pasa a **Simulation**, deja solo el filtro **ICMP** y en el Command Prompt de PC1 escribe `ping -t 10.0.0.1` (si `-t` existe).
4. Avanza con Play o Capture/Forward y anota el *Time(sec)* de los **Echo Request que salen de PC1** (la primera fila de cada sonda, en PC1). La diferencia entre dos consecutivos es el intervalo del ping continuo. Anota 5 valores.
5. Detén el ping con **Ctrl+C** en el Command Prompt.
6. **PDU complejo periódico** (posible alternativa para la sonda de §10.3):
   - Usa la herramienta **Add Complex PDU** (sobre abierto, en la barra derecha) y haz clic en PC1.
   - Destination IP 10.0.0.1, Source IP 10.10.10.11, Sequence Number 1.
   - En *Simulation Settings* elige **Periodic** y prueba a escribir **0.01**, **0.1** y **1** en *Interval (sec)*.
   - Anota **qué valor mínimo acepta** el campo (si redondea, si rechaza decimales o qué mensaje da). Pulsa *Create PDU* y comprueba en el Event List la separación real entre envíos.
   - Captura 5.
7. Borra los PDU creados con **Delete** en el panel *Scenario 0*, abajo a la derecha.

## 6. Resultados
El 24/11/2026 se completó por automatización todo lo que el API documentado permite (método en `event-list/README.md`). Quedan **a mano** las tres filas marcadas «Pendiente»: los pasos 2.2 (solo los decimales que muestra la columna), 2.3 y 5.6.

| Pregunta | Valor observado | Fuente |
|---|---|---|
| Decimales de *Time(sec)* en el Event List | **Pendiente (a mano):** el API da el valor interno como entero en **ms** (`getStartSimTime`), pero no cómo lo muestra la columna | `event-list/README.md` |
| Menor diferencia distinta de cero vista | **1 ms** (valor interno, entero) | `event-list/01-analisis-pasivo.txt` |
| ¿Más precisión en *PDU Information*? | **Pendiente (a mano)** | — |
| Separación de hellos HSRP de D1 | Con `timers 1 3` en vigor: **873–1 000 ms** (mediana 938, n = 23); en D2, 851–998 ms. Tras reabrir el `.pkt` sin temporizadores (H‑PT‑02): 2 554–2 990 ms (por defecto, 3 s) | `event-list/02-…`, `01-…` |
| Separación de hellos OSPF C1–D1 / D1–C2 | **1 000–1 004 ms** (n = 97–98) / **10 000–10 004 ms** (n = 10) | `event-list/01-analisis-pasivo.txt` |
| Separación de LACPDU D1–D2 | **1 000–1 004 ms** (mediana 1 002) en los 4 puertos miembro (D1 y D2, Gi1/0/3 y Gi1/0/4; n = 98 cada uno) | idem |
| Opciones de `ping` en PC‑PT | `Usage: ping [-n count \| -v TOS \| -t ] target`: **no hay opción de intervalo** | `03-ping-opciones.txt` |
| Intervalo de `ping -t` (5 valores) | Echo Request en 297 923, 298 931, 299 941, 300 949, 301 960 ms → **1 008, 1 010, 1 008, 1 011** ms (y 1 007 hasta el sexto). RTT 5–6 ms; la siguiente sonda sale unos 1 003 ms después de cada respuesta; una sonda vencida tarda ≈6 s | `event-list/03-…` |
| Mínimo aceptado en *Periodic Interval* del Complex PDU | **Pendiente (a mano):** no hay método documentado para el PDU complejo | — |
