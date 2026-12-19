# Extraer datos con cita literal desde notas clínicas

Investigación del 2026-12-18. Revisión de publicaciones y documentación. No se ejecutó ningún modelo: las pruebas de acceso están en
[model-access-tests.md](model-access-tests.md).

## Pregunta

¿Cómo se obtienen siete datos de una nota clínica corta en español, cada uno con una cita que no pueda ser inventada, y cuántas llamadas
al modelo hacen falta?

## Respuesta corta

Si la nota va con sus frases numeradas y el modelo responde con el número, la frase la copia el código y siempre existe. El modelo todavía
puede elegir la frase equivocada, y eso se verifica aparte. Conviene que el modelo entregue el dato y no el veredicto, y una sola llamada es
un punto de partida razonable para siete campos en unas 100 palabras. No encontramos un estudio con notas de ese largo en español: hay que
medirlo.

## Qué encontramos

### Una cita pedida por instrucciones a veces se altera

| Fuente | Qué se midió | Resultado |
|---|---|---|
| [Johns Hopkins, 2026](https://arxiv.org/abs/2609.15964) | 14 modelos, 222 preguntas sobre guías clínicas, cita pedida solo con instrucciones | Literales, con normalización leve: Opus 5 y Gemini 3.8 Flash 100 %, Sonnet 5 98,9 %, GPT-5.4 97,4 %, GLM-4.7 Flash 78,8 %, Haiku 4.5 69,0 %, GPT-4.1 mini 66,2 % |
| [Show Your Work, 2026](https://doi.org/10.64898/2026.03.03.26346690) | GPT-5.2, Gemini 3 Flash y Opus 4.5 en 200 resúmenes de ensayos | 83,3 % a 91,2 % de respuestas con cita literal; 48,0 % a 78,8 % con respaldo real, según un modelo juez |
| [Lifen, 2025](https://lifen.substack.com/p/improving-llm-reliability-in-healthcare) (fuente comercial) | GPT-3.5, GPT-4 y GPT-4o en documentos médicos | 78 % a 90 % literales; 92 % a 97 % tolerando diferencias leves |
| [Universidad de Illinois, 2026](https://arxiv.org/abs/2604.23059) | Llama 3.3 70B y 3.1 8B en notas obstétricas | El 70B casi no inventó, pero parafraseó y corrigió errores de tipeo. El 8B inventó más con instrucciones largas |

Nuestra lectura: los modelos grandes copian bien y los chicos fallan bastante más. La falla frecuente no es inventar, sino corregir una tilde,
expandir una abreviatura o unir dos trozos. No hay cifras publicadas para Haiku 5.5 ni para los modelos locales.

### Señalar la frase recupera más que copiarla, con algo de texto de más

- [SafeLLM (University College London, 2026)](https://arxiv.org/abs/2606.12897) comparó copiar texto con elegir números de línea en guías
  clínicas. Los números recuperaron más contenido, en modelos grandes y chicos, y trajeron más texto del necesario: 109 palabras contra 45
  en una prueba. En notas de 80 a 103 palabras ese exceso debería ser menor, porque una frase es corta (inferencia nuestra).
- [TrialGPT (2024)](https://arxiv.org/abs/2307.15051v5), con GPT-4, ya usaba números de frase: 90,1 % de precisión y 87,9 % de cobertura,
  similar a los expertos.

### Lo ausente y lo ambiguo concentran los errores

- **Permitir «vacío» no basta.** En Lifen, cuando el dato no existía, GPT-4 y GPT-4o igual citaron algo en 57 % a 59 % de los casos. Son modelos
  antiguos: sirve como advertencia, no como pronóstico.
- **Completar lo que falta es el error más común al clasificar.** En [VERDICT (2026)](https://arxiv.org/abs/2609.03366), 53 % de los 59 errores
  revisados vino de cómo se resolvió la información faltante, y 17 % de interpretar mal el texto.
- **La frontera difícil es «dice que no» frente a «no lo menciona».** Con esas opciones por separado, el acuerdo entre tres redacciones fue
  moderado (kappa mediano de 0,68 y 0,69). Al reducirlas a dos, casi todo el desacuerdo desapareció
  ([2026](https://arxiv.org/abs/2606.05970)).
- **Lo hipotético y lo familiar cuestan más que la negación simple.** En el corpus i2b2, en inglés, GPT-4o logró F1 de 0,937 en afirmado, 0,891 en
  negado, 0,805 en «otra persona» y 0,677 en hipotético ([2025](https://arxiv.org/abs/2503.17425)). Los autores venden un producto rival.

### Separar el dato de la decisión

- VERDICT separa lectura y decisión, fue el más exacto entre los sistemas comparados y aplicó la regla siempre igual. Entre los que deciden
  solos, al corregir la razón declarada del rechazo, el mejor cambió su decisión solo en 65 % de los casos.
- [TrialTriage (2026)](https://formative.jmir.org/2026/1/e100779) es el caso más parecido: un modelo extrae variables, un motor aplica 7
  criterios y hay tres salidas. Acertó 90 de 90, pero en casos sintéticos alineados con las mismas reglas. Sus autores lo llaman prueba de concepto.
- Un motor lógico no mejora por sí solo: otro sistema con motor formal quedó entre 0,10 y 0,27 puntos de F1 por debajo de VERDICT. Importa
  cómo se trata lo ausente.

### Cuántas llamadas

| Estudio | Comparación | Resultado |
|---|---|---|
| [Stanford, 2024](https://arxiv.org/abs/2402.05125v3) | 13 criterios juntos o de a uno, GPT-4, nota por nota | Juntos: F1 micro 0,93 y US$133. De a uno: 0,92 y US$781 a US$1.022 |
| [Weill Cornell, 2026](https://arxiv.org/abs/2604.13502) | 5 temas sociales, un prompt o uno por tema, 30 notas | Un prompt: mejor F1 (0,806). Separados: mejor cobertura (0,810) |
| [Mount Sinai, 2024](https://pmc.ncbi.nlm.nih.gov/articles/PMC11574261/) | 2 a 150 preguntas por llamada, notas de 400 a 500 tokens | Los mejores modelos aguantaron hasta unas 50; los débiles cayeron antes |
| [CaseReportBench, 2025](https://arxiv.org/abs/2505.17265) | Prompt único o por categoría, casos clínicos densos | El único fue claramente peor: 28 % contra 56 % en Qwen2.5 7B |
| [Erasmus MC, 2025](https://arxiv.org/abs/2511.10658) | 15 modelos abiertos, 6 estrategias, 3 idiomas | Dividir en pasos dependientes: +12,7 % sobre lo básico, con 37,6 s contra 4,5 s por informe |

Los estudios no coinciden. Lo atribuimos al largo del texto, a los modelos débiles y a los campos abiertos. Con un modelo local chico, dividir tiene
más sentido que con uno de nube.

### El esquema garantiza la forma, no la verdad

[OpenAI](https://developers.openai.com/api/docs/guides/structured-outputs) y
[Google](https://aistudio.google.com/docs/structured-output) lo advierten en su documentación. Un JSON puede quedar cortado si se llega al máximo
de tokens, y hay un [reporte en Ollama](https://github.com/ollama/ollama/issues/20223) con `gemma4:e4b` donde un precio con coma decimal («12,90»)
produjo un JSON válido con basura en el campo. Ocurrió en CPU, no se reprodujo en GPU y se corrigió al repetir el esquema dentro de las
instrucciones. Es un solo caso, pero el mismo formato que «8,2 %».

## Qué decidimos

| Tema | Decisión | Qué se descartó y por qué |
|---|---|---|
| Quién decide | El modelo extrae y el código evalúa ([D2](../decisions.md#d2)) | Pedir el veredicto: la regla queda escondida en las instrucciones |
| Llamadas | Una para los 7 criterios ([D3](../decisions.md#d3)). Dividir, solo si no se llega a la meta | Una por criterio desde el inicio: en Stanford costó unas 6 a 8 veces más sin mejorar el F1 |
| Cita | Un fragmento corto que el modelo copia y el código busca en la nota ([D39](../design/minor-decisions.md#d39)) | Ver la tabla siguiente |
| Números y fechas | Se copian como están escritos y los interpreta el código ([D5](../decisions.md#d5)) | Que el modelo entregue el número o la fecha ya convertidos: puede «corregir» el dato sin que se note |
| Estados | Tres: `found`, `not_found` y `unclear` ([D35](../design/minor-decisions.md#d35)). Una negación va en el dato, y una suspensión es `unclear` | Los cinco que proponía la investigación (afirmado, negado, no mencionado, no claro, contradictorio): juntan si el dato está con lo que la nota dice de él |
| Falla técnica | «No procesada» ([D6](../decisions.md#d6)) | Mandarla a «revisar», como proponía la investigación: confunde una falla con una duda clínica |
| Modelo | `gemma4:e4b` local. Haiku 5.5 con suscripción, como una opción para quien no puede correrlo ([D10](../decisions.md#d10)) | Partir con Bedrock, que cobra cada prueba |
| Herramientas | Llamada directa, con un archivo por canal ([D24](../design/minor-decisions.md#d24)). Pydantic, que era lo decidido, no se usó al construir: con tres campos de texto por dato no hizo falta ([D126](../design/minor-decisions.md#d126)) | LangChain, Pydantic AI, Instructor, BAML y LiteLLM: sobran para una llamada |

Formas de citar que se descartaron o quedaron como alternativa:

| Forma | Garantía de que sea literal | Por qué no |
|---|---|---|
| Pedir el texto y confiar | Ninguna | Falla entre 0 % y 34 %, según el modelo (Johns Hopkins) |
| Pedir el número de la frase | Total: la cita sale de la nota | Es lo que más respalda la investigación, pero en guías clínicas en inglés. En notas de 80 a 200 palabras solo ayuda si el mismo trozo aparece dos veces. Queda como alternativa |
| Pedir la cita completa y buscarla con código | Total, si se rechaza lo que no calza | No siempre cabe en un aviso de 60 palabras. El fragmento corto funciona igual |
| Pedir la posición en caracteres | Ninguna | Los modelos leen tokens, no caracteres (inferencia). No hay una medición reciente |
| [Función de citas de Anthropic](https://platform.claude.com/docs/en/build-with-claude/citations) | Apunta a texto real | No se combina con salida estructurada (error 400, [también en Bedrock](https://docs.aws.amazon.com/bedrock/latest/userguide/structured-output.html)), y Ollama no la admite |
| Restringir la generación a trozos de la nota | Total | Exige motores compatibles. No la vimos en Ollama ni en las API de nube revisadas |
| Búsqueda aproximada | Ninguna por sí sola | Sirve para ubicar, no para aprobar. Ver [quote-verification.md](quote-verification.md) |

La investigación proponía probar primero `gemma4:e4b`, aunque estimaba que no cabría entero en una GPU de 6 GB y que `qwen3.5:4b` era la alternativa que sí. La
prueba en el equipo mostró que `gemma4:e4b` corre a una velocidad suficiente, y por eso es el modelo local elegido.

## Qué tan firme es

- **Bien respaldado:** que una cita literal no prueba respaldo (dos estudios de 2026) y que un JSON válido puede traer datos falsos (documentación
  de los proveedores).
- **Medido en otro contexto:** los números de frase, en guías clínicas en inglés; la cantidad de llamadas, en textos más largos y casi todo en
  inglés. No hay un experimento directo con notas cortas y siete campos.
- **No se traslada a fichas reales:** en [MIMIC-CTRL-2026](https://aclanthology.org/2026.findings-emnlp.1297.pdf), un prompt básico pasó de kappa
  0,84 en datos simples a 0,06 en historias reales largas; con mejor preparación, hasta 0,50. Un buen resultado en notas ficticias cortas no
  predice el rendimiento en la práctica.
- **Pista para modelos locales:** en notas en francés, modelos abiertos de 8B a 24B lograron F1 de 99,8 % en búsqueda simple y 0,35 en eventos
  adversos ([2026](https://doi.org/10.2196/86453)). Bien en lo explícito, mal en lo que exige interpretar.
- **Sin confirmar:** el rendimiento de cualquier modelo actual en notas chilenas; la calidad de Gemma 4 en extracción clínica en español; la tasa de
  citas literales de Haiku 5.5 y Sonnet 5.5; y el efecto de pedir la cita antes que el dato.
- **Opinión nuestra:** las lecturas marcadas como tales, las razones por las que los estudios no coinciden y que siete campos sean pocos.
- Varias fuentes son preprints, o no confirmamos su revisión por pares: Show Your Work, Illinois, SafeLLM, VERDICT, Weill Cornell, Erasmus MC,
  patología pediátrica y el estudio de redacciones.

## Detalle para construir

**Corte en frases**
- No cortar en «Dr.», «Sra.», «HbA1c 8.2» ni «aprox.».
- Guardar inicio y fin de cada frase sobre el texto original, sin limpiarlo.
- Una frase mal cortada sigue siendo literal, solo queda menos clara.

**Esquema**
- Todos los campos obligatorios, objetos cerrados, listas de valores y enteros. Texto simple con cadena vacía en vez de «texto o nulo».
- Orden sugerido: frase, texto copiado, estado, dato. La evidencia viene de tareas de razonamiento, no de extracción
  ([Structure Tax, 2026](https://aclanthology.org/2026.aacl-long.209.pdf)), pero no cuesta nada.
- No agregar un campo «razona paso a paso»: [Anthropic](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) avisa que puede
  provocar un rechazo. Tampoco poner datos de salud en nombres ni valores del esquema, porque queda en caché.
- Repetir el esquema dentro de las instrucciones y validar siempre con Pydantic, además de comprobar que el texto copiado esté en la frase. Al construirlo se valida
  siempre, pero sin Pydantic, y el esquema no se repite: las comas salieron bien en [la prueba](model-access-tests.md#con-las-instrucciones-definitivas). Si ese error aparece, es lo primero que se prueba.

| Canal | Límites relevantes |
|---|---|
| Anthropic directo | Hasta 24 campos opcionales y 16 con tipos combinados. Los obligatorios salen primero. Puede cambiar mayúsculas de una lista cerrada |
| Bedrock | 12 opcionales y 16 combinados. Sin mínimos, máximos ni largo de texto. `additionalProperties: false` en cada objeto. La primera llamada puede tardar unos 90 s; esperar al menos 120 s |
| [Ollama](https://docs.ollama.com/capabilities/structured-outputs) | Recomienda validar y usar temperatura 0. El [contexto por defecto](https://docs.ollama.com/context-length) es de 4.096 tokens con menos de 24 GB de VRAM: se fija en 8.192 |
| [llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md) | Omite sin avisar lo que no admite. `minimum` y `maximum` solo en enteros; `pattern` debe empezar con `^` y terminar con `$`. No confirmamos que Ollama tenga los mismos límites |

**Instrucciones**
- Definir cada campo con sus casos límite. En patología pediátrica, las guías por campo mejoraron 7 % a 19 % y los ejemplos 6 % a 38 %, sin
  sumarse ([2026](https://arxiv.org/abs/2604.04168), modelos chicos).
- De 3 a 5 ejemplos variados, según Anthropic, que incluyan una ausencia, una negación y una contradicción. Hay evidencia en contra: en Stanford, un
  ejemplo largo bajó hasta 0,06 el F1 macro de GPT-4.
- Instrucciones cortas para el modelo chico. El idioma se trata en [prompt-language.md](prompt-language.md).
- Haiku 5.5 y Sonnet 5.5 [rechazan](https://platform.claude.com/docs/en/models/haiku-5-5/migration-guide) `temperature`, `top_p` y `top_k`. En Ollama
  siguen vigentes. Ni con temperatura 0 un servicio compartido asegura la misma respuesta: un experimento obtuvo 80 textos distintos en 1.000
  intentos ([2025](https://thinkingmachines.ai/blog/defeating-nondeterminism-in-llm-inference/)).

**Orden escrita dentro de la nota.** El sistema no tiene herramientas, así que lo peor que logra es alterar una clasificación. Se contiene con salida
cerrada, la nota delimitada como dato, la decisión en el código y casos de prueba. En [MPIB (2026)](https://arxiv.org/abs/2602.06268) las defensas
redujeron los ataques directos de 65,7 % a 50,7 % en Qwen 2.5 72B, sin eliminarlos. No mide extracción con esquema cerrado.

**Casos que conviene probar**

| Riesgo | Ejemplo |
|---|---|
| Alcance de la negación | «no usa metformina, sí insulina» |
| Suspendido y futuro | «suspendió insulina en marzo», «iniciará insulina» |
| Familiar | «madre con DM2 insulinorrequirente» |
| Negación de otra cosa | «sin hipoglicemias» no dice nada sobre insulina |
| Formato del número | «8,2» y «8.2»; HbA1c de 66 mmol/mol; «VFG > 60» |
| Fecha parcial | «dg 2019», «hace 5 años» |
| Varios valores | HbA1c de marzo y de agosto |
| Abreviaturas | DM2, ERC, FUR; «s/» puede ser «sin» o «según» |

**Errores que se cuentan por separado**

| Error | Definición | Denominador |
|---|---|---|
| Inventó | Da un valor y la nota no lo menciona | Datos ausentes |
| Omitió | Dice que no está y sí está | Datos presentes |
| Valor incorrecto | Está, pero lo leyó mal | Datos presentes |
| Cita no literal | No es parte exacta de la nota | Citas entregadas |
| Cita que no respalda | Es literal, pero no sostiene el dato | Citas literales, con revisión humana |
| Estado incorrecto | Confunde negado, futuro, pasado o familiar | Datos presentes |

**Costo equivalente por nota en Bedrock.** Supone 1.800 tokens de entrada (nota de unos 300; instrucciones, esquema y ejemplos, 1.500) y 700 de salida. Son
estimaciones: el valor real sale de los tokens informados. Precios globales sin impuestos, publicados el 2026-12-11, en US$ por millón de tokens:
Haiku 5.5, 0,10 de entrada y 0,50 de salida; Sonnet 5.5, 2 y 10. La separación entre precio global y geográfico se dedujo de la
[tabla de AWS](https://aws.amazon.com/bedrock/pricing/).

| Diseño | Tokens (entrada / salida) | Haiku 5.5 | Sonnet 5.5 |
|---|---|---|---|
| Una llamada | 1.800 / 700 | US$0,0005 | US$0,0106 |
| Una llamada y 1.500 tokens de razonamiento | 1.800 / 2.200 | US$0,0013 | US$0,0256 |
| Siete llamadas | 4.200 / 1.400 | US$0,0011 | US$0,0224 |
| Tres respuestas y voto | 5.400 / 2.100 | US$0,0016 | US$0,0318 |

Sesenta notas con una llamada: US$0,03 con Haiku 5.5 y US$0,64 con Sonnet 5.5. El razonamiento viene activado y se cobra como salida; en Bedrock, Haiku 5.5
permite apagarlo y Sonnet 5.5 no del todo.

**Modelos locales, como alternativas al elegido en [D10](../decisions.md#d10).** Todos con licencia Apache 2.0, tamaños del 2026-12-18
([qwen3.5](https://ollama.com/library/qwen3.5/tags), [gemma4](https://ollama.com/library/gemma4/tags)).

| Modelo | Archivo | ¿Cabe entero en 6 GB? (estimado) | MMMLU, según su fabricante |
|---|---|---|---|
| `qwen3.5:4b-q4_K_M` | 3,3 GB | Sí, con margen | 76,1 |
| `gemma4:e4b` | 9,6 GB | Se estimó que no; [la prueba](model-access-tests.md) puso sus 43 capas en la GPU | 76,6 |
| `qwen3.5:9b-q4_K_M` | 6,6 GB | No entero | 81,2 |
| `gemma4:12b-it-qat` | 7,2 GB | No, repartido | 83,4 |

MMMLU mide conocimiento general en varios idiomas, no extracción ni español clínico. La estimación de si caben ya falló una vez. En `qwen3.5:9b` sin razonamiento hay un
[reporte](https://github.com/ollama/ollama/issues/19350) de que el esquema no se aplicaba (Ollama 0.32.8, cerrado el 2026-11-16); no lo comprobamos en la versión actual.

**Para un uso real en Bedrock** (documentación revisada el 2026-12-18)
- Desde São Paulo, Haiku 5.5 se ofrece solo como «global», es decir, puede procesarse en cualquier parte del mundo. gpt-oss-120b, gpt-oss-20b y
  Ministral 14B se procesan dentro de São Paulo.
- La región de Chile se anunció abierta el 2026-12-14, y Bedrock llegaría «dentro del primer año»
  ([AWS](https://aws.amazon.com/blogs/infrastructure-sustainability/now-open-aws-south-america-chile-region/)).
- Existe un modo de [retención cero](https://docs.aws.amazon.com/bedrock/latest/userguide/data-retention.html) (`none`), por cuenta o proyecto. No confirmamos
  que Haiku 5.5 lo acepte.
- En local, evitar los modelos con sufijo `cloud` y fijar [`OLLAMA_NO_CLOUD=1`](https://docs.ollama.com/faq).

## Fuentes

**Texto abierto, con las cifras buscadas en él:** [Johns Hopkins, Verifiable by Construction](https://arxiv.org/abs/2609.15964) ·
[Stanford, Zero-Shot Clinical Trial Patient Matching](https://arxiv.org/abs/2402.05125v3) ·
[Anthropic, citas](https://platform.claude.com/docs/en/build-with-claude/citations) ·
[AWS, salida estructurada](https://docs.aws.amazon.com/bedrock/latest/userguide/structured-output.html) ·
[Ollama, salida estructurada](https://docs.ollama.com/capabilities/structured-outputs) ·
[Ollama, reporte 20223](https://github.com/ollama/ollama/issues/20223)

**Abiertas, leídas solo en las partes relevantes:** [Illinois](https://arxiv.org/abs/2604.23059) · [SafeLLM](https://arxiv.org/abs/2606.12897) ·
[TrialGPT](https://arxiv.org/abs/2307.15051v5) · [VERDICT](https://arxiv.org/abs/2609.03366) ·
[redacciones y acuerdo](https://arxiv.org/abs/2606.05970) · [negación en i2b2](https://arxiv.org/abs/2503.17425) ·
[Weill Cornell](https://arxiv.org/abs/2604.13502) · [CaseReportBench](https://arxiv.org/abs/2505.17265) ·
[Erasmus MC](https://arxiv.org/abs/2511.10658) · [Structure Tax](https://aclanthology.org/2026.aacl-long.209.pdf) ·
[patología pediátrica](https://arxiv.org/abs/2604.04168) · [MPIB](https://arxiv.org/abs/2602.06268) ·
[MIMIC-CTRL-2026](https://aclanthology.org/2026.findings-emnlp.1297.pdf) ·
[Anthropic, salida estructurada](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) ·
[Anthropic, buenas prácticas](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices) ·
[Anthropic, migración a Haiku 5.5](https://platform.claude.com/docs/en/models/haiku-5-5/migration-guide) ·
[OpenAI](https://developers.openai.com/api/docs/guides/structured-outputs) · [Google](https://aistudio.google.com/docs/structured-output) ·
[llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md) · [Ollama, contexto](https://docs.ollama.com/context-length) y
[preguntas frecuentes](https://docs.ollama.com/faq) ·
[AWS, ficha de Haiku 5.5](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-haiku-5-5.html) y
[de Sonnet 5.5](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-5-5.html) ·
[AWS, precios](https://aws.amazon.com/bedrock/pricing/) ·
[AWS, retención](https://docs.aws.amazon.com/bedrock/latest/userguide/data-retention.html) ·
[AWS, región de Chile](https://aws.amazon.com/blogs/infrastructure-sustainability/now-open-aws-south-america-chile-region/)

**Solo el resumen:** [Show Your Work](https://doi.org/10.64898/2026.03.03.26346690) · [TrialTriage](https://formative.jmir.org/2026/1/e100779) ·
[modelos abiertos en un hospital suizo](https://doi.org/10.2196/86453). El sitio de JMIR no respondió; se leyeron en PubMed.

**Con una herramienta que resume la página:** [Lifen](https://lifen.substack.com/p/improving-llm-reliability-in-healthcare) ·
[Mount Sinai](https://pmc.ncbi.nlm.nih.gov/articles/PMC11574261/) ·
[Defeating Nondeterminism](https://thinkingmachines.ai/blog/defeating-nondeterminism-in-llm-inference/)
