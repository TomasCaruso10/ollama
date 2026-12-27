# Corte del prefijo visual sin alterar el historial

Ensayo pareado posterior al control de campo. Las comparaciones en vivo cambian de trayectoria tras un error y no separan bien el coste del historial del coste de responder. En las dos tandas de desarrollo con journal2-anchor-minimal se eligieron las dos primeras observaciones asociadas a operaciones enviadas de cada tarea. Se conservaron los diez pares, aun si no eran correctos. Las respuestas originales no se vuelven a presentar como propuestas, autorización, objetivo ni clave de respuesta.

- Origen: **solo** los píxeles y la consigna pública obtenidos de xmasFieldB y xmasFieldE. En la fase P se barajan los pares con semilla fija; en Q se invierte el orden. Huella del lote: `638723dbd96024c8603de84c9a8dbc0c36c66d54c832e6e100ecbdabca23259b`.
- Se prueba el mismo ejecutable y la misma caché visual. Para **dos turnos** no hay recorte de memoria: las ramas journal2-minimal y journal2-anchor-minimal tienen el mismo historial (0 cuadros previos y luego 1). La rama de ancla marca la posición final de la primera consulta. No se extrapola a un tercer turno. Un cambio de partición puede cambiar los resultados numéricos; retener esas diferencias y no forzar un acierto.
- En cada par se entrega la primera respuesta literal al segundo turno mediante el recibo de prueba. El escritorio está desconectado: no se está probando ejecución ni comprensión del objetivo. El segundo cuadro viene de una captura fija y no depende de la propuesta nueva.
- A = P sin corte; B = P con corte; C = Q con corte; D = Q sin corte. Reiniciar el servidor de prueba en cada serie. Dentro de ella reiniciar la sesión lógica en cada par y verificar las marcas de descarte. No eliminar un fallo de reutilización. No mezclar resultados entre procesos o entradas con primera propuesta distinta.
- Comparar el coste de la segunda entrada, la generación y toda la respuesta en los pares con contexto igual. Registrar coincidencia literal y calcular también el subconjunto con salidas iguales. No estimar velocidad del escritorio o precisión con esta prueba. No hay juez en el bucle.

```sh
# Ubuntu, desde el worktree, con variables de OPERAR.md y sesión nueva.
B=build/lab/xmas
SHA=$(python3 experiments/realtime/desktop_reuse.py freeze "$B")
python3 -u experiments/realtime/desktop_reuse.py run "$B/$TAG" "$U" "$M" "$FASE" "$MODO" "$SHA"
# Mac, usar el puerto temporal P del proceso anterior.
caffeinate -i python3 -u experiments/realtime/desktop_node.py "$U" "$P" realtime22 "$TAG" "$MODO"
# Ubuntu, una vez cerradas las cuatro series en orden A, B, C, D:
python3 experiments/realtime/desktop_reuse_compare.py "$B" xmasBoundA xmasBoundB xmasBoundC xmasBoundD
```
