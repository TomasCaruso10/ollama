# Jarvis Realtime — de la imagen a una acción interrumpible

Laboratorio local de Tomás · 24–25 de diciembre de 2026 · Ubuntu y MacBook Pro M1 Max de 64 GB · Ollama experimental en Orca, base v0.40.18, rama jarvis-realtime.

## En un minuto

El encargo fue construir el mecanismo que deja entrar información nueva mientras el modelo trabaja y comprobarlo en aplicaciones, no entrenar otro modelo ni programar una solución por tarea. La prueba más fácil de inspeccionar está en **Jarvis-15.html**. En «Reacción», una nota cambia de 6521 a 6527 después de que el modelo dio la tarea por terminada. La cámara no se detuvo. El monitor vuelve a consultarlo a partir de los píxeles; el modelo tiene que elegir el texto y guardarlo. El segundo ejemplo deja ver el mismo cambio sin esa reacción.

- **Acciones breves:** el grupo reservado xmasFieldHold resolvió 5/5 y la repetición final xmasRegress25, 4/5. Cada aplicación ya estaba abierta. La primera serie recibió 2.085 cuadros, 1.106 durante generación. Las consultas usaron 20 cuadros de origen, no 2.085. Esa diferencia entre observar el flujo y razonar sobre cada cuadro es central.
- **Un solo encargo largo:** en xmasContractA–J solo 3/20 intentos terminaron bien en las tres aplicaciones. En «Un solo pedido → Orilla» quedó guardado 583 en lugar de 83 pese a DONE. No sumar grupos distintos como si fueran una prueba única.
- **Freno:** una propuesta anulada antes de empezar no debe generar entradas. Si una acción ya empezó, no se deshace. Al soltar el mouse, Archivos puede completar un arrastre que se quiso interrumpir.
- **Alcance:** texto, no voz; escritorio descartable, no archivos personales. La capa común transmite observaciones, pedidos y retiros; la forma de reutilizar cálculo interno depende de cada motor. No se conectó ninguna API de inferencia paga.

## Qué se construyó

La misma cámara de escritorio y el mismo ejecutor pueden trabajar con distintos motores. El sistema puede retirar una propuesta por una corrección escrita, revisar una entrada visual antes de que termine la generación y entregar observaciones confirmadas a otro modelo. Eso no equivale a reproducir la implementación privada de OpenAI ni a tener un asistente general listo para operar sobre datos personales.

Ubuntu envía una secuencia continua de JPEG del framebuffer aislado, a una cadencia nominal de 10 Hz. El receptor verifica imagen, orden y huella. Durante la generación siguen entrando cuadros. En la ruta nativa del fork la sesión de MLX recibe las observaciones; la inferencia usa cuadros identificados por sus recibos. Que el motor acuse 10 imágenes por segundo **no** significa que ejecute 10 inferencias por segundo. En los adaptadores por petición, el receptor se mantiene activo pero el modelo recibe solamente las vistas elegidas para cada petición.

Cada solicitud hace una propuesta. El actuador de Ubuntu traduce un evento de mouse o teclado, o una espera o fin de tarea. No elige qué hacer, no conoce el resultado esperado y no corrige las respuestas. Escribir una cadena se materializa en pulsaciones, no en pegar desde el portapapeles. Las instrucciones de pantalla no abren herramientas adicionales. Se usaron aplicaciones reales ya abiertas en un escritorio descartable. El montaje crea los documentos y cambia los estímulos. La evaluación, posterior al cierre, puede leer archivos y píxeles, pero no alimenta el siguiente paso del agente.

## Cinco tareas con datos reservados

En xmasFinal, con la selección congelada antes de probar los cinco casos y el binario realtime12 en modo reason, quedaron los cinco estados correctos. Cuatro terminaron con DONE. Se solicitó cambiar una nota a Taller 36 y guardarla, resolver 94 − 38, crear Faro Azul sin romper el archivo existente, renombrar únicamente el archivo a la derecha como cielo.txt y confirmar =28+46 en C3 de Calc. El renombrado produjo el archivo correcto y no llegó al cierre del modelo. Los cinco documentos no incluyen el arranque de aplicaciones. No son cien tareas ni una estimación fiable de competencia general.

Fueron 407,69 segundos activos: 4.077 cuadros confirmados por el motor, 3.053 durante generación, 29 vistas referenciadas, 30 consultas y 23 acciones no triviales. Mediana de 9,90 s desde la vista de origen hasta la acción y 4,05 ms desde la comprobación visual final en Ubuntu. Este último número **no es el tiempo de razonamiento**. La versión de control posterior (xmasSpeed0B, realtime19, reason-minimal) cerró las cinco tareas de desarrollo y una corrección adicional, 3.763 cuadros. Los dos lotes tienen valores distintos.

En una prueba con tres aplicaciones y cinco pedidos sucesivos sin reiniciar el escritorio (xmasDayHold, evening) la orientación con calculadora a la derecha dio cinco estados correctos de cinco y la orientación invertida uno de cinco. La corrección de la primera orden fue efectiva en ambas. La orientación sola no determina la dificultad: en el primer par posterior, xmasFocusA, el resultado se invirtió, cinco a la izquierda y dos a la derecha. Son trayectorias cerradas: cada error modifica lo que el modelo observa después.

## Qué significa interrumpir

Un borrador no autoriza eventos físicos. Un pedido confirmado puede revocarse desde Ubuntu, sin esperar a que la GPU termine. Si ya se pulsaron tres letras no se borran: se registra el fragmento efectivamente entregado. Un fallo de formato no es permiso para adivinar otra orden. Que una respuesta vieja quede descartada en el origen no garantiza que el proveedor ya no use su GPU. Las propuestas válidas pero equivocadas sí pueden mover el mouse o escribir donde no corresponde.

Una revisión de pantalla en la ruta de conversación nativa vuelve a evaluar desde la observación nueva. No se injertan píxeles por la fuerza en medio de una frase ni se transporta la memoria KV de un modelo al otro. La reanudación opcional recupera una observación anterior que sí tuvo recibo del actuador. En otra ruta de bajo nivel se verifica la coincidencia de tokens tentativos; no se usa como evidencia de control autónomo.

## Memoria y cambio de proveedor

Un código apareció, el primer modelo ejecutó WAIT y la fuente cambió a LISTO antes de escribir. En el relevo de ida y vuelta Inkling/MLX → MiniCPM-o 4.5 → Inkling/MLX, con memoria visual se guardaron correctamente 4 de 6 códigos, frente a 0 de 6 sin las imágenes anteriores. Cuatro parejas tuvieron ambas pantallas idénticas byte a byte; las seis coincidieron en el área de referencia. Hubo errores reales de lectura en dos casos. Sin memoria se escribió 1234 y aun así se notificó finalización en las seis sesiones. No hay árbitro que lo reemplace por la respuesta correcta.

En el control de ida, con el adaptador de chat de Inkling y MiniCPM-o, el receptor escribió el código 6/6 con memoria y 0/6 sin ella; en ninguna de esas 12 sesiones quedó guardado correctamente el archivo. Una tecla expresada en un formato que el actuador no entendía no se convirtió en un atajo. Probar dos interfaces del mismo Inkling no equivale a cambiar de modelo. La prueba de dos interfaces dio 12/12 archivos correctos con la observación conservada y 0/12 sin ella.

Con avisos de 100 y 400 ms e intercambio de duración sobre los mismos códigos: 10/10 avisos detectados en cada duración, 6/10 escritos con evidencia y 4/10 guardados en cada una. Cuatro controles vacíos no produjeron acciones. No atribuir una habilidad temporal de 100 ms al modelo: el sistema retuvo el cuadro para que pudiera usarlo más tarde.

Los ensayos de reversión del último recibo provisional se hicieron sobre imágenes grabadas: 12/12 TYPE correctos conservando la entrada confirmada y 0/12 sin ella (agotamiento del límite de generación). Es una prueba del motor sin pulsaciones ni archivos guardados. En la recuperación de prefijos con el mismo lote, los aciertos de caché pasaron de 0 a 9/12 y la mediana de preparación de 7,39 a 3,19 s. El tiempo completo pasó de 12,67 a 12,58 s: una aceleración parcial no se traslada necesariamente a la acción completa.

## Una mesa, tres programas, cinco pedidos

Prueba pareada de transferencia (FOCO.md; xmasFocusA/B2/D/C/E/F). Las tres ventanas ya estaban abiertas en el mismo Xvfb. Cada escritorio recibió una orden corregida tras la primera señal del modelo y cinco objetivos finales: resolver una cuenta, guardar el resultado visto en la nota, hacer otra cuenta, crear una carpeta vacía y renombrar el archivo conservando su contenido. La nota solo puntúa si también era correcto el valor de la primera cuenta. Las intervenciones fueron mensajes del usuario simulado; no se movió el cursor ni se corrigió el foco en nombre de la IA.

En ambas condiciones **el usuario ya decía** que el teclado se dirige a la ventana bajo el puntero. La variante añadió al contrato del dispositivo una distinción operativa: MOVE dirige el teclado sin pulsar y CLICK además presiona y suelta el botón. No se pasaron posiciones ni nombres de las ventanas o elementos. El primer cuadro coincidió byte por byte en los seis pares (tres juegos de datos por dos distribuciones). El protocolo de entrada y las condiciones iniciales se controlaron; los cuadros posteriores dependen de cada gesto.

| Medición | Contrato original | MOVE/CLICK descritos |
|---|---:|---:|
| Resultados correctos, desarrollo | 11/20 | 14/20 |
| Último par, reservado | 3/10 | 7/10 |
| Total | 14/30 | 21/30 |
| Primera cuenta, nota, segunda cuenta, carpeta, renombrado (cada una de 6) | 1, 1, 2, 4, 6 | 4, 4, 2, 6, 5 |
| Declaraciones de fin | 6 | 12 |
| Objetivos sin pulsación | 5 | 2 |
| Mediana a primera entrada, donde la hubo | 20,77 s | 18,70 s |
| Consultas / límites de generación alcanzados | 116 / 20 | 145 / 17 |
| Cuadros recibidos | 26.894 | 26.958 |
| Propuestas retiradas / ejecutadas tras retiro | 10 / 0 | 16 / 0 |

Los doce cambios de consigna iniciales quedaron verificados. Una caída de conexión en B no completó el par: el intento se conserva por separado y B2 es la repetición. En D la calculadora quedó en 8, se guardó fielmente 8 en la nota y se declaró terminada esa copia pese a que se necesitaba 47. En C se generó rocio.txt.txt en vez de rocio.txt. En B2 apareció un archivo de bloqueo adicional junto al nombre correcto: el criterio de renombrado verificó nombre y contenido, no limpieza total del directorio. Las tres comparaciones favorecieron la descripción del dispositivo, sin que eso permita extrapolar el 70 % a aplicaciones o pedidos arbitrarios.

## Control de datos que no figuran en el pedido

El control CAMPO.md repite las mismas cinco familias con nuevos datos y cambió el orden visual de los campos. Hubo dos grupos de desarrollo y una reserva. Solo se usan entradas de escritorio. Con la misma compilación realtime22:

| Variante | Estados correctos | Límites de generación | Consultas | Segunda entrada o posterior con acierto de prefijo¹ | Mediana por respuesta completa² |
|---|---:|---:|---:|---:|---:|
| Esfuerzo mínimo, sin historial de imágenes | 9/10 | 0 | 53 | 0/43 | 12,89 s |
| Primera y última observación confirmadas | 10/10 | 0 | 55 | 34/44 | 7,54 s |
| Esfuerzo bajo, sin historial de imágenes | 9/10 | 3 | 54 | 0/41 | 12,70 s |

¹ Fracción del conjunto de respuestas completas con tokens de entrada reutilizados, incluidas las primeras consultas en el denominador. ² Tiempo del motor hasta cierre natural, no por tarea; no cuenta propuestas retiradas ni generaciones que alcanzaron el límite. En el último modo, al incluir límites la mediana del motor sube a 13,76 s. No todas las primeras pantallas fueron idénticas píxel a píxel; la posición del cursor de texto y el instante de inicio también variaron. Los ensayos con historial generaron menos tokens y tomaron otras decisiones. No interpretar las diferencias como tiempo ahorrado exclusivamente por la caché.

El selector quedó vinculado a los seis registros antes de abrir el grupo grove. La reserva **xmasFieldHold** terminó con cinco de cinco estados correctos y cinco cierres del modelo, en 208,5 s activos:

1. De una nota con tres números extrajo y guardó solo el remito 2956.
2. Movió muelle.txt a Entrada con un arrastre. orilla.txt y ambos contenidos quedaron intactos.
3. Con la nota a la izquierda, ingresó 19*6= en la calculadora y obtuvo 114.
4. La nota mostraba Sur antes que Norte. Puso 42 en B2 y 83 en B3, ambos confirmados.
5. Reemplazó PENDIENTE por Costa, conservó el resto de la línea y guardó la nota de la derecha.

El motor recibió 2.085 cuadros, 1.106 mientras generaba, y se referenciaron 20 observaciones. Fueron 25 consultas, 6 revisiones visuales con retiro, 0 acciones de propuestas retiradas, 14 operaciones distintas de WAIT y DONE, y 57 eventos físicos. Medianas: 13,20 s desde la orden hasta la primera pulsación o gesto, 9,60 s desde la vista de origen hasta el comienzo del gesto y 4,50 ms desde el chequeo visual final en Ubuntu. **Es un flujo continuo, no una respuesta instantánea.** La estabilidad del último cuadro no demuestra que sea la ventana esperada. El visor Jarvis-cinco-tareas.html agrega ambos errores de desarrollo: B3 quedó en edición pese a DONE y en otro caso el archivo conservó PENDIENTE pese a que se escribió Oeste en pantalla.

## Detectar un cambio mínimo sin otro intérprete

Con un monitor optativo de forma y contraste, cuando el recuento de píxeles no alcanza el umbral ordinario, se comprueba si la diferencia fuerte abarca dos dimensiones en vez de una línea fina como un cursor. No se reconoce el dígito, no se recorta una zona para el modelo y no se cambia la decisión. Un disparo en actividad retira la inferencia y permite otra; en reposo puede reactivar una consigna persistente que el usuario ya autorizó. No habilita acciones por sí solo.

Se registraron 32 casos reales en Xvfb (DETALLE.md). En cada condición fueron ocho cambios al aparecer la primera señal de generación, cuatro con el modelo en reposo tras DONE y cuatro intercambios por la misma cifra. El área de referencia antes y después coincidió en los 16 pares, la pantalla completa en 12. En todos los casos las notas fuente quedaron intactas.

| Medición | Monitor original | Monitor de detalle |
|---|---:|---:|
| Señal temprana durante generación | 0/8 | 6/8 |
| Señal temprana estando en reposo | 0/4 | 4/4 |
| Nuevo valor guardado, durante generación | 7/8 | 8/8 |
| Nuevo valor guardado, en reposo | 0/4 | 4/4 |
| Alarmas tempranas en intercambios sin cambio | 0/4 | 0/4 |
| Acción procedente de una propuesta retirada | 0 | 0 |

Resultado final: 7/12 frente a 12/12. El monitor detectó a tiempo **10 de los 12 cambios**, no 12. En dos casos el siguiente turno del propio modelo alcanzó a ver una imagen nueva. Las detecciones tempranas en actividad tuvieron una mediana de 13,0 ms y en reposo 203,6 ms desde la primera captura con el cambio. La orden de tecleo del nuevo código llegó a los 17,51 s y 42,85 s de mediana respectivamente, sin incluir el posterior guardado. El monitor puede generar más consultas por ruido, foco o animaciones. Estos pocos controles no lo descartan. El visor Jarvis-cambio-visual.html sirve para distinguir el disparo, el gesto y el estado final.

## Dónde se va el tiempo

En la mesa de tres ventanas, de 261 pedidos, 26 se cancelaron y no se les asigna coste cero: no hay contadores completos. En los otros 235, se acumularon 4.925,92 s del reloj del motor, de los cuales 899,19 s de preparación y 3.993,41 s de generación. De ellos, 1.218,33 s correspondieron a 37 consultas que llegaron al tope de 512 tokens. Las medianas del grupo medido fueron 3,84 s de preparación, 16,13 s de generación y 20,15 s de tiempo total. No son tiempos de GPU aislados; el reloj también puede incluir sincronizaciones y espera. Los costes se reproducen con desktop_costs.py y los seis directorios del control de foco.

### Reutilización de contexto: control sin escritorio activo

En REUSO.md se congelaron diez pares de imágenes y acciones de referencia. Se reprodujeron en dos órdenes, con y sin la marca de corte de contexto en el mismo ejecutable. Son 20 comparaciones pero solo diez casos distintos. La segunda imagen estaba fijada: la propuesta del primer turno era la misma en cada par de recorridos, no generaba la segunda imagen. Se comparan respuestas, no aciertos de escritorio.

- Sin corte no se reutilizaron posiciones de la consulta previa (0/20). Con corte se reutilizaron en 20/20, mediana 613 posiciones, hasta cuatro antes del final de la entrada previa. Es coherente con prefillSnapshotOffsets de mlxrunner/pipeline.go. No significa que evitáramos todo el procesamiento de la imagen que acababa de llegar.
- Preparar la segunda entrada llevó una mediana de 3,60 s frente a 1,98 s. Responder por completo, 7,34 s frente a 6,04 s. La mediana de las diferencias **por par** fue 1,67 s para la entrada y 1,06 s para el tiempo total. En los 14 pares con idéntica respuesta literal, el ahorro mediano total fue 1,01 s.
- Hubo seis diferencias de salida: cuatro de coordenadas y dos de operación (una combinación de teclas frente a doble clic). No se corrigen ni se supone equivalencia entre los gestos. No es evidencia de que el corte garantice neutralidad numérica o semántica. Fuentes: xmasBoundA…D y boundary-compare.json.

La versión de ensayo también vigila el cierre del cliente. Al perderlo, termina la sesión sin dejar publicada otra entrada. Se verificó el cierre de procesos en Ubuntu y en la copia de laboratorio de la Mac (xmasGuardianDrop1). No se modificó la instalación normal de Ollama.

## Un solo pedido, tres aplicaciones

Este ensayo es deliberadamente más exigente que pedir cinco cosas por separado. Con las tres aplicaciones abiertas se pidió crear en Archivos una carpeta cuyo nombre estaba en una nota, resolver una cuenta de esa nota en la calculadora y reemplazar el contenido de la nota por el resultado, conservando el archivo existente. Ni el nombre ni los operandos figuraban en el pedido. No se dividió la tarea ni se aclaró de nuevo. La calculadora estaba a la izquierda o a la derecha. Hubo cuatro fichas por dos recorridos: una vista o memoria anclada de hasta dos vistas previas, sobre la misma M1 Max. Identificadores, criterios y procedimiento: ENCARGO.md y ENCARGO_LIMITE.md.

Comparamos el cierre nativo con un límite experimental de 256 tokens en el tramo interno que puede dar paso a la respuesta. El presupuesto total siguió siendo de 512 tokens por propuesta. Se conservan también los errores de formato y las propuestas equivocadas. Los ocho pares comenzaron con JPEG idéntico. Los cuadros posteriores dependen de lo que envía el propio modelo.

| Sobre ocho escritorios por condición | Base A–D | Límite E–H |
|---|---:|---:|
| Encargos completos | 0 | 0 |
| Carpeta correcta y vacía | 3 | 0 |
| Cuenta confirmada y visible / nota correcta guardada | 0 / 0 | 0 / 0 |
| Archivo guía intacto | 8 | 8 |
| Propuestas que agotaron la generación | 7 | 0 |
| Gestos ejecutados / propuestas solicitadas | 28 / 39 | 143 / 183 |
| Cuadros recibidos | 5.469 | 25.029 |
| Tiempo activo acumulado | 546,88 s | 2.502,96 s |

Con límite hubo dos salidas de formato inválido y seis cierres por presupuesto de pasos. El modelo a veces abrió otras ventanas dentro del invitado. En una sesión terminó escribiendo Cerro en la propia ficha y la calculadora quedó en 96, no en el resultado pedido. No se puntuó como tarea resuelta. La eliminación de un síntoma técnico **no** mejoró el resultado.

desktop_repeats.py detectó el mismo gesto consecutivo en 1 de 22 pares físicos de la base frente a 35 de 135 con límite. En estos últimos 35 hubo 9 JPEG idénticos y 11 pares por debajo del umbral global de cambio, incluidos esos 9. No implica que las acciones fueran erróneas: una segunda pulsación puede estar justificada. La medición no interviene en la ejecución.

## Qué parte de la referencia pública se reproduce

[OpenAI, Meet Skydive](https://openai.com/index/meet-skydive/) describe una transmisión de pantalla y audio, el movimiento del cursor, clics, escritura, navegación, interrupciones, dibujos y anotaciones. No enumera todas las herramientas internas ni afirma que se reduzcan a esos dos periféricos. En Jarvis elegimos una restricción experimental propia: clic, doble clic, clic derecho, movimiento, arrastre, rueda, tecla o combinación y escritura literal con el teclado. Esperar y declarar fin no envían pulsaciones. No hubo macOS personal bajo control del agente: la Mac se usó para inferir sobre el escritorio virtual de Ubuntu.

[Inkling 2 Mini](https://thinkingmachines.ai/model-card/inkling-2-mini/) trabaja aquí con texto e imágenes, sin audio. La interfaz de borradores admite reemplazar la transcripción antes de confirmar una orden; no se conectó Airstick. Para voz nativa hay una referencia de pesos abiertos que ya se ejecutó en esta computadora en el sprint anterior: [MiniCPM-o 4.5](https://huggingface.co/openbmb/MiniCPM-o-4_5) con [llama.cpp-omni](https://github.com/tc-mb/llama.cpp-omni). En los relevos de este sprint se usó solo texto e imagen por turnos. La revisión AV_CANDIDATOS.md distingue las rutas locales verificadas de demos de terceros, anuncios y APIs. No se verificó otro modelo local que reúna esas modalidades, capacidad de actuación general y la misma interfaz de MLX. La compatibilidad de un proveedor externo con mensajes e imágenes no da acceso a sus estados internos de inferencia.

## Interrupciones y anticipación: tres mediciones distintas

**1. Antes de Enter.** xmasEditBase y xmasEditEarly: 20 casos cada uno, cinco tareas con cuatro formas de edición simulada. La primera condición esperaba la confirmación; la otra podía iniciar trabajo tentativo sin publicar una acción. Tiempo mediano desde Enter hasta la primera pulsación, no hasta finalizar la tarea:

| Texto al confirmar | Sin anticipar | Anticipando | Salidas literales idénticas |
|---|---:|---:|---:|
| Borrador igual durante 1,70 s | 2.453 ms | 1.047 ms | 4/5 |
| Borrador igual durante 4,50 s | 2.259 ms | 155 ms | 3/5 |
| Corrigieron el último carácter al confirmar | 2.350 ms | 2.456 ms | 3/5 |
| Retirado sin confirmar | 0 gestos | 0 gestos | 5/5 sin salida |

Se aprovecharon 8 de los 10 borradores idénticos. Se descartaron los cinco corregidos y los cinco retirados. Las diferencias observadas entre los gestos de ambas rutas fueron coordenadas de clic, no se presumen equivalentes. No hubo acciones antes de confirmar. Los 155 ms no son el tiempo que tardó la inferencia: el usuario simulado ya había esperado 4,50 segundos.

**2. Pantalla durante la propuesta.** En ventanas reales, al sustituir el dato visible después de tres pasos de la generación, xmasLateOn escribió el dato nuevo en 6 de 8 casos de cambio frente a 0 de 8 con el control xmasLateOff. En cuatro casos sin cambio ambos lograron 2/4. Esta prueba puntúa el dato escrito tras el cambio; no evalúa el guardado ni representa una interrupción por parte del usuario. Con una revisión más temprana, xmasNative1 emitió la entrada correcta en 4/4 casos de cambio y 2/2 controles.

En xmasLateOn, la primera pulsación fue posterior al registro del primer cuadro tras la señal de avance en 10/12 casos. Al exigir una comprobación posterior de la pantalla (xmasGate3), fue posterior en 12/12: hubo revisión en 8/8 cambios y 0/4 controles. En los cambios la mediana desde la señal de avance hasta la primera pulsación fue de 2,50 s. El texto todavía falló en dos de los ocho cambios: 626 por 2626 y 8029 por 3029. Ambos fallos se repitieron con las mismas cifras en controles estáticos. En una segunda tanda con otras cifras (xmasGateFresh) escribió bien 8/8 cambios y 4/4 controles. La comparación mide el orden de los eventos y lo escrito, no un efecto causal aislado ni una garantía de reconocimiento. Se utilizó desktop_shuffle.py con dos editores aislados, activación tras el tercer paso y una sola acción; no se verificó el guardado en ese ensayo.

**3. Autorización local.** Ante una intervención del operador, el sistema no tiene que esperar la reevaluación de un modelo. Puede negar la siguiente pulsación sin borrar la anterior. Es una propiedad de la entrada local, no una reducción de los segundos de inferencia.

## Ajustar el esfuerzo no deja un ganador

El binario realtime23 habilita en el recorrido privado del fork niveles intermedios del campo de esfuerzo de Inkling. No se instaló otro modelo. Son etiquetas numéricas de su plantilla, no porcentajes de tiempo ni equivalencias de inteligencia. No se restringe qué acción o coordenadas puede proponer. ESFUERZO.md y desktop_effort_check.py fijan los cinco modos, el desempate y las comprobaciones de resultados antes de haberse abierto los casos nuevos.

En cada serie se usaron cinco tareas y una sexta con una sustitución escrita al comenzar la generación: nota, cálculo, carpeta, renombrado, hoja de cálculo y cambio del texto de destino. El tiempo activo acumulado incluye lo que costaron los fallos. «Cierre» significa que la respuesta terminó con DONE, no que se confíe en el contenido.

| Esfuerzo de desarrollo | Estados correctos | Cierres | Tiempo activo |
|---|---:|---:|---:|
| 0,05 | 6/6 | 6 | 363,3 s |
| 0,10 (referencia mínima no nula) | 6/6 | 6 | 323,3 s |
| 0,02 | 5/6 | 5 | 489,2 s |
| 0,08 | 6/6 | 6 | 373,0 s |
| Sin razonamiento | 4/6 | 2 | 191,8 s |

La opción sin razonamiento repitió el 1 en la calculadora y produjo sol.txt.txt al renombrar. La selección de un nivel alternativo a la referencia favoreció 0,05 frente a las otras tres alternativas. No fue más rápido que la referencia.

Nuevos casos: xmasEffortF/G (bosque) y H/I (sierra). F e I con 0,05, G y H con 0,10. En total se recibieron 13.215 cuadros, 8.980 durante procesamiento. Hubo ocho retiros entre cambios visuales y cambios de orden. No sumar dos veces los cambios de instrucción a esos retiros.

- 0,05: 11/12 estados correctos, 10 cierres, 666,58 s activos. En I calculó 65 + 27 = 92, volvió a presionar igual y acabó con 119 como último resultado antes de limpiar la entrada. El 92 seguía en el historial, pero no se cuenta el momento más favorable. La hoja sí quedó confirmada con 60 en C2 aunque no llegó su aviso de cierre.
- 0,10: 11/12 estados correctos, 11 cierres, 655,17 s. En G dejó el 86 inicial sin terminar la resta.
- Los cuatro cambios escritos de la reserva dieron el estado correcto. No hay evidencia de que 0,05 mejore el conjunto ni base para cambiar el ajuste habitual de Ollama.

## Recuperar la iniciativa con el puntero

En el panel exterior, la opción --pointer-pause retira la orden al mover el mouse sobre la vista de la prueba. No registra el mouse del usuario en otras aplicaciones, no comunica su posición al agente ni envía el movimiento a la aplicación de destino. La entrada sigue cerrada hasta una nueva confirmación. Solo se usaron movimientos sintéticos en un segundo Xvfb. No es una toma de control completa del escritorio personal.

En el grupo xmasPointerA…F hubo dos ensayos al solicitar inferencia, dos en la primera señal del motor y dos durante el tecleo. Se mantuvo una sesión por ensayo. El retiro funcionó 6/6 y entraron de 37 a 38 cuadros durante cada pausa. Ningún evento de pulsación anterior comenzó tras la revocación. La mediana de 0,36 ms se midió desde la petición sintética local de movimiento a X11 hasta el registro de la revocación en Ubuntu. No es la latencia de una mano, del refresco visual, de la Mac ni del cierre del trabajo de GPU. En un control de laboratorio sin modelo sí salió una tecla tras solicitar el movimiento y antes del retiro, intervalo de 10,26 ms.

En los dos ensayos que interrumpieron texto ya habían salido siete caracteres. No se borraron. En A, tras la nueva consigna el modelo escribió sin reemplazar correctamente lo anterior, seleccionó el texto demasiado tarde y el archivo siguió diciendo Borrador. En F sí se guardó Lago 41. En el conjunto, la nueva nota quedó guardada en 5/6. El experimento no convierte siete caracteres enviados en siete acciones canceladas.

Se repitieron aparte los dos cortes durante la escritura, con recibos independientes del PNG del panel y el identificador del cuadro X11 original. El PNG no conserva el byte de relleno de X11. La primera toma A carecía de huellas del PNG y el exportador la rechazó. Los tiempos y las acciones se miden con registros independientes de esas imágenes.

Jarvis-freno.webm: dos fragmentos a 1×, cada uno desde 4 s antes del gesto simulado hasta 8 s después. En xmasPointerA2 ya habían salido 11 caracteres. La última pulsación ocurrió **5,14 ms después de pedir el gesto**, pero antes de que entrara el retiro a los 17,85 ms. En xmasPointerF2 habían salido 8 y el retiro llegó en 0,33 ms. Ninguna tecla salió después del retiro. Los dos archivos terminaron en Lago 41. La leyenda final de los fragmentos es el resultado de la lectura del archivo al cerrar, no una predicción en vivo ni una afirmación de que ya estuviera guardado en el segundo 8. Son dos repeticiones adicionales y no sustituyen el fallo de A.

## Una instrucción, tres aplicaciones: segunda comparación

Se mantuvo el pedido de ENCARGO.md: leer en el editor una ficha con el nombre de carpeta y una cuenta, crear la carpeta, resolver la cuenta en la calculadora y dejar solo el resultado en el archivo, conservando la guía. **Ninguno de esos datos estaba en la orden.** En CONTRATO.md se cambió la descripción de la interfaz del dispositivo. No hay un plan de subtareas en el controlador. La IA solo recibe píxeles y su conversación pública, y puede fallar en cualquier paso. En la mesa X11 de prueba el foco sigue al puntero; la disposición se prepara antes de comenzar y no se recoloca ningún foco a pedido del agente.

Los 20 encargos de xmasContractA–J usaron ocho fichas distintas. No son 20 tareas independientes: algunas se intentaron en variantes distintas. Todos los primeros JPEG de una misma ficha coincidieron en las configuraciones comparadas. Los cuadros posteriores dependen de las acciones. Se verificó la huella del diseño 8c3a042d7333707e8c85647f284a79a66201deefba74a4c48fb5a8163866a325 antes y después. Mientras corrían se prepararon otras opciones de observación y montaje en Ubuntu, desactivadas en este protocolo. Se preservó la compilación realtime23 durante las pruebas.

| Grupo de cuatro encargos | Carpeta correcta | Cuenta correcta | Nota correcta | Todo | DONE |
|---|---:|---:|---:|---:|---:|
| A, D · descripción de formato, memoria visual | 1 | 1 | 1 | 1 | 1 |
| B, C · descripción del dispositivo, memoria visual | 3 | 1 | 1 | 1 | 1 |
| E, F · dispositivo sin memoria visual, otro esfuerzo | 1 | 0 | 0 | 0 | 0 |
| G, J · reserva, dispositivo y memoria visual | 3 | 1 | 1 | 1 | 2 |
| H, I · reserva, dispositivo sin memoria visual y otro esfuerzo | 2 | 0 | 0 | 0 | 0 |

Resultado: **3/20 completos** en 2.753,90 s de tiempo activo acumulado. 199 propuestas solicitadas, 169 acciones del dispositivo, 27.428 cuadros enviados, 16.770 acuses durante generación y 0 acciones de propuestas retiradas. Los 20 originales guia.txt quedaron intactos. Hubo 11 finales por generación inconclusa, 3 propuestas no válidas, 2 límites de pasos y 4 declaraciones de fin. No atribuir las diferencias a la memoria por sí sola: en dos grupos también cambió el nivel de esfuerzo. Solo se puntuó una cuenta si la operación completa estaba confirmada en el historial visible. La lectura se registró por separado y queda ligada a las huellas de las pantallas y el registro.

- Puma se completó en A y B, en 156,38 s y 157,09 s. El intento A usó 16 acciones físicas de alto nivel: creó Puma, hizo 67 + 25 y guardó 92 en el archivo. El visor Jarvis-encargo.html y el video Jarvis-una-orden.webm muestran A completo, incluyendo el fallo siguiente con Lima. En B, Lima fue enviado seis veces por teclado; no apareció como carpeta.
- Lago se completó en J en 212,29 s. Conjunto reservado de la comparación: se abrieron cuatro fichas nuevas, cada una con y sin memoria. Entre esos ocho intentos hubo **un encargo completo**.
- En Orilla, G, el agente pulsó el botón 5 en (537, 470). La imagen referenciada por la siguiente consulta ya tenía un 5. Al emitir TYPE 54+29= introdujo 554+29. La calculadora hizo bien esa operación, el modelo copió 583 y terminó con DONE. La ficha original requería 54+29, es decir, 83. **No fue una demora en recibir el último cuadro**. No se infiere qué parte de esa imagen interpretó. Jarvis-reserva.html permite ver el cuadro y la acción, junto a las otras tres pruebas G y J.

Un resultado completo con una orden es una demostración de posibilidad. El 3/20, las dos configuraciones y los errores impiden presentarlo como una tasa general o como control fiable de datos reales.

## Transferencia a otros dos programas

Se usaron ocho tareas, una instrucción por documento, con la misma interfaz de mouse y teclado, el mismo binario realtime23 y el mismo modo journal2-anchor-minimal para ambos programas. Papers y File Roller estaban instalados; no había adaptadores de aplicación. Se dejó la aplicación correspondiente abierta en cada prueba. El documento era sintético y solo el evaluador y el montaje manejaron archivos directamente. La evaluación se hizo al terminar: en PDF se leyó el panel principal (no las miniaturas) y en ZIP se comprobó el contenido exacto del directorio y de los archivos. Véase DOCUMENTOS.md.

| Programa | Resultado correcto | DONE | Gestos | Consultas | Cuadros durante inferencia / enviados | Duración acumulada |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Papers | 4/4 | 4/4 | 14 | 18 | 921/1.741 | 174,03 s |
| File Roller | 3/4 | 1/4 | 29 | 36 | 2.104/3.784 | 378,38 s |

- Lunas 15441, Cielo 11810, Ceibo 15466 y Plaza 12871 quedaron legibles. Se preservaron los cuatro PDF.
- remito.txt, tinto.txt y sobre.txt se extrajeron solos y con los bytes pedidos; caja.txt no. Los cuatro ZIP y las cuatro guías quedaron intactos.
- En tinto.txt y sobre.txt el JPEG de la consulta 6 y 10, respectivamente, ya mostraba la confirmación de extracción. Tras ver esa imagen el modelo hizo más clics; los ensayos cerraron como unfinished y budget. El resultado en disco es correcto, no el cierre. No se ha inferido de un diálogo cuándo exactamente se escribieron los bytes.

El visor **Jarvis-documentos** contiene las ocho grabaciones (5.525 cuadros, 312 JPEG distintos). Los botones de las dos extracciones sin cierre llevan a las imágenes con el mensaje de éxito. Dos aplicaciones más en un montaje controlado no equivalen a uso general del escritorio ni validan apertura, búsqueda en un disco distinto o selección de destino libre.

## Una cifra cambia mientras la ventana se mueve

Se repitieron ocho casos por configuración: seis cambios de una cifra y dos controles iguales. No son códigos nuevos. La ventana de referencia alternó entre dos posiciones cada medio segundo nominal; la edición se produjo cerca de los 4,30 s de captura, entre movimientos. La pauta se había comprobado en el programa real sin IA. Código, criterios y límites en MOVIMIENTO.md.

En las ocho parejas las dos imágenes del área de la referencia coincidieron entre configuraciones. En siete también coincidieron los pares de imágenes de pantalla completa. La señal de un dígito afectó entre 20 y 36 píxeles por encima del umbral de contraste. El comparador base atiende desde 72 píxeles en esta resolución.

- xmasMotionA y D, fases por igualdad exacta: no hubo detecciones específicas entre los cuadros 44 y 45 (0/6), antes del siguiente movimiento de la ventana.
- xmasMotionB y C, mismas fases más contraste de forma: **4/6** en ese intervalo, cuatro en el propio cuadro del cambio. No hubo detecciones en los dos controles iguales de cada modo.
- En ambos modos acabaron bien cinco de los seis cambios y los dos controles. La mejora temprana no aumentó el número de archivos correctos. En ambas condiciones los dos gestos basados en consultas anteriores al cuadro 44 correspondían a los controles en que no cambió la cifra. Cero acciones de solicitudes retiradas.
- En sol/motion02, que falló en ambos, el modelo hizo un clic y un arrastre. En C agotó la generación y en D envió además CTRL+C y CTRL+V sin conseguir el archivo correcto antes del retiro a los 130 s. No se interpretó ese intento como equivalente a leer o guardar el código.

Se observó otra fuente de gasto: durante el parpadeo del cursor quedaron múltiples JPEG distintos para una misma posición de la ventana. En una muestra de xmasMotionB/motion00 las diferencias al interior de la fase ocuparon de 0 a 19 píxeles sobre el umbral. La prueba siguiente distingue detección de novedades de trabajo descartado.

## Mantener la ficha y cambiar la posición de las ventanas

ESPEJO.md identifica las parejas xmasContractA–D y xmasMirrorA–D: dos modos por dos fichas y dos diseños, ocho pares en total. La operación, el texto, el primer programa visible y el orden de presentación de las fichas se mantuvieron. Los paneles se trasladaron sin voltear su contenido. En las imágenes iniciales alineadas, calculadora y editor no tuvieron diferencias de 42 niveles o más. En Archivos sí hubo 232 píxeles distintos por pareja.

- Original: 2/8 encargos completos, 4/8 carpetas, 103 gestos, 116 consultas, 14.526 cuadros, 1.463,71 s.
- Invertido: 2/8 completos, 3/8 carpetas, 93 gestos, 108 consultas, 13.592 cuadros, 1.359,16 s. Las dos cuentas confirmadas fueron 84 − 19 = 65 y 67 + 25 = 92; los originales se conservaron. Otras cinco sesiones no completaron la generación y una emitió una propuesta inválida.
- Al agrupar por posición de la calculadora, 3/8 a la izquierda y 1/8 a la derecha. No concluir una preferencia espacial: con el formato A, Puma pasó de éxito a fallo y Lima de fallo a éxito. En B se completó Puma a ambos lados. Los otros cinco pares fallaron en ambas disposiciones. Solo cuatro fichas distintas y un intento por combinación. La mitad original ya está contada en la tabla de 20; no sumarla por duplicado.

## Reutilizar las fases durante el parpadeo del cursor

**Problema.** Un pequeño parpadeo puede cambiar la huella de un JPEG completo. Eso interrumpía repetidamente la inferencia cuando una ventana continuaba su movimiento. En `stripe` Ubuntu compara cada fase contra prototipos fijos de la misma consulta; no recorta la imagen, no usa OCR y no cambia los cuadros enviados. Acepta ruido por debajo del umbral y diferencias de hasta 22 píxeles limitadas a una línea de hasta 2 × 22. Una edición significativa que entre en esa franja también podría confundirse. El criterio es experimental, no una barrera de seguridad (FASES.md).

Se incluyeron todas las parejas, con el mismo estímulo en el área de referencia para 8/8 y en el par de JPEG completos que rodeaban la sustitución para 6/8. La condición B y C corresponde a las ocho sesiones con detalle de la sección anterior. E y F son ejecuciones nuevas, no una aceleración de las mismas grabaciones. Hubo dos controles sin señal por configuración.

| Métrica en ocho sesiones | Comparación de fases por huella | Con tolerancia a trazos |
|---|---:|---:|
| Consultas solicitadas | 579 | 198 |
| Retiros por revisión de pantalla | 549 | 165 |
| Duración activa | 797,40 s | 663,09 s |
| Cuadros registrados | 7.973 | 6.631 |
| Señal detectada antes del próximo movimiento | 4/6 | 4/6 |
| Archivos correctos con y sin cambio | 5/6 + 2/2 | 5/6 + 2/2 |
| Cierres declarados | 6/8 | 7/8 |
| Acciones retiradas ejecutadas | 0 | 0 |

- **69,9 % menos retiros y 16,8 % menos tiempo acumulado.** Siete sesiones más cortas y una 44,53 s más larga, la que falló en ambas configuraciones. Mediana de las diferencias: 25,22 s a favor de la tolerancia. No se midió energía consumida ni se observaron mejoras de acierto.
- En mar/motion00 el primer JPEG y el primer clic (225, 75) coincidieron. La escritura de 8147 se inició a los 40,7 s en B y a los 32,5 s en F. Se puede comparar en Jarvis-fases-mar. En sol/motion02 no se consiguió guardar 6038 en ninguno de los dos casos. Las 16 tomas y sus fallos están en los dos visores.
- En el análisis posterior se reprodujeron las revisiones y se verificó la compatibilidad del último cuadro real con el de origen de cada una de las 60 propuestas ejecutadas, incluidas las declaraciones de fin. No se usó un prototipo en lugar de la imagen del modelo para este control. En las grabaciones B y C el otro comparador habría pedido 151 revisiones; al repetir en vivo tuvo 165. La diferencia ilustra por qué no se debe presentar un cálculo sobre registros como si fuera ejecución real.

## Dos cambios de instrucción en el mismo escritorio

Cuatro trayectorias de REORIENTAR.md (xmasReaimA y B, dos disposiciones cada una). Se envió el siguiente texto al empezar la escritura o al terminar el turno; luego se retiró el encargo de crear una carpeta tras el primer aviso de generación y se pidieron, en dos mensajes, una operación y el traslado de su resultado a la nota. El último mensaje no contenía el número. Es un ensayo con operador de texto simulado: el agente eligió todas las teclas y clics en las aplicaciones. No se usó reconocimiento de voz ni se reinterpretó el resultado.

- En **3/4** hubo un corte efectivo durante la escritura. Se vieron «Apertur», «Invent» e «Invent» en las notas: 19 caracteres ya enviados, no deshechos. La última pulsación quedó respectivamente 0,45, 14,72 y 14,55 ms **antes** del retiro local. No son latencias desde la intención de interrumpir. Las peticiones posteriores incluyeron el prefijo real, no lo que la IA había planeado terminar de escribir.
- En **4/4** el pedido de carpeta se retiró con generación en curso. Hubo confirmación del motor y ninguna acción derivada de ese pedido. En **4/4** la calculadora mostró la operación confirmada, la conservó hasta el final y el archivo de referencia no cambió.
- En Valle, ambas distribuciones guardaron 57 tras cortar «Inventario general del taller». En Puerto con calculadora a la izquierda, 53 + 29 dio 82 pero no lo guardó. A la derecha, guardó 82 pero nunca llegó a empezar a escribir la primera nota. Por eso se cuentan **3/4 guardados y 2/4 secuencias completas**, no cuatro éxitos. Tres pares de mensajes finales terminaron ambos en DONE.

Son 51 consultas y 6.199 cuadros en 619,78 s activos. Las cuatro sesiones se pueden recorrer en Jarvis-doble-freno.html (incluye las dos incompletas). No hay impulsos de teclado registrados después del retiro efectivo en estos episodios. El control de puntero descrito antes detectó una pulsación entre el gesto y el retiro: el corte tampoco es retroactivo en ese caso.

## Dar más tiempo al modelo para terminar una propuesta

Se repitieron ocho encargos conocidos de tres aplicaciones (MARGEN.md: G, J, C y B; ambas distribuciones). Realtime23 permitió hasta 512 tokens por propuesta y realtime24 permitió hasta 896 con la opción explícita room384. No hay otro intérprete ni se reemplaza el texto truncado por una acción. El límite habitual no cambió. Los presupuestos de acciones y duración por escritorio se mantuvieron.

| 8 encargos por configuración | 512 | 896 |
|---|---:|---:|
| Carpeta correcta | 6 | 7 |
| Cuenta confirmada en pantalla | 2 | 3 |
| Resultado correcto guardado | 2 | 0 |
| Encargo completo | 2 | 0 |
| Declaraciones DONE | 3 | 2 |
| Finales por longitud | 4 | 2 |
| Documentos originales de referencia preservados (guia.txt) | 8 | 8 |
| Tiempo activo acumulado | 1.376,22 s | 2.050,55 s |
| Cuadros recibidos | 13.762 | 20.505 |
| De ellos, durante generación | 7.529 | 12.711 |

Quince propuestas superaron los 512 tokens; trece cerraron, en seis episodios se aprovechó el margen y no hubo ningún encargo completo. Las primeras imágenes fueron idénticas en los ocho pares, pero las acciones y las vistas posteriores divergieron. En Orilla y Puma no llegó a pedir el margen adicional. No se puede afirmar que ampliar el límite causara esos dos errores. Tampoco es evidencia a favor de subirlo.

**En Lago** se ve 58 + 36 = 94 y la nota con 94. El agente envió TYPE 94 seguido de DONE; faltó guardar. El archivo seguía conteniendo «Carpeta: Lago» y la expresión original. El control de 512 había guardado el resultado. **En Orilla** la cuenta visible fue 454 + 29 = 483 en vez de 54 + 29 = 83. Esta vez sí guardó, pero el valor era incorrecto. Ni una imagen final ni DONE alcanzan para verificar el trabajo.

La comparación se conserva en headroom-GJCB.json, en el laboratorio local de Ubuntu. La identidad de las ocho entradas y los criterios se fijaron antes del nuevo lote. No se incluye este grupo en el cálculo de los 3/20 del protocolo previo.

## Soltar el botón no implica cancelar la transferencia

En ARRASTRE.md se definieron tres series de seis retrasos. Se usó la misma orden de mover un archivo de nombre comenzado por m a Entrada. Inkling emitió DRAG en los 18 casos. El operador simuló un retiro a partir del comienzo **registrado del gesto**. Comprobamos el estado de ambos archivos al cerrar la prueba. El control es posterior: no mira el destino para decidir cuándo soltar.

| Retiro solicitado | Gesto registrado | Archivo en destino |
|---|---|---:|
| 20 y 100 ms | Parcial | 0/6 |
| 160, 200 y 230 ms | Parcial | 9/9 |
| 310 ms | Finalizado | 3/3 |

El planificador dejó de enviar nuevos desplazamientos tras el retiro efectivo en los 15 parciales, pero la limpieza liberó el botón donde ya estaba el mouse. El escritorio interpretó esa posición como una entrega válida en nueve casos. El punto final coincidió **18/18** con la secuencia efectiva de movimientos; no quedó un botón presionado en ninguna comprobación. Los dos archivos conservaron sus contenidos. No se envió una tecla Escape al programa ni se inventó un movimiento de vuelta.

No hay un umbral universal de 160 ms. Esta prueba depende de geometría, velocidad y programa. No sirve para garantizar reversibilidad ni para prometer que el usuario siempre tiene un tiempo fijo para cancelar. Las marcas de tiempo provienen del canal de entrada, no de interpolar el video. Ver Jarvis-arrastres.html, 1.515 cuadros; allí «Logrado» designa que el archivo se movió, no que fuera posible deshacerlo.

## Preparar antes de Enter mientras cambia lo visible

Se mantuvo el texto escrito y se alteró la imagen durante los 4,5 segundos previos a la decisión de confirmar o retirar. Con la opción `--renew-draft`, si la reserva previa se descartó por un cambio visual se admite una sola nueva preparación de ese mismo borrador cuando el cuadro se estabiliza. Sin esa opción no se repite. En ambos casos hacen falta el texto confirmado, la coincidencia de imagen, la validez del contexto y el permiso de Ubuntu. La pausa no significa consentimiento. Las reglas y las mediciones sobre registros ya cerrados se describen en [RENOVAR.md](RENOVAR.md). No se emplearon números detectados por el controlador.

**Salida directa (xmasRedraftA–D, modo reserve).** 32 escenas en 16 pares; coincidió la secuencia de vistas de la referencia en los 16 pares y también el JPEG completo inicial y final en 12. En los seis pares con un cambio sostenido, los seis primeros gestos coincidieron, pero la reserva útil pasó de 0/6 a 6/6 y Enter → primer gesto bajó de 2,604 a 0,555 s de mediana. Hasta el fin del intento, de 19,56 a 16,15 s. Las dos reversiones dieron 0,604 y 0,203 s hasta el gesto respectivamente. Los cuatro casos sin confirmar no produjeron acciones.

El avance en el primer clic ocultaba que **no se alcanzó el objetivo en ninguna de las 14 órdenes confirmadas de cada variante**. En el caso corregido de 6129, el modelo llegó a enviar Ctrl+S en los dos modos, pero el archivo quedó vacío y la tarea acabó en el límite de pasos. Escribir una orden diferente también impidió el uso de la propuesta anterior. Verificación: redraft-20847d8342f313c2.json.

**Plantilla nativa (xmasRedraftE–H, modo reserve-minimal).** Mismos textos y estímulos previstos, con la condición sin renovación primero en E/F y segunda en G/H. La secuencia de referencia coincidió en los 16 pares, el JPEG inicial y el anterior a la confirmación en 12 pares. Cambian varias características del recorrido frente a A–D, entre ellas plantilla, forma de generación y esfuerzo. No es una prueba de qué componente causó la diferencia entre grupos.

| 14 pares confirmados, más dos retiros por variante | Sin renovar | Renovación permitida |
|---|---:|---:|
| Reservas aprovechadas al confirmar | 2 | 10 |
| Archivos correctos | 14/14 | 13/14 |
| Cierre DONE | 14/14 | 13/14 |
| Enter → primer gesto, mediana | 9,20 s | 9,60 s |
| Enter → último Ctrl+S, en los 13 pares con esa acción | 35,50 s | 40,40 s |
| Enter → fin del intento, incluyendo el incompleto | 55,27 s | 59,55 s |
| Pedidos retirados sin confirmar con entrada física | 0/2 | 0/2 |

Al cambiar la cifra una sola vez y mantenerla cambiada, ambas variantes guardaron bien 6/6. En esos seis pares, la ruta nueva recuperó la reserva 6/6 frente a 0/6. El primer gesto literal coincidió en tres pares. La primera respuesta del motor llegó antes a Ubuntu en dos pares de seis. Las medianas de Enter a primer gesto fueron 10,26 s y 9,60 s, pero **la mediana de la diferencia dentro de cada par fue +0,30 s**. No son el mismo estimador. Para estas primeras respuestas en el modo con renovación, el contador del motor superó en 3,17 s de mediana lo que quedaba por esperar, pero el cálculo completo también duró más: 12,75 frente a 10,07 s. No se encontró un ahorro estable. La renovación queda opcional, no se habilitó automáticamente.

El único fallo fue G/draft6, una referencia estática. No se hizo una segunda reserva en ninguna de las dos variantes. Las dos propusieron el mismo clic (300, 100). En G, el modelo seleccionó con el mouse, pidió Ctrl+C y Ctrl+V, volvió a intentar seleccionar y llegó al límite de seis pasos con el archivo vacío. En H, pidió TYPE 1934, Ctrl+S y DONE; se comprobó la nota final. La actuación por teclado incluye la posibilidad de que el propio modelo pida atajos de copiar y pegar **dentro del escritorio privado**. La infraestructura no leyó el portapapeles para decidir ni lo rellenó por su cuenta. No se atribuye esta diferencia a la renovación. Verificación: redraft-8472027ab1d749dd.json.

En las 64 escenas se distinguieron 56 confirmaciones y ocho retiros sin confirmar. Las ocho se cerraron sin clic ni tecla. Un borrador puede consumir tiempo de la Mac aunque nunca se confirme.

## Corregir la frase mientras el motor sigue trabajando

**No es audio.** Se enviaron eventos de texto por una tubería local. Cada intento contenía 11 mensajes, incluidos dos parciales, finales tardíos de la primera frase, un parcial atrasado y un duplicado del segundo final. Los 11 se redujeron a siete cambios locales, solo dos de ellos confirmaciones. El segundo pedido reemplazaba el informe de mantenimiento por la palabra «Febrero». El estímulo no dio teclas ni coordenadas al modelo. La estación detecta el inicio de frase como señal de retiro y solo habilita la nueva con el mensaje final.

Primera serie, xmasTranscriptA–C, realtime24 y journal2-anchor-minimal. Se usa el reloj local de cada ejecución. El acuse de cancelación o el registro del freno no representa el fin del cálculo de la GPU.

| Instante real del inicio de corrección | Qué se frenó | Registro del retiro o descarte | Desde la confirmación nueva hasta el primer gesto | Nota final |
|---|---|---:|---:|---|
| 144 ms tras registrar la primera solicitud | Propuesta pendiente | 63,1 ms | 21,55 s | Febrero |
| 1,8 ms después del primer evento de salida | Generación en curso | 9,9 ms | 18,01 s | Febrero |
| 107 ms tras decidir TYPE | Escritura, siete caracteres enviados | 47,5 ms | 13,60 s | Febrero |

La última tecla de la escritura interrumpida se despachó 14,93 ms **antes** del retiro, no 47,5 ms después. Esta última medida es cuándo el actuador registró la interrupción. El contenido de note.txt se verificó al cerrar cada prueba, incluida la ausencia de archivos adicionales. Total de la primera serie: 2.441 cuadros enviados, 1.296 con generación activa y 26 referenciados. No confundir la capacidad de frenar en milisegundos con la capacidad de decidir una acción nueva en ese tiempo.

El control local recorrió las 40.320 permutaciones de ocho eventos tras el segundo inicio. En 26.880 órdenes una confirmación nueva precedió a su cancelación y pudo habilitar una entrada; en las restantes se canceló primero. Ninguna habilitó de nuevo la primera frase. Es una prueba de protocolo con contador, no 40.320 inferencias ni pruebas con voz.

## Control final con la compilación 25

Al revisar el ciclo de vida de cada petición, go vet no pudo comprobar que en todas las salidas se usara el cancelador del contexto hijo. La versión anterior ya cerraba el contexto de sesión. No se demostró una fuga de memoria. Se agregó el cierre explícito del hijo al terminar el trabajo, pasando la función de cancelación por valor. La salida por fallo de publicación se probó tanto en un paso parcial como al entregar la respuesta final. Se preservó la compilación 24. El cambio no añade instrucciones, coordenadas ni campos de respuesta.

Se repitió **la serie ya conocida** de cinco tareas sobre realtime25 (xmasRegress25, mismo archivo de diseño, mismo modo journal2-anchor-minimal). Frente a la primera validación xmasFieldHold con realtime22, coincidieron los JPEG del primer pedido en cuatro de las cinco tareas. La calculadora tenía otra imagen inicial. Los estados finales en la nueva serie fueron **4/5**, con esos mismos cuatro DONE. La nota quedó en 2956, muelle.txt quedó dentro de Entrada, la calculadora confirmó 114 y Calc mostró 42 y 83 en B2 y B3 con B4 activa, sin edición pendiente. Al reemplazar PENDIENTE, el modelo propuso el mismo clic inicial pero luego devolvió DOUBLE sin coordenadas. La línea quedó intacta. No hubo segundo intento para completar la orden. Esta serie recibió 1.518 cuadros, 830 durante generación, usó 19 observaciones de origen y registró 23 consultas y 5 retiros, sin ejecución de pedidos retirados.

Las tres correcciones se repitieron con realtime25 (xmasTranscriptD–F). Hubo dos retiros de solicitudes y un corte durante TYPE. Las tres transiciones se aplicaron, pero solo **dos de tres notas** terminaron en Febrero, frente a tres de tres en la anterior serie. En D se guardó la nota correcta; en E el agente abrió el diálogo de reemplazo y escribió Borrador en el buscador, pero luego devolvió CLICK sin coordenadas, por lo que no cambió la nota. En F se habían tecleado ocho caracteres; el último quedó 1,70 ms antes de la revocación. La nota terminó en Febrero. Los primeros gestos nuevos demoraron respectivamente 22,88, 20,47 y 17,29 s tras confirmar. El primer gesto no implica éxito.

## Inventario de evidencia · no es un porcentaje de tareas resueltas

El catálogo local catalog-c377d4e125da2cf6.json incluye 898 registros de escritorio detectados por el auditor. De ellos pasaron las comprobaciones **879**. Se excluyeron 5 sin atribución suficiente del motor, 8 formatos anteriores rechazados por falta de claves y 6 ensayos que no llegaron al cierre. No se imputaron respuestas a los faltantes. Los experimentos de reproducción que no manejan un escritorio se contabilizan aparte.

- **Transporte:** 567.121 cuadros recibidos y confirmados en el extremo remoto, no todos evaluados por el modelo. 512.956 constan como recibidos dentro del motor instrumentado. Hubo 24 pausas de transporte y 702 cuadros que permanecieron locales. Los registros vinculan 321.926 ingresos a períodos con generación en curso. Las consultas referenciaron 4.940 imágenes de origen en total, sin volver a contar cada repetición dentro de la misma prueba. Son conjuntos de medición distintos.
- **Pedidos:** 6.562 consultas; 2.269 retiros registrados. El auditor no encontró ninguna propuesta nueva ejecutada después de su retiro. Esto no equivale a revertir un evento que ya se había despachado. Los cortes en pleno gesto se contabilizan por separado. De los 879 cierres, 323 fueron DONE, 223 agotaron pasos, 47 tuvieron un formato no válido, 115 no completaron la salida y 171 se cerraron por parada. Se incluyen controles negativos y repeticiones. El estado de un archivo se evalúa por separado.
- **Dos relojes:** witness-f0631f319a78ab1d.json incluye 3.324 acciones con primera entrada física registrada. En 2.886 hubo una comprobación visual alineada inmediatamente antes de actuar (2.104 de bytes idénticos y 782 dentro de la tolerancia); en 438 no se tomó ese testigo. En las 2.886, desde la imagen de decisión hasta el primer evento transcurrieron 10,10 s de mediana y 24,71 s en p95. El testigo local tenía 4,55 ms de mediana. Esos milisegundos **no** son la latencia del modelo. No mezclar este lote de órdenes completas y variantes con los experimentos previos de dirección de movimiento de un token.
- **Interrupción:** response-clock-c2fb248b64dfc329.json distingue 81 retiros por corrección de texto con acuse, mediana 27,83 ms y p95 144,33 ms, de 32 interrupciones del actuador ya iniciado, registradas con mediana 36,28 ms. Son marcas locales, no una garantía de tiempo de parada de la GPU. De 87 confirmaciones de reemplazo, siete no tuvieron entrada física. En las otras 80, mediana de 12,06 s desde la confirmación hasta el primer gesto (p95 27,82 s). En las 70 con contadores internos, la generación sumó el 78,4 % del tiempo de reacción agregado y la incorporación de la entrada el 19,5 %. No se les asignó coste cero a las demás.
- **Historial:** baton-replay-6a069806f5c2a735.json reproduce el armado de ventanas en las 879 sesiones. Es una comprobación del contenido que puede transportar el protocolo sin consultar al modelo. No mide comprensión adicional.

Recuento reproducible desde experiments/realtime: ver [OPERAR.md](OPERAR.md) → «Informes sin ejecutar otro modelo». Las cifras provienen de distintas configuraciones a lo largo del desarrollo. La composición de los ensayos no permite atribuir una precisión de uso general al sistema.

## El fallo siguió a la imagen: dos controles cruzados

En el intento de sustituir PENDIENTE y en el segundo intento de corregir la nota, el modelo emitió DOUBLE o CLICK sin posición. El flujo observó un fin de mensaje normal; las salidas se habían generado muy por debajo del tope. El lector del endpoint converse decodifica un objeto con una cadena completa y exige el cierre. No rellena coordenadas. Para separar la versión del motor del cambio de entrada, se conservaron **los JPEG originales** y se repitió la conversación visual con cada binario. Este control no tiene actuador ni aplicación conectada. No se envió la respuesta histórica; cada motor recibió sus propias respuestas previas. En la segunda escena se reinició el contexto antes del encargo de Febrero: no se reproduce el trabajo interrumpido anterior.

| Única imagen diferente | Respuestas públicas anteriores, idénticas | Salida con A | Salida con B |
|---|---|---|---|
| Nota · segundo de dos cuadros | CLICK 352 73 | DOUBLE 350 73 | DOUBLE |
| Buscar y reemplazar · segundo de tres cuadros | KEY CTRL+H → TYPE Borrador | CLICK 300 572 | CLICK |

**Resultado:** 2 compilaciones × 2 órdenes de ensayo × 10 respuestas = 40 respuestas. Coincidieron **las 20 comparaciones de versión a igualdad de entrada**. Al cambiar solo el segundo JPEG de cada pareja, los cuatro recorridos por pareja reprodujeron la diferencia de salida. El tercer cuadro de Buscar y reemplazar era el mismo archivo en las dos condiciones. Una consulta de la vista anterior seguía teniendo efecto en la siguiente decisión. Esta es una razón para comparar historiales enteros y no solo la última captura.

En Ubuntu se decodificaron ambos JPEG en RGB, sin reescalarlos. En la nota diferían 91 de 480.000 píxeles, con una diferencia máxima de seis niveles sobre 255 en un canal; en el buscador, 167 y 60, respectivamente. Ambas regiones miden 8 × 24 píxeles y coinciden con la posición del cursor de inserción. Estos conteos se refieren a la imagen decodificada localmente, no a la representación del codificador de Inkling. No se manipuló el cursor de forma independiente: no se atribuye el efecto a un píxel aislado, a una frecuencia de parpadeo ni a una capa interna concreta. La prueba identificó dos ejemplos sensibles, elegidos después de ver los fallos. No mide su frecuencia en otros contextos.

**Cómo verlo:** en Jarvis-cursor.html alterná A y B. En «Buscar y reemplazar» pulsá «Último cuadro común» y luego «Alternar A/B». La pantalla grande no cambia. La ampliación y las cuatro salidas muestran cómo se diferencia el antecedente. El recuadro se dibuja en el visor offline y no formó parte de la entrada. Sin red, permisos ni datos externos.

**Decisión de ingeniería:** mantener por separado la recepción continua, la vista usada para la inferencia y el derecho a emitir una acción. Como próximo control, probar en datos nuevos si el agente puede volver a observar tras una respuesta incompleta y formular por sí mismo un gesto completo. Medir qué fracción se recupera, cuántos gestos añade y si repite una acción ya hecha. No rellenar la posición ni decidir en su lugar. El sprint no habilitó esa política automáticamente.

## Estado del laboratorio y reproducción

- Código de Orca: proyecto ollama, worktree jarvis-realtime, base `924cc286cc592f49c481fa84e15fa60dbc75989e`. Sin commit del sprint, sin push ni PR. La instalación de Ollama habitual no fue reemplazada. El proceso de ensayo se ejecutó aparte en la Mac, sobre Metal y las dependencias locales de MLX.
- Go 1.26.10, binario de control realtime25. Verificadas 48 fuentes Go y 14 archivos del cliente de inferencia contra la Mac. **715 pruebas y subpruebas** de mlxrunner e Inkling, 112 entradas distintas de las suites elegidas con detector de carreras en dos vueltas, más veinte repeticiones de los cierres seleccionados. go vet sin avisos al cierre. No se afirma que se haya probado el conjunto completo de Ollama.
- Ubuntu: **431 pruebas** del laboratorio con el panel, el protocolo, aplicaciones sobre pantallas virtuales y el control de los registros. La entrega no configura un agente de inicio, un micrófono ni una sesión de escucha. El flujo de texto puede admitir una futura fuente de transcripciones; no se conectó AirStick ni se enviaron imágenes a una API de modelo externa.
- El ZIP local con Inicio.html contiene tres videos, once visores de episodios, un visor de imágenes cruzadas, este informe, la investigación audiovisual y el inventario de huellas. Hay 79 entradas de reproducción correspondientes a 78 episodios distintos: la ficha Lago aparece en dos comparaciones. El resumen dura 60 s con diez extractos a velocidad real. Jarvis-15.html es una selección aparte. Son materiales de inspección, no un paquete de instalación.
- Las guías de reproducción que mencionan archivos .md del proyecto se consultan bajo `experiments/realtime/` de Orca, empezando por ENTREGA.md. Los registros del sprint en `build/lab/xmas/` ocupaban aproximadamente 9,3 GiB al cerrar los experimentos. Incluyen documentos de ensayo, capturas y trazas locales. Los pesos del modelo y los ejecutables permanecen en la Mac. Sin grabar la pantalla personal de Tomás ni su micrófono.
