# Jarvis Realtime · Recuperación autónoma en el escritorio

**Resultado principal: 10 de 10 fichas nuevas completadas.** La meta era ocho. La misma consigna pedía leer una ficha, crear la carpeta indicada, hacer la cuenta en la calculadora y guardar en la nota solo el resultado. Cambiaron los nombres, las cuentas y la disposición de las ventanas. No fueron diez flujos diferentes. Cada prueba tuvo un intento, con posibilidad de revisar decisiones durante la ejecución. Las aplicaciones ya estaban abiertas.

**Límite de transferencia: 4 de 10 en la última reserva variada.** Con documentos y consignas distintos la meta de ocho no se mantuvo. En Giros corrigió una cuenta propia y la nota pasó de «Pago -23» a «Pago 62», pero consumió la última decisión sin guardar. En disco seguía «Falta calcular». El resultado es un fallo. La edición completa lo muestra en Jarvis-Confirmacion.html, episodio 10.

**La prueba de un error propio:** sin intervención externa, Inkling escribió sur66.txt en el buscador en vez de cambiar el nombre de un archivo. Cerró la búsqueda, volvió a la lista, seleccionó ficha.txt, abrió el diálogo, reemplazó el nombre y lo confirmó. Transcurrieron 85,68 s entre la última tecla del error y el Enter final. El archivo se renombró con su contenido intacto y sin modificar la guía ni la nota en disco. La última acción agotó las 22 decisiones: fue un acierto sin DONE. Este caso se descubrió en desarrollo; no se contó como intento de validación.

**Qué cambió la decisión:** en un encargo nuevo, Inkling insertó dos nombres delante del texto anterior. Seleccionó todo, borró, reescribió los nombres y los guardó. Al repetir solo la inferencia, con el mismo historial y cambiando la imagen actual, eligió Ctrl+A con el sobrante y Ctrl+S sin él. El contraste se mantuvo al invertir el orden. Son dos reproducciones de un caso, no cuatro tareas nuevas.

**No usar en documentos reales.** En otro encargo ya se había trasladado el archivo correcto. Una revisión tras la propuesta de cierre hizo que Inkling arrastrara también un archivo que debía dejar quieto. Fue una decisión nueva, no una repetición del ejecutor. Una segunda mirada puede reparar una omisión o introducir un error.

## Para mirar primero

1. Descomprimir Jarvis-Recuperacion.zip y abrir Inicio.html. No requiere red, GPU ni servidor. El resumen de un minuto tiene diez cortes de seis segundos a velocidad real, sin audio. El índice identifica cuáles son alteraciones externas.
2. Jarvis-Rectificacion.html: las nueve acciones finales del error propio. Jarvis-SinCortes.webm: la sesión desde la orden hasta la última pantalla. Ir a 4:28 para la búsqueda en falso.
3. Jarvis-Cierre.html: tres consecuencias de revisar una propuesta de cierre. En Trigo salvó la nota; en Traslado dañó el resultado; en Fórmula volvió a cerrar sin guardar.
4. Jarvis-Cruce.html: 49 y 490 con las doce consultas anteriores controladas. Jarvis-Caja.html: una conjetura inicial desmentida al abrir una carpeta. Jarvis-Diagnostico.html: clasificar una imagen sin oportunidad de actuar no equivale a corregir el escritorio.
5. Resultados.csv separa el estado final del cierre declarado. Lecturas.csv permite contrastar las cinco condiciones retrospectivas sin confundirlas con encargos nuevos. Las huellas SHA-256 verifican la integridad de los archivos, no la autoría.

## Qué cambió

El perfil F incorpora una lectura visual inicial del mismo Inkling 2 Mini, el historial literal de entradas entregadas, la última posición pedida al puntero y una revisión acotada del primer DONE. Una salida mal formada, truncada o retirada no se convierte en una acción inventada. Un aviso general puede pedir otra inferencia sin indicarle la respuesta. La lectura se trata como información falible: en las fichas la primera inferencia ya incluía la cuenta resuelta, pero en Caja anticipó datos que no estaban visibles.

