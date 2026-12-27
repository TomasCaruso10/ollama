# Jarvis Realtime · MLX

**Escritorio interrumpible · 24–25/12.** Para el ensayo con aplicaciones
reales empezar por [la entrega](ENTREGA.md), [el informe](INFORME_ESCRITORIO.md)
y [cómo probarlo](OPERAR.md). La [arquitectura del escritorio](DESKTOP.md)
distingue cámara, motor y actuador. [RENOVAR.md](RENOVAR.md) documenta
la preparación de borradores sin dar permiso para mover el mouse.
**El resto de esta página trata el ensayo anterior de movimiento sintético.**
Sus decisiones de un token no miden el tiempo necesario para trabajar
en una aplicación ni la tasa de éxito del agente.

Investigación local sobre la revisión `v0.40.18` de Ollama. No es un servidor
de producción. El cambio del motor vive en `mlxrunner/`; este directorio
contiene **clientes y evaluación**, no lógica de acciones del modelo.
No se necesita FreeCAD para el ensayo de movimiento sintético.

## Qué admite

1. El cliente recibe JPEG en un hilo independiente. Publica una respuesta
   sólo si sigue siendo la solicitud vigente. Cambiar la consigna invalida
   el identificador anterior y corta su conexión HTTP. La llegada tardía de
   una respuesta no equivale a la cancelación inmediata de una orden en Metal.
2. El runner MLX permite preparar una imagen o evaluar un prefijo **sin
   muestrear**. La petición siguiente envía el mismo prefijo y una observación
   más reciente. La coincidencia de caché se mide; no se da por cierta.
3. La consulta de dirección devuelve el primer token greedy del vocabulario
   entero, sin gramática, lista de candidatos ni traductor semántico. La
   pregunta y el formato de mensajes son específicos de Inkling 2 Mini.
   Un token no equivale a una respuesta conversacional completa.
4. En las pruebas de varias palabras el cliente reenvía los identificadores
   devueltos, en orden, y distingue EOS de un límite de longitud. Interrumpir
   significa abandonar ese prefijo y enviar el nuevo; no se sobrescribe el
   estado interno de un decoder en marcha.
5. El evaluador observa el flujo **después** de publicarse las decisiones.
   No elige objetos, no compensa desfases y no corrige decisiones del modelo.
   Los experimentos no incluyen micrófono, captura de pantalla personal,
   transcripción, acceso a APIs de inferencia externas ni movimientos reales.

## Versión y aislamiento

- Ubuntu: Python 3.14.4 con Pillow 12.1.1; para la reproducción opcional,
  GStreamer 1.28.2 (VP8/WebM) y DejaVu Sans. Ruff se usa para comprobación.
- Mac Apple Silicon: Python 3.14.7, módulos estándar, Go 1.26.10 según
  `go.mod`, payload MLX/Metal de la misma versión de Ollama y un modelo local
  `inkling-2-mini:latest`. Las pruebas de Go con MLX requieren ese payload.
  La etiqueta del modelo es mutable: registrar la huella del manifiesto.
- Mantener el worktree y la instalación normal separados. Transferir por el
  canal privado sólo el export de compilación y ficheros del ensayo necesarios,
  comprobando SHA-256 en ambos equipos. No transferir `.git`, el almacén de
  claves, trazas, etiquetas ni pesos. No ejecutar `pull` ni exponer Ollama a la red.
- En el directorio **de compilación separado**, usar Go con el payload ya
  disponible, como indica el AGENTS del proyecto. En esta prueba
  `build/lib/ollama` es un enlace local a los recursos de la app instalada,
  sin escribir en ellos. No sustituir rutas existentes. Para compilar el
  control, usar el export de la revisión original antes de aplicar el diff.
  Usar un nombre nuevo para cada binario y para cada corrida.

```sh
# Mac · desde la raíz del export con la biblioteca nativa ya disponible
go test -count=1 -mod=readonly ./mlxrunner ./mlxrunner/model/inkling2
go build -mod=readonly -o ollama-step .
shasum -a 256 ollama-step
pmset -g batt
```

