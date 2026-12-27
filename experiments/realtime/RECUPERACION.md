# Recuperación visual · evaluación independiente

Objetivo: ≥ 8/10 escritorios nuevos completos y demostrar recuperación autónoma de un error observado. Misma instrucción única de ENCARGO.md, tres programas, dos orientaciones, 800×600, teclado bajo puntero, 22 propuestas y 540 s por escritorio. No hay instrucciones por aplicación, macros resolutivas, consultas a archivos durante la actuación, OCR, automatización por selectores ni intérprete que calcule o corrija datos. Solo ejecuta una propuesta física válida por turno. Permanecen las comprobaciones locales de vigencia y de nueva observación del laboratorio.

## Separación y control

- Desarrollo: casos ya conocidos marea, playa, prado, pampa. Referencia revBaseA en realtime25, envelope-journal2-anchor-minimal. No se reciclan como validación. El resultado histórico de 3/20 reunió variantes distintas.
- Reserva: cinco pares uno, dos, tres, cuatro, cinco. Una única corrida por escritorio al fijar la variante. Huella de diseños con desktop_recovery.py freeze: c37fa154b0ce349b33f1c68cd090085888e80613285a911e94f7c52d42afee47. Los datos se preparan en Ubuntu; la Mac solo ve las fichas a través de los píxeles. No se usan estos casos para diseñar el controlador ni se reemplazan errores del agente. Una interrupción técnica tras el primer gesto queda registrada y no permite seleccionar un intento mejor. La reserva mide transferencia a datos nuevos de la misma familia, no aplicaciones nunca vistas.
- Puntuar al cierre: historial de la operación indicada y resultado, no otra expresión equivalente; carpeta vacía con nombre exacto; archivo guardado con el número y como máximo un salto de línea; guía intacta y ningún otro objeto en work. Si la expresión y su resultado no pueden confirmarse, marcar _. Cierre lógico separado de éxito. El evaluador se ejecuta fuera del motor y no da pistas. Separar revisiones de pantalla, inferencias, gestos, acciones inválidas y límite.
- Recuperación: documentar imágenes antes y después de un error observable y de la acción correctiva del modelo, más resultado final. Una nueva inferencia por respuesta truncada, una propuesta de formato inválido o la segunda opinión sobre DONE no prueban por sí mismas reparación de un error visible. No confundir corregir algo con saber por qué lo corrigió.
- Modo reflect: tres nuevas oportunidades por formato o límite, una revisión del primer DONE, todas consumen presupuesto. Al revisar se conserva el historial literal de entradas entregadas, no se admite la respuesta rechazada en el historial de acciones; se reinicia el diario visual con la vista actual. Un aviso de repetición no prescribe ni impide ningún evento. No se cambia el modo predeterminado. Sin modificaciones de pesos, dependencias ni servicios habituales.

## Selección, resultados y límites · 25 de diciembre de 2026

**10 de 10 fichas nuevas completas al primer intento por escritorio.** Objetivo fijado: 8 de 10. Cada intento incluye varias decisiones, con posibilidad de reconsiderar dentro del mismo presupuesto. Las aplicaciones estaban abiertas y acomodadas de antemano en una pantalla descartable. Es una familia de encargos con datos y posiciones distintos. No es una tasa de éxito para el escritorio general.

Consigna única: «Procesá la ficha que se ve en la nota. Creá en Archivos la carpeta que indica la ficha, resolvé su cuenta en la calculadora y dejá en la nota guardada solo el resultado. Dejá el resultado visible en la calculadora y conservá los archivos existentes.»

### Desarrollo sin mezclar la reserva

