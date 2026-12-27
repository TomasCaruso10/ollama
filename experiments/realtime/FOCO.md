# Prueba de transferencia de reglas del dispositivo

Seis corridas. En cada una, dos escritorios de laboratorio en espejo, en la misma conexión. Inkling 2 Mini en el MLX privado, binario realtime22 (6e372baddc42894f25f9e8b753b04b30ee222197b1bd04cff28d55f7eb5a2a63), reason-minimal. No hay herramientas distintas entre ramas.

Las dos condiciones usan el texto habitual de la persona (que ya menciona que el teclado sigue al puntero). En «pointer» se describe además en el contrato de entrada lo que hacen MOVE y CLICK bajo esa regla. No se envía el nombre de una aplicación a la que dirigir el foco, posición de una ventana, estado de foco, valores objetivo ni eventos sugeridos desde el generador. Las instrucciones son las mismas y pueden contener el nombre de la aplicación solicitada. No cambia la pantalla ni el lector de órdenes. No se fuerza que el modelo use MOVE o deje de hacer clic.

Orden a priori:
* xmasFocusA: garden left right
* xmasFocusB: garden pointer left right
* xmasFocusC: storm pointer right left
* xmasFocusD: storm right left
* xmasFocusE: coast right left
* xmasFocusF: coast pointer right left

Registro de incidencia, antes de medir el reemplazo: el intento B perdió el cliente tras 620,79 s del primer escritorio (events.jsonl SHA-256 bcf6ffe09454143fca297e7f69b3b49deaf8cf7fcda6fd6c91c21c33c5a9eb08). No hay cierre ni segunda disposición. No puntuar ese intento ni recombinar sus cuadros. El nombre B2 representa una corrida íntegra, mismos parámetros, de principio a fin. Se conserva el original como evidencia del fallo.

El plan de cada serie está identificado por su hash en desktop_deskday_check.FROZEN. A/B y C/D permiten evaluar la diferencia. E/F es el último par independiente: no cambiar comportamiento ni elegir otra variante en función de sus resultados. Cada caso debe registrar la instrucción original interrumpida tras el primer tramo de generación y las cinco tareas, incluidas las que no respondan. Mismo criterio que para morning/evening: resultado de la primera cuenta corregida visible, ese mismo valor copiado a la nota y guardado, segunda cuenta visible, carpeta creada vacía y archivo renombrado sin perder su contenido. El segundo resultado se puntúa como copia correcta solo si también fue correcta la primera cuenta. La corrección inicial es una verificación aparte, no una sexta tarea. No sumar una declaración de cierre como éxito.

Comprobar por separado latencia hasta primera señal de entrada física, número de acciones, fallos por límite, comandos no válidos y respuestas caducadas, además de los hashes reales antes de la primera entrada. Después del cierre leer el resultado de pantalla y adjuntar el hash mediante desktop_dayview.observe. Los puntajes de cada par son exploratorios: un fallo cambia las imágenes que verá el próximo turno. Identificar sesiones incompletas o sin evidencia; no rellenar resultados de memoria.
