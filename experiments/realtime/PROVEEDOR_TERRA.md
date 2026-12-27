# Terra en la sesión continua del fork

El runner, no la orden, selecciona el proveedor. El camino normal con Inkling no cambia.
En Linux o macOS, `--vision-provider terra` sirve solamente
`POST /v1/vision/converse` en loopback sin iniciar MLX ni cargar pesos locales.
El proceso es para un laboratorio local de confianza, no un servicio multiusuario.
El cliente de escritorio y las pruebas de aplicaciones requieren Ubuntu.

## Ctrl+Shift+F12 · escritorio real de Ubuntu

GNOME ejecuta el siguiente comando con rutas absolutas y la referencia del
gestor de secretos, no el valor de la clave:

```sh
/usr/bin/python3 -I -B /ruta/experiments/realtime/desktop_native.py /ruta/audio 'op://boveda/elemento/campo'
```

Requiere el binario del fork en build/ollama-visual, el contador compartido
existente build/lab/practice/_terra_budget, el lector local ~/.local/bin/jarvis-op,
AirStick Preview con f9_audio.py y f9_turn.py en el directorio de audio,
NumPy, Pillow, PyGObject, GTK 3, PipeWire, GStreamer y el portal de GNOME.
No instala servicios ni cambia la configuración de AirStick.
Una segunda activación de la aplicación solicita el cierre de toda la sesión.

1. Compartir un monitor con interacción remota. El teclado actúa sobre
   **el foco real de GNOME**, que puede cambiar a otro monitor.
2. Al aparecer «Escuchando», hablar. No hay confirmación por frase.
   AirStick reconoce localmente; una pausa de 2,5 s cierra el turno.
   Una nueva voz retira el permiso de entrada incluso antes de la transcripción.
   Una frase vacía o DONE no desactivan la escucha. El texto final se muestra
   brevemente antes de pedir una decisión.
3. Ctrl+Shift+F12 termina la sesión. Detener no deshace lo ya ejecutado.

El monitor se escala a 800 × 600 en memoria. El puente reserve-dialogue recibe
los cuadros locales y deriva las decisiones al runner de Ollama. Los turnos
envían a OpenAI imágenes seleccionadas, la orden y el historial aplicable,
no el micrófono ni el video continuo. El observador local conserva capturas de decisión y
transcripciones, no audio. La sesión mantiene las tres últimas órdenes
cerradas y el registro de entradas, no un historial visual ilimitado.
El audio ambiental también puede originar órdenes. No se distingue al hablante.
Ante 48 decisiones en una orden o tres cambios grandes seguidos se pausa esa
orden, no la escucha. Una caída del proveedor o del portal requiere reiniciar.

## Observador local del escritorio real

Ctrl+Shift+F12 inicia el registro automáticamente, incluso si el visor está
cerrado. El visor no arranca Terra, no captura ni inyecta entradas. Ejecutar
desde la raíz del fork, preferentemente en **otro monitor** para que no
aparezca en la captura. Hacer clic en el visor puede cambiar el foco del teclado;
revisar las decisiones anteriores después de detener el control.

```sh
/usr/bin/python3 -I -B experiments/realtime/desktop_observe.py
/usr/bin/python3 -I -B experiments/realtime/desktop_observe.py --summary
```

«Seguir en vivo» muestra la última decisión. Seleccionar una fila o sesión
congela la revisión, no la ejecución. «Sesión» reúne voz, órdenes y cierre.
Cada decisión muestra el JPEG del puente (la marca se dibuja solo en el visor),
las instrucciones, respuesta pública, tiempo, consumo informado y notificaciones
aceptadas por el portal. El costo nominal usa la estimación del contador del
fork (1 y 5 USD por millón de tokens de entrada y salida); no incluye consumos
sin respuesta ni ajustes por caché. No es la factura. No hay razonamiento privado.

