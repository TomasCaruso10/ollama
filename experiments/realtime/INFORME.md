# Jarvis Realtime · Motor visual de Ollama sobre MLX

**23 de diciembre de 2026 · M1 Max de 64 GiB y Ubuntu · Inkling 2 Mini local**

[Fork público nativo](https://github.com/TomasCaruso10/ollama) · Rama de trabajo local en Orca: `jarvis-realtime`. El fork remoto no incluye los experimentos.

## Resultado principal

**Se acortó el ciclo de decisión un 43,6 %, sin una mejora apreciable de precisión al responder.** La serie corta de dos imágenes permitió 4.810 decisiones más en el mismo tiempo. La edad de la última observación siguió prácticamente igual. Las dos series llegaron a los objetivos de recepción, duración, mediana de antigüedad y descarte de canceladas. Ninguna alcanzó el 90 % de acierto al publicar.

Son **dos sesiones independientes de dos horas**, no una sesión ininterrumpida de cuatro. Se verificaron por SHA-256 los mismos 72.000 JPEG de origen, en el mismo orden, y los mismos 347 instantes de cambio de pregunta en ambas. En ambos casos se transmitió también la versión reducida de cada cuadro para poder seleccionar una observación final de 96×72. No son 144.000 imágenes distintas ni 10 inferencias por segundo.

| Métrica | Tres iniciales + una nueva | Una referencia + una nueva |
|---|---:|---:|
| Duración verificada | 2 h | 2 h |
| Recepción sostenida | 10 FPS | 10 FPS |
| Cuadros confirmados | 72.000/72.000 | 72.000/72.000 |
| Imágenes de origen distintas en decisiones publicadas | 23.889 | 21.131 |
| Consultas iniciadas | 7.378 | 12.188 |
| Decisiones publicadas | 7.030 | 11.840 |
| Decisiones por segundo | 0,98 | 1,64 |
| Canceladas publicadas | 0/348 | 0/348 |
| Ciclo completo, mediana / p95 | 937 / 1.331 ms | **528 / 916 ms** |
| Edad de la imagen más antigua, mediana | 1.190 ms | 884 ms |
| Edad de la imagen más nueva, mediana / p95 | 274 / 532 ms | **272 / 558 ms** |
| Recuperación tras invertir el sentido, mediana / p95 | 1.016 / 1.900 ms | **823 / 1.523 ms** |
| Giros completos sin respuesta correcta | 7 | 9 |
| Aciertos al publicar, con velocidad no nula | 5.331/6.600 (80,8 %) | 8.889/11.036 (80,5 %) |
| Tiempo correcto si se mantuviera la última respuesta, sobre tiempo móvil | 60,2 % | 66,5 % |
| Mayor intervalo sin decisiones | 10,45 s | 13,94 s |

El 90 % se exigía **al publicar**: no basta con acertar el sentido que tenía la pelota antes. El intervalo correcto estimado al mantener la respuesta aumentó en unos 429 s de dos horas. Se trata de una simulación de pantalla, no de movimiento continuo seguro.

La versión 1+1 utiliza una referencia de 160×120 tomada tres posiciones atrás del búfer, con una antigüedad adicional deliberada de 300 ms, y una imagen de 96×72 posterior al procesamiento de esa referencia. La separación mediana real fue de 600 ms. Se redujo el tiempo mediano de evaluación del prefijo de 618 a 204 ms, pero la etapa final siguió cerca de 203 ms. También cambió la redacción de la pregunta y la revisión del binario. Es una comparación de configuraciones completas, no una medición causal atribuible a un único cambio.

En 1+1 los aciertos fueron 7.791/7.917 (98,4 %) si no hubo giro entre la primera vista y la publicación, pero sólo 1.098/3.119 (35,2 %) cuando lo hubo. Hubo 804 respuestas durante una pausa horizontal, excluidas de la precisión principal. En las 10.244 decisiones con dirección definida tanto al captar la última imagen como al publicar, 1.100 fallaban ya al captar y seguían mal al publicar; 290 eran correctas al captar y quedaron desactualizadas. En la referencia, estos recuentos fueron 677 y 158 sobre 6.080 casos comparables. Por lo tanto, **bajar sólo el tiempo de transporte no resolvería el problema**.

En las dos sesiones se reutilizó todo el prefijo en las 18.870 decisiones publicadas. De las 696 consultas canceladas, 48 llegaron a devolver una respuesta y ninguna se publicó. Eso no garantiza frescura de las demás: en 1+1 hubo un acuse demorado 12,36 s, un pico de 105 paquetes en cola, 90 publicaciones con imagen de más de un segundo y seis de más de dos segundos. La edad máxima en esa serie fue 3,14 s. La cadencia de captura sí se sostuvo: la mayor separación entre dos cuadros consecutivos de origen fue 121 ms.

**¿Alcanza con entregar imágenes recientes?** Al restringir el diagnóstico a publicaciones con dirección definida y una última imagen de menos de 300 ms, 3+1 acertó 3.457/4.175 (82,8 %) y 1+1 acertó 5.815/7.002 (83,0 %). En esta última serie, 1.113 de esos 1.187 errores coincidieron con al menos un giro desde la primera observación. Es un corte descriptivo de los datos, no una estimación de lo que pasaría si se aceleraran todas las consultas, ni un filtro de ejecución.

### Dos demoras distintas

Al revisar las 18.870 publicaciones con `admission.py` separé **recibir una respuesta a partir de una imagen vieja** de **pasar varios segundos sin recibir respuestas**. No son la misma falla. El análisis es posterior a los ensayos y no modifica ninguna salida.

| Sólo publicaciones con última imagen de más de 1 s | 3+1 | 1+1 |
|---|---:|---:|
| Casos sobre todas las publicaciones | 39 / 7.030 | 90 / 11.840 |
| Espera de admisión final superior a 500 ms | 36 / 39 | 80 / 90 |
| Evaluación final superior a 500 ms | 0 / 39 | 0 / 90 |
| Espera de admisión final, mediana | 788 ms | 980 ms |
| Evaluación final, mediana | 205 ms | 210 ms |

En 116 de los 129 casos, la última imagen ya estaba preparada para entrar al planificador y **esperó más de medio segundo antes de comenzar su evaluación**. El contador `queue_us` de `visual_next.go` va desde que se termina de preparar la entrada hasta que el planificador abre la evaluación. Incluye la coordinación del hilo MLX; no prueba que la GPU estuviera ocupada ni identifica por sí solo el motivo de la espera. En el conjunto completo de 1+1, la mediana de esa espera fue de apenas 6,68 ms.

El hueco más largo en 1+1 duró 13,936 s. La respuesta que lo cerró (consulta 577) **sí** usó una imagen reciente: tenía 242 ms. Transcurrieron 2,695 s antes del envío de esa consulta, con una cancelación intermedia. El trabajador en la Mac registró 1,554 s para esa consulta. Los otros 9,687 s quedaron fuera de su temporizador, con una acumulación de hasta 105 paquetes en el emisor. No se pueden adjudicar todos esos segundos a la red ni al procesador con estas mediciones.

**Decisión de ingeniería:** conservar el motor experimental y la separación entre preparar, observar y decidir. No sustituir el chat general ni habilitar acciones sobre documentos reales. El próximo ensayo útil es instrumentar por separado el envío al planificador, el hilo MLX y la limpieza posterior a cada consulta; en paralelo, comprobar si el modelo percibe un cambio de sentido con observaciones recientes que no oculten el giro. La variante 1+1 es mejor para renovar decisiones, no para todas las tareas.

La demo `Ollama-MLX-40s.webm` reproduce los primeros 40 segundos de estas dos series en tiempo real. El rótulo de acierto describe el instante de publicación y se conserva hasta la respuesta siguiente. No se grabó el escritorio personal.

## Qué cambió en el motor

Se trabajó en el fork nativo [TomasCaruso10/ollama](https://github.com/TomasCaruso10/ollama), en el worktree local `jarvis-realtime` de Orca, partiendo de la revisión `924cc286cc592f49c481fa84e15fa60dbc75989e` (v0.40.18). **Las modificaciones experimentales no están publicadas en el fork.**

La idea útil no fue preparar ciegamente todo lo que llega: fue **dejar abierta la decisión hasta recibir una observación nueva**. La primera petición prepara la pregunta y las imágenes iniciales. Se guarda el prefijo exacto sin emitir un token. Al terminar se espera una imagen posterior a la última recibida, se completa el prompt y se evalúa el siguiente token sobre todo el vocabulario. El runner restaura lo que puede; el evaluador mide cuánto reutilizó realmente.

Hay dos memorias distintas:

- **Imágenes:** la misma imagen puede reaprovecharse en otra posición. Se usa un identificador de los bytes y las dimensiones, un límite de 32 entradas y un presupuesto de 32 MiB de tensores lógicos por carga. Esto no limita toda la memoria del proceso. Sólo Inkling optó por ese contrato en esta versión.
- **Prefijo de inferencia:** el orden, los tokens y las imágenes anteriores importan. Se usa el sistema de evaluación de Ollama para conservar el estado del modelo y sus representaciones ocultas. No es una colección desordenada de cuadros.

Las rutas son internas, locales y opcionales. No se modifica el protocolo público de chat. No se ha incorporado una cámara a un decoder convencional que ya está generando: se eligen puntos explícitos de preparación, decisión y sustitución. No hubo entrenamiento, uso de APIs de inferencia de pago, micrófono ni captura del escritorio personal. No se usó otro modelo ni un filtro para corregir errores semánticos.

## Primera sesión sostenida: tres imágenes iniciales y una reciente

Ensayo `sustained96c`: dos horas reales, 10 JPEG/s, una pelota sintética, velocidad horizontal regular, pausa breve en los extremos y cambio de dirección cada tres segundos. Las imágenes iniciales fueron de 160×120; la final, de 96×72. Cada 207 cuadros se alternaron dos formulaciones en inglés de la pregunta de dirección. A la salida se leyó literalmente el primer token. No se ejecutaron acciones.

| Observación | Resultado |
|---|---:|
| Cuadros emitidos, confirmados y verificados | 72.000 / 72.000 |
| Índices distintos en decisiones publicadas | 23.889 |
| Consultas iniciadas | 7.378 |
| Decisiones publicadas | 7.030 (0,98 por segundo) |
| Prefijo completo reutilizado | 7.030 / 7.030 |
| Consultas canceladas | 348 (347 cambios y cierre) |
| Canceladas que aun así devolvieron una respuesta | 17 |
| Canceladas publicadas | **0** |
| Antigüedad de la última imagen, mediana / p95 | **274 / 532 ms** |
| Antigüedad de la primera imagen, mediana / p95 | 1.190 / 1.577 ms |
| Ciclo completo, mediana / p95 | **937 / 1.331 ms** |
| Decisiones con la última imagen de menos de 300 ms | 4.454 / 7.030 |
| Consistencia de los píxeles con las posiciones reconstruidas | 0 discrepancias |

**10 FPS de recepción no son 10 decisiones por segundo.** La edad de la última imagen tampoco es el tiempo desde que se formuló la consulta. Las medianas de evaluación del prefijo y de la etapa final fueron 618 ms y 203 ms respectivamente. La espera mediana por una imagen posterior fue de 75 ms. No se suman medianas para reconstruir un tiempo total.

Durante los doce bloques de diez minutos, la mediana de antigüedad osciló entre 266 y 288 ms. Hubo una demora considerable al principio: máximo de 81 paquetes en la cola emisora, un acuse de 8,82 s y un intervalo de **10,45 s sin nuevas decisiones**. Esos eventos no se quitaron. El p99 de antigüedad fue 866 ms y el máximo, 1,49 s. Que un identificador siga vigente no garantiza información reciente.

### Qué entendió y cuándo

| Comparación | Correctas / evaluables |
|---|---:|
| Sentido instantáneo al captar la última imagen | 5.823 / 6.510 (89,4 %) |
| Sentido al publicar, sin excluir los giros | **5.331 / 6.600 (80,8 %)** |
| Sin giro entre la primera imagen y la publicación | 3.950 / 4.008 (98,6 %) |
| Con al menos un giro en ese intervalo | 1.381 / 2.592 (53,3 %) |
| Giro posterior a la última imagen | 42 / 444 (9,5 %) |
| Movimiento a la derecha al publicar | 2.363 / 3.286 (71,9 %) |
| Movimiento a la izquierda al publicar | 2.968 / 3.314 (89,6 %) |

Los denominadores cambian porque en algunos instantes no hay desplazamiento horizontal. Se excluyeron 430 publicaciones en esa pausa de la métrica principal, no las respuestas erróneas ni las ventanas con cambio de sentido. El modelo emitió 4.114 veces `left` y 2.916 veces `right`.

La recuperación tras un giro llevó una mediana de 1.016 ms (p95: 1.900 ms) desde el primer cuadro que se movía en el sentido nuevo. Siete tramos completos no tuvieron ninguna respuesta correcta. Como diagnóstico adicional, si una aplicación mantuviera la respuesta hasta que llegara otra o cambiara la pregunta, habría acertado durante 4.042 de 6.720 segundos de movimiento, con alguna respuesta visible durante 6.305 segundos. Es una simulación de visualización, no una medición de actuación física.

### Integridad y fallos

Dos intentos anteriores de esta serie quedaron fuera de la comparación. Se desacopló la captura del envío para que una demora de red no frenara el reloj de cámara. El servidor externo descargaba el modelo a los dos minutos de su última consulta de chat: las solicitudes directas al runner no renovaban esa reserva. Se amplió únicamente la reserva efímera del ensayo a 135 minutos y se descargó el modelo al salir.

En un segundo ensayo de transporte local **sin modelo**, de dos horas, se devolvieron a propósito todas las respuestas canceladas. Se confirmaron 72.000 cuadros, 6.261 consultas y 348 respuestas tardías, con cero publicaciones obsoletas. El verificador iniciado dentro del mismo proceso mezcló versiones de la cámara al cierre y falló después de escribir el evento final. Dos verificaciones independientes del registro inalterado coincidieron en todos los campos comunes. Se corrigió la carga de módulos y se reprodujo el cierre automático en corto. Ese control no se suma a las dos horas de inferencia.

## Comparaciones exploratorias

- Con cuatro imágenes juntas y el mismo prompt, la generación normal de un token dio 879 ms de antigüedad mediana (27/43 al publicar); la evaluación greedy de un token, 672 ms (35/50). Ambas recibieron los mismos 400 JPEG en 40 segundos.
- En otros dos pilotos, con 500 cuadros cada uno, preparar tres y tomar el último disponible dio 301 ms y 43/49; esperar una observación posterior a la preparación dio 263 ms y 40/45. La validación de dos horas reemplaza al piloto como referencia de rendimiento sostenido.
- La demo exploratoria anterior, distinta de la comparación final, reconstruye los primeros 40 segundos de `normal10` y `fresh96a` con JPEG verificados y las marcas de tiempo de publicación. Las condiciones cambian en varios aspectos, incluidos el orden de la pregunta, el tamaño del último cuadro y la vía de cálculo. No atribuir toda la mejora a la caché.
- La prueba histórica de 4 Hz y 1.577 ms con el chat habitual no es un control equivalente: también cambian la cadencia, las instrucciones, el formato y el número de tokens que se esperan.

## Cuánto aportó cada modificación

### Caché de imágenes

En la primera prueba exploratoria Ollama eligió uno y cuatro espacios de ejecución según su estimación de memoria, así que se repitió en orden sin/con/con/sin, con el mismo binario, paralelismo 1 en esos procesos y una consulta inicial de calentamiento excluida por corrida. Fueron 18 ventanas por corrida, nueve en los dos sentidos. Las **18 respuestas literales coincidieron en los cuatro recorridos**, incluido el mismo error (17/18).

| Mediana | Sin caché de imagen | Con caché de imagen |
|---|---:|---:|
| Tiempo al primer fragmento visible | 900 ms | 837 ms |
| Evaluación de entrada informada por Ollama | 730 ms | 672 ms |
| Respuesta completa de chat | 1.114 ms | 1.052 ms |

Con caché, en cada recorrido se reutilizaron 60 representaciones y se calcularon 12 sobre 72 solicitudes de imagen. La reducción de tiempo de respuesta fue de unos **62 ms (5,6 %)**. Es una carga con mucha repetición a propósito, no una expectativa para cualquier video. Codificar por adelantado en el mismo dispositivo también puede quitarle tiempo al modelo: no es paralelismo gratuito.

### Incorporar la observación tarde

En la verificación de 12 ventanas, la evaluación de un token coincidió con el primero de la generación ordinaria 12/12 veces. En un control con tres cuadros idénticos se invirtió únicamente el desplazamiento final. Se obtuvieron 12/12 a 160 y a 96 píxeles y 11/12 a 64. Con 96 nuevos ejemplos mezclados, 48/48 a 160 y 48/48 a 96. La última observación sí podía cambiar la salida. Eso no implica que el modelo siempre infiera bien un giro.

### Cómo se eligió la ventana corta

Antes del juego reservado se compararon 13 métodos con 48 secuencias cada uno, más ocho de ellos con una pregunta explícita sobre los últimos dos cuadros (624 + 384 consultas). Se variaron cantidad de vistas y dimensiones. Las duraciones internas del lote no son latencias de video en vivo; algunos prefijos se repetían.

En los nueve pilotos siguientes se usaron 90 s a 10 Hz, con la misma trayectoria, cuatro cambios de pregunta y cierre. En el modo corto se usó una imagen de referencia del búfer y luego una nueva. El retardo de referencia se aplica **hacia atrás en la historia**, no demorando la imagen nueva. Las preguntas se alternan entre dos formulaciones del mismo objetivo. “Reciente” pide el sentido entre los dos últimos cuadros. No se eligieron cuadros en función de la respuesta.

| Registro | Vistas, anchos en píxeles | Pregunta | Separación mediana | Edad final | Ciclo | Al publicar |
|---|---|---|---:|---:|---:|---:|
| pA1 | 160 + 64 | Reciente | 300 ms | 227 ms | 509 ms | 126/166 |
| pA2 | 160 + 96 | Base | 300 ms | 246 ms | 510 ms | 120/157 |
| pA3 | 3×160 + 96 | Base | 900 ms | 247 ms | 915 ms | 70/87 |
| pA4 | 64 + 64 | Base | 200 ms | 225 ms | 395 ms | 116/218 |
| pA5 | 160 + 96 | Reciente | 300 ms | 245 ms | 511 ms | 124/152 |
| pA6 | 160 + 96 | Reciente | 400 ms | 236 ms | 509 ms | 129/160 |
| pA7 | 160 + 96 | Reciente | 500 ms | 243 ms | 510 ms | 135/164 |
| **pA8** | **160 + 96** | **Reciente** | **600 ms** | **240 ms** | **509 ms** | **129/152** |
| pA9 | 160 + 64 | Reciente | 600 ms | 235 ms | 509 ms | 135/165 |

La más rápida (pA4) apenas acertó el 53,2 %. Entre las que cumplieron la meta de edad mediana se eligió pA8 por aciertos al publicar (84,9 %). Se congeló esa elección antes del segundo juego de datos. No se promedian estos pilotos con las sesiones largas ni se tratan como validación independiente.

### Prueba reservada B

En cada pareja de trayectorias las direcciones finales son opuestas y el último JPEG es idéntico. El criterio es el sentido del último desplazamiento real, no el movimiento neto de toda la ventana. Sólo el evaluador de Ubuntu conoce las anotaciones. La Mac recibe imágenes y preguntas, nunca la respuesta correcta. La variante seleccionada se evaluó con las dos vistas nominales separadas por 600 ms. En esta prueba de entradas fijas no se simula el retraso de publicación.

| Variante | Aciertos | Pares con ambos sentidos correctos | Rectas | Giros tempranos | Giros tardíos |
|---|---:|---:|---:|---:|---:|
| 3+1, base | 50/96 | 17/48 | 20/20 | 26/46 | 4/30 |
| 3+1, pregunta reciente | 51/96 | 16/48 | 20/20 | 27/46 | 4/30 |
| 1+1, pregunta reciente | **62/96** | **22/48** | 20/20 | 35/46 | 7/30 |

La mejora en esta batería es real en los registros, pero el mejor resultado en giros tardíos es sólo 7/30. En 14 casos las dos últimas observaciones seleccionadas mostraban la misma posición horizontal aunque entre ellas hubiese movimiento. Una representación más rápida también puede descartar información crucial. El juego está diseñado para revelar esas ambigüedades; no es una muestra representativa de uso cotidiano.

### Control en vivo, giros irregulares

La trayectoria reservada usó velocidades y extremos variables, sin pausas ni cambios de color que anunciaran el giro. Ambos procesos enviaron 1.200 cuadros de origen en dos minutos, con los mismos índices y SHA-256, y no publicaron solicitudes canceladas. No se retocó la variante a partir de estos datos.

| Modo | Aciertos al publicar | Antigüedad mediana | Ciclo mediano | Recuperación mediana |
|---|---:|---:|---:|---:|
| 3+1 | 88/125 (70,4 %) | 240 ms | 921 ms | 1.158 ms |
| 1+1 | 176/225 (78,2 %) | 243 ms | 509 ms | 758 ms |

La edad final casi no cambió. La diferencia fue emitir más decisiones y reducir la antigüedad de la referencia inicial. Aun así, al cruzar giros acertó apenas 27/71 en 1+1. El número de publicaciones varía por método; no son pares de decisiones simultáneas.

## Más de un token y cambio de consigna

El segundo binario acepta, en cada paso, los identificadores exactos emitidos con anterioridad. No recompone texto parcial para volver a tokenizarlo. Devuelve el siguiente token y el mensaje acumulado. Para interrumpir se cambia de solicitud y no se arrastran los IDs anteriores. Este esquema es más controlable, pero reenvía los adjuntos y tiene costo adicional por paso. No es una implementación de generación general optimizada.

En una primera pasada las dos vías llegaron al límite de diez tokens en todos los casos. El cliente confundía terminar el **mensaje** con terminar la **secuencia**. En las 128 comparaciones se encontró el delimitador de mensaje de Inkling. Se implementó su lectura en el cliente según `model/parsers/inkling2.go` y se volvió a ejecutar todo. El control registra el instante del delimitador y drena la respuesta para recoger los contadores. El motor incremental deja de pedir tokens en el límite de mensaje. No se sustituyen comas, verbos, idioma ni color.

### Imágenes reales de la prueba anterior de FreeCAD, sin ejecutar movimientos

Se verificaron los SHA-256 de los MJPEG de dos escenas aisladas. Se construyeron pares con dos instantes de esas grabaciones. En la mitad de los casos el segundo JPEG venía de la escena con las piezas invertidas. La orden escrita en español indicaba subir o bajar la pieza de cierto lado según **la última imagen**. Se pidió una respuesta corta en inglés, acción y color. Hay 64 combinaciones por resolución, no 64 escenas independientes.

| Tamaño y recorrido | Mismo lado | Cambio de lado | Exactas | Mediana hasta el fin del mensaje |
|---|---:|---:|---:|---:|
| 160×120, ordinario | 22/32 | 12/32 | 34/64 | 820 ms |
| 160×120, incremental | 24/32 | 14/32 | 38/64 | 563 ms |
| 320×240, ordinario | 24/32 | 9/32 | 33/64 | 1.030 ms |
| 320×240, incremental | 24/32 | 12/32 | 36/64 | 1.463 ms |

Las 128 comparaciones cerraron el mensaje. Se restauró el prefijo en todos los pasos incrementales; eso **no** garantiza el mismo resultado numérico. Las vías coincidieron literalmente 50/64 a 160 píxeles y 57/64 a 320. La variante incremental acertó el prefijo de acción exacto en 63/64 y 62/64, respectivamente, pero no el color con la misma frecuencia. Se vio una tendencia a responder rojo. No es evidencia para mover piezas de un documento real.

### Sustituciones con un token en vuelo

En cada prueba se dejó salir el primer token de una orden. Una vez enviada la segunda solicitud de token, pero antes de recibirla, se invalidó el turno y se cambió tanto la pregunta como el último JPEG. Se dejó terminar la petición antigua deliberadamente para verificar el descarte. En **24/24** la contestación anterior llegó tarde y **0/24** se publicaron como mensaje. En el flujo de cámara también se cierra la conexión HTTP de la consulta anterior.

El primer contraste dio 16/24 coincidencias con las respuestas obtenidas sin la interrupción, pero los controles usaban recorridos diferentes: uno separaba la preparación de la primera imagen y el otro no. Por eso se hicieron tres corridas nuevas con el mismo orden de casos, las mismas entradas de reemplazo y un solo espacio de ejecución:

- **En serie frente a superpuestas:** coincidieron 24/24 respuestas nuevas y 24/24 conteos iniciales de caché. Se volvió a verificar que las 24 respuestas antiguas llegaron después de invalidarse y no produjeron mensajes. La mediana hasta el cierre del nuevo mensaje fue 555 ms con esta configuración, frente a 983 ms en el primer ensayo de sustitución.
- **Sin orden previa frente a superpuestas:** coincidieron 21/24 respuestas y 17/24 conteos iniciales de caché.
- Estos controles no demuestran independencia total del historial ni igualdad numérica entre todos los recorridos. La coincidencia de texto tampoco demuestra que el modelo eligió la pieza correcta. No se estableció la causa exacta de las diferencias.

### Trabajo interno del modelo

Doce casos de prefijo instrumentado dieron los doce sentidos esperados. En la fase final con JPEG de 160 píxeles, las medianas medidas fueron unos 8 ms de barrera visual, 258 ms de espera de estado y 3 ms de salida del token. Son tiempos de espera del hilo durante la ejecución con barreras, no tiempos exclusivos de kernels de GPU. Los contadores no deben sumarse como si cada mediana procediera del mismo ejemplo. La sesión larga no usa esas barreras.

## Material y verificaciones

- Guía local: `experiments/realtime/README.md`. Criterios previos: `experiments/realtime/PLAN.md`. Las trazas, entradas, compilaciones, paquetes de fuentes y resultados intermedios no se versionan. En el worktree, `build/lab/frozen/` conserva los estados relevantes y la selección anterior al juego B.
- Entorno de compilación en la Mac: `~/orca/builds/ollama/jarvis-realtime/src`, separado de la app instalada. Go obtuvo la versión indicada por el módulo y las dependencias necesarias en su propia caché. La biblioteca MLX existente se usó por enlace local. La única copia de manifiesto utilizada por los servidores de prueba corresponde a Inkling. No se descargaron nuevos pesos.
- Binarios de control, piloto y continuación, respectivamente: `ollama-base` (SHA-256 empieza por `ca9b6fc0d4c6`), `ollama-split` (`af8b9893363d`), `ollama-step` (`95d97638d8b6`). Los servidores experimentales se inician en loopback con puertos efímeros. `caffeinate -i` sólo acompaña a cada proceso.
- Salieron bien 559 pruebas y subpruebas de `mlxrunner` y 56 de `mlxrunner/model/inkling2`, el detector de carreras en las pruebas `TestVisual*`, `go vet` en esos dos paquetes y 38 pruebas de Python con Ruff y formato. Las cuatro últimas corresponden al diagnóstico posterior de admisión en Ubuntu; no cambian los 39 archivos de la instantánea del motor y el laboratorio. No se ejecutó la suite completa de todas las plataformas y modelos de Ollama.
- El fork es público por ser un fork nativo de un repositorio público. No se hizo commit, push, PR ni despliegue. El código experimental está sólo en Orca y en los exports de compilación de la Mac.