`bench.server` crea un servidor efímero en un puerto libre de loopback.
En `build/lab/models/` copia únicamente el manifiesto de Inkling y enlaza
los blobs existentes. Desactiva la poda, el historial y el servicio en la
nube **en ese proceso**. No usar ese directorio para escritura de modelos.
La consulta inicial reserva el modelo por 135 minutos: las solicitudes al
runner interno no renuevan el plazo del servidor externo. Se pide la descarga
al cerrar y se termina sólo el grupo de procesos propio. Si un cliente se
interrumpe de forma abrupta, verificar el proceso experimental por
nombre, PID y carpeta antes de intervenir. No detener la instalación normal.

## Alcance del cambio en Go

| Componente | Responsabilidad |
|---|---|
| `model/inkling2/vision.go` | Declarar que sus representaciones dependen de imagen y dimensiones, no de la posición en la secuencia. Ningún otro backend se habilita por inferencia. |
| `media.go`, `visual_cache.go` | Identidad SHA-256 sobre longitud, JPEG y dimensiones. LRU por carga de modelo; tope de 32 entradas y presupuesto de bytes de los tensores. Handles propios para llamadas concurrentes. No es un límite de toda la memoria unificada. |
| `runner.go`, `server.go` | Ciclo de vida por modelo y dos rutas internas en el runner local, no en la API pública. |
| `pipeline.go`, `scheduler.go`, `evaluation.go` | Tiempo de preparación, espera, sincronización de estado y finalización. Las barreras adicionales de perfilado distorsionan el rendimiento; medir velocidad con el perfil desactivado. |
| `visual_prefetch.go` | Preparar un JPEG por vez en el hilo MLX. Una respuesta de preparación no es una decisión. |
| `visual_next.go` | Evaluar sin muestrear o calcular el siguiente token, reutilizando el scheduler y los estados ocultos/prefijos de evaluación ya existentes. |

En el proceso experimental, `OLLAMA_MLX_VISION_CACHE_BYTES=33554432` activa
el presupuesto. Ausente, inválido o no positivo: no se instancia la caché
ni se registran las rutas nuevas. `OLLAMA_MLX_VISION_PROFILE=1` activa las
mediciones con barrera para modelos que han optado por el contrato.
No hay que exportar estas variables en el perfil del usuario.

- `POST /v1/vision/prefetch`: cuerpo JPEG, máximo 4 MiB, dimensiones hasta
  2048×2048. Devuelve si ya estaba en caché y si se retuvo al terminar.
- `POST /v1/vision/next`: `Prompt`, `Media` con un desplazamiento **en bytes**
  por JPEG y, opcionalmente, `prepare_only` o `previous`. Se limita a un
  chunk, 8 MiB de cuerpo, 16 adjuntos y 8.388.608 píxeles agregados. No
  acepta elegir candidatos. `previous` conserva hasta 128 IDs válidos sin
  EOS. El cliente debe mantener idéntico el resto del prefijo. Ver
  `incremental.py` y `continuation.py` para el formato exacto.
- El runner es interno y local. El cliente del laboratorio obtiene el puerto
  del registro de **su propio** servidor. No es un protocolo estable ni
  equivalente a `/api/chat`. No habilitar acceso remoto a esos puertos.

## Reproducir

Todos los comandos parten de la raíz del worktree o del export indicado.
No usar Python con `-O`: las auditorías usan aserciones. No ejecutar dos
ensayos de inferencia simultáneamente. Mantener la Mac enchufada. Si se
interrumpe una corrida, preservar el registro e iniciar otra con nombre nuevo.

```sh
# Ubuntu · pruebas sin GPU y generación de la referencia 4 Hz
python3 -m unittest discover -s experiments/realtime -q
ruff check experiments/realtime
mkdir -p build/lab
PYTHONPATH=experiments/realtime python3 - <<'PY'
import json,base64,hashlib,pathlib
from camera import frame
raw=json.dumps([base64.b64encode(frame(i,4,160)).decode() for i in range(64)]).encode()
assert hashlib.sha256(raw).hexdigest()=="c6bc796f38839fa335745697b93959a5bad30f434c551ab863362e16c5fad6e3"
p=pathlib.Path("build/lab/frames.json")
if p.exists():
    assert p.read_bytes()==raw
else:
    p.write_bytes(raw)
PY
```