El segundo cuadro es la primera muestra disponible a partir de 450 ms tras el
gesto, o la pantalla que causó un descarte. Puede faltar si se cerró la sesión.
«Sin cambio apreciable» usa el umbral del controlador; no demuestra un fallo.
×3 o superior indica acciones idénticas consecutivas, no necesariamente un bucle.
Ni el envío a GNOME ni DONE acreditan el resultado en la aplicación.

Datos sensibles en texto claro en ~/.local/state/terra-observer/ (directorios
0700, archivos 0600), fuera del repositorio: events.jsonl y JPEG por SHA-256.
Pueden incluir secretos visibles o dictados. No se registran el audio, el
entorno del runner ni sus credenciales de transporte. Al iniciar se conservan
hasta nueve sesiones anteriores de menos de siete días; sin nuevas aperturas
no hay limpieza automática. Cada sesión tiene un tope de 64 MiB. Si falla el
disco o se llena la cola, la traza puede quedar incompleta; el control continúa.
Para retirar una sesión detenida, mover su carpeta a la papelera.

Prueba local sin portal personal, micrófono ni API:

```sh
cd experiments/realtime
xvfb-run -a /usr/bin/python3 -B -m unittest test_native_trace test_desktop_native
```

## Alcance del banco histórico

- Mismos `Lab`, `TextInput`, `Bridge` o `ReserveBridge`, `VisualSession`,
  observaciones, diario y arbitraje de publicación de Ollama. No se cambia el
  ejecutor de teclado y mouse. El proveedor no conoce la lista de acciones:
  recibe un contrato de salida con un único campo de texto.
- La cámara continúa durante una generación. No se sube el video continuo.
  Las imágenes de los turnos seleccionados, los objetivos, el historial aplicable
  y, en el modo especulativo, borradores de texto **pueden salir a OpenAI**.
  Usar solo datos sintéticos del escritorio aislado. Los registros locales del
  laboratorio incluyen imágenes y texto. El runner no recibe audio ni instala
  atajos.
