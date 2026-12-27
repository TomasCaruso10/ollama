# Continuidad de una orden · diseño de comprobación

### Confirmación entre tres aplicaciones · 25/12 00:12 UTC

Se eligió el límite de 64 tras observar 5 de 6 estados correctos en seis casos de desarrollo. Las dos orientaciones de 8 documentos **nuevos** quedan aquí fijadas antes de probarlos. Usar el mismo binario de la M1 Max (`realtime20`), el mismo pedido, un escritorio vacío de usuario por caso y la biblioteca de pruebas `desktop_tandem`. Un bloque es una conexión con ocho épocas. A=`journal2-anchor-minimal`; B=`journal2-anchor-minimal-cap64`. B acota el tramo previo a la respuesta si el modelo puede cerrarlo. No restringe qué operación, coordenadas o texto elige. El orden ABBA evita que un modo se ejecute siempre en segundo lugar.

1. A y luego B: `birchleft frostright slateright spruceleft birchright frostleft slateleft spruceright`.
2. B y luego A: `ashright clayleft surfleft cedarright ashleft clayright surfright cedarleft`.

Huellas del diccionario (JSON Python, UTF-8, claves ordenadas, ensure_ascii=False, solo las 16 claves de TRANSFER): estímulos `81416b7be65a87af7fe13dadbb12cb6b08151eeea95259476bdb7a0879098952`, criterios del verificador `f50dc1c4084228f985a0f8db71e48c7f750afced9cd6d3b5b7744c68a181b5e0`. No enviar nombres de caso ni etiquetas a la Mac.

Contar solo resultados correctos a la vez en pantalla de calculadora (verificar la operación además del valor), texto guardado en la nota e integridad exacta del origen, sin pulsaciones retiradas. Cierre DONE aparte. Separar casos de carpeta e inmediatos, tiempo total y duración de la decisión. Verificar parejas con mismo JPEG inicial y mismo pedido, y en las secuencias de carpeta cotejar también si el modelo necesitó ver el nombre recién revelado. Repetir solo fallos de infraestructura con otro identificador. No sustituir fallos del modelo ni dar por válido un promedio de acciones.


### Registro adicional · 24/12 a las 21:18 UTC (antes de las corridas de avisos)

Comparar en el mismo binario `realtime20` la delimitación histórica por imagen y por grupos de observaciones completas: `motion-anchor-minimal` frente a `motion-anchor-grouped-minimal`. Usar el ensayo flash, semilla 624009, seis situaciones, disparador `later`, 420 ms nominales, primero sin agrupar y después agrupando. Estos datos ya se habían usado en desarrollo. Medir exposición real en la cámara y separar órdenes literales, archivo final, cierre y posiciones reutilizadas. Un acuse de grupos solo identifica el contexto solicitado. No certifica que el planificador haya restaurado esa memoria.

Tras DONE: el estímulo de `desktop_pulse.py` llega después de una pausa inicial y ocupa 1, 4, 0, 1, 4 y 1 muestras respectivamente. La muestra de cero es control negativo, no una sexta tarea. Comparar `stable` y `pulse`, mismo modelo en modo `motion-anchor-minimal` (semilla 813101); control sin memoria con `reason-minimal` y `pulse`. Un único mensaje de usuario por sesión. No se inyecta ni se programa una nueva orden al cambiar el aviso. Si no hay cierre inicial, se registra y se mantiene el caso en el denominador. Para acreditar la tarea: estado de los píxeles antes/durante/después, evento TYPE posterior a la desaparición con comprobante de la vista adecuada, cuatro caracteres entregados, contenido persistido, originales intactos, ninguna acción anterior al regreso de la primera pantalla ni acción de un resultado retirado. DONE posterior y control sin aviso se informan aparte. No inferir que se atiende a cada cuadro del video.

Comandos análogos a OPERAR, desde Ubuntu y luego la Mac, con etiquetas distintas por condición. Usar directorios inexistentes:

```sh
python3 -u experiments/realtime/desktop_pulse.py run "build/lab/xmas/$TAG" "$U" "$M" stable 813101
python3 -u experiments/realtime/desktop_node.py "$U" "$P" realtime20 "$TAG" motion-anchor-minimal
python3 experiments/realtime/desktop_pulse.py audit "build/lab/xmas/$TAG"
```

En el panel de prueba `--standing --pulse` habilita la reacción a la primera diferencia de ≥144 píxeles (800×600). El modo normal sigue esperando ≥3 cuadros y 180 ms. Esc retira la autorización. Un destello incidental grande también puede despertar una nueva evaluación. Ninguna diferencia elige el contenido ni el tipo de acción.

