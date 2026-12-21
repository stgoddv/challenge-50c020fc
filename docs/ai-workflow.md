# Cómo trabajé con IA

Usé Claude Code con varios agentes, y los dirigí como un líder técnico con su equipo. El diseño y las decisiones son míos; los agentes escribieron el código, las pruebas y los textos.

La IA que funciona dentro del producto es otra cosa, y está [al final](#la-ia-dentro-del-producto).

## Cómo diseñé la solución

Antes de programar conversé cada parte del diseño con los agentes. Muchas veces ya tenía una solución en mente, pero en vez de decírsela les preguntaba cómo lo resolverían ellos. Si proponían algo mejor, lo tomaba; si no, seguía con la mía. Después venían preguntas más dirigidas, para cuestionar y acotar.

Por ejemplo, un agente había agregado la regla de no procesar dos veces la misma nota. Le pregunté de dónde salía: nadie la pedía, y además impedía repetir la medición. [La saqué](decisions.md#d13).

Otra pregunta fue qué nos tocaba decidir a nosotros y qué a la clínica. Por eso los [supuestos](assumptions.md) están escritos como preguntas para ella, aparte de las [decisiones técnicas](decisions.md).

Hice lo mismo con el tradeoff principal. El modelo puede leer mal un dato, así que algo tiene que confirmarlo. Si la confirmación es muy estricta, el médico revisa más casos; si es muy laxa, se cuelan errores. En vez de elegir un punto por la clínica, pedí construir varias opciones, medirlas con las mismas notas y [explicar qué se gana y qué se paga con cada una](README.md#elegir-cómo-se-confirma-un-dato). Así elige ella, con los datos a la vista.

## Qué definí antes de programar

Los [requisitos](specs/requirements.md), los [supuestos](assumptions.md) y la [meta de evaluación](specs/evaluation-plan.md#4-métrica-principal-) se escribieron antes que el código. Con esas especificaciones trabajaron los agentes, y con las reglas de [CLAUDE.md](../CLAUDE.md), que es el archivo que leen al empezar.

## Dónde puse más revisión

En lo que puede descartar mal a un paciente o mostrar un dato personal: ocultar datos, verificar citas y decidir. Cada una tuvo casos límite escritos aparte y más de una revisión. Lo simple llevó menos pasos.

## Quién revisó el código

Un agente programaba y otro distinto buscaba cómo romperlo. En lo delicado, la mayoría de los casos de prueba los escribió un agente que no había visto el código. Cada parte llegó en un pull request con un solo propósito y las pruebas en verde. Otro agente la revisó antes; algunos arreglos finales se comprobaron solo con pruebas. Yo decidí si cada uno se integraba.

Así se hicieron las formas de confirmar un dato:

1. **Un agente las programó,** y las probó solo con notas que ya se conocían.
2. **Otro, sin ver el código, escribió lo que las mide:** [pruebas con respuestas buenas y malas del modelo](../tests/test_second_round_cases.py) y [12 notas nuevas](../data/trap-cases/second-reserved-notes.toml), cada una con su respuesta. Las notas se corrieron por primera vez al medir, con todo congelado.
3. **Un tercero intentó romperlas.** Encontró, por ejemplo, que un límite escrito con palabras, como «VFG por debajo de 30», podía pasar por un resultado. [Ahora no se acepta](specs/verification.md#la-segunda-ronda).

## Qué controles automáticos puse

Un agente suena igual de seguro cuando se equivoca, así que las reglas escritas no bastan:

- **[CI](../.github/workflows/checks.yml).** Cada pull request corre las pruebas y el linter, y busca secretos y dependencias con fallas conocidas.
- **[Hook de git](../.githooks/pre-push).** Rechaza las subidas directas a `main`.
- **[Guardia de los agentes](../.claude/hooks/guard.py).** Bloquea los comandos que mostrarían las notas con respuesta oficial, y los que aprueban o integran un pull request. Detiene descuidos, no a quien quiera rodearlo.
- **Notas reservadas para medir.** Son las 30 con respuesta oficial. Los agentes no las leyeron mientras construían; solo conocían lo que el paquete de datos publica como ejemplo de dos de ellas. Para comprobar que no quedara un dato personal a la vista, la lista de esos datos la hizo un modelo local, después de las corridas ([D149](specs/minor-decisions.md#d149)).

## Algunas correcciones

Unas partieron de una pregunta mía; otras, de una prueba o de la revisión de otro agente.

| Qué se propuso | Qué decidí | Por qué | Dónde se ve |
|---|---|---|---|
| 19 reglas propias para interpretar las notas | Probarlas una por una con las notas de desarrollo. Quedaron 6 | 12 no se usaban nunca, y otra dejaba en duda a dos pacientes que el estudio descarta | [Las 6 reglas](specs/verification.md#las-reglas) y [las que no se construyeron](specs/possible-rules.md) |
| Si la nota trae dos exámenes, usar el más reciente | Si llevan a valores distintos, el paciente queda en «revisar» | El estudio no dice cuál vale, y elegir mal podía descartar a un candidato | [Ejemplo 11](specs/verification.md#ejemplos-que-fijan-el-comportamiento) y [su prueba](../tests/test_eligibility_mentions.py) |
| Una regla para leer rangos, como «HbA1c 7,2 - 7,8 %» | No agregarla, y dejarla anotada | Ninguna nota de desarrollo trae uno | [Posibles reglas](specs/possible-rules.md) |
| Buscar dependencias con fallas con la versión instalada de la herramienta | Fijar otra versión | Probada con un paquete vulnerable, terminaba en verde sin revisar nada | [D115](specs/minor-decisions.md#d115) |
| Mostrar el margen de error con las notas de desarrollo | Mostrarlo solo en la medición oficial | El sistema ya conocía esas notas: el margen prometería un acierto que nadie midió | [D132](specs/minor-decisions.md#d132) |

## La IA dentro del producto

Cuando el sistema corre, un modelo de lenguaje lee la nota y copia los datos que encuentra. No conoce los límites del estudio ni decide, y por defecto el código comprueba en la nota todo lo que responde.

Sus [instrucciones](../src/trial_screening/assistant/instructions.md), con ejemplos, están en un solo archivo, y las [preguntas de la segunda ronda](../src/trial_screening/assistant/second-questions.toml), en otro. Con las notas de desarrollo [no hubo que cambiarlas](specs/build-plan.md#ajustar-el-modelo). Después de la primera medición se agregó una palabra, «insulinoterapia» ([D150](specs/minor-decisions.md#d150)).
