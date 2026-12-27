# Motor de observación e interrupción · 24/12

Para sustituir Inkling por Terra en el mismo motor, ver [Terra en la sesión continua](PROVEEDOR_TERRA.md). El montaje MLX que sigue es la referencia local.

El producto es la infraestructura de inferencia, no una automatización de tareas. Prueba: Inkling 2 Mini en la compilación aislada de MLX de Ollama. Canal de entrada: JPEG continuo y revisiones de instrucciones escritas. Sin audio, plantillas de resolución, macros, OCR auxiliar, herramientas de aplicaciones, terminal, ejecución de código del modelo, navegación externa ni lectura de accesibilidad. Solo eventos físicos simulados en Xvfb. Verificación posterior y fuera del modelo.

Cinco familias predefinidas (cada escenario parte con la aplicación abierta):
1. Calculadora GNOME: evaluar una expresión, comprobar el resultado visible. Variante solo mouse.
2. Editor de texto GNOME: cambiar el contenido de una nota de ensayo y guardarla.
3. Archivos GNOME: crear una carpeta con el nombre pedido.
4. Archivos GNOME: identificar y renombrar un archivo por lo que se ve, sin alterar los demás.
5. LibreOffice Calc: ingresar una fórmula en la celda indicada y comprobar el resultado.
Casos de desarrollo y de validación con valores distintos; demostrar cambio de objetivo durante una generación, incluyendo descarte de decisiones vencidas. No contar el cierre DONE como éxito. Medir por separado cumplimiento, salidas literales, cadencia, frescura y tiempo a la acción. Escenarios incompletos, acciones incorrectas o límites de infraestructura se conservan.

## Capas y contrato

1. **Origen, Ubuntu** — `desktop_lab.py` crea un Xvfb privado de 800 × 600 con una carpeta de trabajo descartable. Bubblewrap, D-Bus privado, Xauth. Se montan bibliotecas y fuentes de sistema en lectura, sin el home personal y sin conexión a Internet. Al inicio se acomodan una o dos ventanas. A partir de ahí solo se lee el framebuffer. No es un agente autorizado para el escritorio de una persona.
2. **Usuario y video** — `desktop_run.py`, `desktop_input.py`, `desktop_wire.py` y `desktop_flow.py`. El emisor recorre el framebuffer a 10 Hz nominales sin esperar al modelo. Cada JPEG lleva un índice y SHA-256. Se puede repetir exactamente el anterior o transportar diferencias de bytes; el receptor verifica la reconstrucción. No se usa promedio de imágenes. No toda imagen confirmada implica visión o decodificación del modelo. La cola de acuses tiene 12 lugares; un cuadro captado pero no enviado queda identificado localmente. Atraso del acuse superior a 1,5 s: se retira la autorización de entrada; para reanudar se exige señal reciente.
3. **Adaptador, Mac** — `desktop_node.py` abre un proceso aislado y se conecta hacia el origen. Solo recibe píxeles, instrucción, historial de entradas efectivamente enviadas, dimensiones e identificadores. No recibe nombres de casos ni soluciones previstas. El canal de acciones no admite código, llamadas a aplicaciones, portapapeles ni listas de pasos. Las claves internas de cada modelo viven en el adaptador. Otros protocolos pueden usar el transporte sin compartir su caché, su tokenizador o la capacidad de revisar una generación.
4. **Motor experimental, Mac** — `mlxrunner/visual_*.go`, en el binario del fork, no en el Ollama instalado. Los endpoints son del **runner interno**, no de la API general. Solo se registran con la caché visual habilitada. Un cliente NDJSON dúplex conecta por HTTP/1.1 en loopback; la cámara no se detiene durante la generación. Los sockets de experimento no se diseñaron como servicio para terceros.
5. **Actuación, Ubuntu** — `desktop_actions.py` solo conoce CLICK, DOUBLE, RIGHT, MOVE, DRAG, SCROLL, KEY, TYPE, WAIT y DONE. TYPE recibe una línea de hasta 96 caracteres ASCII imprimibles y genera teclas individuales; KEY es una combinación de teclas. Se comprueban formato, tamaño, conexión y vigencia, no si el blanco, verbo, cuenta o texto son correctos. Se sueltan teclas y botones al interrumpir; lo ya pulsado no se deshace. El modelo elige cada acción. Tras el cambio se le devuelve la pantalla real.
6. **Evaluación posterior** — `desktop_audit.py`, `desktop_metrics.py`, `desktop_review.py`, `desktop_paircheck.py`. Comparar los archivos y las vistas reales, además de la cronología de edición y los acuses. El cierre lógico y el estado final son métricas distintas. La calculadora y Calc se verifican también visualmente. La revisión no produce eventos de entrada.

### Sesión y sustituciones

