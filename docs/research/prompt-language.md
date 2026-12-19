# Idioma de las instrucciones al modelo con notas en español

Fecha de la investigación: 2026-12-18.

## Pregunta

Para extraer datos a un JSON con esquema en inglés desde notas clínicas en español, ¿escribir las instrucciones en español o en
inglés cambia el acierto o la fidelidad de las citas?

## Respuesta corta

Para extraer datos, el idioma cambia poco: en los dos estudios de extracción en español la diferencia típica va de 0 a 2,4 puntos, en
ambas direcciones. No encontramos mediciones que aíslen el idioma en los modelos actuales (Claude 5.5, Gemma 4, Qwen 3.5).
Las instrucciones y los ejemplos van en español, y los nombres de campos y valores, en inglés. El acierto queda en empate; decide que las
instrucciones se puedan comparar palabra por palabra con los criterios originales.

## Qué encontramos

Los «puntos» son puntos porcentuales de F1 o de acierto. La diferencia es instrucciones en el idioma del texto menos
instrucciones en inglés: un valor positivo favorece al idioma del texto.

### Estudios que incluyen español

| Estudio | Modelos | Tarea | Diferencia | Cercanía al caso |
|---|---|---|---|---|
| [GenSIE 2026, un equipo][1] | Llama 3.2 3B, Salamandra 7B, Qwen2.5 14B | JSON con esquema en inglés desde textos en español | **+2,4**; **−1,3**; **+0,1** | Muy cerca. Solo 40 casos, sin intervalos |
| [GenoVarDis 2024][2] | GPT-3.5 | Entidades biomédicas en español, 9 pares de prompts | Promedio **−0,1** (de −3,6 a +2,2) | Cerca en dominio y tarea; modelo antiguo |
| [Verificación de afirmaciones, 2025][3] | Qwen3, Gemma 3 y Llama 3.1, de 8B a 70B | Clasificación sí/no | Tarea sin describir: **−3,3** (de −13,3 a +6,2). Descrita: **+5,2** (de +2,6 a +13,1; gana en los 6 modelos). Con descripción y ejemplos: **+3,1** (de −2,1 a +11,7) | Mismas familias que los modelos locales, una generación antes. No es extracción |
| [CEDAR, 2026][4] | Gemma 3 27B, Qwen3-VL 8B | Elegir una emoción | Solo texto: **+0,1** y **+0,3**. Con imagen: **−6,2** y **−6,1** | Lejos: tarea subjetiva |
| [P-MMEval, 2024-2025][5] | Modelos abiertos de la época | Comprensión, razonamiento y traducción, varios idiomas | De **−2,0 a +0,3** en comprensión; **+5,7** en traducción | Media: promedio multiidioma |
| [INCLUDE, 2024-2025][6] | GPT-4o, Llama 3.1, Qwen2.5 y otros | Preguntas de examen, 44 idiomas | Casi siempre de **−1 a −2**, con excepciones al pedir razonar paso a paso | Media |
| [Prompt de sistema, 2025][7] | Gemma 3 12B, Llama 3.1 8B, Qwen2.5 7B | Preguntas y razonamiento, 5 idiomas | **+0,6**, marginal según los autores | Media |
| [Instrucciones imperativas, 2026][8] | Claude Haiku 4.5, Gemini 2.0 Flash, DeepSeek V3, Mistral Medium 3.1 | Obedecer un prompt de agente largo, con el usuario escribiendo en inglés | **−11,7**; −2,6; −4,2; +6,2 | Lejos en tarea, pero es la única con un Claude reciente |

- **La redacción pesa más que el idioma.** En [GenoVarDis][2], cambiar la redacción o los ejemplos mueve el F1 de 0,26 a 0,53, con
  instrucciones en inglés. En [verificación de afirmaciones][3], Qwen3 pierde con español si la instrucción es
  escueta (8,3 puntos en 8B y 13,3 en 14B) y gana si la tarea está descrita (3,1 y 4,1).
