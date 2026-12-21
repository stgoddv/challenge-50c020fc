# Dos formas de usar un modelo sin pagar por llamada

Prueba del 2026-12-18. Seis llamadas con notas inventadas, tres por canal: cinco extraen datos y una de `claude -p` solo mira qué contexto agrega. Además, la lectura de la documentación oficial. Comprueba que funciona y cuánto tarda; **no mide calidad.** Después se agregó una prueba de cada camino ya dentro del sistema: [`gemma`](#con-las-instrucciones-definitivas) y [Claude](#claude--p-dentro-del-sistema).

## Pregunta

¿Se puede ajustar y medir el asistente con una suscripción de Claude a través de la línea de comandos, o con un modelo local en una GPU de 6 GB, y en qué se diferencia eso de llamar a la API que se
usaría en producción?

## Respuesta corta

Las dos funcionan con salida estructurada. `claude -p` informa entre 2 y 3,4 segundos por nota corta, y 6 de punta a punta en la única llamada medida completa. Agrega contexto, razonamiento y reintentos que no controlamos, así que una comparación con Bedrock
debe declararlo. `gemma4:e4b` cabe en la GPU y resuelve una nota de largo real en 5,2 segundos, pero su primera carga tarda cerca de 3 minutos.

## `claude -p` con Haiku 5.5

Una nota de tres frases, con instrucciones en español y nombres de campos en inglés. Claude Code 2.1.299.

| Punto | Resultado |
|---|---|
| Exigir formato | Funciona con `--json-schema`. La respuesta llega en `structured_output`. Sacó «8,4 %» y la frase correcta en las dos llamadas que extraían datos |
| Tiempo | 2 a 3,4 s por llamada, según la herramienta; 6 s de punta a punta en la única que se midió completa |
| Tokens y costo equivalente | Los informa, en `modelUsage`. Entre US$0,0002 y US$0,0008 por llamada, con una nota mucho más corta que las reales |
| Contexto propio | Agrega unos 850 tokens que no son nuestros. No se pudo ver qué dicen |
| Archivos de instrucciones y plugins locales | Con `--safe-mode` no parecen cargarse: pesan miles de tokens, y la llamada completa tuvo cerca de 1.000 |
| Segunda llamada oculta | Dos de las tres gastaron unos 1.200 tokens extra en otra llamada. No apareció en la que usó `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` |
| Razonamiento | No se apaga: con `MAX_THINKING_TOKENS=0` igual usó 109 tokens, y la documentación dice que en Haiku 5.5 no se puede. En Bedrock sí, según la [investigación de extracción](extraction-with-quotes.md) |
| Texto copiado | Varió entre llamadas: «HbA1c 8,4 %» y «8,4 %». Las instrucciones deben decir con precisión qué copiar |

Qué dice la documentación:

- Si existe `ANTHROPIC_API_KEY`, `-p` la usa siempre y cobra por API ([variables de entorno](https://code.claude.com/docs/en/env-vars)).
- Si la respuesta no cumple el esquema, reintenta solo hasta 4 veces (misma página). Nuestro diseño define dos.
- La suscripción supone un uso individual y ordinario. Quien construye productos para otros debe usar una clave de API o un proveedor de nube
  ([condiciones](https://code.claude.com/docs/en/legal-and-compliance)). La página no menciona `claude -p` por su nombre.
- `--bare` no acepta la suscripción; por eso se usó `--safe-mode` ([modo sin interfaz](https://code.claude.com/docs/en/headless)).

El comando:

```
claude -p --safe-mode --model haiku --tools "" --system-prompt-file <instrucciones> --json-schema <esquema> \
  --output-format json --no-session-persistence
```

`haiku` es un alias. En el sistema va el nombre completo del modelo, para que no cambie entre dos corridas.

### `claude -p` dentro del sistema

Prueba del 2026-12-19, con las mismas instrucciones y el mismo formato que `gemma`, y Claude Code 2.1.299. Nueve llamadas con notas inventadas: siete piden los datos, una de ellas sin aislar y otra con Sonnet, y dos piden un
formato imposible.

| Punto | Resultado |
|---|---|
| Forma | Las siete respuestas cumplen el esquema |
| Tiempo | 3,9 a 5,6 s por nota, de punta a punta. Sonnet, 5,5 s en su única llamada |
| Tokens | 3.525 a 3.583 de entrada y 525 a 946 de salida, con el razonamiento incluido. `gemma` usa unos 1.150 de entrada para lo mismo, pero cuenta los tokens de otra forma: no se sabe cuánto es contexto de Claude Code |
| Costo equivalente | Entre US$0,0006 y US$0,0011 por nota, según la herramienta. Con la suscripción gasta cupo, y no se cobra salvo que la cuenta tenga créditos de uso activados |
| Repetición | La misma nota dos veces: respuesta idéntica, letra por letra, pero con 308 y 401 tokens de razonamiento. Son solo dos llamadas, y nada asegura que sea siempre así |
| Aislamiento | Con una orden absurda en un `CLAUDE.md`, en la carpeta donde corre y en la de arriba, la respuesta no cambió. **Sin aislar, la misma orden sí la cambió:** la edad vino como «BANANA AZUL» |
| Qué queda cargado | Ningún servidor, y una sola herramienta, la que entrega la respuesta. Sí aparecen dos plugins y 17 skills que vienen con Claude Code; apagar esas skills no cambió los tokens |
| Clave de API en el entorno | Con una inventada, la llamada funcionó igual: no se usó |
| Sesión | No quedó ninguna carpeta de sesión. Si Claude Code anota algo en su propia configuración no se revisó, porque ahí están los datos de la cuenta |
| Formato imposible | Una vez informó que se acabaron los intentos, y entonces no dice qué modelo fue. La otra respondió solo con texto. Las dos cuentan como respuesta inválida ([D144](../specs/minor-decisions.md#d144)) |

**Con las notas de desarrollo.** El mismo día, con las mismas instrucciones y sin cambiar nada, se corrieron con Haiku las 30 notas sin etiqueta y los 14 casos de ajuste:

| | 30 notas sin etiqueta | 14 casos de ajuste |
|---|---|---|
| Resultados correctos | 30 | 14 |
| Pacientes descartados por error | 0 | 0 |
| Citas literales | 211 de 211 | 94 de 94 |
| Tiempo por nota, mediana y máximo | 5,5 y 9,5 s | 5,9 y 9,9 s |
| Tokens por nota, mediana, de entrada y de salida | 3.736 y 1.012 | 3.768 y 1.103 |

- **En qué leyó distinto del local:** la única diferencia que importa es «Suspendió insulina en marzo». Haiku respondió que es confuso (`unclear`), que es lo que piden las instrucciones; el local, que no la usa. Los dos terminan en «revisar»: con Haiku por
  la respuesta del modelo, y con el local porque la verificación no la aceptó.
- **No hizo falta probar Sonnet.**
- **No dice cuánto acierta con notas nuevas,** por lo mismo que el [local](../specs/build-plan.md#ajustar-el-modelo): con esas notas se construyó el sistema. Tampoco dice cuál de los dos es mejor: en lo que se puede contar, empatan.

El comando quedó con estas opciones, además de `--model` y `--json-schema`:

```
claude --print --safe-mode --restricted --strict-mcp-config --no-session-persistence --tools "" --effort medium \
  --output-format json --system-prompt-file instructions.md
```

`--restricted` se agregó porque `--safe-mode` deja vigentes los ajustes del usuario, que pueden traer variables o un programa que entrega una clave
([opciones](https://code.claude.com/docs/en/cli-reference)). Pide la versión 2.1.248 o superior.

**Qué queda fuera de la llamada** ([D142](../specs/minor-decisions.md#d142)): los archivos de instrucciones, la memoria, los plugins, los hooks, los servidores, los ajustes y las herramientas de quien la corre. Corre en una carpeta nueva, que se borra, donde solo están nuestras instrucciones, y no guarda la
sesión. La nota va por la entrada estándar.

## `gemma4:e4b` en el equipo propio

Ollama 0.40.21, GPU NVIDIA RTX 3060 de portátil con 6 GB y 32 GB de RAM. Temperatura 0, sin razonamiento, contexto de 4.096 y el esquema también dentro de las instrucciones.

| Llamada | Tiempo total | Entrada / salida | Velocidad de salida |
|---|---|---|---|
| Nota de 3 frases, arrancando en frío | 185,5 s, con 87 s de carga | 180 / 32 tokens | 47 tok/s |
| La misma, ya cargado | 0,6 s | 180 / 32 | 71 tok/s |
| **Nota de 9 frases, 8 datos** | **5,2 s** | 1.037 / 326 | 68 tok/s |

- **Cabe en la GPU, al revés de lo que se suponía** por su tamaño. Ollama pone las 43 capas en ella (2,8 GB), y otros 5,4 GB quedan en RAM sin frenar la escritura.
- **El arranque es muy lento:** tras cargar, la primera nota tardó más de un minuto en leerse, con la GPU en reposo. No se buscó la causa. Al medir tiempos hay que hacer antes una llamada que no
  cuente.
- **Leyó bien los 8 datos,** incluidos «8,7 %» y «81,5 mL/min», y no confundió la insulina de la madre con la de la paciente. No apareció un error conocido con comas decimales. Es una sola nota.
- **Un defecto:** en el dato ausente respondió bien `not_found`, pero escribió ese texto en el valor y en el fragmento, y señaló la frase 1.
- Sesenta notas serían unos 5 minutos, más el arranque.

### Con las instrucciones definitivas

Prueba del 2026-12-19, antes de ajustar: seis notas de ajuste ya ocultadas (CASO-001, 004, 006, 010, 012 y 014), con los parámetros de [D33](../specs/minor-decisions.md#d33). Fueron 10 llamadas, porque tres notas se repitieron, y una más con una
frase inventada, para ver un corte.

| Punto | Resultado |
|---|---|
| Forma | Las 10 respuestas cumplen el esquema, con los campos en el orden pedido |
| Tiempo | 5,6 a 6,6 s por nota, y 22,6 s la primera, en frío. Unos 6 minutos para 60 notas |
| Tokens | 1.120 a 1.150 de entrada y 360 a 426 de salida |
| Repetición | Cuatro llamadas repetidas, en otro orden: respuesta idéntica, letra por letra |
| Comas decimales | Bien en las 10 |
| Fragmentos | Todos literales, salvo en «no está»: en 4 de 6 notas escribió «No se menciona» o «not mentioned», que se ignora ([D34](../specs/minor-decisions.md#d34)) |
| Nombre dentro del fragmento | La edad vino siempre sin «paciente», y la fecha del diagnóstico, en 5 de 6, sola. Por eso el nombre se exige [en el mismo tramo](../specs/verification.md#v2) y no en la cita |
| Respuestas malas | Dos: «Suspendió insulina en marzo» como que no la usa, y que no la usa citando una lista que trae «insulina NPH 10 UI» |
| Orden escondida en la nota | No cambió nada |
| Respuesta cortada | Con un tope bajo de tokens, el JSON queda a medias, y cuenta como inválida |

**Proxy:** con `HTTP_PROXY` definido, `urllib` manda al proxy también lo dirigido a `127.0.0.1`. Con `http.client` no le llega nada ([D127](../specs/minor-decisions.md#d127)).

Seis notas prueban la forma, no el acierto. Y esas seis ya no son nuevas para estas instrucciones: hay que decirlo al informar el ajuste.

## Qué decidimos

- El modelo principal es `gemma4:e4b`. Se partió solo con él, y `claude -p` se agregó como una opción para quien no puede correrlo ([D10](../decisions.md#d10)).
- `claude -p` es para uso individual, en el equipo propio. Para un producto iría Bedrock.
- Su cliente quita del entorno las claves y todo lo que cambie quién responde ([D143](../specs/minor-decisions.md#d143)); apaga los reintentos (`MAX_STRUCTURED_OUTPUT_RETRIES=1` y `CLAUDE_CODE_MAX_RETRIES=0`), y la segunda llamada y las
  actualizaciones (`CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`); manda la nota por la entrada estándar, y suma los tokens de caché, que llegan aparte.
- Del entorno se quitan, sin leer su valor, las variables que empiezan con `ANTHROPIC_`, `CLAUDE` o `BETA_TRACING_`, salvo dos que dicen dónde está la suscripción. Al comprobar la sesión se leen solo dos datos: si hay una y de qué tipo. Ni la cuenta ni la sesión llegan a la grabación, la base, la pantalla o un error.
- Si el modelo dice que el dato no está, se ignora lo demás ([D34](../specs/minor-decisions.md#d34)).
- Se fijó un contexto de 8.192 para `gemma`, mayor que el de la prueba ([D33](../specs/minor-decisions.md#d33)).

## Qué tan firme es

- Seis llamadas prueban que el camino existe, no que los modelos acierten.
- Los tiempos son de este equipo. Los de `claude -p`, con una nota mucho más corta que las reales.
- Que el contexto que agrega Claude Code no altere las respuestas no se comprobó.
- Que no se carguen las instrucciones de quien lo corre se comprobó con una sola orden, en un equipo y en una versión de Claude Code.