- `POST /v1/vision/session`: decodificación incremental, pasos provisionales y cierre. `prepare_only` permite incorporar una entrada sin muestrear; un prefijo solo de texto no puede producir una acción. En revisiones de pantalla el runner puede volver a evaluar los primeros 16 identificadores provisionales frente a la nueva imagen y abandonar el resto al divergir. No se copian sin comprobar.
- `POST /v1/vision/converse`: mismo control de observaciones y cancelación, con plantilla, muestreador y analizador de Inkling de Ollama. Se pide solo un campo de cadena, sin enumerar respuestas correctas. Antes del cierre solo emite señales de avance, no el texto de razonamiento. La revisión en este modo reinicia la solicitud sobre la nueva vista. No inserta arbitrariamente imágenes dentro de los tokens privados de una respuesta ya iniciada.
- Secuencia: `observe(frame,sha256,jpeg)` → `observed`; `next(id,frame,payload)` → `accepted` → `step*` → `result`. Los últimos ocho índices son referenciables. Se fija el JPEG original por transacción. Un acuse de imagen no reemplaza por sí mismo una orden.
- Nuevo objetivo: `cancel` o una nueva solicitud. Cambio visual manteniendo la misma instrucción: `revise(id,parent,frame)`. Solo hay un trabajo activo y el último pendiente. Un padre que ya cerró no puede resucitar: recibe conflicto; se conserva el historial de lo efectivamente ejecutado. El publicador del motor y el permiso de entrada local son controles independientes. Cancelar trabajo en GPU puede tardar más que retirar el permiso.
- Con `--watch`, la diferencia se calcula por píxeles del JPEG. Umbral por canal 42, al menos 72 píxeles a 800 × 600. Puede haber falsos positivos por animaciones y falsos negativos por cambios pequeños. Se espera un cuadro posterior a la recepción de la propuesta antes de pulsar. La edad de este control local **no** es la edad de la imagen que razonó Inkling.
- Opción `stage`: la solicitud queda retenida por la sesión; solo informa del estado sin entregar contenido. `commit` exige el mismo ID y payload byte a byte, un índice más reciente y el último JPEG idéntico. Un cambio intermedio también retira el trabajo aunque la pantalla vuelva a su apariencia inicial. El cliente no entrega teclado hasta que haya texto confirmado y la propuesta esté cerrada. Los borradores se procesan solo con el modo `reserve` elegido explícitamente en el ensayo local, tras 320 ms sin otra edición. Es distinto de `weave`, que adelanta el prefijo de texto pero no genera.
- Opción `partition` en converse: `before` separa el comienzo de la imagen y `both` separa además su final. Vacía por defecto. Mantiene claves con el ancho de cada bloque y los límites de observaciones completas. La cuantización y el enrutamiento de expertos pueden cambiar respuestas cuando cambia el ancho del cálculo. No suponer equivalencia por observar más hits.

### Separación de ensayos y alcance de la memoria

- Desde `realtime18` la cabecera de capacidad `X-Ollama-Visual-Forget` habilita `forget` en la conexión privada. Revoca el trabajo provisional, drena el trabajador y confirma `forgotten` con el último cuadro y ticket. Invalida las vistas, los turnos, las propuestas en espera y la cadena de revisiones de esa conexión. **No** es un borrado físico de la memoria ni una descarga de pesos, ni garantiza purgar la caché global. No se vuelve a usar un identificador viejo.
- `desktop_epoch.py`: prueba directa de cancelación, propuesta preparada, reintento sin el historial anterior y rechazo del identificador caducado. `desktop_epochs.py`: verificación posterior de las fronteras de una tanda de escritorio, incluidos los marcos de relevo. No aplicar retroactivamente a pruebas que no recibían esos acuses.
- `realtime19` permite indicar `allowance` en una solicitud visual de Inkling (8 a 464, además de reservar al menos 48 tokens del presupuesto total). Ausente o cero: sin límite adicional. Requiere esfuerzo minimal o low. Al llegar al máximo del tramo de razonamiento se permite solo su delimitador natural de cierre, y únicamente si la gramática ya lo admitía. No se suministra un verbo, un argumento ni una lista de comandos; no se asigna una acción al agotar el presupuesto. El resto de la respuesta queda sujeto a la misma estructura de cadena libre y al presupuesto total. Este cambio **sí puede alterar** la elección de la IA.
- Cada solicitud usa un contador propio. Las hipótesis del decodificador especulativo operan sobre copias del contador; solo se contabilizan tokens confirmados. Se conserva una bandera de límite alcanzado y tiempos, no el razonamiento. La prueba de gramática con propuestas es sintética: el manifiesto utilizado en la Mac no declara cabezal MTP. Ni el chat habitual ni el endpoint de pasos individuales usan este límite.

## Repetición local

