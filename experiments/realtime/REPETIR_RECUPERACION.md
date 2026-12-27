# Reproducción y límites del laboratorio

Trabajar solo en el worktree jarvis-realtime y con datos sintéticos. La raíz de laboratorio R se encuentra en build/lab/recovery dentro del worktree. Los archivos de prueba, videos e imágenes no están en Git. El paquete interactivo no lleva los pesos ni la carpeta de trabajo de las máquinas.

## Inspeccionar la evidencia sin GPU

Descomprimir el ZIP entero en una carpeta nueva y abrir Inicio.html. En la portada se puede alternar entre 940, 94 antes de guardar y 94 después del guardado. Las tres imágenes proceden de las consultas 11, 13 y 15 de Lago, no son fotos reconstruidas. El punto en el título es una pista visual; la constatación de que el archivo quedó guardado se hizo fuera del agente al final. El video contiene diez tomas de seis segundos, con su reloj de ensayo y sin audio ni aceleración. La posición temporal de una toma no implica continuidad con la anterior.

En Ubuntu, desde la carpeta extraída, verificar las huellas con «sha256sum -c SHA256SUMS.txt». No se requiere iniciar Ollama ni acceder a los equipos del laboratorio. La lista de huellas comprueba integridad de archivos, no la autenticidad de una firma digital.

Para contrastar con los originales en Ubuntu, desde el worktree que tiene los registros:

~~~sh
R=build/lab/recovery
python3 experiments/realtime/desktop_recovery.py freeze
python3 experiments/realtime/desktop_recovery_transfer.py freeze
python3 experiments/realtime/desktop_recovery_second.py freeze
python3 experiments/realtime/desktop_recovery_check.py "$R/revHold3"
python3 experiments/realtime/desktop_recovery_transfer_check.py "$R/revMix2"
python3 experiments/realtime/desktop_recovery_replay.py check "$R/revReplayAB" AB
python3 experiments/realtime/desktop_recovery_replay.py check "$R/revReplayBA" BA
python3 experiments/realtime/desktop_recovery_compare.py "$R"
python3 experiments/realtime/desktop_recovery_delivery.py "$R"
~~~

Los dos últimos comandos verifican las publicaciones locales ya generadas. No usar la opción de construcción sobre una entrega existente. El paquete no sustituye los registros completos ni permite recalificar por sí solo el contenido de las carpetas. Para los archivos ya calificados no repetir los argumentos de lectura manual.

## Ejecuciones adicionales

Seguir OPERAR.md antes de iniciar el escritorio de prueba y usar una carpeta nueva. No activar el entorno sobre el escritorio personal. U y M representan los dos extremos privados ya autorizados, P es el puerto efímero impreso por Ubuntu. TAG tiene que ser alfanumérico y no haberse utilizado en ninguno de los dos equipos. Abrir una sola pareja por vez. El cliente F contiene desktop_reflect.py, desktop_contract.py y desktop_reactive.py tal como quedaron en el conjunto original de recuperación.

Ejemplos de lanzamiento en Ubuntu desde la raíz del worktree, eligiendo una sola alternativa y usando siempre un TAG distinto:

~~~sh
R=build/lab/recovery
MODO=proof-journal2-anchor-minimal
python3 -u experiments/realtime/desktop_recovery.py run "$R/$TAG" "$U" "$M" marea "$MODO"
python3 -u experiments/realtime/desktop_recovery_transfer.py run "$R/$TAG" "$U" "$M" 1 "$MODO"
python3 -u experiments/realtime/desktop_recovery_second.py run "$R/$TAG" "$U" "$M" 1 "$MODO"
~~~

En la Mac, desde la copia experimental src, lanzar el cliente correspondiente:

~~~sh
MODO=proof-journal2-anchor-minimal
env PYTHONPATH=build/lab/revClientF:experiments/realtime caffeinate -i python3 -u -m desktop_node "$U" "$P" realtime25 "$TAG" "$MODO"
~~~