- **En lenguas romances también hay empate.** Recalculamos la tabla de [«Beyond English»][10] (extracción de entidades; GPT-3.5, Gemini 1.0 y Mixtral)
  para francés, italiano y portugués: 54 pares, diferencia media de 0,06 puntos; el inglés gana 25, pierde 19 y empata 10.
- **Los modelos de 2023 castigaban más al español,** con 8 a 25 puntos a favor del inglés en algunas tareas
  ([GPT-3.5 y Llama 2][9]). Con modelos de 2024-2025 lo habitual es de 0 a 5, con excepciones de 6 a 13.
- **Con razonamiento activado,** Qwen3 8B siguió favoreciendo al inglés, entre 1,0 y 2,5 puntos según la variante (promedio de 20 idiomas, en
  [verificación de afirmaciones][3]).
- **Español no es un idioma de pocos recursos.** En [verificación de afirmaciones][3], con Qwen3 14B y la tarea descrita,
  pasar a la lengua local resta 10,5 puntos en birmano y suma 4,1 en español. «Siempre en inglés» suele venir de promedios con idiomas de pocos recursos.

### Ejemplos, traducción y citas

| Hallazgo | Contexto | Fuente |
|---|---|---|
| Los ejemplos en el idioma del texto rinden mejor: ganan 29 de 36 pares en francés, italiano y portugués. La media de 11 puntos la empuja el italiano (19 a 32); en los otros dos va de 0 a 7 | Extracción de entidades; recálculo propio | [«Beyond English»][10] |
| Traducir el texto al inglés antes de extraer baja el puntaje 0,11, 0,22 y 0,25, sobre 1 | Informes clínicos en holandés, 28 tareas | [Extracción en holandés][13] |
| Con instrucciones en inglés, los modelos «siempre generan respuestas en inglés», y la traducción baja de 30,0 a 24,3 | Tareas de generación, no de copia | [P-MMEval][5] |
| El idioma de salida pedido se respetó solo el 56 % a 63 % de las veces; tendían a quedarse en el del texto | Extracción, modelos de 2023-2024 | [«Beyond English»][10] |
| Al traducir el prompt, el nombre de una herramienta («Explore») pasó a ser un verbo común, y una prueba bajó de 1,00 a 0,22 | Claude Haiku 4.5 | [Instrucciones imperativas][8] |
| Con preguntas en inglés sobre notas en español, los dos médicos coincidieron con la respuesta en 86 de 98 casos (88 %) | GPT-4, solo siete notas en español. Muestra que mezclar funciona, no que sea mejor | [Notas en tres idiomas][15] |

### Qué dicen los fabricantes

[Anthropic][17] no recomienda un idioma para las instrucciones; pide declarar el de entrada y el de salida. Informa el rendimiento en español
como porcentaje del inglés: 99,0 % en Sonnet 5.5 y 98,1 % en Haiku 5.5, con pregunta y respuesta en español y
esfuerzo máximo. Aclara que menos de 1 punto es ruido. Eso indica que entiende el español casi igual, no qué idioma conviene en las instrucciones. Las fichas de [Gemma 4][18] y [Qwen 3.5][19] no dicen nada
al respecto ni separan el español.

### Costo en tokens

| Modelo | Español frente a inglés, mismo contenido | Base |
|---|---|---|
| Qwen2, 2.5 y 3 | 1,52 veces | [Estudio de tokenizadores][22] |
| Gemma 3 | 1,30 veces | [Estudio de tokenizadores][22] |
| Claude Haiku 4.5 y Sonnet 4.6 | 1,59 veces | [Publicación personal][23], un texto de 94 palabras |
| Claude Opus 4.8 | 1,45 veces | [Publicación personal][23], el mismo texto |

Solo crecen las instrucciones: la nota está en español en ambos casos. Mil tokens en inglés serían unos 1.300 a 1.600 en español. No hay
cifras para los modelos actuales.

