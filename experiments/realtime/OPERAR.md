# Jarvis Realtime · Guía del laboratorio de escritorio

## Qué se conecta

Se trabaja desde la raíz del worktree de Orca. Ubuntu controla exclusivamente un Xvfb descartable. La Mac de compilación usa la copia aislada de fuentes y el binario local indicado. **El modelo no recibe acceso a la máquina, al bus de escritorio, a archivos, al evaluador ni a la consola de comandos.** Recibe pixeles, texto y estado público. Lo que devuelve se interpreta como una entrada física, una espera o un aviso de que considera terminado el trabajo. Un error de comprensión no habilita otro modelo ni una rutina para corregir esa decisión.

**Alcance de la prueba**. Los programas ya están abiertos. La escena se prepara antes de medir. Las únicas alteraciones externas deliberadas de la escena son las del estímulo anunciado en cada ensayo. Ejemplo: en las pruebas de memoria se cambia de página el editor de referencia; no se enfoca el destino para ayudar a la IA. En el ensayo de dos aplicaciones el foco de X11 sigue al mouse y XFixes aporta la imagen real del cursor. El supervisor puede leer archivos *al terminar*, nunca para decidir qué entrada física enviar. El panel pertenece a otra pantalla. No se comparte su imagen con el modelo.

No utilizar con datos reales, un navegador, aplicaciones autenticadas o un escritorio del usuario. Los eventos físicos tienen efectos reales en la carpeta temporal. Las propuestas nunca se ejecutan como programas, pero una tecla o una fórmula incorrecta puede hacer daño en un entorno menos acotado. **No es un mecanismo de seguridad para producción**.

## Preparación

1. En Ubuntu verificar las dependencias de [DESKTOP.md](DESKTOP.md). En la Mac verificar la alimentación y la versión de Go, así como la copia del modelo ya instalada. Los nombres de compilación no cambian el Ollama instalado. No ejecutar `ollama serve` sobre su puerto habitual.
2. Revisar los requisitos MLX del [laboratorio de referencia](README.md). En la copia de la Mac se necesitan el manifiesto de Inkling, los pesos, el binario aislado, las bibliotecas compatibles y el archivo de calentamiento `build/lab/frames.json`. Comprobar hashes del cliente, del motor y de ese archivo antes de una comparación.
3. Usar solo las IP de la red privada. Definir `U` como IP privada de Ubuntu y `M` como IP privada de la Mac. Los escenarios escuchan en la IP indicada, durante una prueba y para una sola conexión; comprueban IP de origen, no la identidad de una persona. Tailscale provee el transporte entre los equipos. No publicar el puerto. En la Mac, definir `P` como el número impreso por Ubuntu y `TAG` como un nombre alfanumérico **nuevo** por ejecución. Los registros se crean en forma exclusiva.

```sh
# Ubuntu, con una pantalla disponible para el panel. Elegir text, files, calc o sheet.
python3 -u experiments/realtime/desktop_console.py text "$U" "$M" --watch
# Mac, otra terminal. P corresponde al puerto efímero impreso por el primer comando.
caffeinate -i python3 -u experiments/realtime/desktop_node.py "$U" "$P" realtime23 "$TAG" reason
```

Esperar la primera imagen, escribir una tarea sin datos privados, **Enter** para habilitarla. Escribir la corrección retira la autorización antes de otro Enter. **Esc** desarma la acción sin requerir que el modelo interprete la palabra “pará”; cerrar el panel termina la sesión. En una interrupción puede haber quedado texto parcial ya tecleado. El registro conserva los caracteres efectivamente enviados y la siguiente orden puede verlos. No hay deshacer automático.

El panel usa un directorio temporal local salvo que se pase `--evidence` seguido de una ruta nueva. El modo `--standing` incluye observación y permite que un cambio visual sostenido después de DONE reactive el mismo objetivo hasta que el operador edite o desarme. Es optativo. En los lotes se conservan JPEG únicos, directorios de prueba y trazas locales. En la Mac quedan logs de laboratorio. Ni los registros ni las imágenes están destinados a Git.

## Opciones del receptor

### Mesa con tres aplicaciones

Para dar órdenes propias en una instancia limpia de práctica:

```sh
# Ubuntu. La ventana muestra el puerto efímero; U y M se definen como arriba.
python3 -u experiments/realtime/desktop_console.py mesa "$U" "$M" --typing-watch
# Mac, otra terminal en la copia de compilación. TAG nuevo, P impreso por Ubuntu.
caffeinate -i python3 -u experiments/realtime/desktop_node.py "$U" "$P" realtime20 "$TAG" reason-minimal
```

