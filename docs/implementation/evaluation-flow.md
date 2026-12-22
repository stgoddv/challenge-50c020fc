# El recorrido de una evaluación

Una corrida es la evaluación completa de un grupo de notas. Este documento sigue una corrida desde el archivo de notas hasta la base de datos. Las rutas son dentro de `src/trial_screening/`.

## Recorrido

1. `cli.py` recibe el comando `evaluate`, valida las opciones y lee las notas con `notes/reading.py`. Las filas dañadas se apartan con un motivo y las demás siguen.
2. Si se pidió un modelo, `record_answers`, en `screening.py`, oculta los datos personales, pregunta por cada nota y guarda las respuestas en una grabación. Si no, se usa una grabación que ya existe.
3. `run_screening` evalúa todas las notas leyendo esa grabación. Con palabras clave no hay grabación.
4. Cada nota pasa por `_evaluate_note`, que oculta los datos, autoriza el texto, obtiene los datos de los criterios, comprueba las citas contra la nota original y clasifica al paciente.
5. `save_run`, en `storage.py`, guarda la corrida completa en una sola transacción.
6. Si la hizo el asistente, el comando crea los avisos con `alerts.py`.

El texto se oculta dos veces, al preguntar y al evaluar, y el resultado debe ser idéntico. Si no lo es, la grabación ya no corresponde a la nota y la corrida se detiene.

`domain.py` define los tipos que se pasan entre las etapas. Varios se validan al crearse: por ejemplo, no se puede construir un criterio cumplido sin una cita.

## Las fallas

| Qué falla | Qué pasa |
|---|---|
| Una nota: el modelo no respondió, hay un posible dato personal o un error interno | Queda como `UnprocessedNote` y las demás siguen |
| La grabación no corresponde o le faltan notas | Se detiene todo, porque omitir notas cambiaría las cifras |
| El archivo de notas o la base | Se detiene todo y no se guarda nada |
| Los avisos, con la corrida ya guardada | La corrida queda, y los avisos se crean después con `generate-alerts` |

Los errores llevan un código fijo y nunca el mensaje original, porque podría repetir parte de una nota. Por eso el código usa `raise ... from None` y captura excepciones amplias en algunos puntos.

## La base de datos

El esquema está en `SCHEMA`, al comienzo de `storage.py`, que es el único módulo con SQL. El diagrama está en [arquitectura](../architecture.md#los-datos-guardados).

- Una corrida nunca se modifica después de guardarse. Solo se agregan sus avisos y las respuestas de los médicos.
- La base rechaza combinaciones inválidas, como un criterio sin información que no diga el motivo.
- `version` es una huella de todos los archivos de `src/trial_screening/`, y `notes_fingerprint`, una de los textos leídos. Sirven para comparar corridas.

## Qué cuidar

- **Cualquier cambio en `src/` cambia la versión,** aunque sea un comentario. Las corridas anteriores ya no se pueden comparar con las nuevas y hay que evaluarlas otra vez, lo que con una grabación toma segundos.
- **Los valores permitidos están escritos dos veces,** en `domain.py` y en el SQL. `test_storage.py` comprueba que una base nueva acepte todos los de `domain.py`.
- **Las bases ya creadas conservan sus restricciones.** `CREATE TABLE IF NOT EXISTS` no las actualiza, así que un valor nuevo sería rechazado en una base antigua. Ninguna prueba cubre ese caso.
- **El avance que imprime el comando lo lee la app web.** Está explicado en [flujos de usuario](user-flows.md#la-app-web).

## Cambios frecuentes

**Agregar una columna.** Hay que cambiar `SCHEMA`, la lectura y la escritura en `storage.py`, y el tipo en `domain.py`. Para las bases existentes se agrega un paso en `_prepare_tables`, como el de `ADD_VERIFICATION`.

**Agregar un valor a una lista cerrada.** Además de `domain.py` y el SQL, hay que darle un nombre en `study/wording.py`. Un motivo nuevo de `UnknownReason` va también en `alerts.py`, `queries.py`, `measurement/alert_checks.py` y `webapp/run_rows.py`. Si falta, los avisos fallan y ninguna prueba lo detecta. Las bases existentes se deben volver a crear, o migrar copiando la tabla.

**Leer notas desde otra fuente.** Basta con producir un `NoteBatch`, como hacen `read_official_notes` y `read_own_notes`. El resto del programa no depende del formato del archivo, salvo la medición, que lo vuelve a leer para comprobar las citas.

## Pruebas

`test_screening.py`, `test_assistant_flow.py`, `test_storage.py`, `test_note_reading.py`, `test_domain.py` y `test_cli.py`.
