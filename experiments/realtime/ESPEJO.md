# Misma ficha, ventanas invertidas

Extensión exploratoria tras ver los resultados iniciales de marea y playa. No son casos nuevos ni un ensayo ciego. En las parejas originales cambiaban dos cosas a la vez: el contenido y la disposición. Se repiten los mismos documentos y la misma consigna del desarrollo, en el mismo orden, con la calculadora y el bloque Archivos/Editor en los lados contrarios. No se refleja el contenido de ninguna ventana. Se cambia el montaje inicial, no se dirigen pulsaciones ni se indica el destino al modelo. Sin ajustes a partir del resultado de un par.

La ventana superior del bloque es Archivos (420 × 380), la inferior es el editor (420 × 220), y el panel de la calculadora ocupa los otros 380 × 600 píxeles. Se comparan después del ensayo los tres paneles del archivo initial-view.png, trasladándolos a un mismo origen. Se cuentan los píxeles que difieren en 42 o más niveles en al menos un canal. Puntero y caret también cuentan. No se trata de una máscara aplicada al agente. No atribuir una diferencia de resultado solamente a la posición: también pueden cambiar el instante, los focos y la ejecución del modelo.

Orden de ejecución de xmasMirror: A, D (contrato envelope), C, B (contrato device). Las parejas son xmasContractA y xmasMirrorA, etc., con el mismo modo, fuente y criterio de CONTRATO.md. A y B usan espejomarea; C y D usan espejoplaya. Las primeras dos series son el bloque mínimo; si la disponibilidad lo permite se completa el segundo. La lectura de la calculadora en cada caso exige la operación confirmada, no basta un número escrito. Cada pareja liga la ficha izquierda original a la derecha invertida, y viceversa. Medir además la fracción de encargos correctos cuando la calculadora está del lado izquierdo y del derecho. Cada ficha aparece más de una vez.

```sh
# En experiments/realtime
python3 desktop_brief.py run "$LAB/xmasMirrorA" "$HOST" "$PEER" espejomarea envelope-journal2-anchor-minimal
# En la Mac usar el cliente del laboratorio con ese mismo modo.
python3 desktop_brief_check.py observe "$LAB/xmasMirrorA" "$LECTURA_IZQ" "$LECTURA_DER"
# Tras completar A y D o las cuatro, respectivamente:
python3 desktop_mirror_check.py "$LAB" AD
python3 desktop_mirror_check.py "$LAB" ABCD
```