La calculadora ocupa la izquierda. A la derecha hay Archivos y una nota editable. El escritorio de prueba dirige el teclado a la ventana bajo el puntero. El panel ve solo la cámara de ese escritorio. Se puede dar una instrucción como «Hay tres ventanas; el teclado sigue al puntero. En la nota, escribí Lago 41 en vez del texto que hay y guardá». El agente decide las coordenadas, teclas y orden de acciones. El panel no añade palabras ni instrucciones ocultas sobre ninguna aplicación. El modo mesa habilita el monitor de escena. `--typing-watch` añade la comprobación entre caracteres explicada en [CONTINUIDAD](CONTINUIDAD.md). Para probar una consigna persistente, agregar explícitamente `--standing`; `--pulse` requiere esta última opción y permite la reactivación por un solo cuadro. Riesgo de falsas alarmas. No habilitado por defecto.

El contador «recibidos» son acuses del receptor, no inferencias. «Modelo» marca una propuesta, «Enviado» un despacho físico completado. «Con envío» también cuenta una operación interrumpida después de al menos un evento. Ninguno implica que el objetivo se haya conseguido. Un comando que no cumple el formato no se convierte en otra cosa.

### Modos

- `reason`: MLX nativo. Recibe avisos de cada cuadro y puede retirar/reemplazar una generación. No asume que se evaluó el flujo entero ni transfiere el estado privado de un razonamiento a otro.
- `reason-none`, `reason-minimal`: variantes de esfuerzo. “Minimal” no es “sin razonamiento”. Medir tiempo y calidad, no dar por más rápida ninguna etiqueta.
- `reserve-timeline`, `reserve-dialogue` y variantes con sufijo `-minimal`: servicio de borradores. Tras 320 ms sin cambios se puede adelantar trabajo privado. Solo sale si coinciden exactamente el texto, la imagen y la autorización al confirmar. El historial de diálogo conserva como máximo tres órdenes cerradas con DONE, no considera DONE una prueba de éxito ni conserva borradores. No usarlo para datos sensibles.
- `journal2-minimal`: dos observaciones de propuestas anteriores confirmadas por el origen. `journal2-anchor-minimal`: primera y última. `journal2-resume-minimal`: estudia la partición del prefijo. Restaurar una caché o cambiar el tamaño de un lote puede alterar el resultado numérico del modelo.
- `motion-minimal`: en una cadena de revisiones visuales del mismo objetivo conserva hasta dos vistas reemplazadas más la vigente. `motion-memory-minimal` puede llevar ese grupo al próximo paso confirmado; `motion-anchor-minimal` conserva el primer grupo y el último además del grupo en curso. La cota es nueve imágenes, no una videoteca ilimitada. Si se escribe un objetivo diferente, no se hereda la cadena de revisiones del anterior.
- `chat-extended`, `compatible`: adaptadores por turno contra el Ollama local. El segundo utiliza el protocolo compatible Chat Completions por SSE en **localhost**. No es una prueba de OpenAI ni implica que una API remota permita modificar su planificador. Las credenciales de terceros no intervienen.

## Entrada continua de texto

`desktop_textstream.py` traduce JSON por línea a las revisiones de `desktop_input.py`. Se ejecuta en Ubuntu y no abre un servicio. No lee micrófono, audio, portapapeles ni sistema de dictado. Un único origen entrega identificadores crecientes. Cada parcial es el texto completo que reemplaza al anterior, no una palabra que se deba concatenar. El inicio retira la autorización de la orden anterior incluso si la primera palabra tarda. Los parciales se pueden procesar en privado, nunca autorizan una acción. Solo un final habilita la petición; una cancelación del turno actual la retira incluso después de emitir el final. Otra frase necesita otro número. Duplicados o finales de una frase reemplazada no se vuelven a ejecutar. Un mensaje mal formado o el cierre de entrada detiene el flujo.

```sh
# Ubuntu. La tubería debe permanecer abierta durante la tarea.
python3 -u experiments/realtime/desktop_textstream.py | python3 -u experiments/realtime/desktop_run.py "build/lab/xmas/$TAG" "$U" "$M" 800 16 --watch live text
# Mac: usar el puerto que acaba de imprimir Ubuntu.
caffeinate -i python3 -u experiments/realtime/desktop_node.py "$U" "$P" realtime19 "$TAG" reserve-timeline
```

Ejemplo de líneas sucesivas de entrada, una por vez y después de que la cámara haya iniciado:

```jsonl
{"event":"start","utterance":1,"revision":0}
{"event":"partial","utterance":1,"revision":1,"text":"Reemplazá todo por Lago"}
{"event":"final","utterance":1,"revision":2,"text":"Reemplazá todo por Lago 41 y guardá."}
{"event":"start","utterance":2,"revision":0}
{"event":"final","utterance":2,"revision":1,"text":"Mejor dejá únicamente Sol 18 y guardá."}
```

Enviar `{"event":"cancel","utterance":2,"revision":2}` para quitar la autorización sin cerrar el canal o `{"event":"stop"}` para cerrar. No pegar todas las líneas seguidas si se desea ver el efecto intermedio. Un inicio o un final es una señal **externa**, no el resultado de interpretar palabras clave.