## Qué decidimos

Instrucciones y ejemplos en español, con campos y valores en inglés. Es una excepción a la regla de escribir el código en inglés, y es la decisión
[D27](../design/minor-decisions.md#d27).

| Opción | Por qué no |
|---|---|
| Todo en español, también campos y valores | El código usa valores en inglés: obligaría a traducir la respuesta y agrega un punto de error |
| Todo en inglés | Los ejemplos no se parecerían a las notas, que es lo que peor respaldo tiene. Habría que traducir criterios y matices clínicos |
| Inglés con ejemplos en español | Alternativa razonable y con menos tokens. Pierde porque obliga a traducir definiciones («suspendió», «antecedente familiar») y cuesta más compararla con los criterios |
| Bilingüe | Ninguna ventaja medida, más del doble de instrucciones y dos versiones que pueden contradecirse. En [otro sistema de GenSIE][26], los prompts más largos empeoraron a los modelos chicos |
| Traducir las notas | Empeora la extracción y rompe la cita literal (R3) |

- **No se parte comparando idiomas.** La prueba descrita abajo queda para el caso de no llegar a la meta de extracción. Lo esperable es que
  diga «no se ve diferencia», y antes conviene mejorar la redacción, que pesa más.
- **Una cita traducida no pasa como dato bueno,** porque el código comprueba que el texto citado esté en la nota
  ([D4](../decisions.md#d4), [D5](../decisions.md#d5)).

## Qué tan firme es

- **Alta:** que la diferencia esperable es chica.
- **Baja:** cuál idioma gana por acierto. Los estudios se contradicen y ninguno compara idiomas en los modelos actuales.
- **Juicio nuestro:** la ventaja de poder comparar las instrucciones con los criterios.
- **Principal indicio en contra:** los 11,7 puntos que perdió Haiku 4.5. Es otra tarea, con traducción automática, tres repeticiones por prueba y un
  evaluador que en parte era el mismo modelo.
- **Sin evidencia:** no hallamos estudios con notas clínicas reales en español que comparen ambos idiomas, ni que midan si las instrucciones en inglés
  provocan citas traducidas o más errores de negación y de familiares.
- **Cautelas de lectura:** en [GenSIE][1], la tabla da +16,2 a Llama 1B, pero el texto la contradice; no se usa. En
  [verificación de afirmaciones][3] no hay intervalos por idioma; sus promedios y los de [GenoVarDis][2] son cálculos propios. En [«Beyond English»][10] el encabezado de las configuraciones es ambiguo y lo
  interpretamos según los resultados en chino.

## Detalle para construir

### Cómo escribir las instrucciones

- Describir la tarea y definir cada valor en español junto a su nombre en inglés: «`discontinued`: la usó y ya la dejó».
- Dejar campos y valores idénticos al esquema, entre comillas invertidas y sin traducir. La salida restringida al esquema evita que el modelo
  responda la categoría traducida.
- Decir que la nota está en español y que el fragmento se copia tal cual, sin traducir ni corregir.
- Preferir frases descriptivas a acumular «NUNCA» y «SIEMPRE», y decir qué hacer en vez de qué no hacer. Lo sugieren [Anthropic][27] y un
  [estudio sin revisión de pares][8].
- Incluir de 3 a 5 ejemplos en español ([Anthropic][27]): una negación, un familiar, un medicamento suspendido y un dato ausente.

### Prueba de idioma, si hace falta

Con unas 60 notas que no sean las etiquetadas oficiales y la respuesta esperada escrita antes. Mismo esquema, mismos ejemplos y misma
configuración. Son 180 llamadas por modelo.

| Variante | Instrucciones | Para qué |
|---|---|---|
| A | Español | La elegida |
| B | Inglés, traducción fiel de A | La comparación |
| A2 | Español, otra redacción con el mismo contenido | Cuánto cambia el resultado solo por redactar distinto |

Se mide: citas literales, citas traducidas, acierto por campo, «no está» cuando sí estaba, errores de negación y de familiar, y tokens.

| Unidad | Las variantes difieren en | Diferencia mínima detectable |
|---|---|---|
| 60 notas, nota completa correcta | 20 % de las notas | 16 puntos |
| 420 decisiones (60 notas por 7 criterios) | 10 % de las decisiones | 4,4 puntos |
| 420 decisiones | 5 % de las decisiones | 3,1 puntos |

Cálculos propios, con prueba pareada al 5 % y 80 % de potencia. Las decisiones de una misma nota no son independientes: en la práctica hay que
contar con 5 a 6 puntos, y calcular el intervalo remuestreando notas completas.

**Regla, fijada antes de medir:** cambiar a inglés solo si B supera a A por 5 puntos o más, el intervalo excluye el cero y la diferencia es
mayor que la de A con A2. Un error que descarte mal a un candidato se mira caso a caso, aunque no alcance significancia. Con 60 notas no se puede
demostrar una diferencia de 1 o 2 puntos, que es la que anticipan los estudios.

## Fuentes

Todas abiertas y leídas en la parte citada, no completas.

- GenSIE 2026, [artículo 2][1] y [artículo 5][26] · [GenoVarDis 2024, artículo 4][2] · [Verificación de afirmaciones, 2025, tablas 2 y 10][3] ·
  [CEDAR, figura 7][4] · [P-MMEval, tabla 4][5] · [INCLUDE, tablas 1, 3 y 4][6] · [Cross-Lingual Prompt Steerability, tabla 2][7] ·
  [Imperative Interference, tabla 5][8] · [Is Translation All You Need?, tablas 10 a 12][9] · [Beyond English][10]
- [Extracción clínica en holandés][13] · [GPT-4 y notas médicas en tres idiomas, Lancet Digital Health, 2025][15] ·
  [Eficiencia de tokenizadores, tabla 4][22] · [Tokens por palabra en 7 idiomas, publicación personal][23]
- Documentación: [Anthropic, soporte multilingüe][17] · [Anthropic, buenas prácticas de prompts][27] · [Gemma 4][18] ·
  Qwen 3.5, [4B][19] y [9B][20]

**No se pudieron abrir:** un estudio de 2026 con 11 modelos abiertos y notas psiquiátricas en español de Colombia (JMIR, e93328), y uno de
*Radiology* sobre informes en varios idiomas.

[1]: https://ceur-ws.org/Vol-4273/GenSIE2026_paper2.pdf
[2]: https://ceur-ws.org/Vol-3756/GenoVarDis2024_paper4.pdf
[3]: https://arxiv.org/html/2509.25138v1
[4]: https://arxiv.org/pdf/2601.13024
[5]: https://arxiv.org/pdf/2411.09116
[6]: https://arxiv.org/pdf/2411.19799
[7]: https://arxiv.org/pdf/2512.02841
[8]: https://arxiv.org/pdf/2603.25015
[9]: https://arxiv.org/html/2403.10258v3
[10]: https://arxiv.org/html/2502.09331v1
[13]: https://arxiv.org/pdf/2507.20859
[15]: https://pmc.ncbi.nlm.nih.gov/articles/PMC12182955/
[17]: https://platform.claude.com/docs/en/build-with-claude/multilingual-support
[18]: https://ai.google.dev/gemma/docs/core/model_card_4
[19]: https://huggingface.co/Qwen/Qwen3.5-4B
[20]: https://huggingface.co/Qwen/Qwen3.5-9B
[22]: https://arxiv.org/pdf/2602.11961
[23]: https://dev.to/savi444/tokens-per-word-gpt-5-vs-claude-vs-gpt-4-measured-across-7-languages-4419
[26]: https://ceur-ws.org/Vol-4273/GenSIE2026_paper5.pdf
[27]: https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices
