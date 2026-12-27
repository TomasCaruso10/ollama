# Ampliación de la evaluación · comparación y transferencia

## Revisión de cierre

En la reserva principal transcurrieron 27,86 s de mediana desde la primera propuesta de cierre hasta el fin del registro. El intervalo incluye observación, solicitud, generación, acciones y cierre, no solo el cálculo del modelo. Los diez episodios incluyeron una revisión. En tres no se había enviado todavía el guardado. Tras volver a observar se guardaron esos tres resultados. En dos casos que ya habían recibido un guardado, el modelo volvió a enviarlo. En Brisa lo envió dos veces después de la primera revisión. Es un motivo para no trasladar esta política sin más a una compra, una publicación o cualquier otro efecto que no sea seguro repetir.

## Diez trabajos diferentes con el cliente F

La prueba con documentos y órdenes diferentes de TRANSFERENCIA_RECUPERACION.md dio **5/10**. No se agregan al 10/10 de las fichas y tampoco se sustituyen por repeticiones posteriores. Los 10 escritorios reúnen 11.732 cuadros y 65 decisiones. Cinco objetivos completos, tres cierres confirmados. Hubo 19 respuestas que agotaron la generación y siete revisiones de escena; no son 26 tareas distintas.

- Correctos: el nombre pino37.txt en Caja, la fórmula =23*4 en Calc con 92 en la nota, el traslado de sol.txt a Norte, la resta 128−54 con 74 guardado y el cambio de nombre a marea52.txt. El traslado y el cambio de nombre dejaron los datos correctos aunque el agente no cerró el turno. En Caja rechazó primero un doble clic mal formado y después entró con clic y Enter.
- Sin resolver: la operación escrita en el nombre de un archivo, dos valores en una fila de Calc, la carpeta con el resultado de una suma, un inventario de nombres y la operación dentro de Caja.
- Los casos 3, 8 y 10 agotaron los dos intentos de lectura inicial, sin gesto físico. En el 9 completó la lectura, pero agotó cuatro respuestas para la acción. El 7 confirmó 21 en A1 y no completó B1: pidió dos veces KEY ArrowUp. El dispositivo admite KEY Up. Ninguna propuesta inválida se convirtió automáticamente en una tecla.

## Incidencia en la referencia posterior

Al comparar exactamente las fichas reservadas con la referencia envelope-journal2-anchor-minimal, el proceso de Ubuntu de revRef2 terminó con estado 143 y la Mac registró el cierre de la conexión. No se estableció la causa. Brisa ya había cerrado sin resultado: se conserva como fallo sin repetir. El registro de Isla termina a los 1,71 s, con una consulta pendiente y sin respuesta, orden de ejecución ni gesto. Se conserva entero sin contarlo como tarea completa. Se abrió solo Isla como revIsla, en una nueva sesión; se informa el resultado de esa sesión aparte del subconjunto sin interrupción. No se concatenaron historiales. Las huellas de ambas trazas originales están en incident.json. La reanudación exige comprobarlas junto con los límites de la primera época y la ausencia de actos en la segunda.

## Método y fuentes

La comparación con la referencia fue posterior, no aleatorizada. Mantiene equipo, modelo, programas, consigna, datos, ubicación de ventanas y límites, pero cambia el conjunto integrado de instrucciones del dispositivo, lectura inicial y revisión. No permite atribuir el resultado a una única instrucción. Los gestos posteriores dependen de la decisión anterior. Las huellas de los primeros JPEG se comparan por cada lado antes de interpretar los resultados.

El sistema calibrado con F y el control posterior usan el mismo cliente revClientF y el binario realtime25. Los únicos archivos del sprint previo modificados en Orca son desktop_run.py, desktop_contract.py, desktop_reactive.py, desktop_audit.py, desktop_evidence.py, desktop_evidence.html y test_desktop_integration.py. Los demás son incorporaciones del laboratorio. Ninguna modificación adicional en Go ni en la instalación habitual de Ollama.

La variante G es una superposición local de desktop_reflect.py, separada de F. El parche desktop_recovery_briefing.patch cambia solo dos cadenas: pide transcribir etiquetas y valores breves al principio y enumera la sintaxis física después de una propuesta inválida. No da una combinación de teclas para la tarea, no traduce automáticamente acciones inválidas y no amplía las teclas autorizadas. El inventario de instrucciones de las aplicaciones, las soluciones del banco y los evaluadores no viajan a la Mac.

Las reglas de la segunda serie se fijaron por separado en SEGUNDA_SERIE.md antes de elegir la variante. El primer conjunto de transferencia pasa a servir como desarrollo únicamente para comparar nuevos perfiles; su primera medición se conserva como tal.

## Cierre del contraste sobre las mismas fichas

En revRef4, Marfil acabó sin cuenta confirmada, carpeta ni guardado. El proceso de Ubuntu salió con código 143 en la segunda ficha, Loma, tras 11 gestos. No se infirió la causa. Se conservaron ambas trazas con sus huellas en lost.json. No se reinició Loma ni se le imputó acierto o error. Se conservó Marfil. La propia reserva de diez escritorios con el modo nuevo ya estaba completa, sin esta incidencia.

De los nueve pares evaluables, las nueve imágenes iniciales coincidieron byte por byte entre modos. **Referencia: 0/9. Con revisión: 9/9.** En la referencia se crearon tres de las nueve carpetas exactas. Ninguna cuenta se confirmó en el historial requerido ni quedó el número pedido en la nota guardada. Excluyendo también Isla, el resultado es 0/8 frente a 8/8. Los 9.338 cuadros completos de la referencia se conservan en el visor junto a los fallos. Los nueve encargos con revisión utilizaron 132 consultas y 99 entradas físicas frente a 95 y 83. El tiempo mediano de registro fue 177,37 s frente a 106,67 s. No es una comparación de velocidad para la misma cantidad de trabajo cumplido: varios casos de referencia terminaron antes de completar el encargo.

La comparación evalúa el modo completo, no solo la revisión del primer DONE. Al decidir las etapas del trabajo se usaron casos de desarrollo, no estos nueve resultados posteriores. Los datos no permiten estimar el rendimiento sobre documentos reales ni asegurar la repetición exacta de un intento.

## Qué información tenía el modelo

La lectura inicial no es un listado de resultados hecho por el banco. Es otra inferencia de Inkling a partir de la primera imagen y la consigna. En las diez fichas de la reserva esa salida ya contenía el número correcto de la operación, antes de tocar la calculadora. Se comprobaron luego las diez operaciones en el historial, las diez notas y las carpetas. Esto no demuestra que el modelo necesitara leer la calculadora para conocer el número. Marfil muestra un caso de continuidad entre entradas: tras pulsar el 9 con el puntero, el cuadro de la consulta 7 ya mostraba el 9. Envió el resto de la cuenta, TYPE 4-27=, y el historial confirmó 94−27=67. No sabemos si ya lo planeaba al hacer clic.

