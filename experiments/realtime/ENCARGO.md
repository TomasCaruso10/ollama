# Un encargo a partir de una ficha

Hipótesis: conservar imágenes de observaciones anteriores podría ayudar a terminar un trabajo cuando el agente ya alteró el documento que contenía los datos. Contraste exploratorio de paquetes: el historial también cambia el contexto, los tiempos y el coste de procesar imágenes. No atribuir una diferencia únicamente a la memoria.

**Criterio previo**. Entregar el mismo pedido una vez, sin subdividirlo en mensajes posteriores, en cuatro fichas distintas y dos recorridos del mismo modelo. Las cifras y el nombre no figuran en la orden. Las ventanas están abiertas y colocadas antes de empezar, nunca se reorientan para ayudar a completar el encargo. La información sobre el foco del teclado es idéntica en todos los recorridos. El orden de los actos es libre. No hay un intérprete de la consigna ni ejecución guiada por resultados parciales.

- A y B: marea, calculadora izquierda y luego derecha; A sin memoria visual de pasos y B con ella.
- C y D: playa, primero derecha y luego izquierda; C con memoria y D sin ella. La parte más alta de la ficha contiene primero la cuenta en playa y la carpeta en marea.
- Mismo equipo, Inkling en realtime22. Modos reason-minimal y journal2-anchor-minimal. Se descartan pendientes y se vacía la sesión de trabajo entre fichas.
- Hasta 22 propuestas por escritorio, 540 segundos. Los límites, formatos inválidos, errores y silencios no se eliminan. No seleccionar un caso exitoso como resultado del conjunto.
- Se puntúan carpeta correcta y vacía, cálculo visible y confirmado (debe quedar constancia de la expresión de la ficha y su resultado), y nota guardada que contenga solo el número. Se admiten cero o un fin de línea. Éxito conjunto únicamente con las tres partes y sin alterar el archivo guía ni dejar otros objetos en la carpeta. DONE se mide aparte. Una declaración de DONE no basta. Los resultados se leen al terminar. Revisar por separado si la aplicación ya no es visible o si no puede atribuirse el resultado al cálculo indicado.
- Diseño congelado con `desktop_brief.py freeze`: 0075d8cf17dc09ff74419403848da059da1a183ed4850e9f789075cc0a9cb9e1. Los dos archivos de control se ejecutan en Ubuntu, no en el nodo de inferencia.

Repetir según OPERAR.md, con la misma copia aislada y los procesos detenidos entre series:

```sh
python3 -u experiments/realtime/desktop_brief.py run "build/lab/xmas/$TAG" "$U" "$M" "$SERIE" "$MODO"
# Mac: P es el puerto anterior; no exponer Ollama.
caffeinate -i python3 -u experiments/realtime/desktop_node.py "$U" "$P" realtime22 "$TAG" "$MODO"
# Ubuntu tras el cierre. Una lectura por lado, valor confirmado para la operación solicitada o _.
python3 experiments/realtime/desktop_brief_check.py observe "build/lab/xmas/$TAG" "$IZQ" "$DER"
python3 experiments/realtime/desktop_brief_check.py audit "build/lab/xmas/$TAG"
# A–D bajo xmasBriefA .. xmasBriefD.
python3 experiments/realtime/desktop_brief_check.py report build/lab/xmas
```
