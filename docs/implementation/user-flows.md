# Flujos de usuario

Hay tres usuarios: el operador, que evalúa las notas; el médico, que recibe los avisos; y el equipo científico, que revisa los datos que faltan y mide los resultados. Los comandos están en `src/trial_screening/cli.py`, y la app web, en `webapp/`.

## El médico

1. Al terminar una evaluación del asistente, `generate_alerts`, en `alerts.py`, crea un aviso por cada posible candidato y por cada paciente por revisar.
2. El médico ve la lista de sus avisos. Leerla no los marca como vistos.
3. Cuando abre a un paciente suyo, se muestra el detalle y después `mark_as_seen` registra que lo vio, si el aviso no tenía otra respuesta.
4. Al aceptar o descartar, `record_response` agrega la respuesta. Las anteriores no se borran, y vale la última decisión.

`write_alert` arma el texto con una plantilla. Si pasa de 60 palabras, quita las citas del criterio que más palabras suma, deja su nombre y repite hasta que quepa. Un aviso acortado incluye «Ver detalle», donde están las citas completas.

## El equipo científico

Puede abrir a cualquier paciente, sin que eso marque el aviso como visto. `show_missing_data`, en `queries.py`, lista los criterios sin información, con el médico a quien pedir cada dato. La medición se explica en [su documento](measurement.md).

## La app web

La app lee la base directamente. Evaluar y medir son comandos que corren en otro proceso, pero responder un aviso llama a `alerts.py`, y los datos que faltan se arman en `run_rows.py`. No contiene reglas clínicas.

| Archivo de `webapp/` | Qué hace |
|---|---|
| `app.py` | Abre la app y muestra los errores |
| `home_page.py`, `operator_page.py`, `doctor_page.py`, `team_page.py` | Las páginas |
| `components.py` y `run_rows.py` | Lo que comparten las páginas, y cómo se describe cada resultado |
| `commands.py` | Ejecuta los comandos y lee lo que imprimen |
| `evaluate_strategies.py` | Evalúa con las tres estrategias, y consulta al modelo una sola vez |
| `strategies.py` | Agrupa las corridas que vienen de una misma evaluación |
| `figures.py` y `measurement_text.py` | Leen las cifras del comando `compare` y los textos de `measurement.md` |

Un clic en «Evaluar» genera tres corridas, una por estrategia. La primera es la de verificación extra, que es la que ve el médico: si alguien cancela después, esa ya quedó guardada.

## Qué cuidar

- **La app lee los textos que imprimen los comandos.** `commands.py` busca líneas como «Nota 7 de 30», «Corrida 5, …», «Grabación: …» y «Error: …», y `figures.py` busca las filas de la tabla de `compare` por su nombre. Si se cambia uno de esos textos en `cli.py` o en `measurement/comparison.py`, hay que cambiarlo también en la app.
- **La base no guarda qué corridas son de una misma evaluación.** `strategies.py` lo deduce del orden, las notas y la hora de inicio. Dos comandos ejecutados a mano, muy seguidos, pueden aparecer como una sola evaluación.
- **No hay control de acceso.** El médico se elige de una lista. El rechazo de un paciente ajeno evita un «visto» equivocado, pero no protege la información.
- **Las páginas no pueden leer notas, grabaciones ni respuestas oficiales.** `test_structure.py` lo comprueba revisando los imports.
- **Las citas se muestran como texto simple,** porque el formato Markdown podría alterarlas.
- **La medición tiene su propia copia de la plantilla del aviso,** en `measurement/alert_checks.py`. Es intencional.

## Cambios frecuentes

**Cambiar el texto del aviso.** Se cambia en `alerts.py` y en `measurement/alert_checks.py`. `test_alerts.py` comprueba que quepa en 60 palabras con todas las combinaciones.

**Agregar un comando.** Se define en `_build_parser`, en `cli.py`. Si trabaja sobre una corrida guardada, `_define_use_of_run` ya resuelve la opción `--run` y sus errores. La función debe devolver el código de salida y no contener reglas.

**Agregar una página.** Se registra en `app.py`, que ya muestra los errores. Un código nuevo lleva su frase en `commands.py`.

**Enviar los avisos por correo u otro medio.** Hoy solo se guardan. Habría que decidir de qué corrida se envían, porque también crean avisos las que se hacen para medir o comparar.

## Pruebas

`test_alerts.py`, `test_alert_flow.py`, `test_alert_commands.py` y `test_queries.py`. Las de la app están en `webapp/tests/` y se corren aparte.