**AirStick**: revisión local de solo lectura `16b2d8e91e7b48afa015aab1990e6a7ee6109d15`. En macOS, `TranscriptionBackend.swift` define `finish()` y separa hipótesis de diagnóstico. En Linux, `recognition.py` recoge la respuesta de transcripción por bloque de audio. Ninguna de estas observaciones acredita un canal público de parciales para Jarvis. Este contrato permite aportar texto completo o parcial desde una futura fuente autorizada. No se cambió AirStick ni se lo usó para escuchar.

## Relevo de proveedor

Hay dos ensayos distintos. `desktop_handoff.py` pasa de un adaptador a otro después de N entradas completadas. `desktop_relay.py` recibe una secuencia de adaptadores, asigna uno por cada orden confirmada que llegó a inferencia y mantiene el último al agotar la lista. Una corrección de pantalla no consume otra entrada de la lista. Nunca se selecciona el modelo según el tema, si acertó o si se equivocó.

```sh
# Ubuntu. Disparador: prefill, token o typing. El último argumento messages es opcional.
python3 -u experiments/realtime/desktop_interleave.py "build/lab/xmas/$TAG" "$U" "$M" token messages
# Mac. Elegir una lista como mlx-sse o chat-mlx. Agregar el directorio local de
# MiniCPM-o como último argumento solo si la lista incluye reference.
caffeinate -i python3 -u experiments/realtime/desktop_relay.py "$U" "$P" realtime19 "$TAG" mlx-sse
# Ubuntu una vez finalizada la conexión
python3 experiments/realtime/desktop_relay_audit.py "build/lab/xmas/$TAG"
```

La cámara sigue conectada al receptor MLX. El otro proveedor recibe el JPEG elegido para ese turno y la parte pública de la conversación, no una transmisión de su propia caché. Cancelar un resultado externo lo invalida en el origen; no garantiza que el proveedor detenga inmediatamente su GPU. Con MiniCPM-o el control usa imagen y texto por turnos, no audio. Al cancelar se abandona ese contexto y no se reanuda en otra tarea. El interruptor de protocolo no toca la instalación habitual.

## Pruebas de exposición breve y cambios recurrentes

Todos los comandos de origen se emparejan con el comando de Mac `desktop_node.py`, como arriba. Solo cambia el modo seleccionado. No reutilizar TAG ni iniciar dos motores en la misma GPU.

- `desktop_flash.py run "build/lab/xmas/$TAG" "$U" "$M" 67811 2 early 900` con `motion-anchor-minimal`: el aviso desaparece mientras el modelo está ocupado. Auditar con `desktop_flash.py audit "build/lab/xmas/$TAG"`. Distinguir código leído, texto enviado, archivo guardado y confirmación de finalización.
- `desktop_tandem.py "build/lab/xmas/$TAG" "$U" "$M" boxa boxb` con `reason`: dos tareas que parten de la misma vista; el nombre a transcribir solo aparece después de abrir una carpeta. Ejecutar después `desktop_tandem_check.py "build/lab/xmas/$TAG"`.
- `desktop_conversation.py run "build/lab/xmas/$TAG" "$U" "$M" north east` con `reserve-dialogue-minimal` o `reserve-timeline-minimal`. El segundo no agrega las órdenes ya cerradas. Verificar con `desktop_conversation_audit.py "build/lab/xmas/$TAG"`.
- `desktop_blink.py run "build/lab/xmas/$TAG" "$U" "$M" align 92 pulse flicker` con `reason`; usar `renew` para el control. Una ventana cambia periódicamente mientras el usuario pide trabajar en otra. Con `align`, solo después de dos cambios rápidos A→B→A puede conservarse el cálculo durante una repetición breve de B. Tercera apariencia o alejamiento persistente invalidan el cálculo. Ninguna orden se entrega mientras la imagen no vuelva a estar dentro del umbral original. Verificar con `desktop_blink.py audit "build/lab/xmas/$TAG"`. La semejanza de píxeles no prueba equivalencia semántica, especialmente en elementos pequeños. Esta opción de planificación no está habilitada de forma general.

### Tres aplicaciones y comprobación fuera de línea

En Ubuntu ejecutar `python3 -u experiments/realtime/desktop_tandem.py "build/lab/xmas/$TAG" "$U" "$M" cartonright billleft cartright billright cartleft cartonleft`. En la Mac elegir `journal2-anchor-minimal` con el cliente `desktop_node.py`. La serie de referencia usó `realtime18` y las fuentes de Ubuntu archivadas como v1802. La familia `ticketleft ticketright` se usó para desarrollar la prueba. Las ventanas se ubican una vez, antes de la primera decisión; no hay activación dirigida del destino. La carpeta Caja oculta el nombre del archivo en los grupos cart y carton. Reportar **por separado** nombre y contenido intactos, cálculo visible en la imagen final y contenido guardado en la nota. Revisar también los controles fallidos.