- Una conexión dúplex local por sesión. El proveedor usa
  [Responses WebSocket](https://developers.openai.com/api/docs/guides/websocket-mode/)
  con `gpt-6.1-terra`, `store:false`, sin herramientas ni reintentos automáticos.
  El runner no expone la clave al cliente. El estado autorizado es el del diario
  local, no una conversación remota ilimitada. Solo se usa `previous_response_id`
  con el último ticket confirmado y el prefijo visual completo. Al mover la
  ventana de historial se vuelve a enviar solo el contexto permitido.
- Una cancelación durante una generación descarta el socket de esa generación;
  el siguiente turno abre otro sin cerrar la sesión local. No se garantiza que
  el servidor deje de facturar. Los fragmentos son señales de progreso, nunca
  texto ejecutable. Un error de transporte, rechazo o salida incompleta no
  constituye una acción. No hay recuperación automática ante caída de red.
- Cada propuesta requiere una generación, aunque reutilice conexión y contexto.
  Esto no es decodificación permanente de video ni una llamada que resuelve
  una secuencia completa de gestos. `DONE` no cierra una sesión interactiva;
  un ensayo de tarea individual sí puede terminar ahí. La vigencia de la
  autorización y la cadencia dependen del cliente.
- `motion-memory`: una observación confirmada anterior y hasta dos cambios por
  turno. `reserve-dialogue`: historial textual de pedidos cerrados, orden
  cronológico y preparación especulativa. Un borrador no habilita gestos;
  solo se reutiliza si la instrucción confirmada y la imagen coinciden. Son
  perfiles distintos, no todas las capacidades a la vez. Ambos usan esfuerzo
  `none`, hasta 192 tokens de salida. El protocolo también admite `low`;
  opciones internas de MLX como particiones y headroom se rechazan.
- En cada resultado, `remote.reused` indica reutilización de socket;
  `remote.incremental` indica continuación con el identificador anterior;
  `remote.images` cuenta las imágenes enviadas en ese turno, no las capturadas.
  `elapsed_us` incluye red. Los tokens de entrada y salida no son tiempos de GPU.

## Comprobación sin API

Desde la raíz del fork con Go y los prerrequisitos de compilación del proyecto:

```sh
go test -mod=readonly -race -count=2 -run '^TestVisual' ./mlxrunner
go vet -mod=readonly ./mlxrunner
(cd experiments/realtime && python3 -B -m unittest test_desktop_reactive test_desktop_reserve)
(cd experiments/realtime && xvfb-run -a -s '-screen 0 1280x900x24 -nolisten tcp' \
  env JARVIS_NESTED_DISPLAY=1 python3 -B -m unittest test_desktop_voice test_desktop_native test_desktop_console)
```

El servidor WebSocket de las pruebas Go se ejecuta en loopback. Se comprueban
la continuación, las revisiones, el corte de una lectura bloqueada, el cambio
de objetivo, el olvido, las respuestas truncadas y la última reserva concurrente.
La suite MLX completa requiere el entorno nativo documentado en README.md.

## Ensayo pago opcional

Desde la raíz del fork. No usar una instalación global ni abrir el puerto a la red.
Usar el **mismo directorio de consumo existente** para todos los procesos.
No iniciar otro contador al agotar el saldo. El límite local acumulativo es
USD 10: reserva USD 0,10 antes de enviar; una respuesta completa con uso
válido se imputa al doble de la tarifa nominal de entrada y salida, redondeando
hacia arriba al centavo. Un intento sin comprobante conserva la reserva.
No hay reinicio automático ni consulta de otros consumos de la cuenta.
Revisar el saldo mensual externo y las [tarifas](https://developers.openai.com/api/docs/models/gpt-6.1-terra)
antes de usarlo. La reserva no es la factura.

1. Compilar con un nombre libre. En una terminal privada dedicada, inyectar
   `OPENAI_API_KEY` desde el gestor de secretos solo en el proceso del runner.
   No exportarla a la terminal del escritorio. Si el puerto está ocupado, elegir
   otro para ambos extremos.

```sh
go build -mod=readonly -o build/ollama-visual .
build/ollama-visual runner --vision-provider terra \
  --vision-ledger build/lab/practice/_terra_budget --port 18741
```

2. En otra terminal sin clave, iniciar un caso de conversación existente con
   destino nuevo y anotar el puerto impreso:

```sh
python3 -B -u experiments/realtime/desktop_conversation.py run \
  build/lab/duplex-a 127.0.0.1 127.0.0.1 north
```

3. Desde otra terminal sin clave, asignar a `PUERTO` el valor anterior:

```sh
python3 -B experiments/realtime/desktop_node.py --terra "$PUERTO" 18741 reserve-dialogue
python3 -B experiments/realtime/desktop_conversation_audit.py build/lab/duplex-a
```

Esperar el cierre del receptor antes de auditar. Verificar el contenido de
`north/home/work/note.txt`, además de `strong` y los eventos de cancelación.
El auditor se puede repetir sin conexión.

Para el otro perfil repetir los pasos 2 y 3 con estos comandos y el nuevo puerto:

```sh
python3 -B -u experiments/realtime/desktop_run.py \
  build/lab/duplex-b 127.0.0.1 127.0.0.1 800 20 --watch revise
# Otra terminal:
python3 -B experiments/realtime/desktop_node.py --terra "$PUERTO" 18741 motion-memory
```

Comprobar `revise/home/work/note.txt` y `revise/events.jsonl`. Para órdenes
sucesivas sustituir `revise` por `live text` en el receptor y enviar por stdin
una línea JSON por evento, por ejemplo `{"kind":"commit","text":"Escribí Hola y guardá."}`,
después otro pedido, y `{"kind":"stop"}` al terminar. Un `draft` revoca el
permiso previo. Detener el runner con Ctrl+C después del ensayo.