Transferir `build/lab/frames.json` y los clientes Python de la prueba a la
misma ruta relativa de la Mac. Los binarios se nombran `ollama-<nombre>`.

```sh
# Mac · cada línea termina antes de iniciar la siguiente
python3 experiments/realtime/bench.py step sin_cache 0 0 3
python3 experiments/realtime/bench.py step con_cache 33554432 0 3
python3 experiments/realtime/bench.py step perfil 33554432 1 3
python3 experiments/realtime/next_token.py step un_token
python3 experiments/realtime/incremental.py step prefijo
python3 experiments/realtime/incremental.py step perfil_prefijo profile
```

### En vivo entre dos equipos

En Ubuntu enlazar **sólo** la IP de la red privada, con el peer de la Mac
como única procedencia admitida. El puerto se elige al iniciar y se imprime
en stdout. Es un protocolo de laboratorio de un solo cliente: depende del
canal privado, no autentica por sí mismo a un usuario.

```sh
# Ubuntu · sustituir las variables por las IP privadas verificadas
python3 -u experiments/realtime/camera.py build/lab/serie01.jsonl \
  "$IP_UBUNTU" "$IP_MAC" --seconds 90 --hz 10 --count 4 --change 207
# Mac · pasar el puerto que acaba de imprimir Ubuntu, dentro de 120 s
caffeinate -i python3 -u experiments/realtime/worker.py \
  "$IP_UBUNTU" "$PUERTO" step serie01 split96_fresh ac
# Ubuntu · una vez terminada la sesión
python3 experiments/realtime/diagnostics.py --save build/lab/serie01.jsonl
```

- Para reproducir dos horas usar `--seconds 7200`, procesos con plazo de
  al menos 7.460 s y conexión de control estable. `--change 207` alterna dos
  formulaciones cada 20,7 s: no es una solicitud de cambiar la dirección.
- Los argumentos de las dos configuraciones y sus versiones de motor se
  detallan en «Configuración exacta de las dos series largas» más abajo.
- `normal` usa completion greedy de un token; `next` usa el mismo prompt y
  el vocabulario completo en la ruta de evaluación. `split96` prepara el
  prefijo antes de tomar la última vista. `split96_fresh` espera la primera
  oportunidad con índice posterior al último recibido al acabar el prefijo.
  La cámara emite 160×120 y, si corresponde, también la versión reducida
  del **mismo** cuadro. No se adelanta información futura.
- `--count 4` prepara tres imágenes; `--count 2` prepara una. El último JPEG
  tiene el ancho indicado en el modo. Para cambiar también el ancho del
  prefijo usar `--width`. Un `--seed` no nulo genera velocidades y posiciones
  de giro irregulares a 10 Hz; nunca se envían la semilla o las coordenadas.
- `off`, `cache` y `ahead` comparan el chat de salida JSON, no el primer
  token crudo. `ahead` precodifica imágenes con una cola de un elemento.
  No confundir esa caché de imágenes con la caché del prefijo causal.
- `stress.py` es un control de transporte en loopback sin inferencia.
  Inyecta demoras tomadas de una sesión de chat previa y devuelve incluso
  respuestas obsoletas. No se cuentan los aciertos de un modelo en esa prueba.

### Controles independientes

- `last_frame.py mix` (Ubuntu) prepara, con semilla fija, tres vistas iguales y
  un último JPEG que cambia la dirección. Transferir sólo `mixed.json`;
  en Mac: `python3 experiments/realtime/last_frame.py step contrarios mixed`.