```sh
base="build/lab/xmas/$TAG"
python3 experiments/realtime/desktop_review.py "$base"
python3 experiments/realtime/desktop_tandem_check.py "$base"
python3 experiments/realtime/desktop_epochs.py "$base"
python3 experiments/realtime/desktop_metrics.py "$base"
```

El control de cambio de proveedor separa el permiso local, el acuse de la Mac y el descarte final. Ver en `desktop_relay_audit.py` los campos `to_revision_ms`, `to_ack_ms`, `to_discard_ms`, `to_key_stop_ms` y `commit_to_new_query_ms`. No sumar esos intervalos. El campo histórico `to_stop_ms` puede incluir el descarte y **no** mide un freno físico. El adaptador de MiniCPM-o comprueba la vigencia al cargar, entre llamadas HTTP y durante la lectura de respuestas. Un POST ya enviado puede tardar en terminar; nunca se detiene un proceso de terceros.

### Duración de la deliberación

Para comparar `reason-minimal` y `reason-minimal-cap64` en vivo usar el mismo lanzador con el mismo tamaño de entrada y etiquetas nuevas. El sufijo `-capN` también está previsto en `journal` y `motion`. No se activa por defecto ni ante una respuesta incorrecta. No usarlo en las rutas no compatibles. No confundir señal de cierre, sintaxis válida y resultado correcto.

Para el control fijo de 22 consultas se requiere el lote local `build/lab/xmasProbe.input.json` en los dos equipos. SHA-256: `3ceecd2ee9977bea8056dc555b4412dd0207eb95ba712a1abdf18dcf3b8f9720`. Una nueva grabación es otra prueba. En la Mac, una ejecución por vez, sustituir N por 0, 16, 64 o 128. Transferir solo el comprobante al subdirectorio indicado en Ubuntu. Los archivos con huellas y los resultados son artefactos locales, no entradas versionadas.

```sh
# Mac: N y TAG definidos previamente. Usar un TAG nuevo en cada prueba.
caffeinate -i python3 experiments/realtime/desktop_prefix.py limited "$TAG" realtime19 xmasProbe minimal "$N"
python3 experiments/realtime/desktop_allowance.py emit "$TAG" xmasProbe > "build/lab/$TAG.limited.json"
# Ubuntu: después de copiar los comprobantes en build/lab/xmas y definir las cuatro etiquetas.
python3 experiments/realtime/desktop_allowance.py score xmasProbe minimal "$TAG0" "$TAG16" "$TAG64" "$TAG128"
```

## Cierre y límites

Los procesos de Ubuntu cierran la entrada, esperan confirmaciones, liberan la pantalla privada y sus procesos. El cierre normal de una ventana no equivale al cierre de Xvfb: si el modelo cierra la aplicación, la cámara sigue mostrando el resultado. No se lanza un reparador. Un huésped de laboratorio no queda instalado. El receptor experimental se cierra mediante el gestor de contexto de `bench.py`. Usar `desktop_review.py`, `desktop_metrics.py` y el evaluador propio de cada prueba después del cierre. Una traza incompleta no se puntúa. Un resultado visible no prueba que el modelo haya reconocido que terminó. El intervalo entre capturas, la antigüedad de la observación, la demora de cálculo y el freno local son relojes distintos.

## Control de puntero dentro del panel

Opción explícita: añadir `--pointer-pause` a desktop_console.py. El panel Tk sigue en Ubuntu, por fuera del escritorio del invitado. Mover el mouse **dentro de la vista de 800×600** o presionar un botón en esa vista retira la orden confirmada y envía un único borrador vacío. No se envía el clic ni su posición al invitado. La pausa no inicia trabajo nuevo: para reanudar, verificar lo que quedó en la pantalla y confirmar una instrucción con Enter o Enviar. El contenido anterior queda en el editor del panel para poder enmendarlo. Mover el puntero fuera de la vista no retira la orden. La tecla Esc y el botón de freno siguen funcionando. No hay escucha global del mouse ni captura de la sesión personal.

```sh
# Ubuntu: consola de experimentación, sin guardar la sesión salvo --evidence.
python3 -u experiments/realtime/desktop_console.py text "$U" "$M" --watch --pointer-pause
# Mac: usar el puerto efímero y un TAG nuevo en una copia verificada.
caffeinate -i python3 -u experiments/realtime/desktop_node.py "$U" "$P" realtime23 "$TAG" reason-minimal
```

La cancelación no borra lo ya escrito. La cámara sigue durante la pausa. No prometer una reacción humana o de GPU en función del tiempo de revocación: puede haber un intervalo entre el gesto del operador y su recepción en el canal local. El control registra las pulsaciones (no las liberaciones de seguridad) de la orden anterior y exige que ninguna se haya iniciado una vez retirada la autorización.

### Reproducir una intervención sin usar un mouse personal

