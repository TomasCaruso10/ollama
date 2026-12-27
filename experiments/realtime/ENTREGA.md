# Jarvis Realtime · guía de la entrega local

Esta entrega investiga el motor de inferencia, no una macro para Archivos. La instrucción y el video viajan por caminos distintos. En la mesa de tres ventanas, Ubuntu no sabe si el próximo gesto va a ser un clic, una tecla o el fin del encargo. Puede comprobar si el gesto sigue autorizado, no si es inteligente.

## Para ver el resultado

Descomprimí Jarvis-laboratorio.zip completo y abrí Inicio.html. No se conecta a tu computadora ni necesita servicios. Los videos y los visores son registros de pruebas locales sin sonido, no un agente activo.

1. **Jarvis-60s.webm.** Diez fragmentos de seis segundos a velocidad real. Hay cortes; no mide el tiempo total de la tarea.
2. **Jarvis-encargo.html.** Una misma instrucción sin nombres ni números. En Puma, el agente creó la carpeta, usó la calculadora y guardó el resultado. En Lima, llegó a una pestaña nueva y no resolvió la tarea.
3. **Jarvis-doble-freno.html.** En Valle, al empezar el segundo pedido ya quedaba «Invent» en la nota. El operador retiró también ese segundo pedido, esta vez mientras el modelo calculaba. Las dos ventanas de Valle terminaron con 57 guardado en el documento. Revisá Puerto para las dos trayectorias incompletas.
4. **Jarvis-cambio-visual.html** y **Jarvis-relevo.html.** Una cifra cambia sin otra instrucción; otra serie cambia el proveedor conservando imágenes públicas y no la caché interna del modelo.
5. **Informe-Jarvis.md.** Condiciones, contadores y fallos. DONE es solo una declaración. Para verificar en Linux o macOS, dentro de la carpeta extraída: `shasum -a 256 -c SHA256SUMS.txt` si está instalado shasum.

## Para probar en persona

Seguí [OPERAR.md](OPERAR.md). El modo interactivo requiere la workstation, la copia de compilación privada en la Mac con alimentación externa y los modelos locales correspondientes. No se activa nada al abrir los archivos de la entrega. No suministres datos privados ni abras documentos reales. Trabajá solo en los escritorios virtuales del laboratorio y no redirijas el proceso al puerto habitual de Ollama.

En el panel, escribir modifica el borrador y retira la acción anterior. **Enter** confirma el pedido. **Esc** retira el permiso local. Una interrupción no es deshacer. La pausa por movimiento del puntero requiere la opción específica del panel. Las órdenes habladas no están habilitadas en esta ruta. No se instaló un oyente de ambiente.

## Componentes

- **Mac · motor privado.** `mlxrunner/visual_*.go` y los cambios a los paquetes existentes de MLX: admisión, imágenes, caché, preparación de contexto, sesiones, revisión, respuesta, contadores y cierre. Las rutas locales específicas de visión se registran en el runner experimental cuando se habilita la caché visual. No equivalen a una modificación de la API de un tercero.
- **Mac · clientes.** `bench.py` y `desktop_node.py` arrancan la copia privada y se conectan al emisor. `desktop_session.py`, `desktop_reactive.py`, `desktop_reserve.py` y `desktop_memory.py` enlazan el flujo de cuadros con las solicitudes. `desktop_chat.py`, `desktop_compatible.py`, los adaptadores de referencia y los mecanismos de relevo comparan interfaces distintas. El mismo ejecutor trabaja con respuestas de texto. No depende de una API comercial.
- **Ubuntu · emisor y escritorio.** `desktop_lab.py` prepara los programas aislados. `desktop_console.py`, `desktop_textstream.py`, `desktop_input.py`, `desktop_run.py`, `desktop_flow.py` y `desktop_wire.py` administran instrucciones, JPEG y retiros. `desktop_actions.py` traduce el gesto del modelo a eventos de entrada. No se usa el portapapeles para simular la escritura.
- **Ubuntu · estímulos.** Cada serie declara la consigna, la pantalla de ensayo y las perturbaciones externas. Algunos ensayos usan un operador de texto simulado, otros referencias que cambian o desaparecen. Los montajes no eligen la próxima acción del modelo. Se identifican por separado las reproducciones sin escritorio y los experimentos con gestos reales sobre Xvfb.
- **Ubuntu · evaluación y evidencia.** `desktop_audit.py`, `desktop_catalog.py`, `desktop_metrics.py`, `desktop_freshness.py`, `desktop_response_clock.py` y los verificadores por familia leen los registros ya cerrados. `desktop_evidence.py` reúne pantallas y tiempos. `desktop_showcase.py` compara las reproducciones con las trazas y crea el paquete local. Las imágenes usadas para una decisión se distinguen de los cuadros recibidos y de la verificación final de pantalla. No se usa un segundo modelo para elegir la acción ni para rectificarla.

## Reproducibilidad y límites

El documento [DESKTOP.md](DESKTOP.md) describe la base, [README.md](README.md) describe MLX y el banco previo. Los experimentos de este sprint están documentados en los archivos Markdown de este directorio. Para CPU: `xvfb-run -a -s '-screen 0 1280x800x24 -nolisten tcp' env JARVIS_NESTED_DISPLAY=1 python3 -m unittest discover -q` desde aquí. Para ensayos con Metal hacen falta el runner, las bibliotecas específicas de esa versión y el modelo. Un mismo código no garantiza decisiones idénticas en distintas ejecuciones. Los números corresponden a los artefactos fechados y no sustituyen una nueva medición.