El control anterior de tres ventanas usa envelope-journal2-anchor-minimal en ambos extremos. No se debe cambiar el modo entre la apertura de la conexión y la recepción del último cuadro. Los resultados del conjunto fijo permanecen cerrados: una nueva ejecución no forma parte de esa reserva. Los registros de validación atan el diseño, orden y versión a etiquetas exactas; no cambiar las etiquetas de un registro para reutilizar una calificación.

## Mensajes alternativos

La variante G se construye a partir del módulo original de F. En una carpeta vacía que no esté dentro de otro repositorio, poner una copia de desktop_reflect.py y aplicar exclusivamente desktop_recovery_briefing.patch con git apply --no-index --check y después con git apply --no-index. Comprobar el archivo resultante antes de usarlo. Un comando exitoso de Git no es suficiente: si el directorio temporal está bajo la raíz de otro repositorio, puede omitir las rutas del parche. Comparar siempre las huellas efectivas.

- Fuente F: 5e04b6838099d1fbb483df0b8e679cf1da979db839c55d3f45d438473f8259f9.
- Fuente G: 36b3ec6e88db37cc7db9d19c157fe76f3ad54630783969f5c1b08b2053baecff.

El archivo resultante queda solo en build/lab/revClientG dentro de cada copia experimental. Para esta variante el orden es PYTHONPATH=build/lab/revClientG:build/lab/revClientF:experiments/realtime. No reemplazar la fuente de F ni añadir ese valor al entorno del sistema. El protocolo no identifica por sí solo la versión de los textos: en los nuevos ensayos se cotejan también las huellas de los módulos cargados por la Mac antes y después de cada pareja.

## Pruebas sin conexión

Desde experiments/realtime en Ubuntu con las dependencias del laboratorio ya instaladas y sin una sesión real de operador:

~~~sh
xvfb-run -a -s '-screen 0 1280x800x24 -nolisten tcp' env JARVIS_NESTED_DISPLAY=1 python3 -m unittest discover -q
~~~

La prueba de escritorio y el control de presentación usan servidores X aislados. El ejecutor no conoce resultados esperados. Las comprobaciones posteriores leen las trazas, las pantallas finales y los documentos de las escenas ya cerradas.

## Dar una orden propia sin tocar el panel continuo

desktop_recovery_once.py usa los mismos programas aislados y el modo de la reserva principal. No es el panel de dictado o de cambios de orden: deliberadamente admite una sola consigna. No usar el modo proof con desktop_console.py. El panel ordinario no inicializa la lectura y la revisión de este protocolo. Los modos predeterminados no se modificaron.

Desde la raíz del worktree en Ubuntu, con U y M como en OPERAR.md, elegir una etiqueta alfanumérica nueva en **ambos** equipos. Los datos son sintéticos, no apuntan a archivos locales y no deben contener credenciales. El lanzador lee un único objeto JSON por entrada estándar hasta EOF. Solo incorpora goal y note, sin programas ni archivos del usuario. El ejemplo siguiente tiene una redacción diferente de la prueba de diez fichas.

~~~sh
TAG=EnsayoMirlo
python3 -u experiments/realtime/desktop_recovery_once.py run "$TAG" "$U" "$M" mesa <<'ORDEN'
{"goal":"Leé la nota. En Archivos creá la carpeta que pide, resolvé la operación en la calculadora y dejá visibles la operación y el resultado. Guardá en la nota solo ese resultado, conservando el resto del directorio.","note":"Carpeta: Mirlo\nCuenta: 72 - 18\n"}
ORDEN
~~~

En la Mac, en la copia de compilación experimental, con P igual al número que imprime el primer comando (antes de los 120 segundos de conexión):

~~~sh
TAG=EnsayoMirlo
env PYTHONPATH=build/lab/revClientF:experiments/realtime caffeinate -i python3 -B -u -m desktop_node "$U" "$P" realtime25 "$TAG" proof-journal2-anchor-minimal
~~~

En Ubuntu, terminada la sesión, volver a comprobar los registros con:

~~~sh
python3 experiments/realtime/desktop_recovery_once.py check "$TAG"
~~~

El informe «Sin calificar» es intencional. Comparar final-view.png con la consigna y examinar home/Referencia.txt y home/work dentro de build/lab/practice/ETIQUETA/practiceleft. En espejo se usa practiceright. Para este ejemplo se espera que el historial de la calculadora muestre 72 − 18 = 54, que la nota guardada contenga solo 54, que la carpeta Mirlo esté vacía y que guia.txt siga intacta. La comprobación de integridad verifica que los archivos y registros no hayan cambiado desde el cierre, no que Inkling haya tenido éxito. Ninguna de estas respuestas esperadas se entrega a la Mac.

Disposiciones: mesa y espejo (Archivos, calculadora y nota, con guia.txt); calc (calculadora y nota); sheet (Calc y nota); files (Archivos y nota, con guia.txt y Caja/hoja.txt). No se inicia un navegador. Cada ensayo crea un entorno propio. No se admiten rutas, comandos de lanzamiento ni etiquetas ya usadas. La aplicación recibe solamente la nota generada como documento de prueba. Se aplican el mismo presupuesto de 22 decisiones y un plazo de 540 s por escritorio. Los archivos de resultados quedan en Ubuntu y no se incorporan a Git.

## Material para contrastar variantes

- Aplicar cada parche por separado sobre F, según el procedimiento anterior. Nunca encadenarlos. Para H: desktop_recovery_immediate.patch, SHA-256 del módulo d26f2e35cdf11797252b32a6e5c697e3fa05cc5862cd2e6ab70e0783b71f9e93. Para J: desktop_recovery_repetition.patch, ff07b884916a27ed8eb30cb4c2884c70ea1743a1983789b4e5ce30580183df32. En cada caso sustituir revClientG por el directorio de ese perfil en el PYTHONPATH temporal. En la Mac se comprueban siempre el módulo de lectura, desktop_contract y desktop_reactive.
- Se pueden revalidar las mediciones de la serie comparativa y la elección cerrada desde la raíz del worktree sin cargar un modelo:

~~~sh
R=build/lab/recovery
python3 experiments/realtime/desktop_recovery_family_check.py "$R/revBrief1"
python3 experiments/realtime/desktop_recovery_family_check.py "$R/revDirect1"
python3 experiments/realtime/desktop_recovery_selection.py "$R"
python3 experiments/realtime/desktop_recovery_family_check.py "$R/revFresh1"
python3 experiments/realtime/desktop_recovery_interference.py check "$R"
~~~

Las etiquetas acabadas en 1 corresponden al primer par de cada serie, y se puede consultar también 2 a 5. Los resúmenes de elección e interferencia comprueban todas las parejas correspondientes. Requieren las trazas locales, no incluidas en el ZIP.

## Verificar la evidencia de Caja

Para las dos parejas de control, desde la raíz del worktree de Ubuntu:

~~~sh
R=build/lab/recovery
python3 experiments/realtime/desktop_recovery_box.py freeze
python3 experiments/realtime/desktop_recovery_box_check.py review "$R/revHidden1"
python3 experiments/realtime/desktop_recovery_box_check.py review "$R/revHidden2"
~~~

El primer JPEG, la secuencia anterior a la revelación y la lectura inicial se comparan con sus respectivas huellas. La entrada de cada marcador se numeró por consulta dentro del episodio y no por número de fotograma o identificador acumulado entre las dos tareas. La lectura de la calculadora es la última confirmada. El visor de Caja permite ampliar el JPEG original en cada momento.

## Últimos contrastes y archivos de entrega

