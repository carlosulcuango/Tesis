# Notas del presentador · Defensa de avance

## 1. Evaluación comparada de la convergencia de capa 2 y 3 y la congestión en una red de campus jerárquica

Buenos días. Mi trabajo compara cómo se recupera una red de campus cuando falla algo, medido con dos programas distintos: GNS3, que ejecuta software de red real, y Packet Tracer, el simulador de Cisco que se usa en clases.

## 2. Recorrido

La presentación sigue el orden del documento: contexto, propuesta, método, resultados del piloto y cierre.

## 3. Una red redundante también se corta

Las redes de campus tienen todo duplicado. Cuando algo se rompe, la red busca otro camino, pero durante ese momento los usuarios se quedan sin red. Cuánto dura ese corte depende de RSTP, LACP, OSPF y VRRP actuando a la vez. Nadie lo sabe sin ensayarlo, y no se puede romper la red real de la universidad.

## 4. Por qué modelar la red

Hay cuatro razones para modelar la red en lugar de medirla en vivo: no se puede provocar la falla en producción, no tengo acceso a la gestión de la red real, el tiempo de corte sale de la interacción de temporizadores y no se puede deducir de la configuración, y no se sabe cuándo basta un simulador y cuándo hace falta un emulador. La última es la más importante: Packet Tracer se usa mucho en clases, pero no se sabe si sus tiempos son fieles.

## 5. Ningún trabajo previo cubre los cuatro criterios

Comparé los trabajos más cercanos con los cuatro criterios de la Tabla 1 del Capítulo I: qué convergencia miden, si estudian la congestión, si contrastan técnicas de modelado y si construyen el modelo con datos medidos. Shaikh y Francois miden la convergencia de OSPF, Abd la de capa 2 y Julia el primer salto, pero ninguno estudia la congestión ni compara técnicas. Chertov y Golightly contrastan técnicas, pero no miden convergencia; Chou compara GNS3 y Packet Tracer solo de forma cualitativa. Ninguno reúne los cuatro criterios: este trabajo mide la convergencia de capa 2, capa 3 y primer salto, incluye la congestión, contrasta emulación y simulación, y parametriza el modelo con datos medidos.

## 6. Objetivos

El objetivo general es modelar la misma red en los dos programas, parametrizada con el goodput y el retardo medidos desde el cliente, y comparar cómo converge y cómo se comporta ante congestión. Los cuatro objetivos específicos van en secuencia: diseñar la red, construirla y comprobar que los dos modelos son iguales, provocar las mismas fallas, y comparar. No incluye acceso a la red real, aplicar las recomendaciones, Wi‑Fi, QoS por clase ni IPv6.

## 7. Pila de protocolos en cada entorno

Son protocolos estándar, los mismos en los dos entornos cuando la herramienta lo permite. La única diferencia de fondo: Packet Tracer no tiene VRRP, así que usa HSRP, que hace lo mismo; eso se documenta como divergencia. Cada falla se prueba con dos perfiles de temporizadores: P0, los valores por defecto, y P1, ajustados.

## 8. Arquitectura de referencia: tres capas, dos bloques

Es una arquitectura de referencia, no la red de la universidad. Núcleo con dos routers, distribución con un par principal y respaldo por bloque, y acceso con doble cable. D1A es el principal: raíz del árbol y puerta de enlace activa. Si falla, D2A toma el control. Eso es lo que mido.

## 9. Entorno 1 · GNS3, emulación

Este es el modelo en GNS3. Cada caja es un contenedor que ejecuta el mismo software que usan equipos reales. Cada distribución tiene dos piezas: un router, que hace OSPF y VRRP, y un switch, que hace VLAN, RSTP y LACP.

## 10. Entorno 2 · Packet Tracer, simulación

Este es el mismo diseño en Packet Tracer, con las mismas IP, VLAN y prioridades. Comparé los dos modelos en ocho puntos: raíz del árbol, puertos bloqueados, port-channels, vecinos OSPF, rutas, puerta de enlace, alcance y camino. Coinciden en siete; en el camino, cada uno elige una de dos rutas iguales.

## 11. Fallas y forma de medir

Cada falla se provoca igual en los dos programas: E1a satura el uplink, E2b corta el uplink de acceso, E2c corta un enlace al núcleo, E3 detiene el nodo principal y E4a cambia cuál switch es la raíz. Un computador hace ping al servidor cada 10 ms; si se pierden 400, el corte duró 4 segundos. Cada falla se prueba con temporizadores por defecto (P0) o ajustados (P1), y como F‑P, el enlace cae y el vecino lo nota, o F‑S, el enlace sigue arriba pero no pasa tráfico. Detener un nodo, E3, es silencioso para sus vecinos. En Packet Tracer se mide con el registro de eventos del modo simulación.

## 12. El instrumento funciona

El piloto valida el instrumento, no da los resultados finales. Los 20 nodos se verifican antes y después de cada ejecución. En modo campaña corrí 17 ejecuciones y 16 fueron válidas al primer intento; la única repetición la causó un pico del detector de bucles, que ya usa media móvil de 3 s. La CPU nunca pasó del 77 %, y la captura en la tarjeta física no vio ninguna trama del modelo.

## 13. Tiempo de corte en GNS3

El gráfico usa escala logarítmica porque los tiempos van de milisegundos a decenas de segundos. Morado es P0, temporizadores por defecto; naranja es P1, ajustados. Arriba, las fallas en que el vecino nota la caída, F‑P: el corte dura milisegundos. Abajo, las fallas silenciosas y el nodo detenido: segundos. El caso más llamativo es E2c F‑S: 30,6 s con P0 y 3,4 s con P1. Al restaurar E2b y E3 hay además un segundo corte de unos 2 s. Son datos del piloto con 1 a 3 repeticiones; la campaña definitiva usa n = 10.

## 14. Estado de Packet Tracer y de la congestión

El título habla de convergencia y congestión en dos entornos, así que muestro dónde está cada parte. Packet Tracer está construido y comprobado contra GNS3, con siete de ocho puntos equivalentes, pero sus mediciones aún no se ejecutan. La congestión ya se probó en GNS3: al saturar el uplink de acceso, los dos flujos TCP se quedan sin tráfico útil. Y ya identifiqué una diferencia entre entornos: en una falla silenciosa, Linux puede cerrar el corte por ARP antes que OSPF, cosa que Packet Tracer no hace.

## 15. Del Tema 1 al tráfico del modelo

El tráfico de fondo del modelo sale de lo que midió mi compañero del Tema 1 en la red real: unos 130 Mbit/s de bajada y 90 de subida. Como la computadora no aguanta esa velocidad, la divido entre 1000, lo que mantiene las proporciones, y cada host genera ese tráfico con colas de 100 ms. El modelo ya tiene 4,7 ms de retardo propio, así que no añado retardo y lo declaro como límite. Son datos del piloto de su trabajo, por eso son provisionales.

## 16. Hallazgos preliminares

Tres cosas que ya mostró el piloto. Una: cuando la falla se repara, la red vuelve a cortarse unos 2 segundos, porque el switch principal recupera su papel de raíz; pasó en todas las ejecuciones de E2b y E3. Dos: en una falla silenciosa, Linux deja de usar al vecino cuando falla su ARP, a veces antes que OSPF, y por eso el corte varía entre 4,5 y 32 segundos. Tres: el propio modelo tiene 4,7 ms de retardo, y lo declaro como límite de la técnica.

## 17. Preguntas

—

