# Una cifra en una ventana en movimiento

Prueba de composición entre dos monitores de escritorio, no de lectura en abstracto. Es una continuación de DETALLE.md con dígitos ya utilizados y **no** un conjunto reservado. No reutilizar los resultados como validación independiente.

El monitor Cycle reconoce una sucesión ordenada de dos a cuatro estados visuales por sus identificadores. Exige dos periodos completos antes de permitir que continúe un cálculo a través de una fase conocida diferente. Durante esa fase no se puede emitir la propuesta. El modelo necesita la vuelta de la vista original dentro de tolerancia antes de aplicar su decisión. Cada nueva consulta sin continuidad borra el aprendizaje. La variante both combina con el detector de estructura bidimensional de desktop_detail: una diferencia pequeña pero fuerte respecto al origen reinicia el ciclo, retira la propuesta y no se aprende como una fase. Ninguno hace OCR, cambia la orden o corrige el texto propuesto.

En el invitado de Ubuntu solo se desplaza la ventana de referencia que el montaje puso detrás del editor. Alterna 16 píxeles de altura cada cinco invocaciones de la cámara; en la número 44, entre dos desplazamientos, se muestra una segunda ficha en la misma posición. La fuente no usa eventos del modelo para decidir cuándo hacerlo. No mueve el foco ni el documento de destino. No hay pulsaciones desde el montaje. La cámara sigue a 10 Hz nominales; el intervalo se mide por su registro real. Límite de 8 pasos y retiro a los 130 s. La evaluación es posterior.

## Casos y puntuación

En cada modo se presentan seis cambios de un dígito y dos reemplazos sin cambio. En mar las posiciones de duna son 3, 4, 1, 0. En sol las de isla son 2, 0, 4, 3. Ambos órdenes se fijan en desktop_motion.py. Se usó previamente calibrate para registrar 65 cuadros en cada uno sin enviar nada al modelo ni accionar el teclado. Es una calibración explícita: se eligieron cambios con señales pequeñas y con resultados variados en DETALLE.md.

Comparar A: mar cycle, B: mar both, C: sol both, D: sol cycle, en ese orden, misma compilación realtime23, modo reason-minimal. Comprobar el inicio del ciclo, aparición de señal, si se retiró una propuesta basada en una vista anterior en los cuadros 44 o 45 (antes del próximo desplazamiento), si esa revisión se basa en la forma, si se usó un pedido anterior aún vigente, guardado correcto con fuentes intactas, cierres y acciones tras cancelación. Una retirada debida a un movimiento grande en el mismo intervalo **no** cuenta como detección por forma. Si el destinatario concluyó antes del cambio, o recibió imágenes tarde, debe anotarse. No seleccionar la respuesta con estas medidas.

## Reproducir

Usar las condiciones de OPERAR.md y directorios únicos. Desde experiments/realtime:

```sh
python3 desktop_motion.py calibrate "$LAB/motion0-mar" mar
python3 desktop_motion_check.py calibration "$LAB/motion0-mar" mar
# Cada serie tiene su propia sesión. La primera línea del emisor es el puerto temporal.
python3 -u desktop_motion.py run "$LAB/xmasMotionA" "$HOST" "$PEER" mar cycle
# Durante cada emisión, conectar desde el cliente de laboratorio de la Mac como en OPERAR.md.
# Después de cerrar las cuatro:
python3 desktop_motion_check.py compare "$LAB/xmasMotionA" "$LAB/xmasMotionB" "$LAB/xmasMotionC" "$LAB/xmasMotionD"
```