- K: aplicar solo desktop_recovery_caution.patch sobre la fuente F; la huella resultante del módulo es cf21e25167e478b5a1da237c78648bdccdeda3573aee74c6318a3cd115307a2f. L: aplicar solo desktop_recovery_focus.patch sobre F; huella f2f89ced17c77f233fc77a238ac1fca6f78c31ae2a17e08e2d8fa7a388469911. No se aplican unos sobre otros. Para una repetición aislada de K o L, el módulo resultante debe estar en build/lab/revClientK o build/lab/revClientL de la Mac y esa carpeta debe preceder a revClientF:experiments/realtime en PYTHONPATH. Los dos se ejecutan con el mismo cliente y el mismo modo que F.
- En Ubuntu, para replicar el primer par con un TAG nuevo, el lanzador de K y L en desarrollo es desktop_recovery_second.py. La última serie usa desktop_recovery_variety.py, con los mismos argumentos. Los nombres de registros del ensayo cerrado no son plantillas para renombrar sesiones. Las huellas, documentos y etiquetas originales quedan en el laboratorio.
- Los perfiles se contrastan por grupos completos. El registro de la última validación se tomó antes de iniciar K o L y se conserva en variety.lock.json. La selección y la verificación de la versión elegida se conservan por separado en revNovel.lock.json. Los datos de entrada usados para preparar el escritorio no llegan al modelo como parámetros.
- Comprobación de solo lectura después de completar ambas comparaciones y la validación, desde la raíz que conserva los registros:

~~~sh
R=build/lab/recovery
python3 experiments/realtime/desktop_recovery_caution.py "$R"
python3 experiments/realtime/desktop_recovery_variety.py freeze
python3 experiments/realtime/desktop_recovery_variety_check.py review "$R/revNovel1"
python3 experiments/realtime/desktop_recovery_delivery.py "$R"
~~~

El cuarto comando coteja el ZIP completo con los registros. No usar register, select, export ni build para revalidar los artefactos: son operaciones de creación.

### Tabla de episodios

Resultados.csv es una tabla UTF-8 con marca de codificación, punto y coma y coma decimal. Cada fila corresponde a un episodio distinto de un visor de la entrega; las explicaciones cortas y el video reutilizan episodios sin duplicar filas. Los archivos de entrada, las carpetas personales, las credenciales y los archivos de bloqueo no se distribuyen. El informe incluye mediciones auxiliares que no se exportan en los visores. No mezclar las series ni promediar filas como si fueran muestras independientes.

- Filtrar por visor. El campo completo refleja el juicio posterior; cierre representa lo que declaró el cliente y puede ser done con completo=0. Registro es una etiqueta relativa de laboratorio, no un enlace a una carpeta incluida.
- verificacion_pedida marca la reconsideración del primer DONE. acciones_despues_verificacion cuenta las órdenes que enviaron eventos físicos después de esa marca. En blanco indica que no hubo tal revisión, no que el modelo confirmara el resultado. Un arrastre cuenta como una acción, no como la suma de movimientos del puntero.
- Capturas incluye la cámara local. Cuadros confirmados cuenta acuses y cuadros usados, imágenes de referencia de inferencia según el auditor. No equivalen a decisiones acertadas. Inicios tras retiro no mide deshacer un gesto iniciado antes del retiro. La última columna es la huella SHA-256 del registro events.jsonl en el laboratorio, no de la propia fila.

## Rectificación sin intervención y clasificación sin dispositivos

Desde el worktree de Ubuntu con la evidencia original:

~~~sh
R=build/lab/recovery
python3 experiments/realtime/desktop_recovery_search_check.py discovery "$R"
python3 experiments/realtime/desktop_recovery_detour.py "$R"
python3 experiments/realtime/desktop_recovery_search.py freeze
for i in 1 2 3 4; do
  python3 experiments/realtime/desktop_recovery_search_check.py review "$R/revSearch$i"
done
python3 experiments/realtime/desktop_recovery_readonly.py check "$R" N
python3 experiments/realtime/desktop_recovery_readonly.py check "$R" O
python3 experiments/realtime/desktop_recovery_diagnostic.py "$R"
~~~

