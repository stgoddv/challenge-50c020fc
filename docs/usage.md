# Cómo usarlo

Amplía la parte «Cómo ejecutar» del [README](../README.md). Todo se corre desde la carpeta del proyecto. Salvo la demo, usa [uv](https://docs.astral.sh/uv/), que instala lo necesario la primera vez.

## La demo

```bash
python demo.py
```

Evalúa las 60 notas con respuestas grabadas, muestra los avisos de un médico y el detalle de un paciente, y mide contra las respuestas oficiales. Pide Python 3.12 o superior y nada más. [Esto es lo que muestra](../reports/salida-demo.txt).

## La app web

```bash
uv run --group webapp streamlit run webapp/app.py
```

Se abre en <http://127.0.0.1:8501>, solo desde el mismo equipo, y no tiene contraseña. Tiene una página por persona:

- **Operador:** elige de dónde salen las respuestas y pulsa «Evaluar».
- **Médico:** ve sus avisos y las frases de la nota que los respaldan, y responde si acepta evaluar o descarta.
- **Equipo científico:** ve qué dato falta pedir de cada paciente y, en «Medición», cuánto acierta cada forma.

![Medición: las tres formas en las notas oficiales y en las 48 propias](images/measurement.png)

## Los comandos

```bash
# Evaluar las 30 notas de desarrollo; con --notes all, las 60
uv run trial-screening evaluate --notes unlabeled

# Los avisos de un médico
uv run trial-screening list-alerts --run 1 --doctor MED-06

# Los 7 criterios de un paciente, con sus frases
uv run trial-screening show-patient --run 1 --patient PAC-340 --doctor MED-06

# Qué hizo el médico: accepted, dismissed o seen
uv run trial-screening respond-alert --run 1 --patient PAC-340 --response accepted

# Qué datos faltan y a qué médico pedirlos
uv run trial-screening list-missing --run 1
```

Cada evaluación queda guardada en `output/results.db` con un número de corrida, que piden los demás comandos.

## Con un modelo en vez de respuestas grabadas

Lo elige `--model`. Los datos personales se ocultan siempre antes.

| `--model` | Qué necesita | ¿Sale algo del equipo? |
|---|---|---|
| `recording`, por defecto | Nada | No |
| `ollama` | [Ollama](https://ollama.com) con `gemma4:e4b`. Se probó con una tarjeta gráfica de 6 GB | No |
| `claude` | [Claude Code](https://code.claude.com/docs/en/setup) 2.1.248 o superior, con sesión iniciada | Sí: la nota, ya sin los datos personales detectados |

```bash
uv run trial-screening evaluate --notes unlabeled --model ollama
```

Con Claude, el proveedor guarda el texto entre 30 días y 5 años, según la [configuración de la cuenta](https://code.claude.com/docs/en/data-usage). Además, Claude Code agrega a cada consulta un contexto propio que no detalla, y podría incluir datos de la cuenta o la ruta de la carpeta. Por eso conviene usar solo notas ficticias: un nombre poco común [puede no detectarse](evaluation.md#límites-conocidos).

La forma de evaluar se elige así: `--verify code` es la IA con verificación extra (por defecto), `--verify none` la IA, y `--evaluator keyword_rule` las palabras clave.

## Medir y comparar

Estos comandos repiten las mediciones publicadas con las grabaciones, en segundos. Se supone que no había corridas antes.

**Las 30 notas oficiales,** con las tres formas:

```bash
uv run trial-screening evaluate --notes all
uv run trial-screening evaluate --notes all --evaluator keyword_rule
uv run trial-screening evaluate --notes all --verify none
uv run trial-screening compare --official --runs 3 1 2
```

**Las 48 notas propias,** con las tres formas:

```bash
uv run trial-screening evaluate --own-notes data/trap-cases/demanding-notes.toml --recording data/recorded/demanding-notes/ollama.json --verify none
uv run trial-screening evaluate --own-notes data/trap-cases/demanding-notes.toml --recording data/recorded/demanding-notes/ollama.json --verify code
uv run trial-screening evaluate --own-notes data/trap-cases/demanding-notes.toml --evaluator keyword_rule
uv run trial-screening compare --runs 4 5 6
```

Para ver cada error, uno por uno: `measure --run 4 --compare-with 6`. Para Claude Haiku, las grabaciones son `data/recorded/claude.json` y `data/recorded/demanding-notes/claude.json`. Los resultados están en los [reportes](../reports/README.md).

## Correr las pruebas

```bash
uv run pytest
uv run --group webapp pytest webapp/tests
```

Son más de 2.000, y ninguna usa un modelo. Corren también en cada pull request, junto con el linter y la búsqueda de secretos.

## Otras opciones

- `evaluate --own-notes ARCHIVO` evalúa un archivo de notas propias, con este [formato](../data/trap-cases/README.md#cómo-escribir-las-notas). Hay que indicar también un modelo con `--model`, una grabación de esas notas con `--recording`, o `--evaluator keyword_rule`.
- `evaluate --count-only` cuenta cuántas notas traen datos personales, sin evaluar ni guardar nada.
- `evaluate --recording ARCHIVO` repite las respuestas de una grabación. Cada vez que se consulta a un modelo, el comando muestra el nombre del archivo donde quedaron.
- `generate-alerts --run 1` crea los avisos que falten, si no se pudieron guardar al evaluar.
- `measure --run 1 --report ARCHIVO` guarda el reporte en un archivo nuevo.
- `measure --run 1 --personal-data ARCHIVO` busca una lista de datos personales en las citas, los avisos y lo enviado al modelo. Cada línea lleva un código de nota, una coma y un dato. Conviene dejar ese archivo en `output/`, que git ignora.

Para contribuir, conviene activar una vez el hook que rechaza las subidas directas a `main`, con `git config core.hooksPath .githooks`.