- `holdout.py lote --seed 12345 --pairs 24` (Ubuntu) genera dos archivos.
  Transferir **sólo** `lote.input.json`. En Mac ejecutar
  `python3 experiments/realtime/compare_windows.py step contraste lote base three_one one_one`.
  Devolver `contraste.jsonl` y evaluar en Ubuntu con
  `python3 experiments/realtime/holdout.py lote --score build/lab/contraste.jsonl`.
  Las parejas comparten exactamente el JPEG final; no usar el último cuadro
  aislado como prueba de comprensión temporal. Examinar también cambios tardíos.
- `cad_assessment.py make DIRECTORIO_ORIGINAL cadA 160` requiere los registros
  locales verificados de las sesiones aisladas `live02` y `live03` de FreeCAD.
  El cliente de Mac recibe sólo imágenes, preguntas y sus identificadores.
  En Mac: `python3 experiments/realtime/continuation.py step ordenes cadA`
  y `python3 experiments/realtime/interrupt.py step interrupciones cadA`.
  En Ubuntu: `python3 experiments/realtime/cad_assessment.py score cadA build/lab/ordenes.jsonl`
  y `python3 experiments/realtime/interrupt.py score build/lab/interrupciones.jsonl build/lab/ordenes.jsonl`.
  Los cambios de escena son pares construidos, no video continuo de una
  interfaz controlada por esta variante.
- `demo.py` compara dos sesiones de 10 Hz con dos o cuatro cuadros por
  decisión y trayectoria periódica (`--seed 0`). A igual resolución comprueba
  que los primeros 400 JPEG coincidan; a distinta resolución contrasta cada
  serie con su propia referencia. Reconstruye 40 segundos con la hora real de
  cada respuesta, sin audio. Ejemplo local (el destino no debe existir):

```sh
python3 experiments/realtime/demo.py build/lab/sustained96c.jsonl \
  build/lab/sustainedPair.jsonl build/lab/reproduccion.webm
```

## Lectura de las métricas

Se usan relojes monotónicos: las diferencias extremo a extremo se calculan
sólo en Ubuntu. Los microsegundos internos de MLX son duraciones de la Mac.
No se restan tiempos absolutos de distintos equipos.

- `age`: publicación menos captura del último cuadro usado. `oldest`:
  publicación menos captura del primero. `lat`: ciclo desde la selección
  inicial hasta publicar, incluida la espera de un cuadro nuevo. Los pares
  de tiempos son [mediana, percentil 95] en milisegundos.
- `current_all`: aciertos y total de **todas** las respuestas publicadas con
  movimiento definido al publicarse. Excluye sólo la pausa sin desplazamiento.
  `last_frame` evalúa el sentido al captar el último JPEG. `comparable` exige
  además una ventana consistente y no debe reemplazar al total anterior.
  Para reproducir el corte rápido del informe sobre `*.decisions.json`, usar
  `r["now"] is not None and r["age"] < 0.300` (segundos). Los errores con
  giro dentro de ese grupo cumplen `not r["now"] and not r["stable"]`.
- `held`: diagnóstico distinto, ponderado por tiempo. Supone que la última
  respuesta sigue visible hasta otra respuesta o cambio de pregunta. Se
  informa tiempo en movimiento, con respuesta visible y correcto.
- `turn_ms`: desde el primer cuadro que se mueve después de cada giro completo
  hasta la primera respuesta correcta en ese tramo. `missed_turns` informa
  los giros sin respuesta correcta. No son tiempos de frenado de FreeCAD.
- `selected` incluye cuadros de consultas canceladas. `unique_published_frames`
  cuenta índices distintos utilizados por consultas publicadas. No equivale
  a número de codificaciones ni a cuadros recibidos. `full_prefix` mide
  restauración completa del prefijo, no comprensión de una imagen.
- Una auditoría completa exige todos los hashes, acuses en orden, una salida
  terminal por consulta, una confirmación por cancelación y ninguna publicación
  obsoleta. `--partial --skip-pixels` es sólo diagnóstico en curso, no evidencia
  de cierre. Conservar los JSONL originales en `build/lab/` fuera de Git.