La variante de escritorio del primer control reservado usó `realtime12`. Los ejemplos de esta guía usan `realtime19` y la lógica de control de Ubuntu actual. Los nombres de las compilaciones son etiquetas locales, no versiones de Ollama. Elegir una etiqueta nueva al recompilar; no reemplazar un binario verificado. Para reproducir un resultado archivado utilizar exactamente las fuentes y parámetros de esa medición; compilar otra vez no garantiza igualdad numérica. Más detalles en [OPERAR.md](OPERAR.md) y [AV_CANDIDATOS.md](AV_CANDIDATOS.md).

Base: v0.40.18, Go del módulo y bibliotecas nativas MLX ya disponibles. Comandos relativos a la raíz del worktree y su copia aislada de compilación. Usar nombres de salida nuevos. No publicar los registros. Verificar alimentación de la Mac y que no se esté usando su GPU para otra sesión.

```sh
# Mac, copia de compilación con el entorno MLX de este laboratorio
go test -mod=readonly -count=1 ./mlxrunner ./mlxrunner/model/inkling2
go test -mod=readonly -race -count=3 -run '^TestVisual' ./mlxrunner
test ! -e ./ollama-realtime19 && go build -mod=readonly -o ./ollama-realtime19 .
# Ubuntu
cd experiments/realtime
xvfb-run -a -s '-screen 0 1280x800x24 -nolisten tcp' env JARVIS_NESTED_DISPLAY=1 python3 -m unittest discover -q
ruff check desktop*.py test_desktop*.py
cd ../..
```

Ubuntu: Python con PIL, python-xlib y tkinter. En este equipo se reutilizan Xvfb, xauth, bwrap, D-Bus, GNOME Calculator, GNOME Text Editor, Nautilus y LibreOffice Calc. Para la reproducción de evidencia: GStreamer/VP8 y WebKitGTK en una pantalla de prueba. La Mac usa Python estándar, la copia del manifiesto y pesos locales existentes de `inkling-2-mini:latest`. Preparar también los JPEG sintéticos de calentamiento de `build/lab/frames.json` descritos en README; sin descargar pesos. No compartir la carpeta de laboratorio ni sus enlaces.

```sh
# Ubuntu: definir U y M como IPs privadas de la workstation y de la Mac.
# Este proceso imprime el puerto efímero y espera al único par esperado.
python3 -u experiments/realtime/desktop_run.py build/lab/xmas/muestra "$U" "$M" 800 8 --watch note sum folder rename formula revise
# Mac en otra terminal: definir P con el puerto que imprimió Ubuntu.
caffeinate -i python3 -u experiments/realtime/desktop_node.py "$U" "$P" realtime19 muestra reason
# Ubuntu, tras el cierre de ambos
python3 experiments/realtime/desktop_review.py build/lab/xmas/muestra
python3 experiments/realtime/desktop_metrics.py build/lab/xmas/muestra
```

Usar un nombre distinto en ambos extremos para cada corrida. `bench.py` lanza el servidor efímero en loopback, comprueba el modelo, usa un manifiesto aislado con enlace a los blobs existentes y no habilita nube, descarga ni poda. El transporte entre Ubuntu y Mac presupone Tailscale privado y comprueba el par esperado; no añade por sí mismo autenticación de aplicación ni cifrado. No exponerlo en una red abierta. No agregar acceso al Ollama normal.

- Desarrollo: `note sum folder rename formula`. `revise` es un control aparte, con una nueva orden al primer aviso de generación.
- Otros valores: `memo balance directory retitle grid`. Otra tanda: `letter account place name cell`. No contar variantes repetidas como conjuntos inéditos.
- Dos ventanas con el mismo texto en cada par: usar presupuesto de 10 entradas, casos `copya mathb organizea retagb transfera copyb matha organizeb retaga transferb`. La nota izquierda contiene el único dato variable de la tarea. Medir diferencias de píxeles fuera de esa nota; no presuponer que no parpadeó un cursor.
- Para editar en vivo la instrucción de una sola aplicación: lanzar en Ubuntu `python3 experiments/realtime/desktop_console.py text "$U" "$M" --watch` y conectar el nodo al puerto indicado. Confirmar con Enter y frenar con Escape. Verificar el panel en una pantalla privada. Sin `--evidence` se usa almacenamiento temporal. Las pruebas por lotes guardan JPEG y trazas de laboratorio; no usarlas con datos privados.
- Para comparar protocolos de texto, iniciar en Ubuntu `python3 -u experiments/realtime/desktop_edits.py run build/lab/xmas/edits "$U" "$M"` en lugar de desktop_run, usar `revise` o `reserve` en la Mac y luego `python3 experiments/realtime/desktop_edits.py compare build/lab/xmas/edits`. En estos controles el límite es una acción; no son pruebas de éxito de tareas.
- Las salidas de prueba son locales, con huellas de entradas y resultados. La edición y análisis se hacen en Orca; no se instalan servicios ni se cambian las opciones permanentes del sistema.
