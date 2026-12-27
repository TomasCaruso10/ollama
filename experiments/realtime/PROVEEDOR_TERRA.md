# Terra en la sesión continua del fork

El runner, no la orden, selecciona el proveedor. El camino normal con Inkling no cambia.
En Linux o macOS, `--vision-provider terra` sirve solamente
`POST /v1/vision/converse` en loopback sin iniciar MLX ni cargar pesos locales.
El proceso es para un laboratorio local de confianza, no un servicio multiusuario.
El cliente de escritorio y las pruebas de aplicaciones requieren Ubuntu.

## Alcance

- Mismos `Lab`, `TextInput`, `Bridge` o `ReserveBridge`, `VisualSession`,
  observaciones, diario y arbitraje de publicación de Ollama. No se cambia el
  ejecutor de teclado y mouse. El proveedor no conoce la lista de acciones:
  recibe un contrato de salida con un único campo de texto.
- La cámara continúa durante una generación. No se sube el video continuo.
  Las imágenes de los turnos seleccionados, los objetivos, el historial aplicable
  y, en el modo especulativo, borradores de texto **pueden salir a OpenAI**.
  Usar solo datos sintéticos del escritorio aislado. Los registros locales del
  laboratorio incluyen imágenes y texto. El runner no recibe audio ni instala
  atajos. El visor de Ubuntu admite una entrada de voz local opcional.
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

## Visor en vivo con interrupción por voz (Ubuntu)

Sobre el mismo binario y **el mismo contador existente** de la sección de
ensayo pago. Requiere el escritorio de laboratorio de [OPERAR.md](OPERAR.md),
Tk, PipeWire, NumPy, AirStick Preview instalado con su modelo local, y el
directorio confiable de los módulos de audio `f9_audio.py` y `f9_turn.py`.
El primero verifica la versión de Preview instalada. No se inicia el chat de
F9, no se pega texto en el escritorio personal ni se cambia un atajo.

Desde la raíz del fork, con `AUDIO_HELPERS` apuntando a esos módulos y
`leer_clave` representando el comando del gestor de secretos que escribe la
clave por stdout (sin mostrarla). No exportar la clave a la sesión gráfica.

```sh
leer_clave | bash experiments/realtime/desktop_voice.sh text "$AUDIO_HELPERS"
```

El script solo coordina procesos: arranca `build/ollama-visual` en loopback
con la clave en el entorno del runner, y abre `desktop_console.py` sin ella.
Si el runner ya está activo, no usar el script; conectar directamente al puerto:

```sh
python3 -B experiments/realtime/desktop_console.py text 127.0.0.1 127.0.0.1 \
  --watch --terra-port 18741 --voice-source "$AUDIO_HELPERS"
```

1. Esperar la imagen del editor aislado. El micrófono empieza **apagado**.
   Pulsar **Activar voz** y esperar **Escuchando**. La entrada por teclado
   sigue disponible. Solo un proceso puede ocupar la captura de AirStick.
2. Decir «Reemplazá todo por el número 42 y guardá la nota». Los parciales
   son locales. Al completar 2,5 s de pausa se envía el texto sin pedir
   confirmación. El ruido que el detector clasifique como voz también frena.
   Una frase vacía no inicia trabajo ni apaga el micrófono.
3. Cuando diga **Procesando** o **Generando**, decir «Mejor, reemplazá
   todo por el número 35 y guardá la nota». El inicio de voz envía un
   borrador vacío al canal de revisiones, sin esperar al reconocedor. Esto
   retira el permiso previo, no deshace entradas ya enviadas. En este visor
   con Terra los borradores de teclado tampoco hacen inferencias pagas.
4. Tras `DONE`, dar otra orden sin reactivar la voz. El visor administra el
   nodo `reserve-dialogue` y el mismo escritorio. El motor sigue observando
   mientras decide, pero cada propuesta requiere otra generación, incluso
   para `DONE`. El audio no se graba en archivos ni se envía al proveedor.
5. **Esc** retira la orden y descarta la frase pendiente; sigue escuchando.
   **Apagar voz** también apaga la captura. Cerrar la ventana termina el
   ensayo y el runner iniciado por el script. Sin `--evidence` los registros
   temporales del ensayo se retiran al salir normalmente. El contador se
   conserva. El límite del laboratorio es de 15 minutos o 48 decisiones,
   además del saldo disponible. **Nuevo ensayo** abre otro escritorio,
   no reinicia el saldo. Una caída de red puede cerrar el ensayo.

## Comprobación sin API

Desde la raíz del fork con Go y los prerrequisitos de compilación del proyecto:

```sh
go test -mod=readonly -race -count=2 -run '^TestVisual' ./mlxrunner
go vet -mod=readonly ./mlxrunner
(cd experiments/realtime && python3 -B -m unittest test_desktop_reactive test_desktop_reserve)
(cd experiments/realtime && xvfb-run -a -s '-screen 0 1280x900x24 -nolisten tcp' \
  env JARVIS_NESTED_DISPLAY=1 python3 -B -m unittest test_desktop_voice test_desktop_console)
shellcheck experiments/realtime/desktop_voice.sh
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