El primer servidor Xvfb contiene exclusivamente el panel Tk. El laboratorio crea otro Xvfb para el escritorio que usa el modelo. El ensayo solo inyecta texto y un movimiento en el panel exterior; no suministra eventos para resolver la tarea. En Ubuntu, `MOMENTO` puede ser `ask`, `first` o `type`. Si no llega la oportunidad de disparar durante la propuesta, se registra `idle`; no contar eso como interrupción en la fase pretendida. El informe separa el guardado de la nota del retiro de la autorización.

```sh
# Ubuntu desde la raíz, U, M y TAG como arriba. Un nombre nuevo por corrida.
xvfb-run -a -s '-screen 0 1280x800x24 -nolisten tcp' env JARVIS_NESTED_DISPLAY=1 python3 -u experiments/realtime/desktop_console_trial.py run "build/lab/xmas/$TAG" "$U" "$M" text "$MOMENTO"
# Mac con la segunda línea del ejemplo anterior.
# Ubuntu, tras cerrar: contrasta los dos registros monotónicos del mismo equipo.
python3 experiments/realtime/desktop_takeover.py "build/lab/xmas/$TAG"
```

Al lanzar el ensayo se conservan capturas del panel sintético y del invitado. La aplicación interactiva solo deja evidencia si se la pide. No se usan credenciales ni datos de trabajo. En desktop_contract.py se eligen mensajes de dispositivo alternativos (CONTRATO.md), sin modificar las primitivas del mouse o del teclado. El binario realtime23 permite decimales de esfuerzo en el recorrido privado (ESFUERZO.md); no modifica el chat público.

## Repetición con el binario de cierre

El cliente de Ubuntu y el del directorio privado de la Mac deben corresponder a la **misma revisión del protocolo**. No copiar el historial Git. Las pruebas originales conservaron sus binarios (realtime6 a realtime23); un binario nuevo no invalida los anteriores ni reproduce exactamente las condiciones de los más viejos. El caso Puma usa realtime23. Las variantes 20–22 corresponden a fases intermedias del experimento. Todos los comandos siguientes parten de la raíz del código, no de experiments/realtime.

En el directorio de compilación aislado de la Mac se requiere Go según go.mod, la carga nativa de Ollama 0.40.18 para Apple Silicon y las bibliotecas de MLX en build/lib/ollama, como en README.md. Conservar vínculos y archivos existentes: no volver a compilar sobre un ejecutable guardado o en uso. Comparar el SHA-256 de build/lab/frames.json en ambos equipos (el generador exacto está en README.md). Los 64 JPEG reconstruidos en Ubuntu coincidieron byte a byte. El nombre de archivo de ensayo no es una versión de Ollama instalada.

```sh
# Mac: en una exportación nueva y aislada con los recursos ya preparados.
test -e build/lib/ollama && test -r build/lab/frames.json
shasum -a 256 build/lab/frames.json
# c6bc796f38839fa335745697b93959a5bad30f434c551ab863362e16c5fad6e3
pmset -g batt
go test -count=1 -mod=readonly ./mlxrunner ./mlxrunner/model/inkling2
go vet -mod=readonly ./mlxrunner ./mlxrunner/model/inkling2
test ! -e ollama-realtime23 && go build -mod=readonly -o ollama-realtime23 .
shasum -a 256 ollama-realtime23
```

El modelo debe estar instalado previamente en el almacén local de la Mac, con el manifiesto manifests-v2/ollama.com/library/inkling-2-mini. El proceso de prueba copia el manifiesto si no existe en build/lab/models y enlaza los blobs existentes. No garantiza que una etiqueta latest actualizada sea el mismo modelo. No usar un manifiesto previo como prueba del modelo actual. El cliente de escritorio activa la caché de visión de 32 MiB para el proceso de prueba; no es un límite de la memoria del modelo. No requiere abrir 11434 ni instalar el fork como servicio.

### Sesión manual

1. Ubuntu: abrir el panel, esperar su puerto y dejarlo activo. Usar una cuenta de prueba sin datos personales. No pasar --evidence salvo que se quieran conservar imágenes y trazas. El panel arranca en un escritorio nuevo, no frente a la ficha Puma.
2. Mac: definir la misma IP privada de Ubuntu en U, el puerto recién impreso en P y un identificador nuevo alfanumérico en TAG. Conectar el cliente; espera alimentación externa.
3. Escribir una orden de prueba y pulsar Enter. Ejemplo: «Creá una carpeta llamada Abril en Archivos y conservá los archivos existentes». Para interrumpir, editar el pedido, usar Escape o mover el puntero sobre la imagen si se habilitó esa opción. Las acciones ya enviadas no se deshacen.

```sh
# Ubuntu
python3 -u experiments/realtime/desktop_console.py mesa "$U" "$M" --watch --pointer-pause
# Mac
caffeinate -i python3 -u experiments/realtime/desktop_node.py "$U" "$P" realtime23 "$TAG" envelope-journal2-anchor-minimal
```