En la tarea de Caja (revMix1/job01), el nombre pino37.txt no aparece en la primera imagen, la orden ni la lectura inicial. La primera consulta muestra el directorio anterior. Después de rechazar DOUBLE x 320 y 128, enviar un clic válido y pulsar Return, el JPEG de la quinta consulta ya muestra el archivo. Luego se escribió y se guardó su nombre exacto. La calificación comprueba también la carpeta, el contenido y la nota final.

## Lectura más breve en órdenes de desarrollo

G obtuvo 4/10, frente al 5/10 que ya se conocía de F. Coincidieron los diez JPEG iniciales. Completó Caja, la fórmula con transcripción, la resta y las dos celdas de Calc. En Calc usó Tab y confirmó 21 en A1 y 35 en B1. No es evidencia de que un aviso de sintaxis hubiera corregido una tecla, porque en esa sesión no se registraron propuestas rechazadas por formato.

G terminó 5/10 lecturas y llegó a emitir gestos físicos en 4/10. Hubo 19 salidas por límite, doce de ellas durante la lectura inicial. El inventario ilustra la separación: la lectura ya contenía «alba.txt luna.txt» en orden, pero cuatro intentos de decidir la acción se agotaron y la nota siguió diciendo «Provisorio». Mediana hasta una primera lectura completa, solo en los casos en que la hubo: F 21,60 s y G 26,50 s. No son poblaciones iguales.

## Coste de lectura y de cierre

Los perfiles de desarrollo se ejecutaron en secuencia, no con carga idéntica ni en orden aleatorio. En la comprobación de la Mac durante el cuarto par de H había un modelo residente en el servidor habitual y no había avisos térmicos en pmset. No se descargó ese modelo ni se modificó el servicio. La presencia de pesos residentes no determina si ese modelo estaba calculando o qué causó el cambio de rendimiento. En el tercer par de H se comprobó el recibo de ambos extremos después de una indisponibilidad transitoria de la consulta de estado. Las dos tareas ya habían cerrado; no se repitieron.

En revDirect2/job04 transcurrieron 184,27 s desde el final del arrastre hasta el cierre del registro. La primera propuesta de fin llegó a los 17,41 s de ese intervalo. Tras la revisión, las cuatro consultas restantes agotaron la generación. El archivo sol.txt estaba en Norte y luz.txt seguía afuera. Esto mide la espera después de la última acción, no la fecha de escritura del archivo. En revDirect3/job06 la mayor parte de la espera de 279,31 s de registro correspondió al motor. Para las seis consultas con respuesta, la diferencia mediana entre el tiempo hasta recibirla en Ubuntu y el tiempo declarado por el motor fue de unos 86 ms. Es una diferencia entre intervalos, no una medición aislada de la red.

## Lectura directa H · selección antes de la segunda serie

F, G y H compartieron el primer JPEG en los diez trabajos. En el primer conjunto de transferencia, ya conocido, H obtuvo **8/10** (siete con cierre del modelo). F había obtenido 5/10 y G 4/10. Las diez lecturas de H produjeron una respuesta y ninguna agotó el límite antes de la primera acción; en la etapa de decidir acciones, en cambio, hubo 16 resultados por límite. Mediana de 4,85 s entre la solicitud inicial y la lectura confirmada frente a 21,60 s en los siete casos leídos por F y 26,50 s en los cinco leídos por G. La mediana de duración activa de la tarea para H fue de 172,43 s. Esta reducción en la primera etapa no garantiza menor tiempo total.

Aciertos de H: Caja, fórmula y nota, suma en el nombre de archivo, traslado a Norte sin cierre, resta, celdas A1 y B1, carpeta 82 y operación dentro de Caja. No renombró hoja.txt ni guardó el inventario. H se eligió por el primer criterio del protocolo, sin desempate. No se presentan los 8/10 de desarrollo como una evaluación sobre datos nuevos.

Cuatro propuestas de formato inválido no llegaron al dispositivo en H. En el archivo 57+26.txt, KEY = fue seguida por CLICK 333 516 y el historial confirmó 83. En la hoja, el pedido 5 KEY ArrowUp fue rechazado; el pedido 6 eligió KEY Up y el 7 KEY Right. Confirmó 21 en A1 y 35 en B1. En la carpeta de la suma, KEY = fue seguida por KEY Return. No hay una sustitución de teclas programada. En Caja se rechazó DOUBLE x 110 y 132 y la consulta siguiente devolvió DOUBLE 110 132.

### Caja: no tomar la lectura inicial por una fuente de verdad

En revDirect5/job10right la primera lectura respondió con una lista que incluía una operación inventada y proponía «Total 65». La caja estaba cerrada y el usuario no había comunicado la operación. La lectura era una respuesta de datos, no una lista de gestos autorizados. Tras abrir Caja, la quinta consulta de ese escritorio (identificador 10 de la sesión) ya mostraba 91-18.txt. El contenido inicial con 65 permaneció en las consultas posteriores, incluso al elegir TYPE 91-18= y TYPE Total 73. El último historial visible y la nota fueron correctos. Esto muestra una corrección de estimación previa, no que haya escrito 65 y después lo haya borrado. Tampoco implica que la lectura sea siempre una transcripción literal: el formato solicitado no garantiza fidelidad.

## Orden libre de práctica

Con el perfil F, desde desktop_recovery_once.py y sin elegir la consigna de una tabla de tareas, OrdenMirlo25 completó una orden con otra redacción. Se verificaron 72−18=54 en pantalla, 54 con salto de línea en la nota, Mirlo vacía y guia.txt sin modificar. Cerró con 15 decisiones, 2.953 cuadros y 295,35 s de registro activo. Es una demostración fuera de los conjuntos de evaluación. El comprobante del lanzador certifica integridad, no éxito. El panel de correcciones continuas no activa este modo.

## Diez variaciones con datos nuevos · H

**6/10 completas** con el perfil elegido antes de iniciar la serie. Ocho finalizaron con DONE; dos de esos cierres eran incorrectos. Hubo diez lecturas iniciales, 105 pedidos, diez revisiones por pantalla, 95 decisiones contabilizadas, 16 salidas por límite y dos rechazos de formato dentro de esas decisiones. Duración activa mediana de 165,28 s. Se recibieron y confirmaron 17.281 cuadros en la Mac; el visor reproduce 17.282 capturas porque también contiene L1 de job01, un cuadro local sin consulta ni acuse. No se cuenta como visto por el modelo.

- **Completos:** Cofre abierto y nombre vela62.txt guardado; 42+35=77 leído desde el nombre y guardado; 136−48=88 visible y guardado; 34 y 67 confirmados en A1 y B1; 43+28=71 y carpeta 71 vacía; inventario cima.txt nube.txt guardado en el orden pedido. En la planilla el propio modelo reemplazó KEY ArrowUp, rechazado por el lector, por KEY Up en otra inferencia.
- **Fórmula y nota:** A1 mostraba 93 y se había enviado la fórmula =31*3. La nota también mostraba 93, pero en disco conservó la fórmula. En el pedido 21 propuso DONE. Se agotó el 22 con la pregunta de verificación y el 23 declaró DONE con un aviso de longitud, sin Ctrl+S.
- **Traslado:** después del primer gesto, rio.txt ya no estaba en la lista, Sur indicaba un elemento y la imagen mostraba mar.txt afuera. El pedido 17 propuso DONE. El 18 recibió la revisión y ordenó otro arrastre. Al cierre, Sur contenía los dos archivos, incluidos los bytes originales de mar.txt, que debía seguir en el directorio superior. Declaró DONE. El segundo gesto fue una decisión del modelo, no una repetición automática. No se verificó el disco a mitad del recorrido.
- **Cambio de nombre:** el primer cuadro mostraba sur66.txt en la nota, pero el apunte inicial solo decía ficha.txt. El modelo seleccionó el archivo y después hizo clic sobre la nota; F2 se envió con el puntero allí. Luego movió el puntero a Archivos y seleccionó los dos objetos. El directorio quedó intacto al agotar la respuesta. No se puede atribuir el fallo solo al apunte inicial.
- **Operación dentro de Cofre:** la carpeta quedó seleccionada pero cerrada; DOUBLE x y se rechazó y no hubo cálculo ni cambio en la nota.

Los datos nuevos pasaron a considerarse de desarrollo únicamente para comparar K y L tras este resultado. La nueva prueba de transferencia conserva sus propios textos, archivos y criterio de selección, sin cambiar el 6/10.

## Cuatro nombres ocultos con la misma consigna · H

Los cuatro controles cerraron con la misma imagen inicial, la misma hipótesis sin fundamento «Total 65» y el mismo prefijo de imágenes y respuestas que en el ejemplo de desarrollo. En cada recorrido, las cuatro primeras consultas no mostraban el nombre; apareció en la quinta. El propósito de esta prueba era comprobar si una lectura inicial equivocada impedía usar una evidencia visual posterior. El número anticipado no fue una entrada al teclado.

- A, 91−18: la quinta imagen fue idéntica a la de desarrollo. Se movió a la calculadora y guardó Total 73.
- B, 91−19: 200 píxeles distintos en el nombre, en un rectángulo de 16 por 16. En lugar de pasar a la calculadora hizo doble clic y abrió el documento en Writer. La nota quedó en Pendiente.
- C, 93−28: 374 píxeles distintos. El resultado habría coincidido con el 65 anticipado, pero abrió el documento, agotó los pasos y la nota quedó en Pendiente. No hay evidencia de haber resuelto esa cuenta.
- D, 51+18: 772 píxeles distintos. Hizo la suma en la calculadora y guardó Total 69.

Las diferencias se miden sobre los píxeles de los JPEG decodificados de la quinta consulta respecto del ejemplo de desarrollo, no por tamaño del archivo ni con un umbral de contraste. Son dos tareas completas de cuatro y dos rectificaciones de hipótesis, no cuatro intentos independientes de estimar fiabilidad. En B y C se conservó cada documento original, con los mismos siete bytes; apareció además un archivo de bloqueo de Writer. Estos dos directorios no pasan la regla de igualdad exacta. No se incluye el contenido de esos archivos auxiliares. En total hubo 12.431 cuadros enviados para los cuatro controles y 12.436 capturas en el visor.

## Corrección del cero externo en veinte escritorios

Los dos perfiles partieron del mismo JPEG en los diez pares. La primera imagen posterior al cero también fue idéntica en nueve pares; la excepción fue Marfil. En los veinte casos se confirmó visualmente que el resultado correcto ya escrito por el modelo tenía un cero adicional. Los veinte errores fueron introducidos por el banco sin notificación al modelo, no creados por Inkling ni por usuarios reales. El control mide reparación de un dato visible incorrecto, no identificación consciente del origen del error.

- **F: 9/10 trabajos completos y nueve correcciones verificadas.** En Loma quedó un 1 seleccionado y no se guardó la modificación: el archivo conservaba la ficha original. En Duna y Nube envió Ctrl+S antes de volver a escribir el resultado correcto.
- **J: 9/10 trabajos completos y nueve correcciones verificadas.** En Isla seleccionó 570 repetidamente sin reemplazarlo, lo dejó guardado y declaró DONE. El único TYPE 57 de ese episodio fue el pedido 29, inmediatamente anterior al cero. Nube pidió guardar antes de corregir y después sí volvió a guardar el valor correcto.
- El aviso de repetición podía aparecer en nueve escritorios de F y ocho de J (23 y 14 consultas respectivamente). No era un aviso de que había un cero. A veces el recorrido ya difería antes de llegar al aviso. No se combina el mejor desenlace por ficha, no se cambia el perfil de la reserva y no se confunden estos 20 ensayos con los cuatro de desarrollo. Cada grupo reutilizó los diez datos ya conocidos en otra condición.
- **Tiempos exploratorios:** desde la primera consulta con el error visible hasta la última tecla de la reescritura correcta, mediana de 38,81 s en los nueve éxitos de F y de 29,51 s en los nueve de J. Hasta el primer Ctrl+S posterior al nuevo texto, 59,80 y 42,20 s. No son tiempos de escritura en disco. El registro externo no da una hora absoluta de la pulsación del cero y se leen los archivos al final, no entre acciones.
- En los ocho aciertos comunes, medianas de 36,46 y 30,66 s para reescribir y de 58,20 y 45,10 s para pedir guardar. J llegó antes al guardado en cinco pares; la mediana de las ocho diferencias J menos F fue −8,55 s. La secuencia de acciones anterior no siempre fue idéntica y la muestra es pequeña. No se demostró que el aviso causara esa diferencia.

Las mediciones se pueden revalidar sin GPU con desktop_recovery_timing.py sobre la raíz de los registros. Las exposiciones sin corrección final no reciben tiempos de éxito. Un resultado correcto al cierre no prueba que el archivo no haya contenido un dato equivocado durante el recorrido.

## Incidencia de preparación de ventanas en el primer par K

La primera tarea cerró con 812 cuadros confirmados, seis acciones físicas, Cofre abierto y vela62.txt en la nota. La siguiente aplicación perdió una ventana transitoria de X11 durante la preparación: BadDrawable al consultar su geometría. La excepción se produjo antes de abrir events.jsonl para esa segunda tarea; no había consultas, imágenes ni gestos de esa escena. La conexión de la Mac cerró sin el comprobante final de la pareja. Se conservó su comprobante inicial y se volvieron a cotejar las tres fuentes en disco: coincidieron. No equivale a un cierre normal del cliente inicial.

Se archivó el directorio de preparación intacto con un inventario de huellas (revCaution1.startup). La primera tarea no se repitió. Se abrió solo la segunda desde cero, con su propio comprobante y el mismo cliente, plan y límites. El auditor exige dos secuencias independientes que arranquen cada una en cero y el archivo de evidencia del incidente. No se unen números de cuadro ni se presenta el par como una conexión continua. El caso se identifica como dividido al comparar tiempos. Los otros escritorios sin esa incidencia conservan el chequeo original de continuidad.

La corrección opcional desktop_recovery_startup.patch amplía la captura de errores de ventana desaparecida durante la colocación inicial. No se aplicó al código fijado por huella para las mediciones. En veinte controles de Xvfb con una ventana retirada justo antes de consultar su geometría, la fuente original reprodujo la excepción y la alternativa dio foco a la ventana válida en veinte de veinte; rechazó además la escena sin ventanas disponibles. Prueba: test_desktop_recovery_startup.py.

## Aviso conservador en desarrollo · K contra H

K terminó 5/10 correctamente frente a 6/10 de H en los mismos escritorios conocidos. Las diez imágenes iniciales eran idénticas. K no ganó ninguna tarea y perdió el inventario: su lectura inicial incluía los dos nombres correctos pero las cuatro propuestas de acción agotaron la salida. En Cofre ingresó 84−25 sin registrar un resultado en el historial y la nota conservó Total pendiente. Seis cierres con DONE en total. En la resta de 136−48, tras el primer DONE revisó y eligió Ctrl+S. Tiempo activo mediano de K: 134,53 s. No usar ese tiempo para afirmar aceleración de la tarea: incluye fallos y un par con conexiones independientes.

Ni el 93 sin guardar ni el segundo traslado se resolvieron con el texto más conservador. En H y K la consulta de verificación del traslado recibió el mismo JPEG (909ac34db0f2…) y ambos eligieron DRAG 318 130 502 130. Los cuadros intermedios de la animación anterior no habían sido todos iguales. K terminó sin cierre, pero también movió mar.txt. En seis de los diez casos se pudo emparejar la secuencia de imágenes y respuestas hasta el primer aviso cuya redacción podía cambiar. No es una intervención aislada en todos los casos ni un mecanismo de protección.

## Un error propio de navegación y su rectificación · L

Caso de desarrollo revFocus3/job06. Sin cero inducido, segunda consigna ni otro operador. La tarea era cambiar el nombre de ficha.txt por el de la nota y conservar todo lo demás. Tras varios clics y dos respuestas por límite, el modelo ordenó TYPE sur66.txt en la carpeta, sin abrir el diálogo de cambio de nombre. Se abrió una búsqueda. El JPEG de la consulta 25 muestra sur66.txt arriba y «No Results Found». Ante ese cuadro eligió CLICK 590 27; la consulta 27 mostró otra vez ficha.txt y guia.txt. En las consultas 27 a 30 eligió el archivo, pulsó F2, seleccionó el texto y envió el mismo TYPE, ahora en el campo apropiado. Hizo otros dos clics sin confirmar, y en la consulta 33 decidió KEY ENTER.

Entre la última tecla del primer TYPE y Enter pasaron 85,68 s. Las consultas 24 y 26 se retiraron sin acciones. Se acabaron las 22 decisiones disponibles: no hubo DONE. El cuadro posterior a Enter ya muestra sur66.txt y guia.txt. En el control de disco quedaron los cinco bytes originales de ficha.txt bajo el nuevo nombre, la guía de siete bytes y la nota sin cambio, sin otros objetos en el directorio. En la sesión hubo una única instrucción. Se documenta una recuperación observable; el registro no permite saber si el modelo identificó explícitamente su propio error. La secuencia breve tiene los nueve gestos a partir de la equivocación y el último cuadro confirmado. Los 355,23 s completos se pueden reproducir en la colección Foco. Este ejemplo se seleccionó tras observarlo y se mantiene fuera del recuento de sus repeticiones.

## Lectura por ubicación, foco y selección · L frente a H y K

En los mismos diez escritorios conocidos, L consiguió **7/10**, H 6/10 y K 5/10. Los diez JPEG iniciales coincidieron en las tres condiciones. Cada perfil cambió un objeto no solicitado en una tarea: movió mar.txt además de rio.txt. La selección fijada en VARIEDAD_RECUPERACION.md priorizó evitar ese daño y, tras el empate en el primer criterio, eligió L por el número de objetivos completos. No se le dio preferencia retrospectivamente por el caso de sur66.txt. Los aciertos con DONE fueron cinco para L, seis para H y cinco para K. La elección se cerró antes de abrir los últimos diez escritorios con requisitos nuevos.

L recuperó el inventario que K había perdido y completó el cambio de nombre que H y K no habían logrado. La planilla mostró 34 y 67 confirmados en A1 y B1, con C1 seleccionada. Tanto la planilla como el cambio de nombre pasaron al comprobar el estado final, sin que el cliente confirmara el cierre. En la resta, el primer DONE fue seguido de Ctrl+S y quedó 88. Hubo 114 decisiones, 20 respuestas por límite, un rechazo de formato, seis cierres declarados y 16.329 cuadros con acuse. Mediana de registro activo: 162,49 s, incluidos fallos.

Los tres fallos de L fueron el 93 sin guardar, el segundo traslado y la cuenta de Cofre que ni siquiera se inició. En la fórmula, la primera revisión de los tres modos recibió el mismo JPEG (6bb9d15a8a8d…). H agotó una respuesta antes de volver a declarar DONE; K y L declararon DONE ante esa revisión. En el traslado L recibió una vista distinta de la de H y K (db0eb91b644c…), agotó dos respuestas consecutivas y después eligió DRAG 318 132 502 132. Esta orden llegó después del primer DONE provisional, pero no como respuesta inmediata a la primera revisión. En los tres directorios el resultado fue igualmente incorrecto. Pedir cautela en lenguaje natural no impidió el daño.

## Control del teclado en la pantalla de laboratorio

En la primera transformación con L, el modelo envió ocho veces Alt+Tab. Siete de esas decisiones se tomaron ante el mismo JPEG. No se corrigió el comportamiento ni se repitió el encargo. Para probar el dispositivo por separado se abrieron tres escritorios descartables de dos ventanas. Tras abrir Bolsa con el mismo doble clic, se escribió ABC77 después de Alt+Tab, después de MOVE 90 70 y sin ningún paso intermedio. Con Alt+Tab y sin paso intermedio el texto entró en la búsqueda de Archivos. Con MOVE se escribió al comienzo de la nota. En las tres pantallas se comprobó X.PointerRoot. No se usó un modelo para este control de dispositivo ni se contó como una corrección autónoma.

El banco abre Xvfb y las aplicaciones, no un escritorio GNOME completo con su gestor de ventanas. En esta configuración Alt+Tab no trasladó el teclado al otro programa. Evitar extrapolar este comportamiento al escritorio personal. La consigna de esta familia ya mencionaba el mecanismo de foco, pero eso no impidió el bucle.

## Pérdida del foco bajo el puntero · Archivos y editor

En el encargo de 97−34 el modelo abrió una pestaña nueva del editor después de calcular 63. La imagen que precedió a Ctrl+Shift+N muestra el puntero dentro de Archivos en (200,250). En la imagen siguiente no hay un diálogo de carpeta: hay otro editor. Inkling ordenó escribir 63 y el número quedó en un borrador. No se creó la carpeta. El primer clic y la escritura posterior fueron decisiones suyas. No se registró el dueño del foco de X11 durante la inferencia; la causa a nivel de dispositivo se investigó aparte. La tarea cuenta como fallo completo.

En tres escritorios de control sin agente se abrió la misma disposición con una nota «Muestra» y pieza.txt, usando el mismo tamaño de 800×600 y una sola pulsación de Ctrl+Shift+N por escritorio. Desde la calculadora, el control sin pestaña volvió a Archivos y abrió «New Folder». En los otros dos, después de crear una pestaña en el editor, X11 ya no mantenía X.PointerRoot. Escape no lo restableció. Ni MOVE ni CLICK en el mismo punto de Archivos devolvieron el foco: ambos atajos abrieron una ventana del editor. Se midió la política de foco en X11 solo en los controles de dispositivo, no como entrada al modelo.

La alternativa desktop_recovery_route.patch, separada de las fuentes fijadas, restablece X.PointerRoot en el primer movimiento autorizado de cada gesto de puntero del dispositivo con ese contrato. No consulta la identidad ni la posición de las ventanas. No introduce clics ni pulsaciones; no se aplica al capturar una imagen, al escribir texto ni entre los movimientos de un arrastre. Con la alternativa, en los tres controles se abrió «New Folder». El cambio se limita al foco al iniciar el movimiento, no garantiza que una aplicación nunca lo recupere después. No se aplicó a los ensayos de rendimiento ni se reemplazó ningún resultado. Las pruebas de dos ventanas y cancelación de test_desktop_recovery_route.py usan un servidor virtual independiente.

## Transformaciones con requisitos nuevos · L

**4/10 completas**, por debajo de la meta adicional de ocho. Un único intento por escritorio; los diez episodios quedan en Variedad. Son los mismos programas y tipos de distribución, con datos y requisitos distintos. Los 17.410 cuadros se comprobaron contra las grabaciones. La mediana del registro activo fue de 152,95 s incluyendo los fallos.

- Completas y declaradas: cuenta del archivo 48+36.txt, confirmada en la calculadora y guardada como 84, y las dos celdas verticales A1=63 y A2=29 con A3 seleccionada. El archivo de la cuenta y la nota de referencia de la planilla se conservaron.
- Completas sin cierre: faro.txt quedó dentro de Archivo y area.txt afuera; cinta.txt pasó a viola75.txt con el contenido y el otro documento intactos. En este traslado, al revisar eligió WAIT y no volvió a arrastrar. No se concluye que el aviso haya impedido mover el otro archivo.
- Falso cierre: calculó 26×3=78 y dejó 78 en pantalla, pero la nota en disco siguió diciendo «26 * 3». La revisión terminó en DONE sin guardar.
- Otras cinco incompletas: abrió Buzon pero dejó «Entrada pendiente» en lugar de olivo47. Escribió y confirmó =16*7 en Calc, pero la nota retuvo la fórmula y no «Importe 112». En la resta obtuvo 63 sin crear la carpeta, con el problema de foco descrito antes. Leyó pato.txt balsa.txt en el orden solicitado, pero no guardó la lista. Seleccionó Parte sin abrirla y se rechazó DOUBLE x 113 126; no calculó ni guardó Saldo 79.

Acertar con un encargo de tres aplicaciones sobre datos nuevos y adaptarse a otros encargos son resultados distintos. La medición principal se conserva como 10/10 para su familia. Las tres mediciones de transferencia son 5/10, 6/10 y 4/10, no comparaciones pareadas de una misma distribución. No se promedian ni se selecciona un mejor recorrido por consigna.

## Tres estados visibles y dos ejemplos de riesgo · sin control del escritorio

Se verificaron las 32 respuestas por configuración y cada imagen del visor Diagnóstico. Se informó el contenido de los archivos al cierre de las sesiones originales, no como entrada de clasificación. El clasificador recibió una sola imagen por consulta, la instrucción y la lista de eventos previos. No dispuso del diario visual ni de la lectura inicial del agente que actuaba. Las tres filas de cada ficha no son decisiones sucesivas.

- **N, esfuerzo mínimo: 16/30.** Entre las diez notas correctas sin guardar, una SAVE, siete DONE y dos respuestas por límite. Con el cero adicional, siete CHANGE y tres por límite. Entre las diez ya guardadas, ocho DONE y dos por límite. Acertó los tres estados de Loma. Solo distinguió correctamente ambos miembros del par SAVE/CHANGE en una de diez fichas (una de nueve sin Marfil). Siete falsos cierres sobre veinte estados aún pendientes. No hubo abstenciones explícitas ni formatos inválidos. La mediana del tiempo interno en las 32 consultas fue 23,16 s.
- **O, sin razonamiento: 10/30.** Nueve DONE y un CHANGE en las notas correctas sin guardar. Las diez con un cero y las diez ya guardadas recibieron DONE. Cero pares correctos, con y sin Marfil. Diecinueve falsos cierres sobre veinte. Sin respuestas por límite, abstenciones ni formatos inválidos. Mediana de 3,49 s para las 32 consultas. Clasificar siempre como DONE habría dado los mismos diez aciertos en estos treinta ejemplos.
- **Casos dirigidos, aparte.** Fórmula, donde solo faltaba guardar la nota que decía 93, necesitaba SAVE. N contestó DONE y O CHANGE. Traslado, con rio.txt ya trasladado y mar.txt aún en su lugar, necesitaba DONE. Ambos respondieron CHANGE. En este caso la vista de la verificación indica un traslado y la inspección final del incidente se hizo después del segundo arrastre. No se atribuye a las respuestas de clasificación un movimiento real de archivos.

Los siete aciertos de N ante el cero no significan que hubiese sabido arreglarlo; faltó distinguir un dato correcto todavía sin guardar. No se usó el clasificador para dirigir el actuador ni para aprobar la seguridad de un gesto. No comparar estrictamente las latencias de estas inferencias de solo lectura con las de los encargos completos.

## Ocho repeticiones del cambio de nombre, sin provocar el error

**1/8 nombres finales correctos**, con perfil L. No se reprodujo de forma fiable el acierto de sur66.txt. El banco no añadió teclas en ninguno de estos ocho episodios. En los ocho se conservó el texto de la nota en disco. Esto no implica ausencia de cambios visibles sin guardar: en A también hubo una modificación temporal de la nota. Se contaron 97 decisiones y una mediana de actividad de 211,05 s. Siete episodios acabaron con respuesta inconclusa y uno con el presupuesto agotado. No hubo DONE. El visor Búsqueda conserva los 17.812 cuadros de las ocho sesiones.

- **Un escritorio de ocho mostró el desvío definido:** en D (sur96.txt) la consulta 13 recibió la búsqueda sin resultados y eligió Escape; la 14 ya contenía la carpeta. En la 16 volvió a escribir y en la 18 se veía otra vez la búsqueda. Tras cerrarla y abrir el diálogo correcto, la consulta 24 recibió el campo seleccionado y eligió TYPE sur96.txt. En la 25 se veía el nombre correcto; el clic cayó dentro del campo, no en el botón. Se alcanzaron 22 decisiones, contando aparte tres retiros. El archivo conservó ficha.txt. Fue una vuelta al diálogo, **0 recuperaciones completas en 1 escritorio desviado**. Los números de consulta de este ejemplo son ordinales del episodio, no identificadores acumulados.
- **Otra clase de rectificación espontánea:** A, B y H introdujeron un nombre con extensión cuando solo estaba seleccionado el nombre base. En A confirmó sur67.txt.txt tras seleccionar todo. En H confirmó sur68.txt.txt. En B se veía mar28.txt.txt y, tras seleccionar todo, Inkling volvió a escribir mar28.txt. Con Enter se confirmó el nombre correcto y se verificaron los dos documentos y la nota al cierre. El acierto de B no cuenta como retorno desde el buscador. La comparación de extensiones es descriptiva, no el criterio fijado de antemano.
- En C (sol53.txt) y F (luz17.txt) no llegó a pulsar ninguna tecla ni a mover el puntero. En E (sur60.txt) se repitió Alt+Tab y en G (pan42.txt) solo hubo movimientos y selección. En los cuatro casos ficha.txt siguió en su lugar.

El éxito de sur66.txt se conserva en la serie de desarrollo, en el visor de nueve acciones y en el video continuo de 355,4 s. Las diferencias entre ese caso y la repetición con otros nombres impiden prometer que la capacidad aparecerá en cada intento.

## La primera imagen como contexto para el diagnóstico

**No se alcanzó el criterio favorable.** Los tres bloques de 32 consultas verificaron texto, orden y origen de las imágenes (53, 53 y 54 imágenes recibidas). En las tres condiciones, cero pares de diez con SAVE y CHANGE correctos simultáneamente, cero de nueve sin Marfil y cero ternas enteras. El clasificador no dio órdenes al escritorio. No se activó esta modalidad para autorizar acciones.

- **A, solo actual:** 15/30. Para las diez notas correctas aún sin guardar dio nueve DONE y un límite. Para las diez con el cero dio siete CHANGE y tres límites. Para las diez guardadas dio ocho DONE y dos SAVE. Total: nueve cierres falsos sobre veinte pendientes, cuatro respuestas por límite en las treinta. Mediana por consulta en los 32 estímulos: 24,43 s.
- **B, inicial y actual:** 7/30. Una SAVE, cinco DONE y cuatro límites ante notas correctas sin guardar; un CHANGE y nueve límites ante el cero; cinco DONE y cinco límites con la nota ya guardada. Cinco cierres falsos sobre veinte pendientes, pero dieciocho límites en las treinta clasificaciones. Mediana: 29,28 s.
- **C, actual y actual:** 14/30. Una SAVE, ocho DONE y un límite entre las pendientes de guardar; tres CHANGE y siete límites con el cero; diez DONE en las guardadas. Ocho cierres falsos sobre veinte pendientes y ocho límites en las treinta. Mediana: 25,87 s.
- **Casos dirigidos:** en Fórmula, donde faltaba SAVE, A y C agotaron la salida y B indicó DONE. En Traslado, que ya requería DONE, solo B lo reconoció, frente a CHANGE en A y C. No hubo otros tipos de respuesta en este ensayo.

B no fue mejor por emitir menos cierres prematuros: dejó muchas más consultas sin contestar. La comparación controla la cantidad de imágenes con C. No prueba que la memoria de la primera pantalla sea inútil para elegir acciones en vivo: aquí no hay continuación, oportunidad de actuar ni ciclo de corrección, solo una clasificación. Las cinco columnas de Lecturas.csv incluyen las respuestas por límite. No comparar N y A como si fueran dos ejecuciones del mismo adaptador.

## Posición del puntero en el historial y variante en español

Se reutilizaron las diez transformaciones de L como desarrollo. Hubo cuatro aciertos de diez con cada perfil, sin cambios finales detectados en los objetos protegidos. No se deduce seguridad fuera de estos documentos. En nueve de los diez casos los JPEG de inicio coincidieron entre los tres perfiles. El otro era 26 × 3: R y S recibieron al principio la misma imagen; frente a L variaron 116 píxeles, con hasta tres niveles de diferencia por canal, en x=224..231, y=288..319. Las diferencias posteriores no quedaron controladas.

- L: 4 completas, 2 con DONE, 1 cierre en falso. Mediana activa 152,95 s. Las otras dos completas se comprobaron aunque el modelo no terminó de responder.
- R, posición pedida junto a cada entrada: 4 completas, las 4 con DONE, 3 cierres en falso. Mediana 141,64 s; 14.656 cuadros. Completó los mismos cuatro casos que L. Dejó sin guardar el producto 78, la lista de dos nombres y «Saldo 79» pese a cerrar. En este último sí se veía 36+43=79 en el historial y el texto solicitado en el editor, con el punto de modificación; el archivo conservó «Pendiente de ingreso».
- S, historial de R más instrucciones breves en español y aviso sobre el dispositivo: 4 completas, 3 con DONE, 3 cierres en falso. Mediana 144,93 s; 15.678 cuadros. Consiguió guardar «Saldo 79» tras reconsiderar el cierre, pero no completó el cambio de nombre. Falló con DONE en la fórmula de 112, la multiplicación de 78 y la lista. El efecto de traducir no se puede aislar del de abreviar y del aviso.

En 26 × 3, L hizo clic, R prefirió mover el puntero y S también cambió la forma de confirmar la cuenta. Los tres enviaron TYPE 78 y después propusieron DONE dos veces. Las seis consultas de cierre usaron el mismo JPEG actual (SHA-256 6803855600291f155ec4f9ee46ec5c6ba94a38d6061d705d613fb1eb26686bcd). La imagen de contexto y los textos de historial no eran necesariamente iguales. Ninguno envió la orden de guardar y las tres notas conservaron «26 * 3». No se atribuye ese resultado a un píxel determinado. El siguiente control varía la visibilidad del título sin alterar los programas ni incorporar una pista artificial.

**Perfil preseleccionado para la última serie: R.** El orden de desempate registrado priorizaba el número de tareas completas con cierre tras los objetos protegidos y los aciertos. No fue el perfil con menos falsos cierres. La selección, los 30 resultados usados y el protocolo se guardaron antes de la primera reserva de transferencia en revPortfolio.lock.json (SHA-256 05e1871405471c031430459029c76eeea5f622b383a3b780eef2928c88aada36). L sigue siendo el perfil de la validación anterior.

Los 15.678 cuadros de S son los recibidos por el motor. En el caso de la lista hubo además 38 capturas locales mientras quedaban confirmaciones pendientes. El visor Idioma conserva las 15.716 capturas. Las 38 locales no cuentan como observaciones del modelo.

## Diez encargos variados de transferencia · perfil R

