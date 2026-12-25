# Calendario de la campaña y del cierre (19/12/2026 – 08/01/2027)

Atiende la observación C2 de la sexta revisión del tutor (18/12/2026). Fecha de cierre: **viernes 08/01/2027**, con la tesis completa. **Propuesta, pendiente de aprobación del tutor.**

## 1. Fechas y responsables

| Fecha | Actividad | Entorno | Responsable | Depende de |
|---|---|---|---|---|
| 19–20/12 | Resumen para la firma, calendario y Periodo de estudio | Documento | Estudiante | — |
| 21–23/12 | Aprobación por escrito, a distancia: criterio de E0, H1, H2 e inicio con la versión 2 del Tema 1 | — | Tutor | Respuesta del tutor |
| 21–23/12 | Ensayo de cada escenario en Packet Tracer, para medir cuánto tarda | Packet Tracer | Estudiante | — |
| 23–24/12 | **Campaña GNS3**, escenarios obligatorios (115 ejecuciones, ≈ 11,4 h) | GNS3 | Estudiante | Aprobación de H1 y H2 |
| 24–29/12 | **Campaña de Packet Tracer** (27 ejecuciones) | Packet Tracer | Estudiante | Aprobación y ensayo |
| 26–27/12 | Datos definitivos del Tema 1. Si cambia la carga de fondo, se repite la campaña GNS3 (≈ 11,4 h) | GNS3 | Tema 1 y estudiante | Entrega del Tema 1 |
| 28–30/12 | Procesamiento, `resultados.csv`, comparación GNS3–Packet Tracer y sección 3.4 (**H4**) | Documento | Estudiante | Campañas |
| 31/12–03/01 | Capítulo IV, resumen, abstract y anexos | Documento | Estudiante | Sección 3.4 |
| 04/01 | Borrador completo al tutor | Documento | Estudiante | — |
| 05–07/01 | Revisión y correcciones | Documento | Tutor y estudiante | — |
| **08/01** | **Entrega (H5)** | — | Estudiante | — |

## 2. GNS3: ejecuciones por celda

Duración por ejecución medida en las campañas piloto y confirmada en las repeticiones de control del 17/12/2026 (E0 y las celdas P0 F‑P de E2b, E2c y E3).

| Escenario | Perfil y método | n | Duración por ejecución | Total |
|---|---|---|---|---|
| E0 | P0 | 5 | 226 s | 19 min |
| E1a | P0 | 5 | 228 s | 19 min |
| E2b | P0 F‑P | 10 | 288 s | 48 min |
| E2b | P1 F‑P | 10 | 376,5 s | 63 min |
| E2b | P0 F‑S | 10 | 290,5 s | 48 min |
| E2b | P1 F‑S | 10 | 379 s | 63 min |
| E2c | P0 F‑P | 10 | 291 s | 49 min |
| E2c | P1 F‑P | 10 | 379,5 s | 63 min |
| E2c | P0 F‑S | 10 | 293,5 s | 49 min |
| E2c | P1 F‑S | 10 | 382 s | 64 min |
| E3 | P0 F‑P | 10 | 348 s | 58 min |
| E3 | P1 F‑P | 10 | 437 s | 73 min |
| E4a | P0 F‑P | 5 | 357 s | 30 min |
| **Total** | | **115** | | **≈ 10,8 h** (≈ 11,4 h con una repetición cada 17) |

La campaña corre sin supervisión y se puede reanudar (`run_campana.py`). Los 70 escenarios opcionales (E1b, E2a, E3r y E4b) solo se ejecutan si los obligatorios de los dos entornos están completos antes del 30/12.

## 3. Packet Tracer: ejecuciones por celda

| Escenario | Perfiles | n | Ejecuciones |
|---|---|---|---|
| E0 | — | 3 | 3 |
| E1a | — | 3 | 3 |
| E2b F‑P | P0, P1 | 3 | 6 |
| E2c F‑P | P0, P1 | 3 | 6 |
| E3 F‑P | P0, P1 | 3 | 6 |
| E4a F‑P | P0 | 3 | 3 |
| **Total** | | | **27** |

**Duración (ensayo del 19/12, `data/raw/pt/ensayo-2026-12-19/`).** La fase de medición tardó de 12 a 39 s en las fallas sin pérdidas (E2b y E2c) y unos 4 min en los cortes de unos 31 s (E2b recuperación, E3 y E4a); E0, 28 s por segundo simulado. E3 con P1 (25/12): 4 min 36 s, con el mismo corte de 31,4 s. E1a: el procedimiento todavía no sirve (el búfer se llena en 155 ms; ver el ensayo), así que su duración queda sin medir. Tampoco se midió la ejecución completa (abrir la copia, converger, verificar y aplicar los ajustes de DV‑12): se mide en las primeras ejecuciones de la campaña. Procedimiento de cada ejecución (SPEC §10.3):

1. Abrir una copia del `.pkt` y, en P1, volver a aplicar los temporizadores HSRP (DV‑09).
2. Comprobar RSTP, OSPF y HSRP.
3. Pasar a modo simulación y lanzar la sonda periódica de 10 ms.
4. Exigir 200 ms sin pérdidas, inyectar la falla y avanzar hasta recuperar el servicio.
5. Leer los tiempos del *Event List* y guardar la evidencia.

## 4. Si el tiempo no alcanza

| Orden | Reducción | Efecto |
|---|---|---|
| 1 | No ejecutar los opcionales | Ninguno sobre los objetivos |
| 2 | E2b, E2c y E3 en GNS3 pasan de n = 10 a n = 5 (recorte ya previsto en el SPEC §9.4) | 65 ejecuciones en total, ≈ 5,9 h |
| 3 | En Packet Tracer, completar primero el perfil P0 y después el P1 | Mantiene los cuatro escenarios de la propuesta con las 18 ejecuciones de P0 |

Toda reducción aplicada se declara en el Capítulo II. La máquina no es el límite en GNS3; lo son la aprobación y la campaña de Packet Tracer.

## 5. Decisión que se pide al tutor

El SPEC §9.4 condiciona la campaña a los datos definitivos del Tema 1 (26/12). Se propone **lanzarla en cuanto se aprueben H1 y H2, con la versión 2**, y repetirla solo si cambia la carga de fondo. Repetirla cuesta una noche de máquina; esperar deja menos margen antes del 08/01.

**Límite:** si H1 y H2 no están aprobados el **28/12**, la campaña GNS3 termina el 29/12 y desaparece el margen para procesar los resultados antes del Capítulo IV.
