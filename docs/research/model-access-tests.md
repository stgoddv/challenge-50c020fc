# Dos formas de usar un modelo sin pagar por llamada

Prueba del 2026-12-18. Seis llamadas con notas inventadas, tres por canal: cinco extraen datos y una de `claude -p` solo mira qué contexto agrega. Además, la lectura de la documentación oficial. Comprueba que funciona y cuánto tarda; **no mide calidad.**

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

Las llamadas gastan del cupo normal de la suscripción, comprobado en la cuenta. Mientras corre una medición no conviene usar ese cupo para otra cosa.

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

Prueba del 2026-12-19, antes de ajustar: seis notas de ajuste ya ocultadas (CASO-001, 004, 006, 010, 012 y 014), con los parámetros de [D33](../design/minor-decisions.md#d33). Fueron 10 llamadas, porque tres notas se repitieron, y una más con una
frase inventada, para ver un corte.

| Punto | Resultado |
|---|---|
| Forma | Las 10 respuestas cumplen el esquema, con los campos en el orden pedido |
| Tiempo | 5,6 a 6,6 s por nota, y 22,6 s la primera, en frío. Unos 6 minutos para 60 notas |
| Tokens | 1.120 a 1.150 de entrada y 360 a 426 de salida |
| Repetición | Cuatro llamadas repetidas, en otro orden: respuesta idéntica, letra por letra |
| Comas decimales | Bien en las 10 |
| Fragmentos | Todos literales, salvo en «no está»: en 4 de 6 notas escribió «No se menciona» o «not mentioned», que se ignora ([D34](../design/minor-decisions.md#d34)) |
| Nombre dentro del fragmento | La edad vino siempre sin «paciente», y la fecha del diagnóstico, en 5 de 6, sola. Por eso el nombre se exige [en el mismo tramo](../design/verification.md#v2) y no en la cita |
| Respuestas malas | Dos: «Suspendió insulina en marzo» como que no la usa, y que no la usa citando una lista que trae «insulina NPH 10 UI» |
| Orden escondida en la nota | No cambió nada |
| Respuesta cortada | Con un tope bajo de tokens, el JSON queda a medias, y cuenta como inválida |

**Proxy:** con `HTTP_PROXY` definido, `urllib` manda al proxy también lo dirigido a `127.0.0.1`. Con `http.client` no le llega nada ([D127](../design/minor-decisions.md#d127)).

Seis notas prueban la forma, no el acierto. Y esas seis ya no son nuevas para estas instrucciones: hay que decirlo al informar el ajuste.

## Qué decidimos

- Se parte solo con `gemma4:e4b`. `claude -p` se agrega si no alcanza ([D10](../decisions.md#d10)).
- `claude -p` sería para ajustar y medir en el equipo propio. Para usuarios iría Bedrock.
- Si se agrega, su adaptador quita `ANTHROPIC_API_KEY` del entorno, porque con ella cobraría por API; apaga los reintentos (`MAX_STRUCTURED_OUTPUT_RETRIES=1` y `CLAUDE_CODE_MAX_RETRIES`), la segunda llamada
  (`CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`) y las actualizaciones (`DISABLE_AUTOUPDATER=1`); manda la nota por la entrada estándar, y suma los tokens de caché, que llegan aparte.
- Si el modelo dice que el dato no está, se ignora lo demás ([D34](../design/minor-decisions.md#d34)).
- Se fijó un contexto de 8.192 para `gemma`, mayor que el de la prueba ([D33](../design/minor-decisions.md#d33)).

## Qué tan firme es

- Seis llamadas prueban que el camino existe, no que los modelos acierten.
- Los tiempos son de este equipo. Los de `claude -p`, con una nota mucho más corta que las reales.
- Que el contexto agregado no altere las respuestas no se comprobó.
- Que `--safe-mode` no cargue archivos locales se deduce del conteo de tokens.
