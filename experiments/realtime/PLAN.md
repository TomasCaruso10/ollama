# Comparación posterior al piloto 3+1

Plan fijado antes de ejecutar los juegos A/B y la segunda serie de pruebas en vivo. La selección se apoya en el piloto y en el resultado parcial del flujo 3+1: hay más errores al atravesar giros que en tramos rectos. Las metas orientan la investigación, no constituyen garantías.

## Métricas y controles

- Se privilegia el acierto **al publicar** entre todas las decisiones con desplazamiento horizontal definido. No eliminar errores, cambios de sentido, respuestas no previstas ni consultas lentas. Registrar pausas y cancelaciones por separado. Las cifras de ventanas consistentes son sólo un diagnóstico.
- Informar p50/p95 de antigüedad del último cuadro, antigüedad del primero, duración completa del ciclo, giros sin recuperación y decisiones por segundo. La ventana corta no se considera una optimización útil si queda rápida a costa de contestar siempre lo mismo. El tiempo que se mantendría una respuesta acertada en pantalla es una métrica secundaria distinta.
- Repetir el control de caché en un único binario con un solo valor de paralelismo por proceso, en orden sin/con/con/sin. No atribuir causalidad a la primera comparación exploratoria: la cantidad de slots elegida automáticamente por Ollama no coincidió.
- Las dos horas con Inkling real y el control de transporte con respuestas siempre tardías son ensayos distintos. No sumar las capturas de ninguno de los dos a las de un intento incompleto.
- Cualquier publicación después de cancelar la solicitud correspondiente invalida la variante. Una caché que no restaure todo el prefijo se contabiliza como tal, no se elimina el registro.

## Desarrollo y validación

1. A: 48 secuencias sintéticas, 24 pares con el mismo JPEG final e impulsos opuestos. Probar división 3+1, ventanas que incorporan dos o tres imágenes tardías y pares con una vista inicial y una tardía. Registrar también la precisión de pares completos y empates de posición. Puede probarse una pregunta relativa a los dos últimos cuadros. Ningún ID de caso, signo, coordenada ni anotación se incluye en el prompt. La Mac recibe la tabla anónima de imágenes; el runner recibe sólo la pregunta y los JPEG seleccionados.
2. Hacer pilotos en vivo sobre la misma trayectoria regular sin filtrar respuestas. Entre las variantes factibles dar prioridad a las que cumplan la antigüedad mediana <300 ms; desempatar por aciertos al llegar y luego por menor ciclo. Si ninguna cumple, informar el mejor compromiso sin declarar la meta cumplida. No reinterpretar una comparación que cambia varios factores como una ablación de un solo factor.
3. Congelar la elección antes del juego B (96 secuencias, 48 pares); repetir el control 3+1 en ese juego. No reajustar la variante según el resultado de B. La latencia interna del lote no se presenta como tiempo desde la cámara. El juego incluye inversiones hasta el penúltimo instante, difíciles o ambiguas cuando faltan imágenes intermedias.
4. Verificar una trayectoria ajena al piloto: 10 Hz, desplazamientos irregulares, semilla 901922, sin señal de color al cambiar de sentido. Separar esa precisión de la del circuito periódico. Sólo si alimentación, comunicación y tiempo disponible lo permiten, validar una segunda sesión larga con la configuración elegida y la trayectoria original. Si se corta, mantener el registro parcial identificado.
5. Generalización fuera de la pelota: 64 combinaciones de orden, lado y dos vistas del ensayo previo de FreeCAD, a 160 y 320 píxeles. Tanto la coincidencia de texto como la presencia de fin de secuencia cuentan. Revisar 24 interrupciones entre tokens respecto de la respuesta sin interrupción y separar coincidencia de corrección. Es una reproducción sin movimiento de la aplicación.

Los pares de una secuencia y las decisiones cercanas no son observaciones independientes. No convertir estos porcentajes en una garantía de rendimiento general.

## Huellas de entradas reservadas

- A: `def157a4f5021535267dc2a00fb419681c6df1c563f348e01483c035bc26ff0d`.
- B: `6300d3a99c17c8e8a5f5e784eedcf83a2c6b82fc0a5b729b878fd609595b3edd`.
- FreeCAD 160: `42d080ae7569fc14708b357037d3f0df757714a7d109327c1a840345970bad79`.
- FreeCAD 320: `843da7da8915b78757ee4f4f7cdaa3b1663ba46a08994087d6bce269c01a5cef`.