Las acciones siguen siendo propuestas por el modelo, de a una. La evidencia son JPEG completos del escritorio virtual, texto y eventos físicos de teclado y mouse. No se usa OCR auxiliar, un modelo juez conectado al actuador, automatización por selectores, API de aplicaciones ni un programa que complete las tareas. El evaluador posterior lee los archivos y vincula las capturas por sus huellas a la lectura visual de Jarvis, independiente del Inkling que actuó. No es una validación humana a ciegas. La evaluación aislada de cambios de pantalla no tiene entrada a los dispositivos. No hay aprendizaje de pesos entre intentos.

## Magnitud y límites de los resultados

- Reserva principal: 146 consultas, 110 acciones físicas y 18.257 cuadros. Mediana de actividad: 173,55 s por escritorio, sin montaje ni carga inicial del modelo. En Brisa, Trigo y Roble la primera propuesta de cierre era prematura y tras la revisión el modelo decidió guardar. En Nube y Marfil volvió a guardar innecesariamente.
- Control posterior: en nueve pares con el primer JPEG idéntico, 0/9 con el perfil anterior y 9/9 con F. Se perdió una ejecución técnica anterior al cierre de Loma y no se repitió. El contraste mide el perfil entero y no aísla la revisión de DONE. La referencia de 3/20 del otro sprint mezclaba varios perfiles.
- Error provocado: el banco agregó un cero sin avisar. Primero se repararon 2/4 fichas de desarrollo. Al volver a usar las diez fichas conocidas con esa alteración, F reparó 9/10 y J, 9/10. Fallaron en casos distintos. No es una tasa de reparación de errores espontáneos.
- Transferencia: F completó 5/10 trabajos diferentes. H llegó a 8/10 sobre ese conjunto ya visto en desarrollo, pero obtuvo 6/10 al modificar los textos y los datos. L llegó a 7/10 sobre ese segundo conjunto conocido y a 4/10 al cambiar también requisitos. No hay una tasa global que se pueda extrapolar a una computadora personal.
- En la prueba siguiente, L, R y S quedaron en 4 de 10 en datos ya vistos. R ganó el desempate y completó 5/10 con otros textos y documentos. En la lista de Z a A, corrigió el texto que había concatenado al anterior y guardó exactamente los dos nombres. En la multiplicación, se veía 108 y declaró el cierre, pero el archivo seguía diciendo «18 * 6».
- Repetición del cambio de nombre: 1/8 resultados finales correctos. En el único caso que volvió a caer en el buscador, llegó al diálogo de cambio de nombre pero no confirmó. El éxito de sur66.txt prueba una posibilidad, no una tasa fiable.
- Control de disposición: cinco cálculos en planilla y cinco en calculadora, cada uno con la nota en dos anchos. 10/10 con el título cubierto y 10/10 con el título visible. No hubo evidencia de ventaja por mostrar el indicador de cambios pendientes.
- Último evento e historial: al pasar los diez casos de R a desarrollo, R, T y U quedaron en 5, 5 y 6 completos. T cambió un archivo ajeno al pedido. La selección favoreció U. En la confirmación posterior U completó 4/10, con un falso cierre y sin cambios finales en objetos protegidos. No se repitieron los encargos fallidos.
- Uso: el perfil de las fichas se activa expresamente en el banco. El ejemplo de orden libre está en la sección «Dar una orden propia sin tocar el panel continuo». No se modificó la configuración del panel normal.

## Qué se verificó

De 238 registros del sprint, 235 pasaron la auditoría de integridad. No significa que se completaran 235 encargos. De las 235 sesiones, 211 aparecen una vez cada una en 23 visores completos y en Resultados.csv. Las 24 restantes son 23 ensayos de desarrollo y una práctica libre. Las ediciones abreviadas reutilizan episodios. Se conservaron fuera del recuento tres registros sin cierre técnico: revLite1/job02, revRef2/briefleft y revRef4/briefleft. Los dos primeros no llegaron a actuar; en el último ya habían salido once acciones físicas. Las reproducciones de inferencia sin actuador no se suman como escritorios.

En los 235 registros se confirmaron 378.046 cuadros y hubo 262 capturas solo locales. 230.564 cuadros se recibieron mientras el modelo generaba. Se enviaron 2.848 consultas: 2.709 cuadros de referencia asociados a generaciones con pasos registrados, no 378.046 decisiones. Hubo 1.765 acciones con eventos físicos, 168 retiros con acuse y ningún inicio de acción correspondiente a una consulta retirada. Esto no implica que una acción incorrecta válida sea revertida. La auditoría contó 143 cierres DONE, 71 finales inconclusos, 14 por límite de decisiones y 7 por formato inválido. No se suman aciertos de grupos con criterios o grados de novedad diferentes.

## Alcance técnico

Trabajo directo en Orca, ollama/jarvis-realtime. Ubuntu: Xvfb de 800×600, X11, Bubblewrap, Xauth y D-Bus privado; aplicaciones GNOME y LibreOffice según la prueba. MacBook Pro M1 Max: el mismo binario experimental realtime25 de Ollama/MLX y los mismos pesos de Inkling 2 Mini. Las variantes locales modifican la presentación al modelo, la memoria o la revisión. Los dos ajustes opcionales de arranque y foco se prueban aparte en copias de ensayo. Las bibliotecas de grabación, GTK/WebKit, Pillow, GStreamer y las utilidades de prueba ya pertenecían al laboratorio. Sin instalar paquetes, activar micrófono, modificar servicios, cambiar permisos de acceso, publicar en Git ni usar inferencia paga.

El informe continúa en el orden de los ensayos. Los recuentos parciales y las referencias a una «última serie» corresponden al momento en que se cerró su apartado. El resumen inicial incluye las confirmaciones posteriores. Las cifras de cada apartado corresponden solo a su conjunto, no a todos los experimentos combinados.

## Qué queda disponible

- **Jarvis-Esencial.zip:** el resumen, cinco comparaciones, tres sesiones completas, ambas tablas y el informe. Descomprimir y abrir Inicio.html. Verificar con sha256sum -c SHA256SUMS.txt desde la extracción en Ubuntu.
- **Jarvis-Recuperacion.zip:** todos los visores de la entrega, los videos de un minuto y de la sesión de rectificación sin cortes, las comprobaciones de integridad, ambas tablas y el informe. Abrir en otra carpeta: la edición esencial utiliza nombres iguales para algunos componentes.
- **Código local:** experimentos y documentación en experiments/realtime, dentro del worktree autorizado. Datos originales del banco en build/lab/recovery; práctica libre en build/lab/practice. Capturas de las pruebas sintéticas seleccionadas aparecen en las demostraciones; ni directorios personales ni sesiones crudas están en los ZIP. Los JPEG de pantalla no equivalen a acceso a una computadora en vivo.
- **Restauración:** jarvis-sprint2.patch.gz contiene el delta contra la base 924cc286cc592f49c481fa84e15fa60dbc75989e, no un repositorio entero. jarvis-sprint2.json contiene la base, las huellas del parche comprimido y descomprimido y la de cada fuente recuperada. Se conserva aparte de las demostraciones. No incluye el binario de la Mac, pesos, fotografías, videos, credenciales ni direcciones privadas de conexión.

### Inventario del sprint

El delta acumulado contiene 444 archivos respecto de la base: conserva los 336 del respaldo anterior, siete de estos con cambios, y añade 108. De los 444, 48 pertenecen a mlxrunner y mantienen sus bytes del sprint anterior. Las diferencias frente a ese respaldo están en experiments/realtime:

- **Fuentes anteriores modificadas (7):** `desktop_audit.py`, `desktop_contract.py`, `desktop_evidence.html`, `desktop_evidence.py`, `desktop_reactive.py`, `desktop_run.py`, `test_desktop_integration.py`.
- **Módulos de ejecución, verificación y exportación nuevos (42):** `desktop_recovery.py`, `desktop_recovery_box.py`, `desktop_recovery_box_check.py`, `desktop_recovery_caution.py`, `desktop_recovery_check.py`, `desktop_recovery_compare.py`, `desktop_recovery_confirmation.py`, `desktop_recovery_delivery.py`, `desktop_recovery_detour.py`, `desktop_recovery_diagnostic.py`, `desktop_recovery_essential.py`, `desktop_recovery_family_check.py`, `desktop_recovery_front.py`, `desktop_recovery_glance.py`, `desktop_recovery_interference.py`, `desktop_recovery_interrupted.py`, `desktop_recovery_inventory.py`, `desktop_recovery_last_check.py`, `desktop_recovery_ledger.py`, `desktop_recovery_multiview.py`, `desktop_recovery_once.py`, `desktop_recovery_portfolio.py`, `desktop_recovery_portfolio_check.py`, `desktop_recovery_readonly.py`, `desktop_recovery_replay.py`, `desktop_recovery_search.py`, `desktop_recovery_search_check.py`, `desktop_recovery_second.py`, `desktop_recovery_segment.py`, `desktop_recovery_selection.py`, `desktop_recovery_timing.py`, `desktop_recovery_title.py`, `desktop_recovery_title_check.py`, `desktop_recovery_transfer.py`, `desktop_recovery_transfer_check.py`, `desktop_recovery_variety.py`, `desktop_recovery_variety_check.py`, `desktop_recovery_verdict.py`, `desktop_recovery_view.py`, `desktop_reflect.py`, `desktop_slip.py`, `desktop_slip_view.py`.
- **Plantillas de presentación nuevas (7):** `desktop_recovery_box_check.html`, `desktop_recovery_detour.html`, `desktop_recovery_diagnostic.html`, `desktop_recovery_essential.html`, `desktop_recovery_front.html`, `desktop_recovery_home.html`, `desktop_recovery_verdict.html`.
- **Parches opcionales independientes (14):** `desktop_recovery_audit.patch`, `desktop_recovery_audit_direct.patch`, `desktop_recovery_briefing.patch`, `desktop_recovery_caution.patch`, `desktop_recovery_compact.patch`, `desktop_recovery_focus.patch`, `desktop_recovery_glance.patch`, `desktop_recovery_immediate.patch`, `desktop_recovery_receipt.patch`, `desktop_recovery_recency.patch`, `desktop_recovery_repetition.patch`, `desktop_recovery_route.patch`, `desktop_recovery_spanish.patch`, `desktop_recovery_startup.patch`.
- **Nuevos archivos de prueba (27):** `test_desktop_recovery.py`, `test_desktop_recovery_box.py`, `test_desktop_recovery_caution.py`, `test_desktop_recovery_delivery.py`, `test_desktop_recovery_detour.py`, `test_desktop_recovery_diagnostic.py`, `test_desktop_recovery_interference.py`, `test_desktop_recovery_inventory.py`, `test_desktop_recovery_last.py`, `test_desktop_recovery_ledger.py`, `test_desktop_recovery_multiview.py`, `test_desktop_recovery_once.py`, `test_desktop_recovery_portfolio.py`, `test_desktop_recovery_readonly.py`, `test_desktop_recovery_route.py`, `test_desktop_recovery_search.py`, `test_desktop_recovery_second.py`, `test_desktop_recovery_segment.py`, `test_desktop_recovery_selection.py`, `test_desktop_recovery_startup.py`, `test_desktop_recovery_timing.py`, `test_desktop_recovery_title.py`, `test_desktop_recovery_transfer.py`, `test_desktop_recovery_variety.py`, `test_desktop_recovery_verdict.py`, `test_desktop_reflect.py`, `test_desktop_slip.py`.
- **Protocolos y documentación nuevos (18):** `BALANCE_RECUPERACION.md`, `BUSQUEDA_RECUPERACION.md`, `CAJA_RECUPERACION.md`, `CAUTELA_RECUPERACION.md`, `HISTORIAL_RECUPERACION.md`, `INTERFERENCIA_RECUPERACION.md`, `INVENTARIO_RECUPERACION.md`, `RECUPERACION.md`, `REPETIR_RECUPERACION.md`, `RESULTADOS_RECUPERACION.md`, `SEGUNDA_SERIE.md`, `SELECCION_RECUPERACION.md`, `TITULO_RECUPERACION.md`, `TRANSFERENCIA_RECUPERACION.md`, `ULTIMA_ENTRADA.md`, `VARIEDAD_RECUPERACION.md`, `VENTANA_RECUPERACION.md`, `VERIFICADOR_RECUPERACION.md`.

