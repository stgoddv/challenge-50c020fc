# Asistente de estudios clínicos (EST-01)

Lee una nota clínica ficticia, evalúa los criterios del estudio EST-01 con la frase exacta que los respalda y avisa al médico cuando el paciente podría ser candidato. La decisión siempre
es del médico.

> Los seis pasos de la primera versión están programados: las notas se evalúan, se avisa al médico y se mide, con un modelo de lenguaje local o con una regla simple de palabras clave, que sirve de comparación. Se midió
> dos veces con las 30 notas que tienen respuesta oficial. El asistente y la regla simple acertaron las 30 en las dos, sin descartar a ningún candidato ([resultados, y qué no se puede concluir](reports/README.md)).

## Documentación

- **[Índice](docs/README.md),** en orden de lectura. Para empezar: [diseño](docs/design.md) y [decisiones](docs/decisions.md).
- Lo que los requisitos no dicen, como qué cuenta como duda, está en [supuestos](docs/assumptions.md), con la pregunta y a quién se le haría.

## Cómo evaluar las notas

Para ver el recorrido completo sin instalar nada, con Python 3.12 o superior: `python demo.py`. [Esto es lo que muestra](reports/salida-demo.txt).

Con [uv](https://docs.astral.sh/uv/), desde la carpeta del proyecto:

```bash
uv run trial-screening evaluate --notes unlabeled --evaluator keyword_rule
```

```text
Corrida 1, regla simple: 30 notas evaluadas y 0 no procesadas.
```

Cada corrida se guarda en `output/results.db`, con los 7 criterios de cada nota, su cita y el resultado. Con `--notes all` se evalúan las 60 notas; el ejemplo usa las 30 sin respuesta oficial. También se
puede:

- evaluar un archivo propio, con `--own-notes data/trap-cases/adjustment-notes.toml` en lugar de `--notes`;
- ver cuántas notas traen datos personales, sin evaluar ni guardar nada, con `--count-only` en lugar de `--evaluator`.

## Cómo correrlo

El asistente necesita las respuestas de un modelo de lenguaje, y `--model` dice de dónde salen. Los datos personales se ocultan siempre antes.

| | Qué necesita | Cuánto tarda | ¿Sale algo del equipo? |
|---|---|---|---|
| `recording`, por defecto | Nada más: repite respuestas ya grabadas | Segundos | No |
| `ollama` | [Ollama](https://ollama.com) corriendo, con `gemma4:e4b` descargado. Se probó con una GPU de 6 GB y 32 GB de RAM | Unos 6 s por nota. La primera puede tardar minutos | No |
| `claude` | [Claude Code](https://code.claude.com/docs/en/setup) 2.1.248 o superior (se probó con la 2.1.299), con la sesión de tu suscripción iniciada. No usa claves de API | Entre 4 y 10 s por nota | Sí: el texto de la nota, ya sin los datos personales que se detectan, va a un servicio externo |

```bash
# Repetir la grabación publicada
uv run trial-screening evaluate --notes unlabeled

# Preguntarle al modelo local
ollama pull gemma4:e4b
uv run trial-screening evaluate --notes unlabeled --model ollama

# Preguntarle a Claude, con tu suscripción
claude auth login
uv run trial-screening evaluate --notes unlabeled --model claude
```

**`--model claude` es solo para notas ficticias, o sin datos de pacientes reales.** Un nombre poco común puede no detectarse ([límites](docs/specs/known-limits.md#límites-del-método)), y entonces sale del equipo. Si todas las notas quedan en
`no_model_answer`, lo más probable es que falte cupo o conexión, o que Claude Code sea una versión antigua.

Las grabaciones publicadas son las de la segunda medición: `data/recorded/ollama.json`, que se usa por defecto, y `data/recorded/claude.json`. Preguntarle a un modelo graba sus respuestas en `data/recorded/` y muestra el archivo; con él, la corrida se repite y da lo mismo:

```bash
uv run trial-screening evaluate --notes unlabeled --recording data/recorded/ARCHIVO.json
```

Con `--verify second-round`, si el código no reconoce una frase se le pregunta otra vez al modelo, y para descartar a un paciente sigue haciendo falta el código ([qué cambia](docs/specs/verification.md#elegir-cómo-se-confirma-cada-dato)). Las grabaciones publicadas no la traen.

Una grabación sirve mientras no cambien las instrucciones del modelo ni las notas. El modelo principal es el local ([por qué](docs/decisions.md#d10)). Con las 30 notas oficiales, Claude dio los mismos
resultados ([reportes](reports/README.md)).

## Cómo avisar al médico y consultar

Al evaluar con el asistente se crean los avisos (salvo con `--verify none`, que es solo para comparar), uno por cada posible candidato y por cada paciente por revisar. No se envían: quedan guardados, y cada médico lee los suyos. Aquí, los de la corrida 2:

```bash
uv run trial-screening list-alerts --run 2 --doctor MED-06
```

```text
PAC-340. Estado: generado, 2026-12-19 17:07 UTC
PAC-340 podría calificar para el estudio EST-01. Falta en la nota: uso de insulina. Se cumple: «47 años», diagnóstico («Diabetes mellitus tipo 2», «marzo de 2023»), «HbA1c 7,7 %». Exclusiones que no se dan: «Test de
embarazo negativo», «VFG estimada 82 mL/min», «No participa en otros estudios clínicos». La decisión es suya.
```

- `respond-alert --run 2 --patient PAC-340 --response accepted` registra qué hizo el médico: `seen` (lo vio), `accepted` (aceptó evaluar) o `dismissed` (descartó).
- `show-patient --run 2 --patient PAC-340` muestra los 7 criterios, cada uno con su frase de la nota. Con `--doctor MED-06`, cuando lo abre su médico, el aviso queda además como «visto».
- `list-missing --run 2` muestra qué datos faltan, de quién y a qué médico pedirlos.
- `generate-alerts --run 2` crea los avisos que falten, si no se pudieron guardar al evaluar.

## Cómo abrir la interfaz web

Hace lo mismo que los comandos, en pantallas para quien evalúa, el médico y el equipo científico. Es opcional, e instala unos 290 MB. Se abre en <http://127.0.0.1:8501>, solo desde el mismo equipo:

```bash
uv run --group webapp streamlit run webapp/app.py
```

## Cómo medir una corrida

```bash
uv run trial-screening measure --run 1
```

Compara la corrida con las respuestas esperadas y muestra un reporte en Markdown: cuántos resultados son correctos, qué condiciones se cumplen y cada error, del más grave al menos grave. Si es del asistente, comprueba también sus avisos. Además se puede:

- ver qué corridas hay, con `measure` sin indicar ninguna;
- mostrar al lado una corrida de la regla simple, con `--compare-with 2`;
- ver en cuántas notas cambia el resultado al volver a preguntarle al modelo, con `--repeat 3 4`;
- buscar los datos personales de una lista hecha aparte, con `--personal-data ARCHIVO`, en las citas, en los avisos y en lo enviado al modelo. Cada línea es un código de nota, una coma y un dato. Va en `output/`, que git ignora;
- guardar el reporte en un archivo nuevo, con `--report ARCHIVO`. La carpeta debe existir;
- poner varias corridas en una tabla, con `compare --runs 1 2 3`.

Sin otra opción, compara con respuestas nuestras: las de las 30 notas sin respuesta oficial y las de los casos propios. Con esas notas se construyó el sistema, así que sirven para encontrar errores y no para decir cuánto acierta. Con
`--official` compara con las oficiales, como en la [medición oficial](docs/specs/measurement.md#la-medición-oficial). Una medición nueva ya no es a ciegas.

## Cómo correr las pruebas

```bash
uv run pytest
```

Para contribuir, activar una vez el hook que rechaza las subidas directas a `main`:

```bash
git config core.hooksPath .githooks
```

Las mismas pruebas, el linter, el formato y la búsqueda de secretos y de dependencias con fallas conocidas corren en cada pull request.