Fecha de corte de este diseño: 24/12/2026, antes de ejecutar las dos series de disposición y el traspaso de imágenes entre adaptadores. La comparación de límites de generación ya había empezado. Todo en el checkout experimental, sin credenciales ni publicación. Los ensayos históricos y el panel anterior siguen disponibles.

## Fuera de muestra y controles

Ensayo continuo adicional: `desktop_deskday.py` prepara el mismo recinto de tres aplicaciones de `desktop_tandem` y usa `Speaker` del banco de conversación. Entrada única por pantalla: cinco instrucciones vigentes y una retirada durante el primer token, sin macrorutinas de resolución, sin reposicionar ventanas, sin consultar al evaluador. A cada pedido se le permite concluir o vencer antes del siguiente. Las mismas líneas se presentan en cada disposición. El reloj de cada escritorio dura a lo sumo 900 s. Las condiciones se guardan por separado. No son cinco muestras independientes: un fallo puede empeorar lo siguiente.

Probar el canal simple `reason-minimal` y el de `reserve-dialogue-minimal` en la serie morning antes de abrir evening. Comparan paquetes de decisiones de ingeniería, no el efecto aislado de una sola opción. La selección prioriza el total de metas cumplidas entre las dos pantallas, luego las reemplazadas sin acción física de la vieja, después más cierres correctos y finalmente menor duración. Atribuir una copia al paso entre aplicaciones requiere ver el número calculado antes de la copia y que la nota esté guardada con ese valor al salir. Un número acertado con la otra aplicación en blanco se informa aparte. La segunda cuenta se evalúa por los píxeles al terminar su turno. La carpeta tiene que quedar vacía y el contenido del archivo renombrado intacto. Separar los casos incompletos e informar cualquier efecto lateral. Los valores esperados solo se consultan al auditar; las huellas se verifican en `desktop_deskday_check.py`.

```sh
python3 experiments/realtime/desktop_deskday.py freeze
python3 -u experiments/realtime/desktop_deskday.py "build/lab/xmas/$TAG" "$U" "$M" morning left right
# Mac: abrir el cliente del motor elegido como en OPERAR.md.
# Ubuntu, una vez cerrada la Mac:
python3 experiments/realtime/desktop_deskday_check.py "build/lab/xmas/$TAG"
```

- Referencia del día: las cinco consignas de `xmasFinal` estaban fijadas antes de ejecutar ese lote. No son un conjunto de entrenamiento. Las cinco familias sí son conocidas. Inicio con aplicaciones abiertas y datos generados para el ensayo.
- Prueba de distinta disposición: seis casos de desarrollo de `desktop_layouts.py`: tres combinaciones de aplicaciones, cada una dos veces, con ventanas intercambiadas. En los ensayos piloto comparar `reason`, `journal2-anchor-minimal` y `journal2-resume-minimal` sobre la misma lista, con 13 decisiones máximas, sin modificar consignas o disposición. Es una comparación de **configuraciones**: varían el contexto y el esfuerzo, no atribuir la diferencia únicamente al historial. El último paso debe incluir el resultado esperado en la nota y conservar el original. El resultado también debe verse en la aplicación para cálculo y planilla. Para Archivos comprobar que la carpeta se abrió y el nombre no fue modificado. Verificación posterior con `desktop_layouts_check.py` y lectura de los cuadros. Contar por separado el resultado en disco, la tarea completa y DONE.
- Selección para seis casos con nuevos datos: priorizar más tareas completas, después más parejas completas en las dos disposiciones, después más notas correctas sin alterar los originales, después menor duración acumulada de las seis pruebas. Empate exacto: primer modo de la lista. Congelar la elección antes de usar `held`. Si ningún piloto resuelve siquiera una prueba, usar `reason` como referencia y no hablar de optimización. Nunca puntuar intentos de conexión incompletos como errores de IA ni eliminarlos del inventario técnico.
- Experimento adicional de tres ventanas: evaluar los límites 64 y 128 contra `xmasDesk3Hold`, sin promover una variante porque termine antes. Orden: cartonright billleft cartright billright cartleft cartonleft. No son casos nuevos ni interviene el agente en la puntuación.
- Traspaso de observaciones: repetir el ejercicio del código que desaparece con la semilla 241206 y seis casos. Comparar dos **interfaces del mismo modelo** (Ollama local → SSE compatible), luego la dirección inversa. Primero sin historial de imágenes y después con ancla y última imagen (invertir el orden de los modos en la vuelta). Cambio después de una operación confirmada. La etiqueta off conserva la misma explicación temporal en el prompt. El segundo modelo no recibe el número esperado ni la lectura de la pantalla de verificación. No atribuir memoria a una cifra tecleada antes de desaparecer, a una cifra expuesta por la propia acción anterior o a un acierto no guardado. Contar tanto los seis intentos completos como los pares con la misma exposición y una única espera previa. MiniCPM-o se admite únicamente como origen antes del primer traspaso de imágenes; sus capacidades no se extrapolan a otras interfaces.
- El control de escritorios animados separa oportunidad de entregar una respuesta sobre la vista correcta, y resultados de las tareas. No demuestra atención continua a cada píxel.

## Canal de teclas

`--typing-watch` en `desktop_console.py` o en lugar de `--watch` en `desktop_run.py` incluye el monitor de propuestas y compara entre caracteres una vista RGB completa reducida a 200 × 150 con la imagen reciente de la cámara. El umbral es 1.500 píxeles que cambian 42 niveles o más en al menos un canal. La muestra se toma en el hilo del actuador, no bloquea el lector de revisiones y no viaja al proveedor. La comprobación de autorización por tecla sigue vigente. En el panel una discontinuidad grande pausa y exige otra orden. Lo ya tecleado no se revierte. Solo se anota lo entregado.

El monitor es optativo. No identifica ventanas, no lee el foco ni texto, no distingue un desplazamiento deliberado de una sustitución. Una ventana visualmente idéntica, una variación pequeña o el intervalo entre muestra y tecla pueden pasar inadvertidos. Puede frenar escritura válida si el editor cambia mucho. No usar fuera del huésped descartable.

## Traspaso

`desktop_baton.py` requiere la confirmación numérica de la última acción completa del emisor y el historial literal; no basta que el controlador haya visto una respuesta ni que dos respuestas sean iguales. Historial optativo, ni una instrucción nueva ni un cambio de sesión lo heredan. Sin KV, pesos, estado privado, texto provisional, audio ni datos del verificador. Políticas: `off` (solo vista vigente), `recent` (dos últimas entradas confirmadas) y `anchor` (primera y última). Cada interfaz genera su propio paquete con los mismos bytes JPEG y el mismo orden. El receptor físico puede haber cambiado la aplicación: la última imagen es la actual. El costo de reenviar imágenes es distinto del canal de cámara hacia la Mac.

```sh
# Desde la raíz de los checkouts aislados. Definir U, M, P y TAG como en OPERAR.md.
# Ubuntu
python3 -u experiments/realtime/desktop_recall.py run "build/lab/xmas/$TAG" "$U" "$M" 241206 6
# Mac
caffeinate -i python3 -u experiments/realtime/desktop_baton.py run "$U" "$P" realtime19 "$TAG" anchor ollama compatible 1
# Ubuntu, tras el cierre
python3 experiments/realtime/desktop_baton.py audit "build/lab/xmas/$TAG"
python3 experiments/realtime/desktop_recall.py audit "build/lab/xmas/$TAG"
```

## Reproducción sin modelo

```sh
# Ubuntu. Usar nombres de salida nuevos. Las dos primeras pruebas no puntúan a la IA.
python3 experiments/realtime/desktop_keystream.py build/lab/xmas/NuevoCorte
python3 experiments/realtime/desktop_backlog.py build/lab/xmas/NuevaRed 33
# Controles independientes de instantáneas locales; no abren el escritorio.
C=build/lab/xmas/catalog-df5f1f7d534a34af.json
python3 experiments/realtime/desktop_baton_replay.py "$C"
python3 experiments/realtime/desktop_cycle_replay.py "$C"
python3 experiments/realtime/desktop_freshness.py "$C"
```

`desktop_keystream.py` usa dos destinos de un mismo servidor virtual de laboratorio y solo cuenta pulsaciones. `desktop_backlog.py` usa un par TCP sobre loopback y un consumidor que únicamente espera. No hay llamadas a un modelo. `desktop_cycle_replay.py` calcula la primera oportunidad de despacho con tiempos de servicio hipotéticos y un video fijo, sin ejecutar nada. `desktop_freshness.py` compara el último testigo de la cámara con la observación usada por el modelo. El tiempo de ese testigo **no** es la latencia de inferencia.

La política `cycle` de `desktop_blink.py` exige dos repeticiones completas de 2–4 vistas distintas antes de esperar por la misma vista original. Una transición fuera de orden o una demora excesiva invalidan la espera. Como en `align`, antes de entregar una propuesta la pantalla debe coincidir dentro de la tolerancia habitual: diferencia de 42 o más en menos de 72 píxeles a 800 × 600. Se compara la vista completa. No hay exclusiones por región ni indicaciones sobre qué píxeles importan. Un ciclo de cinco estados o un contenido no recurrente pueden impedir todo avance.