- `admission.py` (sólo en Ubuntu) repite la auditoría de integridad de cada
  traza `split*_fresh` y separa las imágenes de más de 1 s del mayor intervalo
  entre publicaciones. Necesita `elapsed`, `queue_us` y `eval_us` en las respuestas.
  La espera se mide después de preparar la última imagen y antes de abrir su
  evaluación. `outside_worker_s` es el resto del ciclo fuera del temporizador de
  la Mac: **no** mide la red en un solo sentido. Los umbrales son estrictos,
  no excluyen ningún caso de las puntuaciones y no condicionan la inferencia.

```sh
python3 experiments/realtime/admission.py build/lab/sustained96c.jsonl build/lab/sustainedPair.jsonl
```

## Configuración exacta de las dos series largas

Usar el procedimiento de arranque anterior con estos argumentos. El cliente
necesita también `compare_windows.py` para las instrucciones. La primera
serie usó la revisión del laboratorio preservada en `build/lab/frozen/c/`;
el binario posterior conserva la ruta de un token y añade la continuación.
Cada serie tiene su propio identificador, puertos y calentamiento.

```sh
# Referencia: Ubuntu / Mac. Arrancar cada extremo en su equipo.
python3 -u experiments/realtime/camera.py build/lab/rep3.jsonl "$IP_UBUNTU" "$IP_MAC" --seconds 7200 --change 207
caffeinate -i python3 -u experiments/realtime/worker.py "$IP_UBUNTU" "$PUERTO" split rep3 split96_fresh ac

# Seleccionada: Ubuntu / Mac. No lanzar ambas series a la vez.
python3 -u experiments/realtime/camera.py build/lab/rep1.jsonl "$IP_UBUNTU" "$IP_MAC" --seconds 7200 --hz 10 --count 2 --width 160 --lookback 3 --change 207 --seed 0
caffeinate -i python3 -u experiments/realtime/worker.py "$IP_UBUNTU" "$PUERTO" step rep1 split96_fresh ac recent
```

El argumento `--lookback 3` selecciona una referencia de tres períodos atrás
en el momento de la solicitud, no espera tres períodos adicionales. La
separación real se reconstruye con los índices reportados. Para el control
irregular usar `--seed 901922 --seconds 120` en ambas configuraciones y
otros nombres. El estado provisional no se puntúa como una sesión completa.

En los controles de chat de paralelismo fijo, ejecutar en cada proceso de
Mac `OLLAMA_NUM_PARALLEL=1 python3 experiments/realtime/bench.py step NOMBRE BYTES 0 9`
con nombres distintos y presupuestos 0, 33554432, 33554432, 0, en ese orden.
Comprobar `MLX request scheduler` en el log. El nombre del caso no modifica
el funcionamiento del motor.

La salida de palabras respeta el primer delimitador del mensaje de texto de
Inkling o EOS, sin recortar espacios ni corregir el contenido. La vía
ordinaria drena los eventos para obtener los contadores, pero mide el
instante del cierre visible. La vía de pasos solicita cada ID con el
prefijo íntegro, no una nueva tokenización del texto emitido.

Para separar el efecto de cambiar de consulta del de tener otra distribución
de prefijos, ejecutar en Mac, con los mismos IDs de `interrupciones.jsonl`,
`OLLAMA_NUM_PARALLEL=1 python3 experiments/realtime/replacement.py step NOMBRE cadA interrupciones MODO`
en tres servidores consecutivos. Los modos son `serial`, `overlap` y
`fresh`. El último omite la orden previa dentro de cada par, no reinicia
el servidor por cada pregunta. Recoger los JSONL en Ubuntu y ejecutar
`python3 experiments/realtime/replacement.py score ARCHIVO_SERIAL ARCHIVO_OVERLAP ARCHIVO_FRESH`.

Validación de concurrencia de la versión probada:

```sh
go test -mod=readonly -count=1 -race -run '^TestVisual' ./mlxrunner
go vet -mod=readonly ./mlxrunner ./mlxrunner/model/inkling2
```
