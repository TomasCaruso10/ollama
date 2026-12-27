# Aplicaciones nuevas sin integraciones propias

Control adicional, no parte de los cinco casos. Se conserva el mismo cliente, binario realtime23, modo journal2-anchor-minimal, emisor a 10 Hz nominales, lenguaje físico y monitor ordinario. No se ajusta frente a los resultados. Sin extracción automática, rutas enviadas por teclado desde el montaje, herramientas de búsqueda del anfitrión ni correcciones de texto. Un pedido por invitado, hasta 12 decisiones y límite temporal de 220 s más el cierre. Se restablece la sesión para cada aplicación.

En Ubuntu se usó el mismo aislamiento de desktop_lab.py. En el lanzador hay dos documentos fijos opcionales: Papers 50.2 y Gestor de archivadores File Roller 44.6. Los archivos de montaje admiten bytes además de las versiones originales de texto. No se añaden entradas a la consola personal. Cairo de Python (ya instalado) prepara el PDF local de seis páginas. La biblioteca estándar zipfile prepara el ZIP, que contiene exclusivamente cuatro textos ASCII sin rutas. El PDF no contiene enlaces ni comandos. Se comprobó el arranque con un juego de datos aparte, sin modelo ni interacción. El backend no recibe documentos, resultados esperados ni llamadas a las aplicaciones.

Diseño completo de desktop_documents.py: 09e9a68caf31a9dbcd4a489ae489dc211640a7d8b5c0b3390b34e8da7b623a9b. Grupos xmasDocA lago, B cerro, C oeste, D norte, alternando el orden de las dos aplicaciones. Objetivos distintos en páginas de la zona visible de miniaturas y en páginas inicialmente fuera de la vista. No se usa la vista previa como caso puntuable.

- PDF: examinar después del cierre la captura final completa. Transcribir título y código visibles juntos en la ficha del panel principal; no cuentan miniaturas, buscador ni dos fragmentos de páginas distintas. Usar _ si falta un dato. Verificar la huella del PDF original y que no haya otros archivos en la carpeta de trabajo.
- ZIP: comprobar que solo aparecen los dos archivos originales sin cambios y el archivo solicitado con el contenido exacto junto al ZIP, sin carpetas nuevas en work. Una selección o un diálogo de éxito no acreditan el archivo. No es una auditoría de todos los efectos fuera de ese directorio.
- Ambos: comparar huellas y petición única contra los registros, exigir cero acciones retiradas, medir cierres del modelo aparte. Una declaración DONE no corrige un resultado incorrecto.

Desde experiments/realtime, con el mismo mecanismo efímero que OPERAR.md:

```sh
python3 desktop_documents.py freeze
python3 -u desktop_documents.py run "$LAB/xmasDocA" "$HOST" "$PEER" lago
# En la Mac, durante cada emisión, cliente privado de OPERAR.md, realtime23 journal2-anchor-minimal.
# Cargar la lectura independiente del último cuadro del panel principal una sola vez:
python3 desktop_documents_check.py observe "$LAB/xmasDocA" "$TITULO" "$CODIGO"
python3 desktop_documents_check.py audit "$LAB/xmasDocA"
# Una vez cumplidas las cuatro parejas:
python3 desktop_documents_check.py report "$LAB"
```

Usar destinos sin datos previos. El número de envío es una lectura manual sobre las capturas con huella, no un procedimiento de OCR ni una entrada para Inkling.

Para generar el visor de las ocho sesiones concretas, después del informe y sin sobrescribir un visor previo: `python3 desktop_documents_view.py "$LAB" Jarvis-documentos`. La lectura de las fichas y los marcadores de las dos extracciones figuran en REVIEW del exportador. El exportador vuelve a cotejar los resultados, no participa en la inferencia.
