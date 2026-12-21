# Decisiones principales

Las 17 decisiones técnicas que dan forma al sistema: qué se decidió, por qué, qué se descartó y qué cuesta. Todas están vigentes. D7 era un punto de partida por probar: ya se midió, y el resultado está en su ficha. Los detalles, de D18 en adelante, están en [decisiones menores](specs/minor-decisions.md). Lo que le toca responder a la clínica, en [supuestos](assumptions.md).

R1 a R8 son las reglas que debe cumplir el sistema, y CA1 a CA7, sus criterios de aceptación ([requisitos](specs/requirements.md)).

**Cómo se decidió.** Primero mandan los requisitos. Si no alcanzan, se comparan opciones, y pesan en este orden: no descartar mal a un paciente, no mostrar un dato personal, y ser simple y comprobable.

- Si se puede medir, se parte por lo más simple y se cambia solo si una prueba lo pide ([qué se probaría primero](specs/build-plan.md#si-algo-falla)).
- Si una falla no se notaría, se parte por lo más seguro.

| # | Decisión | Por qué, en una frase |
|---|---|---|
| [D1](#d1) | Se usa un modelo de lenguaje | Ante una frase imprevista, una lista de palabras descarta, y el asistente duda |
| [D2](#d2) | El modelo extrae; el código evalúa y decide | Las reglas quedan a la vista y se prueban completas |
| [D3](#d3) | Una llamada por nota, sin agentes, RAG ni framework | La nota cabe completa |
| [D4](#d4) | El modelo y el código deben leer lo mismo | Una cita puede existir y no respaldar el dato |
| [D5](#d5) | El modelo copia números y fechas; el código los interpreta | Un modelo puede cambiar un número sin que se note |
| [D6](#d6) | Una falla técnica no es un resultado clínico | Las miran personas distintas |
| [D7](#d7) | Los datos personales se ocultan con reglas, en el propio equipo | La nota original no puede salir |
| [D8](#d8) | Una segunda revisión, con otras reglas, autoriza cada envío | Ningún método de ocultar llega a cero |
| [D9](#d9) | La nota no se copia a nuestra base | Sería otro lugar con datos personales que proteger |
| [D10](#d10) | El modelo principal es local. Claude es una opción | Nada sale del equipo, y se puede repetir igual |
| [D11](#d11) | Dos piezas intercambiables, y una grabación | Cualquiera repite los resultados sin costo |
| [D12](#d12) | Todo se guarda en SQLite | La base impide duplicados y resultados a medias |
| [D13](#d13) | Cada corrida guarda lo suyo y no pisa las anteriores | Permite comparar y repetir |
| [D14](#d14) | Se usa por comandos, sin API por ahora | Basta para los requisitos |
| [D15](#d15) | Los avisos se arman con una plantilla en código | Se comprueba que siempre quepan |
| [D16](#d16) | Una métrica simple, detrás de condiciones obligatorias | Descartar a un candidato no se compensa con aciertos |
| [D17](#d17) | Las palabras clave hacen el mismo recorrido que el asistente | La diferencia se debe solo a cómo lee cada uno |

## Qué hace el modelo y qué hace el código

<a id="d1"></a>
### D1. Se usa un LLM, aunque se esperaba un empate en las notas oficiales

- **Decisión.** Un modelo de lenguaje (LLM) extrae los datos de la nota.
- **Por qué.** Por frases como «suspendió insulina» o «su madre usa insulina». Una lista de palabras ve «insulina» y descarta. El modelo entiende que el paciente no la usa, el código no lo confirma, y el caso va a «revisar».
- **Qué se midió.** Las notas del paquete se parecen tanto que se esperaba un empate, y así fue: 30 de 30 en las oficiales. En nuestras [12 notas nuevas](../reports/README.md), con otras frases, las palabras clave descartaron a 2 de 5 candidatos, y el asistente, a ninguno. Acertaron 4 de 12 y 5 de 12: el asistente mandó 10 a «revisar», y lo correcto eran 3.
- **Se descartó.** Usar solo palabras clave: es más barato, pero falla con cada forma de escribir que nadie previó, y es aquello contra lo que R8 pide comparar.
- **Costo.** Más piezas, más lento, y una salida que hay que verificar.

<a id="d2"></a>
### D2. El modelo extrae; el código evalúa y decide

- **Decisión.** El modelo entrega el dato de cada criterio y la frase que lo respalda. No conoce los límites del estudio ni da veredictos. El código aplica las reglas y clasifica.
- **Por qué.** La regla queda en un solo lugar, da siempre lo mismo y se prueba sin modelo, en las 2.916 combinaciones de valores. Lo incierto queda en un solo paso.
- **Se descartó.** Pedirle el veredicto al modelo: es menos código, pero la regla queda escondida en las instrucciones, cambia con el modelo y no se puede probar completa.
- **Costo.** Hay que diseñar qué se extrae de cada criterio, y traducir cada situación a un valor.

<a id="d3"></a>
### D3. Una sola llamada por nota, sin agentes, RAG ni framework

- **Decisión.** Una llamada devuelve los datos de los 7 criterios, con un formato fijo. Si se pide la [segunda lectura](specs/verification.md#la-segunda-ronda), algunas notas llevan además una pregunta corta por criterio.
- **Por qué.** La nota tiene entre 80 y 200 palabras: cabe completa, y los pasos son siempre los mismos.
- **Se descartó.** Una llamada por criterio o por grupos: más costo y más respuestas que coordinar. Un agente, una búsqueda de fragmentos (RAG) o un framework: agregan partes que medir y resuelven problemas que aquí no existen.
- **Costo.** Un error de formato invalida la nota completa. Se cubre con reintentos ([D40](specs/minor-decisions.md#d40)).

<a id="d4"></a>
### D4. Dos lectores, el modelo y el código, que deben coincidir

- **Decisión.** El código comprueba que la cita exista, lee por su cuenta todas las menciones de cada criterio y compara. Si no lee lo mismo que el modelo, o la nota se contradice, el criterio queda sin información. Nunca reemplaza la respuesta del modelo por la suya ([las reglas](specs/verification.md)).
- **Por qué.** «Glicemia 121» está en la nota y no respalda una HbA1c de 121 (R2, R5). Para que pase un error tienen que equivocarse los dos sobre el mismo texto.
- **Se puede elegir.** Esto es **IA con rieles**, la forma por defecto: los rieles reducen la posibilidad de que un error del modelo llegue a la decisión. Con la **segunda lectura**, si el código no reconoce la frase, basta que el modelo repita el dato. Como puede repetir su error, no puede descartar a un paciente, y no vale si el código lee otra cosa ([D153](specs/minor-decisions.md#d153)).
- **Se descartó.**
  - Aceptar si la cita existe: no detecta un dato mal atribuido.
  - Buscar un «no» en toda la frase: el de «no fuma» contamina «usa insulina».
  - Aceptar solo frases que el código reconoce por completo: en un ensayo rechazó 11 de 19 datos buenos.
  - Pedirle más datos al mismo modelo: los responde quien se equivocó. Por eso la segunda lectura tiene límites y hay que pedirla.
  - Un segundo modelo: más costo, y menos explicable.
- **Costo.** Hay que mantener una tabla de nombres. Una nota clara va a «revisar» si usa una forma que el código no lee, como «DM2», o si el modelo falla. Y un error pasa si los dos se equivocan igual ([qué queda abierto](specs/verification.md#qué-queda-abierto)).

<a id="d5"></a>
### D5. Números y fechas: el modelo los copia y el código los interpreta

- **Decisión.** El modelo copia el texto como está («8,4 %», «marzo de 2020»), y el código lo busca en la frase y lo interpreta. Una fecha es un período, y se decide solo si todo queda al mismo lado del límite. Lo que el código no sabe leer, como «VFG > 60» o «hace 5 años», queda sin información.
- **Por qué.** Un modelo puede «corregir» un número, perder un signo o inventar un mes sin que se note. Así, «diciembre de 2025» queda en duda, como pide R5.
- **Se descartó.**
  - Que el modelo entregue solo el número: pierde el signo y la unidad, y puede descartar mal.
  - Que calcule la fecha: puede alterarla sin dejar rastro.
  - Una librería de fechas: suele inventar el día o el mes que falta.
  - Solo código, sin modelo: es la comparación por palabras clave.
- **Costo.** Un intérprete propio, que se amplía solo si un caso lo pide ([posibles reglas](specs/possible-rules.md#posibles-reglas-si-aparecen-casos)).

<a id="d6"></a>
### D6. Una falla técnica no es un resultado clínico

- **Decisión.** Una fila mal formada, un posible dato personal o un modelo que no responde dejan la nota como «no procesada», con un motivo, y las demás siguen.
- **Por qué.** «Revisar» dice que falta un dato clínico, y lo mira el médico. Una falla la mira alguien técnico. Si se mezclan, el médico revisa de más, y una falla se lee como una conclusión sobre el paciente.
- **Se descartó.** Detener todo: una fila mala deja sin resultado a las otras 59. Mandarla a «revisar»: esconde la falla.
- **Costo.** Hay que mirar dos listas. El comando informa ambas, y cada fila termina en una de las dos.

## Privacidad

<a id="d7"></a>
### D7. Los datos personales se ocultan con reglas, en el propio equipo

- **Decisión.** Varias capas de reglas buscan nombres, teléfonos, correos y RUT, cada una por su cuenta. Nada sale del equipo antes de eso.
- **Por qué.** R6 pide ocultar antes de procesar, y que los datos no lleguen a un modelo externo. Los modelos que reconocen nombres pierden mucho al cambiar de tipo de texto: encuentran entre 20 % y 84 % ([investigación](research/note-redaction.md)). Se parte por lo más barato y explicable.
- **Qué se midió.** En las 60 notas del paquete se buscaron 46 datos personales, y ninguno quedó a la vista. Esa lista la hizo el modelo local: no vería un nombre que también se le escape a él ([D149](specs/minor-decisions.md#d149)).
- **Se descartó.** Un servicio de nube (AWS, Azure, Google): recibe la nota original. Un modelo local de nombres: unos 500 MB y dependencias, sin asegurar cero filtraciones. Ocultar todo lo que no sea vocabulario clínico: puede tapar datos necesarios.
- **Costo.** Un nombre poco común, o que también es una palabra, puede no detectarse si va suelto y sin etiqueta, o en minúsculas ([D45](specs/minor-decisions.md#d45)).

<a id="d8"></a>
### D8. Una segunda revisión, con otras reglas, autoriza cada envío

- **Decisión.** Antes de enviar, otro paso busca señales gruesas, como una `@`, un «+56» o 7 dígitos o más que no sean una fecha ([todas](specs/evaluate-notes.md#paso-3-revisar-antes-de-enviar)). Si encuentra algo, la nota no se envía. El cliente del modelo solo acepta texto que pasó por ahí.
- **Por qué.** Ningún método de ocultar llega a cero, y una segunda barrera solo sirve si no falla por la misma causa que la primera.
- **Se descartó.** Confiar en el paso que oculta, o repetir sus mismas reglas: no vería lo que ellas no ven.
- **Costo.** Puede bloquear una nota normal ([ejemplos](specs/known-limits.md#t13)). En las 60 notas del paquete no bloqueó ninguna.

<a id="d9"></a>
### D9. El texto de la nota no se copia a nuestra base

- **Decisión.** La base guarda los códigos de la nota y las frases citadas. El texto se lee del CSV, que simula la ficha clínica, y se descarta. La grabación del modelo sí lleva el texto enviado, ya ocultado, y se publica solo después de revisarla ([D26](specs/minor-decisions.md#d26)).
- **Por qué.** Copiar las notas crea otro lugar que proteger. Agregar el texto después es simple; borrarlo de respaldos y copias, no. Ningún requisito lo prohíbe de forma expresa: es decisión nuestra.
- **Se descartó.** Guardar una copia cifrada: solo si la ficha no permitiera volver a consultar la nota.
- **Costo.** Comprobar una cita obliga a leer otra vez el archivo. No se simulan permisos, caídas de la ficha ni notas corregidas después.

## Modelo

<a id="d10"></a>
### D10. El modelo principal corre en el propio equipo, y Claude es una opción

- **Decisión.** El modelo principal es `gemma4:e4b`, en Ollama ([D33](specs/minor-decisions.md#d33)). Quien no pueda correrlo puede usar Claude Haiku 5.5 con su propia suscripción ([D142](specs/minor-decisions.md#d142)). Recibe las mismas instrucciones, sin ajustar nada para él.
- **Resultado principal.** El del modelo local, y se decidió antes de medir. Elegir después al que salió mejor sería elegir mirando las respuestas.
- **Por qué el local.** Nada sale del equipo, no cobra y, con temperatura 0, respondió lo mismo cada vez que se repitió. Resolvió una nota de largo real en 5,2 segundos ([prueba](research/model-access-tests.md)).
- **Por qué está Claude.** Para probar el sistema con notas nuevas sin un equipo potente. No es por calidad: el local ya llegaba a la meta ([qué dio](specs/build-plan.md#ajustar-el-modelo)).
- **Se descartó.**
  - `qwen3.5:4b`: sus puntajes generales son casi iguales. `gemma4:e4b` es un punto de partida, no una elección por calidad.
  - Haiku como principal: la nota sale hacia un proveedor, y Claude Code agrega contexto que no controlamos.
  - Ajustar los dos a la vez: el doble de trabajo, y un cambio para uno puede empeorar al otro.
  - Bedrock, o la API con una clave: cobra cada prueba, y es camino a producción.
- **Costo.** En las 30 oficiales los dos acertaron todas, así que no se sabe cuál es mejor. A Claude se le envían notas solo porque son ficticias: con reales iría un modelo propio, o un proveedor con retención y uso de datos acordados ([S18](assumptions.md#s18)).

<a id="d11"></a>
### D11. Solo dos piezas intercambiables, y una grabación para correr sin costo

- **Decisión.** Se pueden cambiar dos piezas: quién obtiene los datos de la nota (el asistente o las palabras clave) y la función que le pregunta al modelo. Las respuestas quedan en un archivo, la grabación, y el asistente siempre evalúa leyéndola ([D125](specs/minor-decisions.md#d125)). Por defecto se repite una publicada ([D140](specs/minor-decisions.md#d140)).
- **Por qué.** R8 pide la comparación, y las pruebas necesitan un modelo simulado: nada más se reemplaza de verdad. Con la grabación, cualquiera repite el resultado sin cuenta ni costo, con respuestas reales.
- **Se descartó.**
  - Que la grabación fuera un cliente más del modelo: al repetir se reintentaría una nota que falló.
  - Interfaces también para la base y la lectura: tendrían una sola implementación.
  - Una clase por criterio: unos dependen de otros, como `embarazo` de la edad y el sexo.
  - Exigir una cuenta o un modelo local: deja fuera a quien solo quiere comprobarlo.
  - Respuestas inventadas: sirven en las pruebas, pero no muestran nada del modelo.
- **Costo.** Trae frases de las notas, así que antes de publicarla se buscan datos personales en ella ([D26](specs/minor-decisions.md#d26)). Hay [cuatro publicadas](specs/minor-decisions.md#d141), y valen mientras no cambien las instrucciones.

## Datos e interfaz

<a id="d12"></a>
### D12. Todo se guarda en SQLite

- **Decisión.** Una base SQLite con 7 tablas ([modelo de datos](specs/data-model.md)).
- **Por qué.** Impide duplicar una evaluación o un aviso y guardar algo a medias, y permite consultar por paciente, médico y corrida. Lo asegura la base y no nuestro código. Es un archivo, y viene con Python.
- **Se descartó.**
  - Archivos JSON: se leen a simple vista, pero habría que programar los duplicados, las transacciones y los filtros.
  - JSON para resultados y SQLite para avisos: dos formas de guardar, unidas por código.
  - PostgreSQL: lo habitual en producción, pero obliga a instalar un servidor para 60 notas.
  - CSV: los criterios con varias citas no caben bien en filas.
- **Costo.** No se lee al abrirla ni se ven sus cambios en git. Lo cubren los reportes y los avisos de ejemplo.

<a id="d13"></a>
### D13. Cada corrida guarda su propio resultado y no pisa las anteriores

- **Decisión.** Evaluar un grupo de notas crea una corrida, con su modelo, instrucciones, reglas y fecha. Procesa todo lo que se le pide, aunque ya se haya evaluado.
- **Por qué.** Permite comparar con las palabras clave, repetir para ver si el modelo responde igual, y volver a correr al cambiar algo.
- **Se descartó.** Saltar las repetidas, o sobrescribir: pierden lo anterior. Saltarlas solo si nada cambió: ahorra costo en producción, pero aquí complicaría la medición. Forzar a mano: depende de acordarse.
- **Costo.** Siempre hay que decir qué corrida se consulta ([D82](specs/minor-decisions.md#d82)).

<a id="d14"></a>
### D14. Se construyen comandos, sin API por ahora

- **Decisión.** El sistema se usa por línea de comandos, que no contiene reglas. Después se agregó una app web opcional, que llama a lo mismo ([D147](specs/minor-decisions.md#d147)).
- **Por qué.** Los requisitos dicen que basta un notebook, una CLI o una API. Como los flujos devuelven datos y no texto impreso, una API se puede agregar sin tocarlos.
- **Se descartó.** Una API local: es una [mejora](roadmap.md#4-mejoras-opcionales). Publicada en internet: exige login, y control de abuso y de costo. Un notebook: mezcla código, datos y resultados, y es más difícil de probar; es un criterio nuestro.
- **Costo.** Sin la app, el médico no tiene una pantalla. En los dos casos, quién pregunta se declara, y nadie lo comprueba ([D83](specs/minor-decisions.md#d83)).

<a id="d15"></a>
### D15. Los avisos se arman con una plantilla en código

- **Decisión.** Una plantilla arma el aviso con lo ya verificado. Si pasa de 60 palabras, salen las citas más largas hasta que quepa ([D72](specs/minor-decisions.md#d72)).
- **Por qué.** 60 palabras es un requisito, y una plantilla se comprueba con todas las combinaciones: sin citas, la más larga tiene 56. Y no hay que volver a revisar citas ni datos personales.
- **Se descartó.** Que lo redacte un modelo: suena más natural, pero obliga a verificar todo de nuevo, y puede pasarse de largo.
- **Costo.** Un texto menos fluido, y a veces una cita queda solo en el detalle: en ninguno de los 16 avisos de las 30 notas de desarrollo, y en 3 de los 10 de nuestras notas de ajuste.

## Medición

<a id="d16"></a>
### D16. Métrica principal detrás de condiciones obligatorias, a ciegas y con todo congelado

- **Decisión.** La métrica es cuántas de las 30 notas oficiales quedan con el resultado correcto, y solo cuenta si se cumplen las condiciones obligatorias. Esas notas no se miran hasta medir, y antes se congela todo el código ([plan de evaluación](specs/evaluation-plan.md)).
- **Por qué.** Mide lo que se usa, se entiende sin explicación y se compara nota a nota. Mirar las notas antes convertiría la medición en una prueba de memoria.
- **Se descartó.**
  - F1, kappa, MCC o recall por clase: un sistema que descarta a un candidato, que está prohibido, puede sacar la mejor nota.
  - Costo ponderado: los pesos serían inventados.
  - Abrir unas 10 notas para aprender su criterio: se perdería un tercio de la medición a ciegas, y en las 30 de desarrollo no aparecieron dudas que cambien un resultado.
- **Costo.** La primera medición se publica salga como salga, y las siguientes ya no son a ciegas. Con 30 notas, los márgenes son amplios.

<a id="d17"></a>
### D17. Las palabras clave, sin IA, hacen el mismo recorrido que el asistente

- **Decisión.** Son la «regla simple» que pide R8, y una opción del comando de evaluar. Leen, ocultan, revisan, deciden y guardan igual que el asistente. Cambia solo cómo se obtienen los datos: con una lista corta propia ([cómo leen](specs/measurement.md#la-regla-simple)).
- **Por qué.** Así la diferencia se debe a cómo lee cada uno, y también cumplen R6. No usan la tabla de nombres de la verificación: con ella, el asistente solo podría apartarse hacia «revisar», y el resultado estaría casi decidido antes de medir.
- **Se descartó.** Un comando aparte: duplica el recorrido. Leer la nota original: incumple R6. Decir que la diferencia es «lo que aporta el modelo»: sería falso, porque la verificación también busca palabras clave.
- **Costo.** Aciertan más que una lista muy básica, y es más difícil ganarles. Es lo que se busca.
