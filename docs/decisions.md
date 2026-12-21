# Decisiones principales

Lo que elegimos para construir el sistema, es técnico y tenía una alternativa razonable. Cada decisión se define solo aquí; los demás documentos, el
código y las pruebas la citan por su código.

- **D1 a D17**, en esta página: las que dan forma al sistema. Cada una dice qué se decidió, por qué, qué se descartó y qué cuesta.
- **D18 en adelante**, en [decisiones menores](specs/minor-decisions.md): los detalles de implementación, en una tabla.
- Lo que no es técnico y le corresponde responder a la clínica está en [supuestos](assumptions.md).

Los códigos no se reutilizan, y puede haber saltos en la numeración. Si al construir una regla cambia o queda fuera, se actualiza aquí en
el mismo cambio: este documento describe lo que se construyó, no lo que se pensó.

**Cómo se decidió.** Primero, qué dicen los requisitos. Si no lo resuelven, se comparan varias opciones por lo que se gana y lo que se pierde, y pesan en
este orden: no descartar mal a un paciente, no mostrar un dato personal, y ser simple y comprobable. Donde se puede medir, se parte por la opción más
simple y se cambia solo si una prueba lo pide ([qué se probaría primero](specs/build-plan.md#si-algo-falla)). Donde es una garantía, o donde una falla no se notaría, se toma la más segura desde el
comienzo. Lo marcado **por probar** es un punto de partida que las pruebas pueden cambiar. Hasta ahora se ha medido solo con las notas de desarrollo ([qué dio](specs/build-plan.md#ajustar-el-modelo)), no con las oficiales.

| # | Decisión | Estado |
|---|---|---|
| [D1](#d1) | Se usa un LLM, aunque contra la regla simple se espera un empate | Vigente |
| [D2](#d2) | El modelo extrae; el código evalúa y decide | Vigente |
| [D3](#d3) | Una sola llamada por nota, sin agentes, RAG ni framework | Vigente |
| [D4](#d4) | Dos lectores, el modelo y el código, que deben coincidir | Vigente |
| [D5](#d5) | Números y fechas: el modelo los copia y el código los interpreta | Vigente |
| [D6](#d6) | Una falla técnica no es un resultado clínico | Vigente |
| [D7](#d7) | Los datos personales se ocultan con reglas, en el propio equipo | Por probar |
| [D8](#d8) | Una segunda revisión, con otras reglas, autoriza cada envío | Vigente |
| [D9](#d9) | El texto de la nota no se copia a nuestra base | Vigente |
| [D10](#d10) | El modelo principal corre en el propio equipo: `gemma4:e4b`. Claude es una opción | Vigente |
| [D11](#d11) | Solo dos piezas intercambiables, y una grabación para correr sin costo | Vigente |
| [D12](#d12) | Todo se guarda en SQLite | Vigente |
| [D13](#d13) | Cada corrida guarda su propio resultado y no pisa las anteriores | Vigente |
| [D14](#d14) | Se construyen comandos, sin API por ahora | Vigente |
| [D15](#d15) | Los avisos se arman con una plantilla en código | Vigente |
| [D16](#d16) | Métrica principal detrás de condiciones obligatorias, a ciegas y con todo congelado | Vigente |
| [D17](#d17) | La regla simple hace el mismo recorrido que el asistente | Vigente |

## Qué hace el modelo y qué hace el código

<a id="d1"></a>
### D1. Se usa un LLM, aunque contra la regla simple se espera un empate

- **Decisión.** Un modelo de lenguaje extrae los datos de la nota, aun sabiendo que en las 30 notas oficiales probablemente no supere a una regla de
  palabras clave.
- **Por qué.** Las notas del paquete son muy parecidas entre sí: en las 30 sin etiqueta, una regla corta coincidió con la lectura completa de un agente en
  todas. Un modelo se justifica por frases como «suspendió insulina» o «su madre usa insulina»: una lista de palabras lee un uso y descarta, y con un modelo que las
  entienda el caso va a «revisar». Eso se prueba con los [casos propios](../data/trap-cases/README.md), no con las notas oficiales.
- **Alternativas.** Solo reglas: es más barato y quizás acierte lo mismo aquí, pero es justo aquello contra lo que pide compararse R8, y falla con cada forma
  de escribir que nadie previó.
- **Costo.** Más piezas, más lento, y una salida que hay que verificar. Si tampoco en los casos propios se nota la diferencia, se dice.

<a id="d2"></a>
### D2. El modelo extrae; el código evalúa y decide

- **Decisión.** El modelo entrega el dato de cada criterio y la frase que lo respalda. No conoce los umbrales ni da veredictos. El código aplica las reglas del
  estudio y clasifica.
- **Por qué.** La regla queda a la vista, en un solo lugar, da siempre lo mismo y se prueba sin modelo: son 2.916 combinaciones de valores y se recorren todas. Lo
  incierto queda encerrado en un paso.
- **Alternativas.** Pedirle el veredicto al modelo: es menos código, pero la regla queda escondida en las instrucciones, cambia con el modelo y no se puede
  probar de forma exhaustiva.
- **Costo.** Hay que diseñar qué se extrae de cada criterio, y traducir cada situación a un valor con una tabla.

<a id="d3"></a>
### D3. Una sola llamada por nota, sin agentes, RAG ni framework

- **Decisión.** Cada nota se resuelve con una llamada al modelo, que devuelve los datos de los 7 criterios con un esquema fijo. El resto del sistema no depende de
  cuántas llamadas hay. Si se pide la [segunda ronda](specs/verification.md#la-segunda-ronda), algunas notas llevan además una pregunta corta por criterio.
- **Por qué.** La nota tiene entre 80 y 200 palabras: cabe completa, y los pasos son siempre los mismos. Un agente que decida qué hacer, una búsqueda de fragmentos
  o un framework agregarían partes que medir sin resolver nada.
- **Alternativas.** Una llamada por criterio o por grupos: más costo y más respuestas que coordinar. Un agente, RAG o un framework:
  resuelven problemas que aquí no existen.
- **Costo.** Un error de formato invalida la nota completa, no un criterio. Se cubre con reintentos ([D40](specs/minor-decisions.md#d40)).

<a id="d4"></a>
### D4. Dos lectores, el modelo y el código, que deben coincidir

- **Decisión.** Además de comprobar que la cita exista, el código lee la nota por su cuenta, busca todas las menciones de cada criterio y compara. Si los dos no leen
  lo mismo en la cita, o dos menciones se contradicen, el criterio queda sin información. El código nunca reemplaza la respuesta del modelo por la suya. El detalle está en
  [verificar una cita](specs/verification.md).
- **Por qué.** Que la cita exista no basta: «glicemia 121» está en la nota y no respalda una HbA1c de 121 (R2, R5). Para que pase un error tienen que
  equivocarse los dos sobre el mismo texto.
- **Alternativas.**
  - Aceptar si la cita existe: no detecta un dato mal atribuido.
  - Buscar un «no» en toda la frase: rechaza datos buenos, porque el de «no fuma» contamina «usa insulina».
  - Aceptar solo frases que el código reconoce por completo: en un ensayo rechazó 11 de 19 datos buenos.
  - Pedirle más datos al mismo modelo: los responde el mismo lector que se equivocó.
  - Un segundo modelo: más costo, y menos explicable.
- **Qué cambió después.** Sigue siendo lo que se hace por defecto. Quien evalúa puede pedir una [segunda ronda](specs/verification.md#la-segunda-ronda): si el código no reconoce la frase, basta que el modelo repita el dato, salvo para descartar. Es
  «pedirle más datos al mismo modelo», que se había descartado: por eso no descarta, y no vale si el código lee otra cosa ([D153](specs/minor-decisions.md#d153)).
- **Costo.** Hay que mantener una tabla de nombres. Una nota clara va a «revisar» si el modelo falla, o si está escrita de una forma que el código no lee, como «DM2». Y un error pasa si los dos
  se equivocan igual ([qué queda abierto](specs/verification.md#qué-queda-abierto)).

<a id="d5"></a>
### D5. Números y fechas: el modelo los copia y el código los interpreta

- **Decisión.** El modelo copia el texto tal como está escrito («8,4 %», «marzo de 2020»). El código comprueba que esté en la frase y lo interpreta. Una fecha es un
  período, y se decide solo si todo queda al mismo lado del límite. Lo que el código no sabe leer, como «VFG > 60» o «hace 5 años», queda sin información.
- **Por qué.** Un modelo puede «corregir» un número, perder un signo o inventar un mes sin que se note. Así, «diciembre de 2025» queda en duda, que es lo que pide R5.
- **Alternativas.**
  - Que el modelo entregue solo el número: pierde el signo y la unidad, y puede descartar mal a un paciente.
  - Que el modelo calcule la fecha: puede alterarla sin dejar rastro.
  - Una librería de fechas: suele inventar el día o el mes que falta.
  - Solo código, sin modelo: es la regla simple.
- **Costo.** Un intérprete propio. Lo que no reconoce va a «revisar», y se amplía solo si un caso lo pide ([posibles reglas](specs/possible-rules.md#posibles-reglas-si-aparecen-casos)).

<a id="d6"></a>
### D6. Una falla técnica no es un resultado clínico

- **Decisión.** Una fila mal formada, un posible dato personal o un modelo que no responde dejan la nota como «no procesada», con un motivo, y las demás siguen. No
  es «revisar».
- **Por qué.** «Revisar» dice que falta un dato clínico y lo mira el médico; una falla la mira alguien técnico. Si se mezclan, el médico revisa casos que no lo
  necesitan, y una falla se lee como una conclusión sobre el paciente. Y una nota mala no debe dejar sin evaluar a las otras 59.
- **Alternativas.** Detener todo: una fila mala deja sin resultado al resto. Mandarla a «revisar»: esconde la falla.
- **Costo.** Para saber qué pasó con una nota hay que mirar dos listas. Se cubre con una regla: cada fila termina en una de las dos, y el comando informa ambas.

## Privacidad

<a id="d7"></a>
### D7. Los datos personales se ocultan con reglas, en el propio equipo

- **Decisión.** Varias capas de reglas buscan nombres, teléfonos, correos y RUT, cada una por su cuenta, y se reemplaza una sola vez. Nada sale del equipo antes de
  eso. **Por probar.**
- **Por qué.** R6 pide ocultar antes de procesar y prohíbe que los datos lleguen a un modelo externo. Los modelos que reconocen nombres pierden mucho al
  cambiar de tipo de texto (en la [investigación](research/note-redaction.md) encuentran entre 20 % y 84 %), así que tampoco serían una garantía. Se parte por lo más
  barato y explicable.
- **Alternativas.** Un servicio de nube (AWS, Azure, Google): recibe la nota original, que es lo que R6 prohíbe. Un modelo local de nombres desde el
  inicio: unos 500 MB y dependencias, sin asegurar cero filtraciones. Ocultar todo lo que no sea vocabulario clínico: puede tapar datos necesarios.
- **Costo.** Un nombre poco común, o que también es una palabra, puede no detectarse si va suelto y sin etiqueta, o en minúsculas ([D45](specs/minor-decisions.md#d45)). Se declara y se informa cuántos se escapan.

<a id="d8"></a>
### D8. Una segunda revisión, con otras reglas, autoriza cada envío

- **Decisión.** Antes de enviar, un paso distinto busca con reglas más gruesas: cualquier `@`, un «+56», siete dígitos o más que no sean una fecha, aunque los separen espacios, un punto o un guion, un nombre ya ocultado
  que reaparece, una etiqueta de contacto sin marca. Si encuentra algo, la nota no se envía. El cliente del modelo solo acepta texto que pasó por ahí.
- **Por qué.** Ningún método de ocultar llega a cero. Una segunda barrera solo sirve si no falla por la misma causa que la primera, y por eso usa reglas
  distintas. Que el cliente rechace cualquier otro texto evita que alguien la salte por error.
- **Alternativas.** Confiar en el paso que oculta, o repetir sus mismas reglas: no vería lo que ellas no ven.
- **Costo.** Puede bloquear una nota buena. La meta es ninguna en las 30 sin etiqueta.

<a id="d9"></a>
### D9. El texto de la nota no se copia a nuestra base

- **Decisión.** De cada nota, la base guarda sus códigos y las frases citadas. El texto se lee, se usa en memoria y se descarta. El CSV simula la ficha clínica. La
  grabación del modelo sí lleva el texto enviado, ya sin datos personales, y no se publica hasta revisarla ([D26](specs/minor-decisions.md#d26)).
- **Por qué.** Las notas originales traen datos personales, y copiarlas crea otro lugar que proteger. Es además lo más fácil de revertir: agregar el texto después es
  simple; borrarlo de respaldos y copias, no. Ningún requisito lo prohíbe de forma expresa: es decisión nuestra.
- **Alternativas.** Guardar una copia cifrada: solo si la ficha no permitiera volver a consultar la nota.
- **Costo.** Comprobar una cita obliga a volver a leer el archivo. Aquí no se simulan permisos, caídas de la ficha ni notas corregidas después.

## Modelo

<a id="d10"></a>
### D10. El modelo principal corre en el propio equipo, y Claude es una opción

- **Decisión.** El sistema se construye y se prueba con `gemma4:e4b` en Ollama ([D33](specs/minor-decisions.md#d33)). Quien no pueda correrlo puede elegir Haiku 5.5, a través de la línea de comandos de Claude Code
  (`claude -p`) y con su propia suscripción ([D142](specs/minor-decisions.md#d142)). Claude recibe las mismas instrucciones y el mismo formato: no se ajusta nada para él.
- **Cuál es el resultado principal.** En la medición oficial, el del modelo local. Al lado se informan Haiku y la regla simple. Queda decidido antes de medir, y no cambia según cómo salgan: elegir después al que salió mejor sería elegir mirando las respuestas.
  Es el local porque se puede repetir igual, y porque no sale nada del equipo ([plan](specs/evaluation-plan.md#7-cómo-se-mide)).
- **Qué cambió.** Antes, Haiku se agregaba solo si el local no llegaba a 27 de las 30 notas sin etiqueta. Llegó a 30 sin ningún ajuste ([qué dio](specs/build-plan.md#ajustar-el-modelo)), así que no se agregó por calidad, sino
  para que se pueda probar el sistema con notas nuevas sin un equipo potente.
- **Por qué.** Con el local nada sale del equipo, no cobra y, con temperatura 0, respondió lo mismo cada vez que se repitió. Ningún requisito exige un modelo, y funcionar sin servicios pagados es un
  opcional. En la [prueba](research/model-access-tests.md) resolvió una nota de largo real en 5,2 segundos. Se eligió sobre `qwen3.5:4b` porque ya estaba instalado y sus
  puntajes generales son casi iguales: es un punto de partida, no una elección por calidad.
- **Alternativas.** Haiku como modelo principal: la nota ocultada sale hacia un proveedor, y Claude Code agrega contexto propio que no controlamos. Ajustar los dos a la vez:
  el doble de trabajo, y un cambio para uno puede empeorar al otro. Bedrock, o la API con una clave: cobra cada prueba, y es camino a producción.
- **Costo.** En las 30 notas con respuesta oficial los dos modelos acertaron todas, así que no se sabe cuál es mejor ([resultados](../reports/README.md)). Si se elige Claude, se envían notas a un
  proveedor solo porque son ficticias y van sin datos personales: con notas reales iría un modelo propio, o un proveedor con retención y uso de datos acordados
  ([S18](assumptions.md#s18)).

<a id="d11"></a>
### D11. Solo dos piezas intercambiables, y una grabación para correr sin costo

- **Decisión.** Se reemplazan dos piezas: cómo se obtienen los datos de la nota (el asistente o la regla simple) y la función que pregunta al modelo. Ninguna necesita una clase: basta con
  que la función reciba y devuelva lo mismo. Las respuestas del modelo quedan en una grabación, y toda corrida del asistente se evalúa leyéndola ([D125](specs/minor-decisions.md#d125)): cualquiera la repite sin
  cuenta, sin costo y con el mismo resultado. Quien corre el comando elige con un argumento de dónde salen las respuestas: una grabación, que es lo que pasa si no se dice nada, el modelo local o Claude
  ([D140](specs/minor-decisions.md#d140)).
- **Por qué.** Son lo único que se reemplaza de verdad: la comparación la pide R8, y las pruebas necesitan un modelo simulado. R8 acepta un modelo «simulado», y una
  grabación de respuestas reales muestra cómo funciona de verdad.
- **Alternativas.** Que la grabación fuera otro cliente del modelo, como se diseñó al principio: un cliente contesta un intento, y la grabación guarda un desenlace por nota, así que al repetir se
  reintentaría una nota que falló. Interfaces también para la base y la lectura, o una clase por criterio: tendrían una sola implementación, o reglas que dependen unas de otras
  (`embarazo` necesita la edad y el sexo). Exigir una cuenta o un modelo local: deja fuera a quien solo quiere comprobarlo. Respuestas inventadas: sirven en las pruebas,
  pero no muestran nada del modelo.
- **Costo.** La grabación trae frases de las notas, así que no se publica hasta buscar datos personales en ella ([D26](specs/minor-decisions.md#d26)). Y vale solo
  mientras no cambien las instrucciones.

## Datos e interfaz

<a id="d12"></a>
### D12. Todo se guarda en SQLite

- **Decisión.** Una base SQLite con 7 tablas, descritas en [modelo de datos](specs/data-model.md).
- **Por qué.** Los flujos necesitan no duplicar una evaluación ni un aviso, no guardar nada a medias, agregar respuestas sin borrar las anteriores y consultar por
  paciente, médico y corrida. Eso lo asegura la base y no nuestro código. Es un archivo y viene con Python.
- **Alternativas.**
  - Archivos JSON: se leen a simple vista, pero habría que programar los duplicados, las transacciones y los filtros.
  - JSON para resultados y SQLite para avisos: dos formas de guardar, unidas por código.
  - PostgreSQL: lo habitual en producción, pero obliga a instalar un servidor para 60 notas.
  - CSV: los criterios con varias citas no caben bien en filas.
- **Costo.** Es binario: no se lee al abrirlo ni se ven sus cambios en git. Lo cubren los reportes y los avisos de ejemplo ya generados.

<a id="d13"></a>
### D13. Cada corrida guarda su propio resultado y no pisa las anteriores

- **Decisión.** Evaluar un grupo de notas crea una corrida, con su modelo, instrucciones, reglas y fecha. Procesa todo lo que se le pide, aunque ya se haya evaluado.
- **Por qué.** Permite comparar con la regla simple, repetir para ver si el modelo responde igual y volver a correr al cambiar algo. Saltarse las notas ya
  procesadas impediría repetir y dejaría resultados viejos al cambiar las instrucciones.
- **Alternativas.** Saltar siempre las repetidas, o sobrescribir: pierden lo anterior. Saltarlas solo si nada cambió: útil en producción, donde ahorra costo; aquí
  complicaría la medición. Forzar a mano: depende de acordarse.
- **Costo.** Siempre hay que decir qué corrida se consulta ([D82](specs/minor-decisions.md#d82)).

<a id="d14"></a>
### D14. Se construyen comandos, sin API por ahora

- **Decisión.** El sistema se usa por línea de comandos. Los comandos no contienen reglas, y los flujos devuelven datos y no texto impreso. Después se agregó una interfaz web opcional, que llama a lo mismo ([D147](specs/minor-decisions.md#d147)).
- **Por qué.** Los requisitos dicen que basta un notebook, una CLI o una API. Con esa separación, agregar una API después no obliga a tocar los flujos.
- **Alternativas.** Una API local: es una [mejora](roadmap.md#4-mejoras-opcionales). Publicada en internet: exige login, y control de abuso y de costo; es camino a
  producción. Un notebook: mezcla código, datos y resultados, y es más difícil de probar; es un criterio nuestro.
- **Costo.** Sin la interfaz, el médico no tiene una pantalla. Con ella o sin ella, quién pregunta se declara ([D83](specs/minor-decisions.md#d83)).

<a id="d15"></a>
### D15. Los avisos se arman con una plantilla en código

- **Decisión.** Una plantilla arma el aviso con lo ya verificado. Si pasa de 60 palabras, salen las citas más largas hasta que quepa ([D72](specs/minor-decisions.md#d72)).
- **Qué mostró la prueba.** Sin citas, la combinación más larga tiene 56 palabras, así que siempre cabe. En las 30 notas sin etiqueta no salió ninguna cita de los 16 avisos; en los casos propios de ajuste, en 3 de 10.
- **Por qué.** 60 palabras es un requisito, y una plantilla se puede comprobar con todas las combinaciones. Como solo usa frases ya verificadas, no hay que volver a
  revisar citas ni datos personales.
- **Alternativas.** Que lo redacte un modelo: suena más natural, pero obliga a verificar de nuevo cada cita y cada dato personal, y puede pasarse de largo.
- **Costo.** Un texto menos fluido, y en algunos avisos una cita queda solo en el detalle.

## Medición

<a id="d16"></a>
### D16. Métrica principal detrás de condiciones obligatorias, a ciegas y con todo congelado

- **Decisión.** La métrica es cuántas de las 30 notas quedan con el resultado correcto, y solo cuenta si se cumplen las condiciones obligatorias. Las notas etiquetadas
  no se miran hasta medir, y antes se congelan el asistente, la regla simple y el código de la medición. Todo está en el [plan de evaluación](specs/evaluation-plan.md).
- **Por qué.** Mide lo que se usa, se entiende sin explicación y se compara nota a nota. En las otras métricas, un sistema que descarta a un candidato, que está
  prohibido, puede sacar la mejor nota. Mirar las notas antes convertiría la medición en una prueba de memoria.
- **Alternativas.** F1, kappa, MCC o recall por clase: premian sistemas inaceptables aquí. Costo ponderado: los pesos serían inventados. Abrir unas 10 notas para aprender
  su criterio: se perdería un tercio de la medición a ciegas, y en las 30 sin etiqueta no aparecieron dudas que cambien un resultado.
- **Costo.** Si la primera medición sale mal, se publica igual. Y con 30 notas los márgenes son amplios.

<a id="d17"></a>
### D17. La regla simple hace el mismo recorrido que el asistente

- **Decisión.** La regla simple es una opción del comando de evaluar. Lee, oculta, revisa, evalúa, decide y guarda igual que el asistente, y reemplaza solo cómo se
  obtienen los datos. Usa su propia lista corta de palabras, no la tabla de la verificación.
- **Por qué.** Así la diferencia entre ambos se debe a cómo leen y no a lo demás, y la regla también cumple R6. Cómo lee cada uno está en
  [medir el asistente](specs/measurement.md#la-regla-simple). Si usara la tabla de la verificación, el asistente solo podría apartarse de ella hacia «revisar», y el resultado estaría casi decidido antes de medir.
- **Alternativas.** Un comando aparte: duplica el recorrido. Leer la nota original: incumple R6. Decir que la diferencia es «lo que aporta el modelo»: sería falso, porque
  la verificación también busca palabras clave.
- **Costo.** La regla queda mejor que una muy básica, y es más difícil ganarle. Es lo que se busca.