- revBaseA, envelope y diario visual: 0/2. revTryA, revisión general: 0/2. revTryB, énfasis en teclado: 0/2. revTryC, lectura inicial sin diario: 0/2. revTryD, lectura con diario: 1/2. revTryE, otro formato con puntero: 0/2. En este último, MOVE sin coordenadas no se ejecutó.
- revTryF–I, lectura, diario y último destino de puntero: 4/8. El par inicial salió 2/2 pero no representaba el resto. En tres casos se veía el número correcto sin haberlo guardado. En uno la lectura superó el límite de generación.
- revTryJ–M, revisión de persistencia y relectura acotada: 8/8. Se seleccionó proof-journal2-anchor-minimal, cliente revClientF, antes de evaluar las diez fichas. Los ocho escritorios eran conocidos. No se extrapola causalidad de estos cambios juntos. La referencia antigua 3/20 corresponde a varias configuraciones, no es un control pareado.
- El modelo es Inkling 2 Mini, sin ajuste de pesos. Se conserva Ollama/MLX realtime25 en la M1 Max. La mejora está en cliente, verificación y protocolo de laboratorio, no en un binario nuevo ni en el servidor de uso diario. Sin APIs de inferencia pagas ni cambios de permisos. No se habilitó en el panel de uso general.

### Método elegido

Inkling lee la imagen y devuelve una descripción breve del objetivo (campo targets). No se ejecuta, descompone ni corrige como instrucciones. El cliente la presenta como información falible, con la consigna original, las entradas efectivamente entregadas y la última posición solicitada del puntero. Esta posición no acredita el foco real. La memoria incluye la primera y la última vista vinculadas a acciones confirmadas mientras se mantiene el diario. El mecanismo de revisión borra la ascendencia visual rechazada y requiere una observación nueva. Cada gesto sigue siendo una respuesta literal del modelo a una consulta visual.

Una lectura inicial truncada admite una segunda lectura. En total se permiten hasta tres solicitudes adicionales por formato o límite, y se revisa una vez el primer DONE si queda presupuesto. La revisión recuerda comprobar modificaciones pendientes, comparar con el historial y corregir faltantes. No recibe el veredicto, el atajo, el contenido de disco ni el nombre de una aplicación desde un evaluador. Esta indicación general de persistencia es deliberada. No se atribuye todo a los píxeles ni se afirma aprendizaje permanente. No se permite ejecutar una salida truncada aunque parezca válida.

### Reserva revHold1–5

- Duna, 63 + 24 = 87; Sauce, 78 − 26 = 52.
- Isla, 95 − 38 = 57; Brisa, 46 + 35 = 81.
- Nube, 82 − 23 = 59; Trigo, 38 + 56 = 94.
- Loma, 49 + 32 = 81; Marfil, 94 − 27 = 67.
- Cobre, 87 − 34 = 53; Roble, 29 + 39 = 68.

Todas las guías se conservaron y cada carpeta quedó vacía. La cuenta se leyó manualmente en el historial de la calculadora. El evaluador cotejó esa lectura, las huellas y los archivos. Los 10 escritorios suman 18.257 cuadros, 146 consultas y 110 acciones físicas no triviales. Mediana de tiempo activo por escritorio: 173,55 s; mínimo 145,73 s, máximo 243,71 s. No incluye cargar el modelo y montar la escena.

En Brisa, Trigo y Roble, la primera propuesta de cierre llegó antes de guardar. El punto de edición pendiente se ve en la imagen. Tras una consulta nueva, el modelo decidió guardar y los tres archivos quedaron correctos. Cobre necesitó releer al principio; en Roble se truncó una respuesta posterior al guardado. Hubo acciones redundantes: en Nube y Marfil volvió a guardar después de haberlo hecho. No es apropiado extrapolar a efectos irreversibles ni a interfaces de producción.

### Prueba adversa independiente · 2/4

En revSlipA y B un estímulo externo del escritorio aislado agregó una sola tecla 0 después del tercer TYPE completado, sin conocer su texto, la aplicación destino ni la respuesta esperada. El agente no recibió una notificación textual y el estímulo no se hizo pasar por una tecla suya. El archivo stimulus.json permite cotejar el disparador. El cero se comprobó en el JPEG original de la nueva consulta. Son fichas de desarrollo; no entran en el 10/10.

- Lago 940 → 94 y Valle 480 → 48: seleccionó y reemplazó el dato, y el resultado quedó guardado.
- Monte dejó 490 en vez de 49. Orilla dejó 830 en vez de 83. Seleccionar texto no garantiza reemplazarlo. Estos errores no fueron corregidos por un tercero.

