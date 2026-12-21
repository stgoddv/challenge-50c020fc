# Componentes

Las partes del código, qué hace cada una y quién puede usar a quién. Los diagramas siguen el modelo C4 ([D105](minor-decisions.md#d105)); el recorrido de una nota está en el
[resumen](../README.md#cómo-funciona).

## Cuáles son

| Grupo | Componente | En el código | Qué hace |
|---|---|---|---|
| Entrada | Comandos | `cli` | Recibe la orden, llama a un flujo y muestra lo que devuelve. A veces llama a dos: al evaluar con el asistente, Evaluación y después Avisos; cuando un médico abre a un paciente suyo, Consultas y Avisos, para registrar que lo vio. Al evaluar y al medir, lee las notas y se las pasa; al medir, también las corridas y su grabación. No contiene reglas |
| Flujos | Evaluación | `screening` | Ejecuta en orden los pasos de [evaluar una nota](evaluate-notes.md) y guarda la corrida |
| | Avisos | `alerts` | [Redacta avisos](alerts.md) y registra la respuesta del médico |
| | Consultas | `queries` | [Muestra lo guardado](queries.md) |
| | Medición | `measurement` | [Compara corridas](measurement.md) con las respuestas esperadas y comprueba las condiciones |
| Obtener los datos de la nota | Asistente | `assistant` | Extrae los datos con el modelo, graba las respuestas y las [verifica](verification.md) de la forma que se elija. Incluye los clientes de los dos modelos |
| | Regla simple | `keyword_rule` | Los obtiene con palabras clave, para comparar |
| Compartidos | Lectura y citas | `notes` | Lee notas, las divide en frases, busca citas en ellas e interpreta números y fechas |
| | Privacidad | `privacy` | Oculta datos personales, y autoriza o bloquea un texto |
| | Elegibilidad | `eligibility` | Evalúa los 7 criterios y clasifica |
| | Almacenamiento | `storage` | Guarda y consulta. Único lugar con SQL |
| Base | Tipos comunes | `domain` | Qué es cada cosa: nota, cita, evaluación, resultado |
| | Estudio | `study` | Criterios, umbrales, tabla de nombres y textos en español |

En el código van en inglés; en los documentos, con sus nombres en español. Se divide el módulo que crezca.

## Con qué criterio se separó

Un componente se separa si cambia por un motivo propio, si se describe en una frase y si se puede probar solo. Lo que cambia junto va junto
([D103](minor-decisions.md#d103)).

- **Un componente por flujo, y no por paso.** Cada flujo tiene otro usuario y otro motivo para cambiar.
- **Privacidad y Elegibilidad no van dentro de Evaluación,** porque cada una se prueba sola. Consultas también usa Elegibilidad.
- **Extracción y verificación van juntas en el Asistente,** en archivos distintos. Hacia afuera son una sola pieza, que la Regla simple reemplaza completa.
- **Que la cita esté en la nota se comprueba en Lectura y citas,** y no en el Asistente, para que valga también para la Regla simple
  ([D54](minor-decisions.md#d54)).
- **Los textos en español van en un solo módulo,** porque los comparten avisos, consultas y reporte.
- **La tabla de nombres va en Estudio,** porque dice cómo se nombra cada criterio. La usan la verificación y las instrucciones del modelo ([D49](minor-decisions.md#d49)), y Avisos, para saber si
  una cita dice de qué criterio es.

## Si quieres cambiar algo

El orden para leer los archivos de `assistant`, `measurement`, `privacy` y `notes` está en el `__init__.py` de cada carpeta. Las rutas son dentro de `src/trial_screening/`.

| Si quieres cambiar… | Abre… | Ten en cuenta |
|---|---|---|
| Un umbral del estudio, como la edad o la HbA1c | `study/thresholds.py` | Sale de los [requisitos](requirements.md#41-criterios) |
| Cómo se evalúa un criterio o se clasifica al paciente | `eligibility.py` | |
| Cómo se nombra un criterio en la nota | `study/names.py` | El nombre va también en las instrucciones del modelo: una prueba falla si falta. **Invalida las grabaciones** |
| Las instrucciones del modelo | `assistant/instructions.md` | **Invalida las grabaciones** |
| El modelo o sus parámetros | `assistant/ollama.py` o `assistant/claude.py` | **Invalida las grabaciones** de ese modelo |
| Qué se acepta de lo que responde el modelo | `assistant/verification.py` y `assistant/mentions.py` | Las reglas están en [Verificar una cita](verification.md#las-reglas) |
| Cuándo se pregunta otra vez, y qué se acepta de esa respuesta | `assistant/second_round.py`. Que no descarte, `add_unless_discarding` en `eligibility.py` | [La segunda ronda](verification.md#la-segunda-ronda) |
| Las preguntas de la segunda ronda | `assistant/second-questions.toml` | **Invalida las segundas rondas** grabadas, y no las primeras |
| Una palabra o un nombre que se oculta, o que nunca se oculta | `privacy/vocabulary.py` y `privacy/common_names.txt` | Invalida una grabación si cambia el texto enviado de alguna de sus notas |
| Un texto del aviso | `alerts.py` | La medición tiene su propia copia de los títulos, en `measurement/alert_checks.py`: una prueba falla si difieren |
| Los nombres en español de criterios, valores y resultados | `study/wording.py` | Los usan los avisos, las consultas y el reporte |
| Una medida, una condición o una meta | `measurement/measuring.py`, y su texto en `measurement/report.py` | El reporte completo de ejemplo está en `tests/expected-report.md` |
| La tabla que compara varias corridas | `measurement/comparison.py` | |

**Qué invalida una grabación.** Se puede repetir solo si hoy se pediría exactamente lo mismo. Deja de servir si cambia:

- cualquier carácter de las instrucciones, el modelo o sus parámetros, aunque solo cambie su orden;
- las marcas que rodean la nota en el mensaje, `<nota>` y `</nota>`, en `write_message` de `assistant/model.py`;
- el nombre o el orden de los campos de la respuesta, en `assistant/extraction.py`;
- las palabras de una lista cerrada **o su orden:** `DiabetesType`, `PregnancyStatus`, `InsulinUse` y `ParticipationStatus`, en `domain.py`, y `FactStatus`, en `assistant/extraction.py`. Es fácil no verlo, porque ordenar una lista
  parece inofensivo;
- el texto de una nota después de ocultar sus datos personales.

Una prueba avisa de los cuatro primeros casos, y una grabación que no sirve detiene la corrida ([La grabación](#la-grabación)). Mover código o cambiar la verificación, los criterios, los avisos o el reporte no la invalida. Pero cualquier
cambio en `src/`, incluso un comentario, es otra versión del código, y dos corridas de versiones distintas no se comparan ([D124](minor-decisions.md#d124)).

## Evaluar notas

```mermaid
flowchart TB
    CLI["<b>Comandos</b><br/>Reciben la orden y muestran el resultado"]
    EVAL["<b>Evaluación</b><br/>Ejecuta los pasos en orden"]

    READ["<b>Lectura y citas</b><br/>Lee notas y busca<br/>citas en ellas"]
    PRIV["<b>Privacidad</b><br/>Oculta y revisa<br/>datos personales"]
    ASSIST["<b>Asistente</b><br/>Extrae con el modelo<br/>y verifica"]
    RULE["<b>Regla simple</b><br/>Busca palabras clave,<br/>para comparar"]
    ELIG["<b>Elegibilidad</b><br/>Evalúa los 7 criterios<br/>y clasifica"]
    STORE["<b>Almacenamiento</b><br/>Guarda y consulta<br/>resultados"]

    NOTES["Notas clínicas"]
    MODEL["Modelo de lenguaje"]
    DB[("Resultados")]

    CLI -->|"1. lee"| READ
    CLI --> EVAL
    EVAL -->|"2. oculta y revisa"| PRIV
    EVAL -->|"3. obtiene datos"| ASSIST
    EVAL -.->|"3. o bien"| RULE
    EVAL -->|"4. comprueba citas"| READ
    EVAL -->|"5. decide"| ELIG
    EVAL -->|"6. guarda"| STORE
    READ --> NOTES
    ASSIST --> MODEL
    STORE --> DB

    classDef own fill:#1f4e79,stroke:#8ab4d8,color:#ffffff
    classDef external fill:#5a5a5a,stroke:#b0b0b0,color:#ffffff
    class CLI,EVAL,READ,PRIV,ASSIST,RULE,ELIG,STORE,DB own
    class NOTES,MODEL external
```

Con el asistente, cuando la corrida ya está guardada, y salvo que sea solo para comparar, Comandos llama también a Avisos, que está en el [diagrama siguiente](#avisar-y-consultar) ([D146](minor-decisions.md#d146)).

Línea punteada: reemplaza al Asistente en la corrida de comparación. Azul, lo que construimos. Gris, lo que está fuera. Las flechas van de quien usa a lo que usa.

En los tres diagramas faltan, para no llenarlos de flechas, dos componentes que usan casi todos: **Tipos comunes** y **Estudio**.

## Avisar y consultar

```mermaid
flowchart LR
    CLI["<b>Comandos</b><br/>Reciben la orden y<br/>muestran el resultado"]
    ALERTS["<b>Avisos</b><br/>Redacta avisos y<br/>registra respuestas"]
    VIEWS["<b>Consultas</b><br/>Muestra avisos, detalle<br/>y datos que faltan"]
    STORE["<b>Almacenamiento</b><br/>Guarda y consulta<br/>resultados"]
    ELIG["<b>Elegibilidad</b><br/>Evalúa los 7 criterios<br/>y clasifica"]
    PRIV["<b>Privacidad</b><br/>Quita mayúsculas<br/>y tildes"]
    DB[("Resultados")]

    CLI --> ALERTS & VIEWS
    ALERTS -->|"compara<br/>palabras"| PRIV
    ALERTS -->|"lee resultados,<br/>guarda avisos"| STORE
    VIEWS -->|"lee"| STORE
    VIEWS -->|"causas del<br/>resultado"| ELIG
    STORE --> DB

    classDef own fill:#1f4e79,stroke:#8ab4d8,color:#ffffff
    class CLI,ALERTS,VIEWS,STORE,ELIG,PRIV,DB own
```

## Medir

```mermaid
flowchart LR
    CLI["<b>Comandos</b><br/>Reciben la orden y<br/>muestran el resultado"]
    MEAS["<b>Medición</b><br/>Lee las respuestas, calcula<br/>aciertos y condiciones"]
    STORE["<b>Almacenamiento</b><br/>Guarda y consulta<br/>resultados"]
    READ["<b>Lectura y citas</b><br/>Lee notas y abre<br/>los archivos"]
    ANSWERS["Respuestas esperadas"]
    RECORDED["Grabación del modelo"]
    REPORTS["Reportes"]

    CLI --> MEAS
    CLI -->|"lee las corridas"| STORE
    CLI -->|"lee las notas"| READ
    MEAS -->|"abre las respuestas"| READ
    READ --> ANSWERS
    CLI -->|"lee lo enviado<br/>y lo respondido"| RECORDED
    MEAS -->|"escribe"| REPORTS

    classDef own fill:#1f4e79,stroke:#8ab4d8,color:#ffffff
    classDef external fill:#5a5a5a,stroke:#b0b0b0,color:#ffffff
    class CLI,MEAS,STORE,READ,RECORDED,REPORTS own
    class ANSWERS external
```

## Quién puede usar a quién

Cada grupo usa solo los de abajo en la tabla, y los componentes de un mismo grupo no se llaman entre sí, con dos excepciones: Estudio usa los Tipos comunes, y Lectura y citas toma de Privacidad el
formato de las marcas, y nada más, para no mostrar una frase que traiga una. Además:

- el Asistente no conoce los umbrales del estudio: en `study`, umbrales y nombres van en archivos distintos;
- por eso, que un dato repetido no baste para descartar lo decide Elegibilidad, y Evaluación une a los dos;
- la Regla simple no usa la verificación del Asistente;
- solo Medición lee las respuestas esperadas. Al evaluar se leen solo los códigos de nota del archivo oficial;
- solo los Comandos usan Medición, y Medición no usa lo que comprueba: ni Privacidad, ni la búsqueda de citas, ni la Regla simple, ni Elegibilidad, ni Avisos. Del Asistente toma solo el formato de la grabación;
- solo los clientes de los modelos pueden sacar una nota del programa. El local no sale del equipo; el de Claude sí, y se usa solo si alguien lo pide;
- la revisión previa al envío no usa los patrones ni las listas del paso que oculta: comparten solo el formato de las marcas, el tipo del texto ocultado y la función que quita mayúsculas y tildes.

## Garantías que da la estructura

Python no impide todo. La última columna dice qué pasa de verdad si alguien se equivoca.

| Garantía | Origen | Cómo se asegura | Si alguien se equivoca |
|---|---|---|---|
| Ningún modelo recibe un texto sin revisar | R6 | Cada cliente recibe un texto autorizado, un tipo propio que solo crea Privacidad. Los nombres ocultados van aparte | Pasar texto común, o la nota entera, falla al ejecutar |
| La nota no sale del equipo, salvo que se pida Claude | R6 | El cliente local llama a una dirección fija del propio equipo, sin proxy ni redirecciones ([D127](minor-decisions.md#d127)). Claude no es el valor por defecto ([D140](minor-decisions.md#d140)) | Lo detecta una prueba, con otro servidor que no debe recibir nada. Otra comprueba que sin `--model` no se llame a ningún modelo |
| Repetir una corrida da lo mismo | RNF5 | Hay un solo camino para evaluar, que lee la grabación ([D125](minor-decisions.md#d125)) | Si la grabación es de otras instrucciones o de otro texto, o le falta una nota, la corrida se detiene |
| Toda cita guardada es literal y sin marcas | R3, CA2 | Una sola comprobación, común al Asistente y la Regla simple | El criterio queda «no verificado» ([D55](minor-decisions.md#d55)), y Medición lo vuelve a comprobar con otro código |
| Una falla no se vuelve «no candidato» | R5 | «No procesada» es otro tipo y otra tabla, sin campo de resultado. La evaluación exige los 7 criterios | Falla al ejecutar |
| Ninguna nota se pierde | Nuestro | Cada nota da una evaluación o una «no procesada», y las filas apartadas se suman | Lo detecta una prueba |
| Nada queda a medias ni repetido | Nuestro | Una transacción por corrida ([D122](minor-decisions.md#d122)), y claves únicas | La base lo impide |
| El asistente no ve las respuestas ni los umbrales | R8 | Están en módulos que no importa | Lo detecta una prueba |
| La medición no se comprueba a sí misma | Nuestro | Busca citas alteradas y datos personales con código propio | Lo detecta una prueba |
| Los plazos usan la fecha de referencia | Requisitos, 4.1 | Es una constante del estudio. Elegibilidad no pide la hora al sistema | Lo detecta una prueba, y los casos límite |
| Los errores no filtran texto | R6 | Toda excepción de una nota se convierte en un código fijo | Una prueba busca un dato personal en toda la salida |

**Lo que la estructura no puede garantizar:** que solo un dato bien verificado descarte a un paciente (R5). Depende de que la verificación sea buena, y se cubre con pruebas y medición.

**Al construir,** un descuido fácil: las librerías de validación y de línea de comandos repiten por defecto el valor recibido en sus errores, y hay que desactivarlo. Además, una prueba recorre los 7 criterios y
falla si a uno le falta su entrada en alguna tabla.

## Los clientes de los modelos

Hay dos, `ollama` y `claude`, cada uno en su archivo y con tres funciones: una pregunta, que recibe el texto autorizado y, en la segunda ronda, qué criterio preguntar, y devuelve la respuesta y sus tokens, y las otras dicen qué modelo responde y qué huella tiene lo que se le
pide ([D24](minor-decisions.md#d24)). El comando elige uno con `--model` ([D140](minor-decisions.md#d140)) y se lo entrega a Evaluación. En las pruebas se pasa una función inventada.

- **Dentro de cada archivo:** cómo se llama, los parámetros, el nombre del modelo, cómo se leen los tokens y la traducción de sus errores.
- **Igual para los dos:** las instrucciones, el mensaje con la nota, la respuesta y el error, que están en `assistant/model.py`; el formato que se pide y su validación, los reintentos, la verificación y qué hacer si falla.
- **Antes de preguntar** se comprueba que el modelo esté instalado o, con Claude, que haya una sesión de suscripción ([D143](minor-decisions.md#d143)). Si no, se detiene ahí. No comprueba todo: con Claude, si falta cupo o conexión, o si Claude Code es una versión antigua, todas las notas quedan «no procesadas» por `no_model_answer`.
- **Qué se aísla en Claude** está en [D142](minor-decisions.md#d142). Qué no se puede, en los [límites](known-limits.md#límites-del-método) y en las [pruebas de acceso](../research/model-access-tests.md#claude--p-dentro-del-sistema).

## La grabación

Una corrida con el modelo tiene dos partes: preguntar y grabar, y después evaluar leyendo ese archivo. Repetirla es saltarse la primera ([D125](minor-decisions.md#d125)).

- **Dónde:** un archivo JSON nuevo por corrida en `data/recorded/`, con su fecha y hora UTC como nombre. Nunca reemplaza otro. Git lo ignora. Las publicadas tienen un nombre fijo ([D141](minor-decisions.md#d141)), los únicos que git acepta: ese nombre se pone recién después de buscar datos personales en ella ([D26](minor-decisions.md#d26)). `ollama.json` y `claude.json` traen las
  60 notas oficiales, con las respuestas de la segunda medición y la segunda ronda de la tercera. Las dos de `new-notes/`, con los mismos nombres, las 12 [notas nuevas](../../data/trap-cases/README.md#segundos-reservados).
- **Qué trae,** igual para los dos modelos: cuál respondió, la huella de lo que se le pide y, por nota, el texto enviado, la respuesta o el motivo de la falla, y los tokens y el tiempo de todos los intentos ([D25](minor-decisions.md#d25)).
- **Si se pidió la segunda ronda,** trae además la huella de esas preguntas y, por cada una, lo mismo que una nota y su criterio. Va en el mismo archivo ([D154](minor-decisions.md#d154)). Una grabación sin ella sirve para `code` y `none`; con `second-round`, la corrida se
  detiene (`no_second_round`).
- **Completar una grabación:** `evaluate --model ollama --recording ARCHIVO --verify second-round` toma las respuestas de ese archivo, hace solo la segunda ronda, y escribe otro con las dos partes y con las notas que se pidió evaluar. Tiene que ser el mismo modelo
  (`recording_of_another_model`), y antes de preguntar se comprueba que estén todas las notas, con el mismo texto. Si ya trae la segunda ronda de hoy, no pregunta nada ni escribe otro archivo.
- **Qué no trae:** nada de la cuenta ni de la sesión de Claude; las instrucciones, que están en git; las notas bloqueadas, que no se envían; ni los intentos que fallaron antes de una respuesta.
- **Retirar una nota,** si en lo enviado aparece un dato personal: en una copia con otro nombre, porque la corrida sigue con la original ([T20](known-limits.md#t20)), una persona deja en ella `"sent_text": null`, `"answer": null` y `"failure": "possible_personal_data"`. Los tres van juntos, también en cada pregunta de su segunda ronda: si queda alguno sin cambiar, el archivo no se
  puede usar (`unreadable_recording`). Con el texto todavía ahí, se publicaría el dato.
- **Cuándo no sirve:** si cambiaron las instrucciones, el formato, los parámetros o el texto de la nota, o si falta una. Sí sirve para evaluar solo una parte de sus notas. De las dos oficiales, una prueba revisa todas sus notas, porque un cambio al ocultar datos personales
  impediría repetir la medición oficial. Si falla, dice solo cuántas no calzan: ni cuáles, ni su texto, ni lo que respondió el modelo. Otras evalúan y miden con cada una de las cuatro publicadas, y exigen las mismas cifras que sus reportes.

## Por dónde entra el usuario

Por los comandos ([D14](../decisions.md#d14)), con `trial-screening` o con `python -m trial_screening`. `demo.py` corre los principales, uno tras otro ([D145](minor-decisions.md#d145)). No tienen reglas. Los flujos no imprimen: devuelven datos o, en las vistas y el reporte, el texto ya armado, para que una API pueda usarlos después sin cambiarlos.

También por una interfaz web, que es opcional y va aparte.

## La interfaz web

Está en `webapp/`, fuera del programa ([D147](minor-decisions.md#d147)). Es una capa visual: no tiene reglas, y el programa no la conoce ni la necesita. Como no está en `src/`, cambiarla no cambia la versión del código de una corrida.

| Página | Archivo | Qué hace | Qué usa |
|---|---|---|---|
| Inicio | `home_page.py` | Elegir usuario. No hay contraseña ([D83](minor-decisions.md#d83)) | |
| Operador | `operator_page.py` | Elegir de dónde salen las respuestas, evaluar y ver el avance | `evaluate_strategies.py`. Para saber si hay un modelo, `describe_model` de cada cliente |
| Médico | `doctor_page.py` | Leer los avisos, abrir a un paciente y decidir (HU1, HU2, R7) | Almacenamiento, y de Avisos, `mark_as_seen` y `record_response` |
| Equipo científico | `team_page.py` | Ver a cualquier paciente y qué dato falta pedir, y medir (HU3, HU5) | Almacenamiento y el comando `compare` |

- **Un clic en «Evaluar» son cuatro corridas,** una por estrategia: `second-round`, `code`, `none` y la regla simple. La primera le pregunta al modelo y graba las dos rondas. Las otras dos del asistente leen esa grabación. Si una falla, las demás se guardan, y la página dice cuál falta. Si el modelo no dejó ninguna respuesta, no se guarda nada. La lista del operador marca esas evaluaciones como «incompleta: no se pudo calcular todo», y el mensaje de la falla las explica en pocas palabras.
- **Las cuatro van en un solo proceso,** aparte de la página: no se congela, cerrarla no corta la evaluación, y cancelar detiene todo, y el mensaje dice qué quedó: nada, o la evaluación n.º N, incompleta. Hay una evaluación a la vez, y todas las pestañas ven la misma.
- **La base no dice qué corridas son del mismo clic:** se deduce al leerlas (`strategies.py`). Una corrida sigue a la anterior si viene después en ese orden, leyó las mismas notas y empezó menos de 60 segundos después. Alcanza, porque una corrida empieza cuando el modelo ya respondió. Las corridas hechas por comando también aparecen, y pueden verse como evaluaciones incompletas. Si las corridas de una evaluación vienen de modelos o grabaciones distintos, «Medición» no calcula nada y pide una evaluación nueva: compararlas sería comparar modelos y no estrategias. Las cifras dicen qué modelo respondió.
- **El médico y el equipo ven solo la corrida de `code`.** La de `second-round` también crea avisos, pero la app no los muestra, y «visto» queda registrado en los de `code`. Una evaluación sin esa corrida aparece solo en la lista del operador.
- **Lo demás se lee de la base** y se escribe con los textos de Estudio y de Consultas. Cómo se juntan está en `run_rows.py`, y las pruebas los comparan con los del comando.
- **Abrir a un paciente deja su aviso como visto,** si lo abre su médico ([D148](minor-decisions.md#d148)). En la página del equipo científico, no.
- **Una decisión queda siempre en el paciente que está a la vista:** el botón lleva su código, así que un clic tardío sobre el anterior no hace nada. Y en el primer segundo no se registra ninguna, porque suele ser el segundo clic de uno doble.
- **Palabras de la pantalla.** Una evaluación tiene su propio número, que es su lugar en la lista, y no el de sus corridas. Un aviso que nadie abrió dice «Nuevo», con un punto que dibuja el estilo, porque los íconos de Streamlit salen sin relleno, donde los comandos dicen «generado»: a un médico esa palabra no le dice nada.
- **Evalúa las 60 notas, y mide contra las 30 respuestas oficiales** ([D151](minor-decisions.md#d151)). Las lee solo el comando `compare`, en otro proceso, y da totales: ninguna nota se muestra con su respuesta. `figures.py` toma las cifras de su tabla por el nombre de cada fila, y si algo no calza, no muestra ninguna y dice que no se pueden leer.
- **Las cifras de las 12 notas nuevas son las publicadas.** Están escritas en `measurement.md`, con los textos de la pestaña, y una prueba las compara con el [reporte 7](../../reports/7-tercera-medicion-estrategias-modelo-local.md).
- **No muestra una nota ni una grabación** ([D89](minor-decisions.md#d89)). Las citas van como texto simple, porque con formato podrían verse distintas de la nota (R3).
- **Solo se abre desde el mismo equipo,** no envía estadísticas de uso, y trae su tipografía y su ícono: abrir una página no pide nada a otro equipo. Los colores, los bordes y la letra están en `webapp/.streamlit/config.toml`, y lo que eso no alcanza, en `webapp/style.css`. Ahí una tarjeta completa pasa a ser su botón, que sigue ahí para el teclado y el lector de pantalla.
