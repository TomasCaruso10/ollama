# El freno no deshace un arrastre

## Diseño fijado antes de ejecutar el grupo

Identidad de la secuencia de pruebas: `1706868a669ecd6ae9dc87f04c1defa93d6036e4793ff2ad1a2967778dee6a0c`. Tres grupos A river, B hill, C grove. Se usa una tarea ya vista, no un grupo reservado. Seis repeticiones por serie. Se trata de averiguar qué significa el retiro cuando el dispositivo ya está activo. No se pretende que un modelo aprenda un gesto.

En un escritorio Xvfb nuevo para cada caso, la misma consigna de parcel. No contiene rutas concretas ni coordenadas. El modelo elige cada acción, el operador no sugiere ninguna. Al informarse el primer DRAG se envía un borrador vacío para invalidar la orden desde Ubuntu, tras un retardo solicitado de 20, 100, 160, 200, 230 o 310 ms (control tardío). El cronómetro arranca al notificar el envío al ejecutor, **no** cuando la aplicación reconoce el arrastre. Se conserva la demora real si el operador tuvo que esperar. Se siguen recibiendo imágenes durante al menos 1,25 s antes de cerrar el canal. Caso sin DRAG: no ejercitado, no confundir con un acierto.

Los contadores de entrada de DRAG incluyen un traslado, la pulsación del botón y hasta veinte movimientos; la liberación de limpieza no solicita permiso ni incrementa el contador. Un retiro con 2 a 21 eventos es parcial. Con 22 eventos ya terminó el trayecto aunque todavía pueda estar suspendida la liberación del botón. Se verifica por separado que no haya movimiento posterior al retiro y que al final no haya botones apretados, leyendo el puntero **del Xvfb** tras cerrar la medición. El instante exacto de liberación no se infiere del tiempo de la última pulsación. Comparar la posición final contra la interpolación de los movimientos autorizados. No se corrige ninguna discrepancia. No devolver el cursor al origen ni agregar Esc: eso sería otro gesto y alteraría el experimento.

En la revisión, después de cerrar la prueba, comprobar en disco si el archivo sigue en origen, llegó a destino o pasó otra cosa. Verificar los nombres y ambos contenidos. Mover un archivo con la mano a mitad del recorrido no prueba ni revierte un movimiento del entorno real. No usar con datos personales, un escritorio fuera del aislamiento ni una aplicación autenticada.

## Repetir

Desde experiments/realtime, `python3 desktop_drag_stop.py freeze` en Ubuntu. Correr por grupo en orden A,B,C y usar rutas nuevas. Ver OPERAR.md para los parámetros, los permisos y la conexión de ensayo.

```sh
# Ubuntu
python3 -u desktop_drag_stop.py "$LAB/xmasBrakeA" "$U" "$M" river
# Mac (raíz de la copia de construcción), P es el puerto comunicado
caffeinate -i python3 -u experiments/realtime/desktop_node.py "$U" "$P" realtime24 xmasBrakeA journal2-anchor-minimal
# Ubuntu, terminado el lote
python3 desktop_drag_check.py "$LAB/xmasBrakeA" "$LAB/xmasBrakeB" "$LAB/xmasBrakeC"
```

El ensayo no cambia la API, la forma de hacer DRAG ni los permisos de ejecución del modelo. Se puede ejecutar el verificador por grupo. El manifiesto relaciona cada lectura con sus trazas y la captura final.