El historial permite reconstruir el pedido y lo efectivamente enviado, no el razonamiento privado del modelo. El ZIP de evidencia no incluye una máquina virtual, paquetes de instalación, pesos, todos los documentos ni todas las trazas. El código es local: el fork público no contiene el trabajo sin publicar. El respaldo del código corresponde al árbol completo de trabajo respecto de la base, incluidos los cambios del sprint anterior. No lo apliques encima del worktree actual.

## Recorrido en un archivo

`Jarvis-15.html` se entrega aparte del ZIP; no requiere descomprimir los demás archivos. Sale del manifiesto local `build/lab/xmas/Jarvis-quince.manifest.json`. Tiene 15 reproducciones completas de laboratorio, no 15 pruebas elegidas al azar. Contiene 11.657 referencias a cuadros, 568 JPEG distintos y seis capítulos. En cada uno, elegí una sesión en el selector superior y usá el botón de tiempo para ir al momento señalado. La imagen del escritorio, la elegida para generar la acción y las de memoria son vistas distintas de los datos de ensayo. El selector no accede a tu computadora.

- Cinco tareas: los cinco registros de xmasFieldHold, no una mezcla de los mejores resultados de cada variante. La numeración de cuadros es continua entre encargos: el de Archivos ocupa del 320 al 569 inclusive. Se activan escritorios de prueba por caso. El orden del menú no es un cronómetro de la jornada.
- Reacción: dos desenlaces para 6521 → 6527. Compará el monitor original y el de detalle. Inkling elige la escritura y el guardado.
- Correcciones: el primer retiro corta texto ya en curso y el segundo retira una orden de carpeta durante la generación. Valle termina con 57, Puerto no completa el reemplazo.
- Arrastre: el retiro a los 100 ms y a los 160 ms deja resultados distintos en Archivos. El evento de soltar puede confirmar el gesto.
- Relevo: MiniCPM-o recibe la misma orden cuando ya desapareció la cifra. Con las vistas anteriores escribe 9558; sin ellas, 1234. No hereda los estados internos de Inkling.
- Un solo pedido: Lago y Orilla. En el segundo, el editor termina con 583 y el modelo declara que ya terminó. Las respuestas erróneas también se reproducen.

Para comprobar estas reproducciones contra las fuentes locales, desde `experiments/realtime`:

```sh
python3 - <<'PY'
from pathlib import Path
from desktop_showcase import verify_page
d = Path("../../build/lab/xmas")
print(verify_page((d / "Jarvis-quince.html").read_bytes(), 15,
                  records=(d, "Jarvis-quince")))
PY
```

## Respaldo local sin modificar Git

`build/lab/xmas/ollama-jarvis-final25.patch.gz` y el archivo hermano `ollama-jarvis-final25.json` contienen respectivamente la diferencia binaria completa de las fuentes y su inventario de integridad respecto de `924cc286cc592f49c481fa84e15fa60dbc75989e`. No son un commit. La base debe estar disponible para reconstruir los archivos modificados. El respaldo abarca los cambios ya presentes antes de este sprint en esas rutas y los añadidos durante el sprint. No incluye pesos, binarios, capturas ni trazas locales. No reemplaza los datos de los ensayos.

Para verificar solo con lecturas, desde la raíz del worktree actual:

```sh
python3 - <<'PY'
from pathlib import Path
from hashlib import sha256
import gzip, json, subprocess
s = "build/lab/xmas/ollama-jarvis-final25"
index = json.loads(Path(s+".json").read_text())
raw = Path(s+".patch.gz").read_bytes()
assert sha256(raw).hexdigest() == index["sha256"]
assert sha256(gzip.decompress(raw)).hexdigest() == index["delta"]
assert subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip() == index["base"]
for name, digest in index["files"].items():
    assert name.startswith(("mlxrunner/", "experiments/realtime/"))
    assert ".." not in Path(name).parts and not Path(name).is_symlink()
    assert sha256(Path(name).read_bytes()).hexdigest() == digest, name
print(len(index["files"]), "fuentes verificadas")
PY
```

Solo en caso de recuperación sobre un árbol limpio autorizado que ya tenga la base exacta, verificar primero los dos hashes del paquete y la base antes de usar `gzip -dc RUTA_DEL_PARCHE | git apply --check -`. Eso **no** aplica cambios. Una restauración se hace en ese árbol limpio, no en el trabajo actual, repitiendo la tubería con `git apply -` y cotejando los archivos con el inventario. Los datos locales de partida y las versiones congeladas permanecen aparte en `build/lab/xmas`.

## Inspeccionar un fallo

El capítulo 12 del índice, Jarvis-cursor.html, solo necesita los JPEG de prueba incrustados. En el segundo caso la última observación es común, pero cambiando la imagen previa se pierde la posición del clic. Es un control de inferencia grabada, no de actuación en vivo. Se conserva el lector y el comparador en desktop_cross.py, desktop_cross_check.py y desktop_cross_view.py/.html. El informe explica la selección y el orden de las cuatro corridas. El visor no tiene acceso al motor ni al escritorio.
