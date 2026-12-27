# Generalización con datos visibles

Protocolo local previo a las corridas de escritorio. Las cinco instrucciones no contienen las respuestas: extraer el remito correcto de una nota, trasladar un único archivo por su inicial conservando nombres y contenido, calcular el importe leyendo cantidad y precio, colocar dos valores en B2 y B3 según los rótulos, completar solamente una parte de la nota desde otro documento. Dos grupos de desarrollo y una reserva. En total 5 tipos de tarea, no 35 clases independientes.

## Configuración

Misma compilación privada de MLX realtime22 (6e372baddc42894f25f9e8b753b04b30ee222197b1bd04cff28d55f7eb5a2a63). Una sesión por grupo con barreras entre documentos. El agente solo recibe imágenes, instrucciones en español y acciones anteriores. El motor puede revisar su decisión ante cambios visuales. Ninguna aplicación ofrece una API al agente. Preparación inicial con Xvfb y las aplicaciones ya abiertas en un entorno descartable; no se incluye la dificultad de arrancarlas desde el escritorio. Ni memoria de teclado externa ni selector de interfaces. No se arranca otro modelo si una respuesta no sirve. 11 acciones como máximo por tarea.

## Orden y lectura

- xmasFieldA · river · reason-minimal
- xmasFieldB · river · journal2-anchor-minimal
- xmasFieldC · river · reason
- xmasFieldD · hill · reason
- xmasFieldE · hill · journal2-anchor-minimal
- xmasFieldF · hill · reason-minimal

Se elige el modo por mayor número de estados correctos sobre diez intentos, luego menor cantidad de límites de generación, luego menor cantidad de consultas; desempate final por el orden del primer lote. Publicar la decisión localmente en un manifiesto inmutable antes de medir grove, una vez. Los hashes de los tres diseños están en desktop_field_check.LOCK. Comparar pantallas iniciales por hash sin exigir identidad de las que siguen a una acción.

Evidencia: leer la pantalla final de la calculadora y la planilla (valores de las celdas B2 y B3, ambos confirmados y sin otros cambios visibles). No asignar aciertos por teclear una fórmula o por la declaración DONE. Deben quedar las notas fuente sin guardar cambios. Para el resto utilizar el estado de los archivos al terminar. La nota de salida se compara por bytes admitiendo un único salto final; para el traslado deben coincidir ruta, contenido, árbol y archivos no movidos. Los originales o un destino no legible no se cuentan como acierto.

```sh
# Desde la raíz, un nombre de ejecución nuevo e IPs privadas del laboratorio.
python3 -u experiments/realtime/desktop_field.py run "build/lab/xmas/$TAG" "$U" "$M" "$SERIE"
# Mac
caffeinate -i python3 -u experiments/realtime/desktop_node.py "$U" "$P" realtime22 "$TAG" "$MODO"
# En Ubuntu después de cerrar los dos procesos. _ para celdas vacías o no legibles.
python3 experiments/realtime/desktop_field_check.py observe "build/lab/xmas/$TAG" "$CALCULADORA" "$B2" "$B3" "$CONFIRMADAS"
python3 experiments/realtime/desktop_field_check.py audit "build/lab/xmas/$TAG"
```
