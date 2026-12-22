# Opciones avanzadas

Complementa [cómo usarlo](../usage.md) con las opciones que no hacen falta para probar el sistema.

## Al evaluar

- `--own-notes ARCHIVO`, en vez de `--notes`, evalúa un archivo propio, con este [formato](../../data/trap-cases/README.md#cómo-escribir-las-notas). Pide un modelo, las palabras clave o una grabación de esas notas.
- `--count-only` cuenta cuántas notas traen datos personales, sin evaluar ni guardar nada.
- `--recording ARCHIVO` repite las respuestas de una grabación sin volver a preguntar. Cada vez que se le pregunta a un modelo, sus respuestas quedan en `data/recorded/`, y el comando muestra el nombre del archivo. Una grabación sirve mientras no cambien las instrucciones del modelo ni las notas.
- `--model`, `--recording` y `--verify` valen solo para el asistente: con las palabras clave (`--evaluator keyword_rule`) o con `--count-only` dan un error. Tampoco se pueden pedir juntos un modelo y una grabación.
- Con Claude, si todas las notas quedan en `no_model_answer`, lo más probable es que falte cupo o conexión, o que Claude Code sea una versión antigua.
- En la app web, una evaluación son tres corridas, y su número es el de la lista de la app, no el que piden los comandos.
- Los avisos se crean al evaluar. Si no se pudieron guardar, `generate-alerts --run 1` crea los que falten.

## Al medir

`measure --official --run 1 --compare-with 2` mide la IA con verificación extra junto a las palabras clave. Muestra los aciertos, las condiciones que se cumplen y cada error, del más grave al menos grave. Con `--official` compara con las 30 respuestas oficiales; sin esa opción, con respuestas propias, que sirven para encontrar errores y no para decir cuánto acierta. Además se puede:

- ver qué corridas hay, con `measure` sin indicar ninguna;
- guardar el reporte en un archivo nuevo, con `--report ARCHIVO`. La carpeta debe existir;
- ver en cuántas notas cambia el resultado al repetir la pregunta al modelo, con `--repeat` y sus números;
- buscar datos personales en las citas, los avisos y lo enviado al modelo, con `--personal-data ARCHIVO`. Cada línea es un código de nota, una coma y un dato. Conviene dejarlo en `output/`, que git ignora.

Con la grabación de Claude Haiku, CA3 (ningún dato personal a la vista) queda «pendiente», porque la lista de datos personales no se publica. La grabación de la primera medición tampoco se publica.

## Pruebas y contribuciones

Las pruebas se pueden pedir por [criterio de aceptación](../README.md#qué-debe-cumplir-y-qué-cumple), de `ca1` a `ca6`, con `uv run pytest -k ca3`.

Para contribuir, activar una vez el hook que rechaza las subidas directas a `main`:

```bash
git config core.hooksPath .githooks
```
