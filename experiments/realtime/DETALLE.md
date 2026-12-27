# Cambios pequeños durante la inferencia

Ensayo completamente local, sin OCR ni segundo intérprete. El objetivo es sustituir una propuesta cuando cambió la observación, no decidir qué tecla necesita el documento. No se corrige el texto de salida. Todos los archivos se crean en un Xvfb aislado.

## Motivo y regla propuesta

En una nota real, con ventana y tamaño fijos, pasar de 4286 a 4288 alteró 33 píxeles del JPEG de 800×600 (máximo de la diferencia absoluta por canal de al menos 42). La regla de revisión ordinaria requiere 72; la de reactivación tras DONE, 144. En una prueba preliminar ambas ignoraron la diferencia.

El modo opcional añade una prueba de forma únicamente por debajo de esos umbrales. Exige al menos seis píxeles de contraste fuerte (diferencia de 72 o más), con al menos dos de esos píxeles fuera de cualquier franja de dos columnas y dos fuera de cualquier franja de dos filas. No se comunica al modelo la posición del cambio. Esto elimina algunas líneas como el cursor de inserción. No identifica caracteres y no garantiza que cualquier cambio detectado sea importante. El modo anterior sigue siendo el predeterminado.

## Calibración y comprobaciones

- `desktop_detail_samples.py create DIR`: se renderizaron 40 vistas de cuatro cifras en GNOME Text Editor, directamente desde el framebuffer del laboratorio, en 20 pares. Cada grupo comparte tres dígitos y varía la posición restante entre diez valores. Se comparan los 45 pares distintos por posición, 180 comparaciones no independientes. 280 comparaciones adicionales con el texto quieto fueron idénticas (no son un control de parpadeo).
- `desktop_detail_samples.py measure DIR` y `desktop_detail.py DIR`: 17–68 píxeles distintos en las sustituciones, mediana 42. Regla ordinaria 0/180; señal de forma 178/180. Dos omisiones 5↔6 en las posiciones de los extremos. Son imágenes de calibración de una misma fuente y tamaño; no una medición de lectura de Inkling.
- `desktop_detail_replay.py witness-*.json` (un archivo por invocación): en la cohorte cerrada del índice bc08780fea3e0628, de 1.303 gestos con comprobación final, 328 habrían encontrado alguna diferencia de 6 o más píxeles por debajo del umbral ordinario durante la espera y 5 una diferencia con la forma propuesta. En el último JPEG antes del gesto: 162 y 5, respectivamente. Un gesto puede tener cientos de cuadros; solo se cuenta una vez por criterio. Las cinco señales adicionales aparecieron antes de un clic. No sabemos si eran importantes. Hubo también 8 pasos con un cambio grande intermedio que ya no aparecía en el último cuadro, separados de esas cuentas. Se trata de una reproducción, no de respuestas nuevas ni de una tasa medida de falsas alarmas.

## Prueba controlada en el escritorio

Diseño fijado antes de la primera inferencia de esta serie. Dos decorados con cuatro sustituciones en actividad, dos tras declarar finalización, una entrada idéntica y otra idéntica tras terminar. Invertir el orden de las ramas en la segunda tanda. Misma M1 Max, binario realtime22, modo reason-minimal, presupuesto de 9 decisiones. Las parejas y el orden están en `desktop_subtle.PAIRS`; ni el modelo ni el ejecutor reciben la clave. En actividad cambia la referencia en el primer cuadro capturable tras el primer aviso de generación. En reposo se proyecta 700 ms después de DONE; si no hay reactivación se detiene a los 6 s de presentar la vista, en ambas condiciones. Los plazos son límites del experimento, no aceleración del modelo.

1. xmasSubtleA: duna normal
2. xmasSubtleB: duna detail
3. xmasSubtleC: isla detail
4. xmasSubtleD: isla normal

Contar por separado exposición observable, aviso de revisión o reactivación hasta 600 ms después del estímulo, escritura del valor anterior, escritura desde observación actual, documento correcto y fuente intacta. Si no hubo DONE inicial en una prueba en reposo, no hubo cambio; declararlo dentro del denominador planificado y aparte de los casos expuestos. No sustituir resultados por intenciones ni descartar las respuestas sin cerrar. Un acuse de recibo no demuestra lectura. Además de la suma por condición, comparar lado a lado los SHA de ambas vistas y el área visible de la fuente.

```sh
# Ubuntu, en la raíz del worktree. Direcciones privadas y etiqueta nueva, como en OPERAR.
python3 -u experiments/realtime/desktop_subtle.py run "build/lab/xmas/$TAG" "$U" "$M" "$SERIE" "$MONITOR"
# Mac, desde la copia compilada.
caffeinate -i python3 -u experiments/realtime/desktop_node.py "$U" "$P" realtime22 "$TAG" reason-minimal
# Ubuntu, cerrados ambos extremos.
python3 experiments/realtime/desktop_subtle_check.py "build/lab/xmas/$TAG"
```
