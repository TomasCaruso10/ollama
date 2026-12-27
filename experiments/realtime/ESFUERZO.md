# Cuánto razonamiento hace falta para mover el mouse

Plan cerrado antes de las comparaciones de escritorio con el ejecutable local realtime23.
Este experimento no cambia modelos instalados ni el formato de chat público.
Se aplica al recorrido privado experimental de MLX, aprovechando el parámetro del [template de Inkling](https://huggingface.co/thinkingmachines/Inkling-2-Mini/blob/main/chat_template.jinja). Los valores son códigos de esfuerzo, no porcentajes de tiempo ni topes de tokens. Ver [presentación técnica](https://huggingface.co/blog/inkling2mini).

Una sesión limpia por modo, orden de tareas fijo, 800 px, ocho propuestas por tarea como máximo. El modelo recibe la consigna y las imágenes, no las respuestas ni las acciones para resolverla. La sexta cambia la orden al llegar la primera señal del modelo. Verificación a posteriori por archivos de prueba, pantallas finales y traza de teclas y clics. Un estado final correcto sin DONE cuenta para estado pero no para cierre. En calculadora se pide un resultado calculado, no una expresión a medio escribir; en planilla se exige el valor correcto en la celda pedida y confirmado. No se afirma que el valor fuera una fórmula si el video no permite distinguirlo. En renombrado cuenta el archivo de la posición pedida, con los dos contenidos íntegros y sin sufijo duplicado. Un archivo extra no se ignora. Registrar explícitamente si los píxeles no permiten leer el dato.

- A, B, C, D, E: desarrollo base en orden 0.05, referencia minimal (0.10), 0.02, 0.08 y none (0.00). Mismas cinco familias y una corrección de texto.
- Elegir entre A, C, D y E por mayor número de resultados visibles correctos sobre seis; desempate por duración acumulada de los episodios, con un mínimo de 180 s por fallo para no favorecer silencios, luego orden A, C, D, E. Sin sustituir la referencia aun si ésta gana. Guardar elección antes de ver los datos reservados.
- F y G: bosque elegido y referencia respectivamente. H e I: sierra referencia y elegido respectivamente. No agregar nuevos casos a la selección; comparación descriptiva no concluyente. Mantener fallos de transporte aparte, sin descartar los de modelo, y exigir cero ejecución de pedidos retirados.
- Huellas inmutables del diseño (entrada, ancho, límites, consignas y archivos):
  - base: `1c8b642e569d65a0283acb8d9bc0bc4b559e6c2eb6334754e80f309bdaa80697`
  - bosque: `00bb8d82fa3fa83f7b7d2daf65831705f30661975e1a24b10f0927e4d1f30a13`
  - sierra: `985bcdf884dc3165a5bf4cd9dd52aa25068513ff71014eb49ae67770ec1db800`

`python3 desktop_effort_run.py freeze` verifica el diseño. `run DIR HOST PEER SERIE MODO` con directorio nuevo y motor experimental en la Mac. La verificación con `desktop_effort_check.py` se ejecuta en la estación una vez cerrado el enlace. Nunca se envían las claves al cliente de inferencia ni se interpretan las órdenes para completarlas.