La opción de Ubuntu --observer detail, cycle o both activa respectivamente la revisión por forma y contraste, el reconocimiento de periodos visuales o la combinación. Implica --watch; si se utiliza junto a --typing-watch conserva también el control de discontinuidad durante el tecleo. Cycle y both requieren un modo nativo que admita revisiones, por ejemplo reason-minimal. No activan por sí solos --standing ni --pulse. Las revisiones no autorizan una acción nueva, retiran una decisión pendiente. Véase MOVIMIENTO.md. Si se usa directamente desktop_run.py, colocar --observer y su valor después de --watch o --typing-watch (si se incluyen), y antes de live, standing o pulse. No se traslada ningún parámetro al Ollama de uso habitual.

### Repetir una sola orden en tres aplicaciones

```sh
# Ubuntu: TAG no debe existir. El cliente necesita otra terminal en la Mac.
python3 -u experiments/realtime/desktop_brief.py run "build/lab/xmas/$TAG" "$U" "$M" marea envelope-journal2-anchor-minimal
# Mac, con el puerto impreso y un nombre de log sin usar.
caffeinate -i python3 -u experiments/realtime/desktop_node.py "$U" "$P" realtime23 "$TAG" envelope-journal2-anchor-minimal
# Ubuntu, tras cerrar. Primero leer las capturas, luego registrar lo visible.
python3 experiments/realtime/desktop_review.py "build/lab/xmas/$TAG"
python3 experiments/realtime/desktop_brief_check.py observe "build/lab/xmas/$TAG" "$LECTURA_IZQ" "$LECTURA_DER"
python3 experiments/realtime/desktop_brief_check.py audit "build/lab/xmas/$TAG"
```

Cada LECTURA se toma de la operación confirmada en el historial de la calculadora, no de la consigna ni de la nota. Si no hay una operación confirmada, usar _. El orden de las lecturas es por disposición física (calculadora a la izquierda o a la derecha), no por tiempo. Conservar los resultados fallidos aunque la misma secuencia funcione en otra corrida. Ver CONTRATO.md, ESPEJO.md y DOCUMENTOS.md para los controles de transferencia.

### Reproducción fuera de línea y comprobación de los archivos

Descomprimir el kit de evidencia y abrir Inicio.html. Los reproductores contienen JPEG y marcas de tiempo, no un video reconstruido por un modelo. No envían instrucciones ni necesitan el servidor. Seleccionar la vista de origen para distinguir cuándo el modelo vio la pantalla de cuándo envió una acción. Los WebM reconstruyen a diez imágenes por segundo el último cuadro registrado en cada instante. El anillo sobre los clics y los rótulos de diagnóstico son superposiciones de la reproducción, nunca entradas a Inkling.

```sh
# Sin Mac y sin modelo: desde el directorio que contiene los archivos descomprimidos.
sha256sum -c SHA256SUMS.txt
# O, desde la raíz del proyecto en Ubuntu:
python3 experiments/realtime/desktop_showcase.py check /ruta/al/kit.zip
```

Las huellas del kit permiten detectar cambios accidentales; no son una firma de identidad. El subcomando deliver de desktop_showcase.py coteja cada demo con las sesiones originales de Ubuntu y sus eventos antes de empaquetar. Volver a correr inferencia no garantiza idénticas imágenes o resultados. No hay grabación de audio, pesos ni datos de autenticación en el kit.

### Resumen con cortes

Jarvis-60s.webm es un resumen, no una sesión de un minuto. Son diez tomas de seis segundos reales a 10 Hz, con reloj relativo al primer evento del caso y cortes entre tomas. Las marcas de evento aparecen al registrarse la orden y el campo «Verificación posterior» adelanta el resultado final. El escritorio no recibió estos rótulos. Los instantes y casos se enumeran en desktop_highlights.py; el recibo local .cuts.json vincula los 600 cuadros a los JPEG y registros originales.

Con los registros del ensayo, desde experiments/realtime: `python3 desktop_highlights.py "$LAB" Jarvis-60s` (usar un destino que no exista). La exportación usa Pillow, DejaVu Sans y GStreamer con VP8 ya presentes. La validación incluye reproducción completa. Cambios en la versión del codificador pueden cambiar los bytes del video. El índice del paquete comprueba específicamente los hashes de las versiones distribuidas.

### Extensiones opcionales del sprint

- `--observer stripe` también implica watch. Es ambas comprobaciones anteriores con agrupación de fases por trazos estrechos, solo en la ruta nativa de revisiones. En FASES.md se detallan el límite y el procedimiento. No provee reconocimiento de objetos. El reproductor se prepara tras la prueba con `python3 desktop_phase_view.py "$LAB"` desde experiments/realtime, después de desktop_stripe_check.
- REORIENTAR.md utiliza la misma mesa y la misma conexión. Los mensajes de ejemplo son estímulos del operador simulado y no un plan disponible para el modelo. No reproducir sobre datos personales. El ejecutor real solo envía eventos del dispositivo.
- MARGEN.md describe el binario aislado realtime24. Compilar como la sección anterior indicando un nombre de salida nuevo, con Go y las bibliotecas locales de la Mac. Conservar realtime23 para la comparación. El sufijo opcional room384 permite extender una propuesta visual, no el presupuesto de pasos, las autorizaciones de teclado ni la configuración habitual de Ollama.

## Renovación privada del borrador

Es una opción para el adaptador reserve. Orden de ejemplo desde la raíz del worktree local. Usar directorios de evidencia e identificadores nuevos; la Mac inicia la conexión hacia la IP privada de Ubuntu. Las variables y el aislamiento son los de Preparación. Las pruebas usan texto y pantallas sintéticas, sin captura del escritorio de trabajo.

```sh
# Ubuntu
python3 -u experiments/realtime/desktop_console.py text "$U" "$M" --renew-draft --pointer-pause
# Mac · binario experimental 24, TAG alfanumérico, P anunciado por Ubuntu
caffeinate -i python3 -u experiments/realtime/desktop_node.py "$U" "$P" realtime24 "$TAG" reserve
```

Escribir no habilita gestos. Confirmar explícitamente con Enter. Sin `--renew-draft` no se repite la preparación si la cámara invalida una reserva. Con la opción activa se observa la pantalla y se permite un reintento con un identificador independiente tras un cambio de imagen y un período de estabilidad. No usar con un adaptador que no ofrezca reserve. Para la interfaz de flujo por terminal, pasar `--renew-draft --watch` inmediatamente después del presupuesto numérico, antes de los argumentos de caso de desktop_run.py. Se puede combinar con --typing-watch en lugar de --watch. Si el texto o la vista cambian, el cálculo antiguo no autoriza el nuevo pedido. Ver [RENOVAR.md](RENOVAR.md) para los pares controlados.

## Informes sin ejecutar otro modelo

Con un directorio de ensayo cerrado, `python3 desktop_catalog.py "$LAB"` genera un archivo de inventario cuyo nombre contiene su huella. Los análisis posteriores no abren una sesión X ni autorizan gestos. Desde experiments/realtime, asigná a `CAT` la ruta impresa por el inventario.

```sh
python3 desktop_response_clock.py "$CAT"
python3 desktop_freshness.py "$CAT"
python3 desktop_baton_replay.py "$CAT"
```

En response-clock, text_ack es el intervalo entre recepción de una edición y registro del acuse de retiro del pedido anterior; no certifica el fin de uso de GPU. reaction mide desde confirmación de la sustitución hasta el primer evento físico de esa revisión. La orden puede haber sido incorrecta. La estadística no asigna tiempos imaginarios a los casos sin gesto. Los grupos de tareas no están balanceados. Las verificaciones de los resultados de usuario pertenecen a cada familia.

La variante de tres ventanas con margen optativo se describe en [MARGEN.md](MARGEN.md); las dos correcciones en un mismo escritorio en [REORIENTAR.md](REORIENTAR.md); los eventos físicos durante un arrastre en [ARRASTRE.md](ARRASTRE.md).

## Ensayo de cierre: parciales de texto sobre MLX

Repetir sin cambiar el texto de desktop_interleave y sin interpretar el contenido de la imagen fuera del modelo. No hay audio ni consumidor de AirStick. Se usa el adaptador por stdin, dos frases y dos revisiones parciales. Además del texto en orden, el emisor vuelve a enviar el final de la primera frase, un parcial vencido y un final duplicado. No son nuevas instrucciones. Los eventos de texto quedan en sent.json y se comprueban contra las revisiones que recibió el escritorio.

En orden xmasTranscriptA, B y C, el disparador solicitado es `prefill` (140 ms después de registrar la petición, sin afirmar que la GPU esté en una fase concreta), `token` (primer evento de progreso) y `typing` (105 ms después de decidir TYPE). Registrar el momento efectivo; si no llega la señal, no asumir que se probó la interrupción. Un solo intento válido por condición. No usar el fichero para elegir la siguiente entrada. El cliente no fuerza la terminación de una generación en la GPU antes de aceptar una corrección.

```sh
# En experiments/realtime. Elegir TAG nuevo para cada repetición, TRIGGER prefill, token o typing.
python3 -u desktop_interleave.py "$LAB/$TAG" "$U" "$M" "$TRIGGER" messages
# Mac desde las fuentes de compilación
caffeinate -i python3 -u experiments/realtime/desktop_node.py "$U" "$P" realtime24 "$TAG" journal2-anchor-minimal
# Ubuntu, solo después de cerrar ambos procesos
python3 desktop_interleave.py "$LAB/$TAG"
python3 desktop_epochs.py "$LAB/$TAG"
```

Además de contar descartes e inspeccionar la primera tecla posterior a la confirmación, comprobar por separado la nota final en live/home/work, la conservación de la única nota y el último aviso de la aplicación. La referencia es «Febrero», admitiendo el salto de línea final del editor. Una nota correcta por sí sola no demuestra que se haya podido frenar una escritura en curso.

## Verificación posterior de la versión 25

El cambio de cierre de la versión 25 está en mlxrunner/visual_session.go y su prueba en visual_session_test.go. El trabajo individual recibe su propia función de cancelación por valor y la ejecuta al salir, también si falló el envío. El cierre anterior ya cancelaba el contexto común y esperaba al trabajador: que el análisis estático no pudiera demostrar el cierre de cada hijo no demuestra que hubiera una fuga en las mediciones. El protocolo y los pesos no cambiaron.

En la Mac, desde el mismo árbol privado de compilación que en «Repetición con el binario de cierre». No reemplazar otro ejecutable: si ya existe, verificar su hash o usar un nombre experimental nuevo y reflejarlo en los dos extremos. El nombre de cada ejecución debe ser nuevo. Las siguientes comprobaciones se ejecutan por separado y deben terminar con código cero:

```sh
go vet -mod=readonly ./mlxrunner ./mlxrunner/model/inkling2
go test -count=1 -mod=readonly ./mlxrunner ./mlxrunner/model/inkling2
go test -race -count=2 -mod=readonly -run '^TestVisual|^TestDecodeGrammar|^TestRunMTPDecodeGrammar' ./mlxrunner
go test -race -count=20 -mod=readonly -run '^TestVisualSession(PublicationFailure|Disconnect|ReplacementFence)$' ./mlxrunner
test ! -e ollama-realtime25 && go build -mod=readonly -o ollama-realtime25 .
shasum -a 256 ollama-realtime25
```

La compilación local de referencia usa Go 1.26.10, darwin/arm64. Huella del binario de esta medición: `6c554defd9643f6a38243c3e0a9b6f312f522568681ac2ad519de4ca30debf53`. Las rutas de compilación y herramientas de enlace pueden alterar la huella de una recompilación.

Para el control de regresión de escritorio, seguir [CAMPO.md](CAMPO.md) con SERIE=grove, MODO=journal2-anchor-minimal, nombre nuevo y binario realtime25. No copiar las lecturas de xmasFieldHold: leer nuevamente la calculadora y Calc al terminar. Para la entrada de texto, repetir la sección anterior con realtime25 en lugar de realtime24. Las tres nuevas ejecuciones se registraron con identificadores xmasTranscriptD, E y F para prefill, token y typing, respectivamente.

El control de permutaciones está en test_desktop_textstream.py. Ejecutar `python3 -m unittest -q test_desktop_textstream` desde experiments/realtime en Ubuntu. Un contador reemplaza una pulsación, no usa el escritorio. Para este control no se necesita la Mac.

## Imágenes históricas cruzadas, sin actuador

Los cuatro casos se identifican en desktop_cross.py. Se requieren los registros y los JPEG originales. El diseño de ambos pares se verifica antes de cada ejecución; en cada par la única imagen que puede diferir es la segunda. No se mezclan con el catálogo de episodios de escritorio. Todos usan journal2-anchor-minimal y se reinicia el contexto entre recorridos, no el proceso entre pasos. La última consulta puede depender de dos vistas anteriores.

Desde experiments/realtime, en la estación. Usar un nombre sin reutilizar. Se ensayaron xmasCrossAP y xmasCrossBP con fase P; luego xmasCrossBQ y xmasCrossAQ con Q. A indica el binario realtime24, B el binario realtime25; estas letras de los nombres de archivo identifican compilaciones, no las variantes A/B de imagen que aparecen en pantalla.

```sh
LOCK=$(python3 desktop_cross.py freeze "$LAB")
test "$LOCK" = a4bd4bfd3724b33eee876d1e14725da7fd21aee1a367daf5b177cdfe22a7b0d3
# BIN = realtime24 o realtime25, PHASE = P o Q. El programa exige el motor solicitado.
python3 -u desktop_cross.py play "$LAB/$TAG" "$U" "$M" "$BIN" "$PHASE" "$LOCK"
# En la Mac desde el directorio privado, sin otro ensayo en marcha:
caffeinate -i python3 -u experiments/realtime/desktop_node.py "$U" "$P" "$BIN" "$TAG" journal2-anchor-minimal
# Solo sobre las corridas cerradas y con sus sellos de terminación (ajustar rutas para nuevos lotes):
python3 desktop_cross_check.py "$LAB/xmasCrossAP" "$LAB/xmasCrossBP" P
python3 desktop_cross_check.py "$LAB/xmasCrossAQ" "$LAB/xmasCrossBQ" Q
# Genera una vista nueva a partir de las cuatro corridas originales ya validadas.
python3 desktop_cross_view.py "$LAB" "$LAB/Revision-cruce.html"
```

La prueba de movimiento real usa desktop_run.py. En el control de JPEG fijos, Wire transporta cada entrada de uno en uno. La secuencia no reacciona al modelo y no puede servir para puntuar el resultado de una tarea de escritorio. Ante historias de respuestas divergentes se informa la diferencia de historial y no se concluye que un último cambio visual aislado sea responsable.