El primer comando coteja la sesión de desarrollo con sus registros y sus archivos; el segundo reconstruye el visor breve en memoria y exige coincidencia exacta. El tercer comando solo calcula la huella de las ocho notas nuevas y sus escritorios. El bucle revalida los ocho encargos sin repetirlos. Las marcas de búsqueda, regreso y edición son lecturas visuales del asistente sobre las capturas originales, no etiquetas que entienda el controlador. La marca es un ordinal de consulta que empieza en uno en cada episodio; las consultas canceladas también ocupan posición, pero no cuentan como decisiones entregadas. La validación cruza la secuencia con los identificadores reales de los eventos enviados. Para ver la escena completa original, abrir Foco, sexto episodio. Las ocho repeticiones tienen una colección propia.

El lanzador de las repeticiones es desktop_recovery_search.py con la misma forma de argumentos que desktop_recovery_second.py y pares de 1 a 4. El perfil es siempre L, incluso si otro perfil gana la selección de variedad. No hay tecla inducida. Para cada ejecución se crea una nota y dos archivos sintéticos. Se controlan la nota completa y el directorio final, no el resto del sistema de archivos.

Las dos lecturas retrospectivas se verifican con los últimos tres comandos. Los perfiles N y O son parches independientes sobre F: desktop_recovery_audit.patch (6462385de6e73dfeb3cc6f7822b51d37f6eacad63146c5f89db7b34860955713) y desktop_recovery_audit_direct.patch (c670ae25c1784ae1f7ff504393b6531a008d7c306e49f0446d30112baf57d606). La lista de casos, el orden, el texto, las dos fuentes y las imágenes se comprueban con readOnly.lock.json, las huellas de las consultas y los acuses de cada cliente. No se abre un escritorio y nunca se ofrece la respuesta al ejecutor de gestos. El visor Diagnóstico distribuye los JPEG de los casos, la consigna, las acciones previas y la clasificación literal permitida o la categoría de rechazo. No contiene un razonamiento interno del modelo.

## Verificar las ventanas de observación y los parches del banco

En el worktree de Ubuntu con sus registros:

~~~sh
R=build/lab/recovery
python3 experiments/realtime/desktop_recovery_multiview.py check "$R"
cd experiments/realtime
python3 -m unittest -q test_desktop_recovery_multiview test_desktop_recovery_route test_desktop_recovery_startup
~~~

El primer comando comprueba los acuses, los bloques y la coincidencia de las observaciones con las imágenes de la prueba previa. Para preparar únicamente el lector de dos vistas se aplicó desktop_recovery_glance.patch a una copia de desktop_window.py (huella resultante b565b12f6907894532beb360f6a04f973645275a6179af80ab574b2f7bd6d759). El directorio revClientV de la Mac contiene esa copia y desktop_recovery_glance.py. Se usa delante de revClientN, revClientF y experiments/realtime en el PYTHONPATH del proceso aislado. No se modificó la ruta del cliente para control real.

Lecturas.csv usa separador punto y coma y codificación UTF-8 con marca. Tiene una fila por observación, no por episodio ni por inferencia. N y O son las dos lecturas de la última imagen. A, B y C corresponden al experimento posterior, con transporte distinto y el mismo recordatorio de orden de imágenes en las tres condiciones. Solo B usa la imagen inicial. Las referencias de Fórmula y Traslado son ejemplos dirigidos; no sumarlas a las 30 observaciones de fichas.

Los dos parches del dispositivo son independientes de los perfiles de lectura. Se ensayaron con copias fuera del árbol fuente y no se aplican al instalar el respaldo. El control de arranque usa una copia de desktop_lab.py. El de foco usa desktop_tandem.py y desktop_actions.py juntos. Para revisar la diferencia sin modificar nada se puede leer el parche en Orca. Los tests aplican la copia, comprueban sus huellas y ejercitan un Xvfb nuevo; no hace falta editar la base del laboratorio ni correr el modelo. Los controles de aplicación de tres ventanas usaron una disposición con calculadora a la derecha: MOVE 600 130, opcionalmente CLICK 108 409 y KEY Escape, luego MOVE 200 250 o CLICK 200 250 y KEY CTRL+SHIFT+N. Esta secuencia fija sirvió exclusivamente para calibrar el dispositivo sin modelo. No es un guion del agente.

## Ver la corrección espontánea en tiempo real

El video Jarvis-SinCortes.webm corresponde a revFocus3/job06, con la misma traza del visor Jarvis-Rectificacion.html. Se abre directamente desde Inicio.html. Desde el comienzo de la reproducción: 4:28, escribe en el buscador; 4:35, cierra la búsqueda; 4:52, selecciona el archivo; 5:00, F2; 5:20, vuelve a escribir el nombre; 5:54, Enter. La espera antes del primer error y las dos revisiones visuales también están en el video. «Cancelación» significa retirada de una inferencia por un cambio de pantalla, no otra orden de usuario. Un círculo rojo añadido en la reproducción señala algunos eventos del puntero. Los rótulos del video son posteriores al ensayo.

El exportador existente lee la última captura disponible en cada instante de su reloj de 10 Hz. Las 3.552 capturas no son los 3.554 cuadros codificados del archivo: la reproducción incluye los instantes de apertura y de cierre. Duración 355,4 s, 1280×800, VP8 en WebM sin audio. Las marcas del visor HTML se miden en cambio desde la primera consulta, no desde que se abrió el registro. Para volver a exportar a un nombre no existente desde el worktree con los datos de Ubuntu:

~~~sh
R=build/lab/recovery
python3 experiments/realtime/desktop_recovery_detour.py "$R"
python3 experiments/realtime/desktop_replay.py "$R/OtraReproduccion.webm" "$R/revFocus3/job06"
~~~

No esperar igualdad binaria de dos codificaciones independientes. Para la distribución se verifica el archivo codificado contra su propia huella y la demostración interactiva contra los JPEG originales. En la portada también figuran dos ampliaciones del diálogo de renombrado. Se ven después de seleccionar el nombre completo y antes de la acción diferente, en los pedidos 11 de nameA y 29 de nameB. El recorte es de presentación; el modelo vio la pantalla completa.

## Historial por posición y reserva de transferencia R/S

El archivo HISTORIAL_RECUPERACION.md fija las condiciones y la prioridad para elegir perfil. Los dos parches parten de F, cada uno en una carpeta nueva. No aplicarlos sobre L ni encadenarlos. Dejar las fuentes base y los archivos de los otros perfiles intactos. Las huellas SHA-256 resultantes de desktop_reflect.py son:

- R, desktop_recovery_receipt.patch: d9b10ed389f83b8749184bb74eb5a7afe26ec1a5f956d0b2d85094d7bdafaa8a.
- S, desktop_recovery_spanish.patch: 557077ce42a8ddb1db5d1c748dfeffe0a9a355fd8a522ebd0a5fb360f19730c4.

Solo para nuevas prácticas con etiquetas no usadas: el lanzador Ubuntu de desarrollo es desktop_recovery_variety.py, y el de la reserva de R/S, desktop_recovery_portfolio.py. Admiten la misma forma de ejecución con run y número de pareja del 1 al 5 que desktop_recovery_second.py. La Mac usa el mismo modo proof-journal2-anchor-minimal. La ruta PYTHONPATH de la variante elegida va antes de build/lab/revClientF:experiments/realtime. Ejemplo para R, desde el directorio experimental de la Mac:

~~~sh
env PYTHONPATH=build/lab/revClientR:build/lab/revClientF:experiments/realtime caffeinate -i python3 -B -u -m desktop_node "$U" "$P" realtime25 "$TAG" proof-journal2-anchor-minimal
~~~

Para verificar las observaciones ya cerradas, sin acceso al teclado ni a la Mac, desde la raíz del worktree de Ubuntu:

~~~sh
R=build/lab/recovery
python3 experiments/realtime/desktop_recovery_portfolio_check.py check "$R"
python3 experiments/realtime/desktop_recovery_delivery.py "$R"
~~~

El primer control vuelve a contrastar los tres perfiles, las dos condiciones nuevas de desarrollo, las observaciones registradas y la serie de transferencia. El segundo valida la distribución completa. Las lecturas visuales posteriores de Jarvis están ligadas a los bytes de cada captura y no sustituyen una revisión humana. La verificación independiente del ZIP por sí solo no requiere los registros originales.

## Edición esencial

Jarvis-Esencial.zip es una selección más pequeña. Abrir su propio Inicio.html en otra carpeta. Contiene el resumen de un minuto, cinco ejemplos interactivos, el informe, las dos tablas y el visor Jarvis-Tres.html. Este último usa las mismas 5.981 capturas de tres episodios de la edición completa. No se crea una observación nueva al volver a incluir un episodio. Los marcadores llevan a la primera revisión de cierre de Trigo, a la entrada de texto en el buscador y al segundo arrastre de archivos, respectivamente. Las filas de Resultados.csv nombran los visores de la edición completa.

~~~sh
R=build/lab/recovery
python3 experiments/realtime/desktop_recovery_essential.py "$R"
~~~

La comprobación desde Ubuntu requiere el ZIP completo y los registros. En la máquina donde solo se reproduce, basta ejecutar «sha256sum -c SHA256SUMS.txt» desde la carpeta descomprimida de la edición correspondiente.

## Título de la nota visible u oculto

El protocolo TITULO_RECUPERACION.md define diez pares. Antes de observar la primera imagen solo cambia el ancho del editor de fondo. Verificar desde Ubuntu las imágenes, acciones y archivos de los pares cerrados, sin conectar la Mac:

~~~sh
R=build/lab/recovery
python3 experiments/realtime/desktop_recovery_title_check.py check "$R"
~~~

Para una nueva práctica separada, elegir el número del par entre 1 y 10 en el comando de Ubuntu; no reutilizar una etiqueta existente ni combinar este ejercicio con las muestras originales. Ejemplo del primero, usando las variables del apartado «Ejecuciones adicionales»:

~~~sh
MODO=proof-journal2-anchor-minimal
python3 -u experiments/realtime/desktop_recovery_title.py run "$R/$TAG" "$U" "$M" 1 "$MODO"
~~~

En la Mac experimental, después de recibir el puerto de escucha, usar F sin los otros perfiles:

~~~sh
env PYTHONPATH=build/lab/revClientF:experiments/realtime caffeinate -i python3 -B -u -m desktop_node "$U" "$P" realtime25 "$TAG" proof-journal2-anchor-minimal
~~~

Los visores Jarvis-TituloCalc y Jarvis-TituloCuenta agrupan las parejas de LibreOffice Calc y de calculadora respectivamente. Dentro de cada par se conserva el orden de ejecución. El verificador no proporciona la respuesta al agente y nunca recupera el teclado.

## Lista de Z a A · reproducción sin entrada física

La sesión completa es el episodio 9 del visor Encargos. Las dos ampliaciones de Inicio.html están extraídas de las consultas 5 y 8, antes de que el dispositivo reciba Ctrl+S. En los dos bloques del control sin actuador cada consulta 5 se genera con la historia de las consultas 1 a 4. No se reproducen las acciones de 5 a 7 para obtener la vista B. La comparación solo tiene sentido si se verifican la instrucción, las respuestas previas, los dos antecedentes visuales y los píxeles recibidos.

~~~sh
R=build/lab/recovery
python3 experiments/realtime/desktop_recovery_inventory.py check "$R"
~~~

El control necesita los registros originales, no la GPU ni el servidor de la Mac. El procedimiento de archivo no habilita nuevas entradas de teclado. No usar play o register para verificar una toma cerrada.

## Historial de la última entrada · desarrollo y confirmación

Las dos variantes se reconstruyen por separado a partir de desktop_reflect.py del perfil F. No aplicar una sobre la otra ni sobre el cliente R. Los nombres de los parches y las huellas del módulo resultante son:

- T: desktop_recovery_recency.patch · e917816dd1758dcf867c302c9e7fbb8678acbc0a2a6ff6a8c2824be40df74f97
- U: desktop_recovery_compact.patch · 5893de8a7aa4b296bb85c58ac2d338e5241c6b78f9aecc80fbd4f9542c1b93d9

Desarrollo: mismos casos de desktop_recovery_portfolio.py. Confirmación: desktop_recovery_confirmation.py. Comparación fuera del dispositivo, sin cargar el modelo:

~~~sh
R=build/lab/recovery
python3 experiments/realtime/desktop_recovery_last_check.py check "$R"
~~~

Para una práctica aparte, con el par 1 por ejemplo, elegir el lanzador correspondiente en Ubuntu. La etiqueta debe ser nueva y privada; M es el extremo autorizado de la Mac y U, en las órdenes de terminal, es la dirección local de Ubuntu, no el nombre de una variante.

~~~sh
MODO=proof-journal2-anchor-minimal
python3 -u experiments/realtime/desktop_recovery_confirmation.py run "$R/$TAG" "$U" "$M" 1 "$MODO"
~~~

En la copia experimental de la Mac, elegir la carpeta del perfil elegido. Ejemplo para U, que se eligió para la confirmación final:

~~~sh
env PYTHONPATH=build/lab/revClientU:build/lab/revClientF:experiments/realtime caffeinate -i python3 -B -u -m desktop_node "$U" "$P" realtime25 "$TAG" proof-journal2-anchor-minimal
~~~

Los controles posteriores de huellas, cierre del cliente y puntuación de la serie original son independientes del lanzamiento. Una práctica nueva no queda incorporada a las listas ni al informe. En el trabajo auditado, cada carpeta de variante tenía una copia del módulo y comprobantes de sus sesiones, sin cambios al servidor habitual.

## Comprobar el catálogo de este sprint

Este control es local, de solo lectura de los registros y sin inferencia. Requiere los directorios originales de Ubuntu, no basta con descargar los ZIP. La lista cerrada abarca los registros de rev* en build/lab/recovery y la práctica OrdenMirlo25. No agrega intentos posteriores. El catálogo local conserva huellas, no es parte del respaldo de fuentes. Ejecutar desde la raíz del worktree:

~~~sh
(
cd experiments/realtime || exit 1
python3 -B - <<'PY'
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
from desktop_catalog import PLANS, proofs, summarize
base = Path("../../build/lab/recovery")
snap = base / "sprint2-catalog-402b5b45781bbedb.json"
raw = snap.read_bytes()
assert sha256(raw).hexdigest() == "402b5b45781bbedb6c3e965b9d2417784da3b09b2a20c5796ac6947b21084603"
data = json.loads(raw)
totals, status, causes = Counter(), Counter(), Counter()
for key, rec in sorted(data["cases"].items()):
    case = base.parent / key
    assert case.resolve().is_relative_to(base.parent.resolve())
    assert rec["context"] == proofs(case.parent, PLANS)
    v = summarize(case)
    assert v == rec["audit"], key
    status[v["status"]] += 1
    if v["status"] == "verified":
        causes[v["closed"]] += 1
        totals.update(v["totals"])
assert dict(status) == data["counts"] == {"verified":235, "incomplete":3}
assert dict(causes) == data["endings"]
assert dict(totals) == data["totals"]
assert totals["sent"] == totals["ack"] == 378046 and not totals["after_cancel"]
print(status, causes, totals)
PY
)
~~~

Las sumas de la distribución cubren los 211 episodios de Resultados.csv; las del catálogo incluyen también 24 sesiones verificadas sin visor. Los tres registros incompletos se controlan por sus huellas y se excluyen de los acumulados. La comprobación no vuelve a interpretar el contenido visual de los JPEG ni reclasifica los aciertos.
