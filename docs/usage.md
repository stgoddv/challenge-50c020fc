# Cómo usarlo

Todo se corre desde la carpeta del proyecto. Para empezar basta la demo; lo demás usa [uv](https://docs.astral.sh/uv/), que instala lo necesario la primera vez.

## La demo

```bash
python demo.py
```

Corre los comandos principales, uno tras otro, con una explicación antes de cada uno: evalúa las 60 notas con respuestas ya grabadas del modelo, muestra los avisos de un médico y el detalle de un paciente, y mide contra las respuestas oficiales. Pide Python 3.12 o superior, y nada más: ni modelo, ni red, ni instalación. [Esto es lo que muestra](../reports/salida-demo.txt).

Al final quedan `output/demo.db` y `output/demo-report.md`, que se crean de nuevo cada vez.

Si falta la grabación, o Python es anterior a 3.12, se detiene y dice qué falta.

## Evaluar las notas

Una **corrida** es una evaluación de varias notas.

```bash
uv run trial-screening evaluate --notes unlabeled
```

```text
Corrida 1, asistente: 30 notas evaluadas y 0 no procesadas.
Avisos guardados: 16.
```

Cada corrida se guarda en `output/results.db` con un número, que piden los demás comandos. `unlabeled` son las 30 notas de desarrollo, sin respuesta oficial, con las que se construyó el sistema; con `--notes all` se evalúan las 60 del paquete.

Los avisos se crean solos: uno por cada posible candidato y por cada paciente por revisar.

### De dónde salen las respuestas

Lo dice `--model`. Los datos personales se ocultan siempre antes.

| `--model` | Qué necesita | Cuánto tarda | ¿Sale algo del equipo? |
|---|---|---|---|
| `recording`, por defecto | Nada: repite respuestas ya grabadas | Segundos | No |
| `ollama` | [Ollama](https://ollama.com) corriendo, con `gemma4:e4b` descargado. Se probó con una tarjeta gráfica de 6 GB y 32 GB de RAM | Unos 6 s por nota. La primera puede tardar minutos | No |
| `claude` | [Claude Code](https://code.claude.com/docs/en/setup) 2.1.248 o superior, con la sesión de tu suscripción iniciada. No usa claves de API | Entre 4 y 10 s por nota | Sí: el texto de la nota, ya sin los datos personales que se detectan |

```bash
# Con el modelo local
ollama pull gemma4:e4b
uv run trial-screening evaluate --notes unlabeled --model ollama

# Con Claude Haiku
claude auth login
uv run trial-screening evaluate --notes unlabeled --model claude
```

**Usar Claude solo con notas ficticias, o sin datos de pacientes reales:** un nombre poco común [puede no detectarse](specs/known-limits.md#límites-del-método), y entonces sale del equipo. Si todas las notas quedan en `no_model_answer`, lo más probable es que falte cupo o conexión, o que Claude Code sea una versión antigua.

Cada vez que se le pregunta a un modelo, sus respuestas quedan en una grabación en `data/recorded/`, y el comando muestra el nombre del archivo. Con `--recording ARCHIVO` se repiten sin volver a preguntar. De las notas del paquete hay dos publicadas: la que se usa por defecto, del modelo local, y `data/recorded/claude.json`. Una grabación sirve mientras no cambien las instrucciones del modelo ni las notas.

`--model`, `--recording` y `--verify` valen solo para el asistente: con las palabras clave (`--evaluator keyword_rule`) o con `--count-only` dan un error. Tampoco se pueden pedir juntos un modelo y una grabación, salvo para completarla con la segunda lectura.

### Cómo se confirma cada dato

Lo dice `--verify`, y cada opción es una estrategia. Cuál conviene según el caso está en los [reportes](../reports/README.md#qué-estrategia-elegir).

| Estrategia y su `--verify` | Qué dato se usa | ¿Crea avisos? |
|---|---|---|
| **IA con rieles:** `code`, por defecto | El que el código también lee en la nota | Sí |
| **IA con rieles y segunda lectura:** `second-round` | Además, si el código no reconoce la frase, el que el modelo repite al leerlo otra vez, sin saber qué respondió antes. Para descartar a un paciente sigue haciendo falta el código | Sí |
| **IA sin rieles:** `none` | El que dio el modelo, si su cita está en la nota | No: es solo para comparar |

Los rieles evitan que un error de la IA llegue a la decisión: el código comprueba cada dato, y si no puede, lo mira una persona.

```bash
uv run trial-screening evaluate --notes unlabeled --model ollama --verify second-round
```

Para usar la segunda lectura sin un modelo, la grabación tiene que incluir esas preguntas. Si no las trae, el comando lo dice, y se completa con `--model ollama --recording ARCHIVO --verify second-round`, que pregunta solo lo que falta.

### Otras opciones

- `--evaluator keyword_rule` usa la cuarta estrategia, **palabras clave, sin IA**. El programa la llama «regla simple». Es solo para comparar y no crea avisos.
- `--own-notes ARCHIVO`, en vez de `--notes`, evalúa un archivo propio, con este [formato](../data/trap-cases/README.md#cómo-escribir-las-notas). Pide un modelo, las palabras clave o una grabación de esas notas.
- `--count-only` cuenta cuántas notas traen datos personales, sin evaluar ni guardar nada.

## Avisos y consultas

```bash
uv run trial-screening list-alerts --run 1 --doctor MED-06
```

```text
PAC-340. Estado: generado, 2026-12-21 11:12 UTC
PAC-340 podría calificar para el estudio EST-01. Falta en la nota: uso de insulina. Se cumple: «47 años», diagnóstico («Diabetes mellitus tipo 2», «marzo de 2023»), «HbA1c 7,7 %». Exclusiones que no se dan: «Test de embarazo negativo», «VFG estimada 82 mL/min», «No participa en otros estudios clínicos». La decisión es suya.
```

```bash
# Los 7 criterios de un paciente, con sus frases. Con --doctor, su aviso queda como visto
uv run trial-screening show-patient --run 1 --patient PAC-340 --doctor MED-06

# Qué hizo el médico: accepted (aceptó evaluar), dismissed (descartó) o seen (lo vio)
uv run trial-screening respond-alert --run 1 --patient PAC-340 --response accepted

# Qué datos faltan, de quién y a qué médico pedirlos
uv run trial-screening list-missing --run 1
```

Los avisos no se envían: quedan guardados, y cada médico lee los suyos. Si no se pudieron guardar al evaluar, `generate-alerts --run 1` crea los que falten.

## La app web

```bash
uv run --group webapp streamlit run webapp/app.py
```

Es una capa sobre los comandos, con una página para cada persona:

- **Operador:** elige de dónde salen las respuestas y pulsa «Evaluar». Al modelo se le pregunta una sola vez, y con esas respuestas se calculan las cuatro estrategias que se comparan en «Medición».
- **Médico:** ve sus avisos, si ya los vio, los aceptó o los descartó, y las frases de la nota que los respaldan.
- **Equipo científico:** en «Pacientes» ve qué dato falta pedir. En «Medición», cuánto acierta cada estrategia en las 30 notas oficiales.

El médico recibe solo los avisos de «IA con rieles», que es `--verify code`: la IA lee la nota y un programa comprueba cada dato. Una evaluación son cuatro corridas, y su número es el de la lista de la app, no el que piden los comandos.

Es opcional, instala unos 290 MB y se abre en <http://127.0.0.1:8501>, solo desde el mismo equipo. No tiene contraseña: cada uno elige quién es.

## Medir y comparar

Los comandos de esta sección usan las grabaciones publicadas: no piden un modelo, tardan segundos y repiten la tercera medición. Cada `evaluate` muestra el número de su corrida. Aquí se supone que no había otras.

**Las 30 notas oficiales.** Se evalúan las mismas notas con las cuatro estrategias. `measure` mide la IA con rieles junto a las palabras clave, y `compare` pone las cuatro en una tabla, y dice qué se gana y qué se paga con cada una:

```bash
uv run trial-screening evaluate --notes all
uv run trial-screening evaluate --notes all --evaluator keyword_rule
uv run trial-screening evaluate --notes all --verify none
uv run trial-screening evaluate --notes all --verify second-round
uv run trial-screening measure --official --run 1 --compare-with 2
uv run trial-screening compare --official --runs 3 1 4 2
```

Para Claude Haiku, los tres que usan el asistente llevan `--recording data/recorded/claude.json`. Dan las cifras publicadas, y CA3 (ningún dato personal a la vista) queda «pendiente», porque la lista de datos personales no se publica. También son las de la segunda medición, menos sus repeticiones. La grabación de la primera medición no se publica.

**Las cuatro estrategias, en las 12 notas nuevas.** Son las corridas 5 a 8:

```bash
uv run trial-screening evaluate --own-notes data/trap-cases/second-reserved-notes.toml --recording data/recorded/new-notes/ollama.json --verify none
uv run trial-screening evaluate --own-notes data/trap-cases/second-reserved-notes.toml --recording data/recorded/new-notes/ollama.json --verify code
uv run trial-screening evaluate --own-notes data/trap-cases/second-reserved-notes.toml --recording data/recorded/new-notes/ollama.json --verify second-round
uv run trial-screening evaluate --own-notes data/trap-cases/second-reserved-notes.toml --evaluator keyword_rule
uv run trial-screening compare --runs 5 6 7 8
```

Los errores de esas notas, uno por uno, salen con `measure --run 6 --compare-with 8`. Para Claude Haiku, la grabación es `data/recorded/new-notes/claude.json`. Los resultados están en los [reportes](../reports/README.md), y cada uno dice la versión del código que midió.

**Qué muestra `measure`.** Los aciertos, las condiciones que se cumplen y cada error, del más grave al menos grave. Con `--official` compara con las 30 respuestas oficiales; sin esa opción, con respuestas propias, que sirven para encontrar errores y no para decir cuánto acierta. Además se puede:

- ver qué corridas hay, con `measure` sin indicar ninguna;
- guardar el reporte en un archivo nuevo, con `--report ARCHIVO`. La carpeta debe existir;
- ver en cuántas notas cambia el resultado al repetir la pregunta al modelo, con `--repeat` y sus números;
- buscar datos personales en las citas, los avisos y lo enviado al modelo, con `--personal-data ARCHIVO`. Cada línea es un código de nota, una coma y un dato. Conviene dejarlo en `output/`, que git ignora.

## Correr las pruebas

```bash
uv run pytest
```

Son más de 2.000 y ninguna usa un modelo. Se pueden pedir por [criterio de aceptación](README.md#qué-debe-cumplir-y-qué-cumple), de `ca1` a `ca6`, con `uv run pytest -k ca3`. Las de la app van aparte: `uv run --group webapp pytest webapp/tests`.

Las mismas pruebas, el linter, el formato y la búsqueda de secretos y de dependencias con fallas conocidas corren en cada pull request. Para contribuir, activar una vez el hook que rechaza las subidas directas a `main`:

```bash
git config core.hooksPath .githooks
```