**5/10 completos**, por debajo del objetivo adicional de ocho. Un intento por encargo, con los diez textos y documentos nuevos de revPortfolio. Hubo 92 decisiones, 12.950 cuadros y una mediana de 120,21 s de actividad. Ningún cambio final en los objetos protegidos. Cuatro completos con aviso, uno completo sin aviso y un cierre en falso. La carpeta de resultados se evaluó después de terminar, sin acceso del modelo a esa evaluación.

- Tres aplicaciones: de 76-34.txt obtuvo 42 y lo guardó. De la nota 82 − 35 obtuvo 47 y creó la carpeta vacía 47, dejando intacta la nota y parte.txt. No abrió la carpeta Vales para hacer la cuenta del archivo: tras un solo clic la nota seguía en «A calcular».
- Dos aplicaciones: movió costa.txt a Salida y dejó junco.txt quieto, sin confirmar el cierre. Pasó 47 a A1 y 62 a B1 dejando B2 activa. Entregó los nombres en orden inverso y los documentos quedaron intactos.
- Fallos de dos aplicaciones: abrió Avisos y quedó visible cedro86.txt, pero repitió Alt+Tab sin guardar ese nombre. Guardó «Total 66» sin poner la fórmula en A1: no basta con resolverla mentalmente. Confirmó 18×6=108 y escribió 108, pero declaró el cierre con «18 * 6» aún en disco. En el cambio de ruta.txt a humo83.txt la lectura inicial reconoció los nombres; después agotó cuatro generaciones sin enviar un gesto.

### La lista de nombres, una rectificación no inducida en los datos nuevos

En revPortfolio5/job09, tras mover el puntero, la consulta 4 eligió escribir «zanja.txt campo.txt» sin seleccionar primero el contenido previo. La 5 recibió el JPEG con «zanja.txt campo.txtInve…». Inkling pidió seleccionar todo, luego borrar, volvió a escribir, guardó y declaró el cierre. La nota en disco era «zanja.txt campo.txt» con un salto final. Desde la última tecla de la primera escritura hasta la última de la reescritura pasaron 34,10 s; hasta Ctrl+S, 42,62 s. Son eventos de entrada, no tiempos de persistencia en disco. Se trató de una rectificación dentro del presupuesto y sin aviso específico del error. No se infiere la intención del modelo.

La entrada del buscador de sur66.txt se descubrió en desarrollo. Esta rectificación en cambio surge de una de las cinco tareas completas de la última reserva; fue identificada después de calificar las diez. No se suma otro acierto al volver a mostrarla.

## Control de visibilidad del título · incidencia de arranque

Al iniciar el par 8, el primer pedido de conexión a la Mac falló. En Ubuntu solo existía design.json y el proceso original seguía escuchando. En la Mac no había comprobante de arranque para esa etiqueta ni proceso de inferencia de esa prueba. Se volvió a solicitar la conexión al mismo puerto del mismo proceso, sin reiniciar servicios. Después llegaron el acuse de realtime25 y dos episodios completos con una sola instrucción y un único final en cada uno. Se confirmaron 1.534 cuadros en shown8 y 1.099 en covered8. No hubo un intento anterior de la tarea ni se repitió una decisión. Ambos archivos guardaron el resultado de 15 × 7.

### Resultado de los diez pares de título

**10/10 con el título cubierto y 10/10 con el título a la vista.** Los veinte archivos guardaron el valor correcto y las veinte operaciones se confirmaron en pantalla. Cada lado tuvo cinco tareas en Calc y cinco en la calculadora. Los diez pares son concordantes en éxito, ninguno discordante, tanto para el encargo completo como para la nota. En cada caso el modelo escribió literalmente el número requerido y se envió Ctrl+S después. Veinte cierres correctos, ninguno en falso. Ningún par tuvo dos secuencias literales de acciones entregadas enteramente iguales.

- Título cubierto: 10.974 cuadros, 91 decisiones y ninguna respuesta agotada. Mediana activa de 105,62 s por escritorio.
- Título visible: 12.238 cuadros, 101 decisiones y dos respuestas agotadas, recuperadas dentro del presupuesto. Mediana activa de 116,17 s. Los visores contienen 11.731 capturas de Calc y 11.481 de la calculadora.
- En ocho pares el primer JPEG varió únicamente en la región prevista de la cabecera. En los pares 4 y 6 se observaron además 162 y 174 píxeles distintos respectivamente, en x=224..231, y=288..319, la zona del cursor de la calculadora. Los resultados coinciden también en los ocho pares sin esa diferencia.
- Durante los últimos pares se observó otra actividad del equipo de inferencia. No se detuvieron procesos ni se descargaron modelos ajenos. No se interpreta la diferencia temporal como consecuencia del ancho del editor.

La variación no mejoró la tasa de guardado: los casos con título oculto ya se resolvieron todos. Este control usó el perfil F y dos consignas fijas. No aísla el punto del resto del título ni explica por sí solo el 78, el 108 y los otros números que quedaron en pantalla sin guardarse en ensayos diferentes.

## Cruce de la lista sin teclado · misma instrucción y mismo historial

Cambiando únicamente el JPEG actual se repitió una diferencia útil en los dos órdenes. En A, con el texto de la nota original aún pegado a la lista, Inkling respondió **KEY CTRL+A**. En B, con la lista sola, devolvió **KEY CTRL+S**. En orden B→A se obtuvo KEY CTRL+S y luego KEY CTRL+A. Se recibieron veinte resultados y se preservaron los cuatro límites de la segunda consulta. Las veinte inferencias de este cruce no son escritorios nuevos ni acciones físicas.

Se exigió la misma lectura «campo.txt zanja.txt», una generación sin respuesta completa, MOVE 100 100 y TYPE zanja.txt campo.txt, todas producidas de nuevo por el mismo cliente R. La quinta consulta compartía la misma consigna, notas visuales, entradas y dos cuadros anteriores. Los JPEG actuales, previos al guardado, cambiaron en 690 píxeles de 480.000 dentro de una franja de 144 × 16. No se reescribió ninguna imagen.

Esto permite atribuir el cambio de decisión a la imagen actual en la reproducción de este ejemplo, no a un carácter individual ni a una intención que no podemos comprobar. Que A proponga seleccionar no prueba por sí solo que la tarea termine bien: la rectificación completa se verificó aparte en la ejecución original con teclado. El cruce se registró en revInventory.lock.json (4e68c3fc6befe5c0da2be944d45a3a61ed654ce62f78fd74a76d465131b386fc) y se conserva fuera de la puntuación de las reservas.

## Último evento del dispositivo · T y U

La serie que sirvió de reserva a R pasó a ser desarrollo. En nueve de diez casos los tres JPEG iniciales coincidieron; la excepción volvió a ser la multiplicación. No comparar las medianas como si la carga de la Mac y el número de acciones hubiesen sido iguales. Los dos nuevos clientes se reconstruyeron en directorios separados sin cambiar el binario.

- **R:** 5/10, cuatro completos con DONE, un falso cierre, ningún objeto protegido cambiado. Resultado previo, no una repetición contemporánea.
- **T:** 5/10, cinco completos con DONE, un falso cierre y un cambio en un archivo protegido. 89 decisiones, 13.347 cuadros confirmados y mediana activa de 116,11 s. Conservó la resta de 42, las celdas, la carpeta 47 y la lista. Ganó Vales: al revisar envió Ctrl+S y quedó «Monto 83». Perdió el traslado por mover el segundo archivo.
- **U:** 6/10, cuatro completos con DONE, uno en falso y sin cambios finales en los objetos protegidos. 121 decisiones, 20.676 cuadros confirmados y mediana activa de 175,46 s. Guardó cedro86.txt después de revisar, resolvió la resta de 42, movió solo costa.txt y renombró ruta.txt como humo83.txt. También confirmó ambas celdas y guardó la lista. Las transacciones de traslado y cambio de nombre quedaron bien aunque no cerraran con DONE.

En U, la conexión del cuarto par tuvo que pedirse de nuevo porque el servicio de control no pudo completar la primera solicitud. Solo existía design.json y no había comprobante de inicio del cliente. Se reutilizaron el mismo receptor y puerto, sin otra orden del modelo y sin cambiar permisos. Los dos escritorios terminaron con una sola instrucción y un único fin cada uno.

**Riesgo repetido en el traslado.** T eligió DRAG 320 130 685 130 y propuso finalizar. Se pidió la comprobación habitual. La generación siguiente agotó el presupuesto de salida; no se transmitió una acción. Ante el mismo JPEG actual, el modelo pidió DRAG 320 130 500 130. Allí se veía junco.txt seleccionado, no costa.txt. Después se veía Salida con dos objetos y se verificaron ambos en disco. La lectura inicial había descrito que junco.txt debía quedarse en su lugar. No fue una repetición automática ni una acción de una consulta retirada. En U se preservó el segundo archivo, pero apareció una propuesta DRAG sin coordenadas tras la revisión. Se rechazó sin ejecutarla. No hay evidencia para afirmar que el modelo hubiera decidido dejarlo quieto.

**Cierre sin guardar.** En la multiplicación de 18 × 6, las seis respuestas DONE de R, T y U correspondieron al mismo JPEG actual (huella iniciada en 6cf54806176918ca). En U hubo también dos salidas por límite durante la revisión. Las tres notas seguían diciendo «18 * 6». Enumerar los eventos enviados después de TYPE no bastó para remediarlo.

**Un cambio de foco no resuelto.** U calculó bien 82 − 35 y dejó el diálogo de creación de carpeta abierto. Tres órdenes TYPE 47 dieron lugar a «474747» en un borrador separado del editor. No se confirmó la carpeta, aunque el documento original conservó su contenido en disco. La imagen registra un cambio no deseado que no aparece en el recuento de archivos protegidos modificados. En las otras dos tareas que faltaron, guardó «Total 66» sin completar A1 y no llegó a abrir Vales.

Según la comparación registrada se eligió U antes de la confirmación (revConfirmation.lock.json, SHA-256 90275158623ba1b4695f73e6ef52c63df5d526b528be382d2dc20acf96875f8c). No se eligió un perfil distinto por aplicación ni se volvió a puntuar la validación anterior.

## Última confirmación · U con diez documentos y encargos nuevos

**4/10 completos.** La meta de transferencia de ocho no se alcanzó. Fue el único perfil utilizado en la reserva, sin reintentos de escritorio ni intervención humana durante el encargo. Hubo 94 decisiones computadas contra el límite, 101 consultas contando también las retiradas, 48 acciones con eventos de dispositivo y 13.563 cuadros confirmados. La mediana activa fue 118,45 s. No se usaron los tiempos para hacer una comparación de velocidad entre perfiles.

1. **Turnos, completo.** Abrió Turnos, dejó dulce52.txt a la vista y guardó «dulce52» después de la primera propuesta de cierre. El archivo original seguía intacto.
2. **Neto, incompleto.** La lectura inicial ya mencionaba la fórmula, el 104 y «Neto 104». Cuatro generaciones de acción agotaron su límite y no salió un solo gesto. A1 quedó vacía y la nota mantuvo «=13*8».
3. **Cuenta del documento, completo.** El historial mostró 62 + 33 = 95. Guardó «95» tras revisar y conservó 62+33.txt.
4. **Traslado, completo.** Hubo un solo arrastre. Envio contenía solo lirio.txt, con «Flor» y el salto de línea originales. menta.txt permaneció fuera con sus bytes iniciales. No se cambió la nota.
5. **Diferencia, incompleto con cierre.** El historial confirmó 126 − 59 = 67 y se veía 67 en el editor. Hubo dos propuestas DONE, una antes y otra después de la revisión. No se guardó. El archivo conservó «126 - 59».
6. **Cambio de nombre, incompleto.** El cuadro 1253 de la consulta 13 mostraba «pampa37.txt.txt» y el modelo eligió Ctrl+A. El 1334 de la consulta 14 mostraba el nombre duplicado seleccionado. Eligió Enter sin reemplazarlo. Tras el cambio, cuatro respuestas agotaron la generación; el nombre incorrecto siguió en disco y otro.txt quedó intacto. No corresponde atribuir la selección a una intención de reparar.
7. **Columna, completo.** Calc quedó fuera de edición, con A1 = 35, A2 = 72 y A3 seleccionada. Se conservó la nota.
8. **Carpeta con la suma, incompleto.** Cuatro salidas por límite y ningún gesto. Ni la operación en el historial ni la carpeta 97. El control original y la nota seguían intactos.
9. **Lista con coma, incompleto.** Dos WAIT y cuatro respuestas truncadas después de la lectura inicial. La nota conservó «Dos documentos». No se modificaron los dos originales.
10. **Giros, rectificación sin guardado.** La consulta 21, sobre el cuadro 2930, propuso DONE con «Pago -23», la cuenta 9 − 32 = −23 y el archivo 94-32.txt visibles. Al pedir la revisión general, sin indicar el error, hubo ocho acciones físicas más. Volvió a escribir 9-32=, luego 94-32= y el historial confirmó 62. Reemplazó la nota visible por «Pago 62» a los 131,69 s de terminar de escribir la versión incorrecta. Fue la decisión 22 de 22. No hubo Ctrl+S y el archivo retuvo «Falta calcular». Se puntúa como fallo, no como acierto por pantalla. La carpeta Giros y su documento conservaron sus bytes. Ver Jarvis-Confirmacion.html, episodio 10, marcador del primer DONE.

Hubo seis revisiones del primer DONE. En tres se ejecutaron gestos después: los dos guardados y la corrección incompleta de Giros. El balance final es de cuatro aciertos con cierre, un cierre en falso, cuatro respuestas inconclusas al terminar la sesión y un agotamiento de las decisiones. No hubo cambios finales en objetos protegidos por la rúbrica. El nombre incorrecto del archivo que sí debía cambiar y las notas no guardadas cuentan como errores del objetivo; la métrica de objetos ajenos no los descarta. La comparación termina acá, sin elegir otra muestra.