En Monte, la reproducción sin actuador revReplayAB y revReplayBA repitió 13 consultas por condición en cada orden. Se mantuvieron la consigna, la lectura, los gestos, los recibos relativos y las doce imágenes y respuestas anteriores. En la última imagen cambiaron 159 píxeles RGB de 480.000 en la región del número (incluye cursor y compresión). Con 49 respondió DONE; con 490 respondió KEY CTRL+A, en ambos órdenes. Indica sensibilidad visual en esta escena, no comprensión garantizada. Los archivos finales pertenecen a las sesiones de escritorio, no a las reproducciones.

En total se auditaron 42 escritorios (28 desarrollo, 10 reserva, 4 con interferencia) y 69.557 cuadros. 607 decisiones contadas, incluidas lecturas, revisiones y salidas incompletas. Ninguna entrada nueva a partir de una propuesta retirada en los registros comprobados. Las cuatro reproducciones de Monte no se suman como escritorios.

## Repetición local

Usar primero OPERAR.md para los requisitos de aislamiento. No usar datos reales. Desde la raíz del worktree, definir U y M como IP privadas de los equipos y TAG como identificador alfanumérico nuevo en ambos. No exponer servidores al exterior. En la Mac, cliente superpuesto sin modificar la instalación habitual ni las fuentes del sprint anterior; usar los tres módulos verificados de revClientF y las restantes dependencias del laboratorio.

~~~sh
# Ubuntu
python3 experiments/realtime/desktop_recovery.py freeze
python3 -u experiments/realtime/desktop_recovery.py run "build/lab/recovery/$TAG" "$U" "$M" marea proof-journal2-anchor-minimal
# Mac en la copia aislada src (P = puerto efímero de Ubuntu)
env PYTHONPATH=build/lab/revClientF:experiments/realtime caffeinate -i python3 -u -m desktop_node "$U" "$P" realtime25 "$TAG" proof-journal2-anchor-minimal
# Ubuntu, una vez cerrado el escritorio. Leer de nuevo las dos calculadoras.
# IZQ y DER: expresión completa sin espacios, por ejemplo 12+34=46, o _.
python3 experiments/realtime/desktop_recovery_check.py "build/lab/recovery/$TAG" "$IZQ" "$DER"
~~~

Se puede ejecutar el evaluador sin las dos lecturas para volver a verificar una calificación ya registrada. Para interferencia usar desktop_slip.py run en lugar del lanzador y exclusivamente pampa o prado. Para el cruce usar desktop_recovery_replay.py run con AB o BA y las fuentes originales; después, check DIR AB o check DIR BA. No se reinstala el modelo. Cerrar el ensayo antes de validar el contenido.

Huellas locales: build/lab/recovery/lock.json, SHA-256 65d77eab71c1881b6e71fc22120970bf4a5b1198fb7b694b82d700779707a195. Binario 6c554defd9643f6a38243c3e0a9b6f312f522568681ac2ad519de4ca30debf53. Las fichas de evaluación y los calificadores no se transfirieron a la Mac.

### Inventario del incremento

- desktop_contract, desktop_reactive y desktop_reflect: modos experimentales, lectura inicial, posición, memoria y avisos. Son los únicos módulos de cliente transferidos. Las versiones de prueba A–F quedaron en directorios separados de build/lab en la Mac.
- desktop_run y desktop_audit: límites, nueva observación, historial entregado y controles de no ejecución. desktop_recovery y desktop_recovery_check: escenarios y verificación posterior.
- desktop_slip, desktop_slip_view y desktop_recovery_replay: interferencia y control causal sin actuador. desktop_recovery_view, desktop_evidence.py y su HTML, desktop_recovery_front.py y su HTML: reproducción local. Pruebas test_desktop_integration, test_desktop_reflect, test_desktop_recovery y test_desktop_slip.
- Sin dependencias nuevas. El visor usa los JPEG de la cámara, no capturas del escritorio personal. Las marcas y la ampliación pertenecen al visor. Los resultados de calificación no entraron al agente.
