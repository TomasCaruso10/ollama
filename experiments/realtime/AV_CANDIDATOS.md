# Voz, visión y control · 24/12/2026

## Contrato

Se desarrolla infraestructura para observar e intervenir sin depender de un modelo. Cambiar el adaptador no cambia las modalidades entrenadas ni da acceso al planificador de otro proveedor. En este sprint hubo texto y pantalla de ensayo, sin micrófono ni escritorio personal. No se instalaron ni descargaron modelos adicionales.

[OpenAI](https://openai.com/index/meet-skydive/) muestra clics, movimiento del cursor, escritura, navegación, feedback, voz y anotaciones. Describe la transmisión continua y la optimización de inferencia. No da un inventario exhaustivo de las herramientas internas ni una especificación reproducible del motor de Terra. Jarvis usa una interfaz propia. Véase también la [documentación de seguridad](https://deploymentsafety.openai.com/gpt-6-1-terra/skydive).

## Evidencia disponible

- [Inkling 2 Mini](https://thinkingmachines.ai/model-card/inkling-2-mini/): texto e imágenes. El renderer local de esta versión, en model/renderers/inkling2.go, rechaza audio. [Inkling Interaction](https://thinkingmachines.ai/news/inkling-interaction/) es otro sistema.
- [MiniCPM-o 4.5](https://huggingface.co/openbmb/MiniCPM-o-4_5) + [llama.cpp-omni](https://github.com/tc-mb/llama.cpp-omni): referencia con audio y visión en esta M1 Max, probada en otro sprint. El control actual es de imagen y texto por turnos, no la ruta de voz.
- [vLLM Metal / Omni](https://github.com/vllm-project/vllm-metal/blob/main/docs/omni.md): dúplex con audio y video para 4.5, perfil BF16. Documentan pruebas de voz en una **M2 Max de 64 GB**, con posibles cortes. No es una medición en nuestra Mac, ni usa los GGUF que ya tenemos. [Conversión MLX comunitaria de 4 bits](https://huggingface.co/andrevp/MiniCPM-o-4_5-MLX-4bit), no probada aquí.
- [MiniCPM-o 5.5](https://github.com/OpenBMB/MiniCPM-o) anuncia herramientas mientras escucha y mira. El anuncio del 23/12 fue de la **API**. [CPM-o Desktop](https://github.com/OpenBMB/CPM-o-Desktop) documenta un endpoint de voz. No verifiqué pesos 5.5 descargables más runtime dúplex para esta Mac. Un cliente local no implica inferencia local.
- [Realtime-Venus](https://huggingface.co/inclusionAI/Realtime-Venus) tiene pesos de audio y omni. El [port experimental MLX de 9B](https://huggingface.co/DaMHuggingface/Realtime-Venus-Omni-9B-MLX-8bit-g32) documenta reproducción de entradas grabadas en una **M4 Pro de 64 GB** y una regresión en vivo sin resolver. Falta medir la cadencia en M1 Max.
- [Gemma 4 12B](https://huggingface.co/google/gemma-4-12B-it) admite audio e imágenes/video y genera texto. Existe [cuantización MLX comunitaria](https://huggingface.co/mlx-community/gemma-4-12B-it-4bit). La ficha no demuestra que el port acepte todas las modalidades mientras genera.
- [Nemotron Omni para MLX](https://github.com/nicedreamzapp/nemotron-omni-mlx) documenta tres modalidades en una Mac más nueva. [vLLM-Omni-MLX](https://github.com/InferMatrixLab/vllm-omni-mlx/) documenta Qwen3-Omni con audio, imagen y texto en su ruta de chat. Ningún resultado demuestra simultáneamente voz dúplex, control de GUI y baja latencia en nuestra M1 Max.

## Orden de investigación

1. Mantener Inkling como banco de pruebas de escritorio. Para audio, empezar por la referencia de 4.5 ya compilada y la misma pantalla sintética. Medir tiempo al primer movimiento útil, interrupciones, acciones incorrectas y continuidad de voz por separado.
2. Un futuro adaptador de Airstick suministraría **borradores y confirmaciones** de texto. No sería un veto ni un segundo agente. Una corrección reemplaza la revisión anterior; el borrador nunca puede mover el mouse ni enviar teclas. El ensayo de teclado no mide Airstick.
3. Un proveedor externo podría recibir historia pública e imágenes según su API, no necesariamente ofrecer control de KV, continuación por tokens ni revisión en vuelo. Requiere autorización de destino y datos antes de cualquier envío.

No encontré evidencia suficiente de un único reemplazo abierto que demuestre tanto control visual genérico como voz dúplex en la M1 Max.