Las fuentes experimentales no son un servicio. Las copias aisladas de la Mac usaron subdirectorios revClientA a revClientH, revClientJ, K, L, N, O, R, S, T, U y V en build/lab. A–E corresponden a los tanteos previos a F. No se carga esa lista completa a la vez; la precedencia para cada ensayo figura en la guía. F es el perfil de la validación principal. Los parches para G, H, J, K, L, R, S, T, U, N y O replican variantes sobre la base. El de ventanas de observación se usa en el cliente V. Los otros dos son controles del dispositivo de ensayo, no una modificación en producción. El posterior registro de una prueba no vuelve a habilitar los dispositivos.

### Comprobación del respaldo de fuentes

Desde un árbol **limpio y separado**, situado exactamente en la base indicada y nunca sobre la copia de trabajo actual. Definir RESPALDO como el directorio absoluto de ambos archivos. La primera fase es de solo lectura y no prepara cambios para Git.

~~~sh
set -e -o pipefail
test "$(git rev-parse HEAD)" = 924cc286cc592f49c481fa84e15fa60dbc75989e
test -z "$(git status --porcelain)"
python3 - "$RESPALDO" <<'PY'
import gzip, hashlib, json, sys
from pathlib import Path
p = Path(sys.argv[1])
m = json.loads((p / "jarvis-sprint2.json").read_text())
raw = (p / "jarvis-sprint2.patch.gz").read_bytes()
assert hashlib.sha256(raw).hexdigest() == m["sha256"]
assert hashlib.sha256(gzip.decompress(raw)).hexdigest() == m["delta"]
assert len(m["files"]) == 444
PY
gzip -dc "$RESPALDO/jarvis-sprint2.patch.gz" | git apply --check --whitespace=nowarn -
~~~

La fase siguiente sí crea y modifica archivos en ese árbol independiente. No se ejecuta sobre la rama de trabajo. No crea un commit ni requiere publicar nada.

~~~sh
gzip -dc "$RESPALDO/jarvis-sprint2.patch.gz" | git apply --whitespace=nowarn -
python3 - "$RESPALDO" <<'PY'
import hashlib, json, sys
from pathlib import Path
m = json.loads((Path(sys.argv[1]) / "jarvis-sprint2.json").read_text())
for name, expected in m["files"].items():
    path = Path(name)
    assert path.is_file() and not path.is_symlink()
    assert hashlib.sha256(path.read_bytes()).hexdigest() == expected, name
print(len(m["files"]), "archivos comprobados")
PY
gzip -dc "$RESPALDO/jarvis-sprint2.patch.gz" | git apply -R --check --whitespace=nowarn -
~~~

La última orden solo comprueba que la aplicación se podría revertir. Para ejecutar las pruebas desde la copia recuperada, usar el apartado «Pruebas sin conexión». Para compilar la parte de Mac, seguir OPERAR.md en el directorio experimental con su entorno local, no sobre la instalación normal. La reconstrucción de fuentes no repone las imágenes ni los registros del laboratorio: estos permanecen en los equipos originales.
