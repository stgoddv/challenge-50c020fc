# Arquitectura

El sistema toma una nota clínica, oculta los datos personales, extrae los datos de los 7 criterios, los verifica y clasifica al paciente. Con ese resultado crea el aviso para el médico. Solo la extracción usa un modelo de lenguaje, y el resto es código.

```mermaid
flowchart LR
    READ["Leer<br/>la nota"] --> PRIV["Ocultar datos<br/>personales<br/>y revisar"]
    PRIV --> EXT["Extraer<br/>con el modelo"]
    EXT --> VER["Verificar<br/>en la nota"]
    VER --> ELIG["Evaluar<br/>y decidir"]
    ELIG --> STORE["Guardar"]
    STORE --> ALERT["Avisar<br/>al médico"]

    classDef own fill:#1f4e79,stroke:#8ab4d8,color:#ffffff
    classDef model fill:#7a4a00,stroke:#e0b070,color:#ffffff
    class READ,PRIV,VER,ELIG,STORE,ALERT own
    class EXT model
```

## Un ejemplo

Supongamos una nota que dice: «Paciente mujer de 58 años, Sra. Rosa Soto. Diabetes mellitus tipo 2 diagnosticada en marzo de 2020. HbA1c 8,4 %. Suspendió insulina en marzo.»

1. El nombre se reemplaza por una marca, y el texto queda «Sra. [NOMBRE]». Otra revisión busca correos, teléfonos y RUT que se hayan escapado.
2. El modelo recibe ese texto y devuelve la edad, el diagnóstico con su fecha y la HbA1c, cada uno con la frase de donde lo sacó. Sobre la insulina responde que la paciente no la usa.
3. El código busca esos datos en la nota. Encuentra los tres primeros, pero en el caso de la insulina ve una mención sin una negación, que no coincide con lo que respondió el modelo.
4. Las tres inclusiones se cumplen y el embarazo no aplica por la edad. La insulina queda sin confirmar, y la nota no dice nada sobre la función renal ni sobre otro estudio, así que la paciente queda en «revisar».
5. El médico recibe un aviso que indica qué criterios se cumplen y qué datos faltan.

## Las etapas

**Lectura.** Cada fila del archivo se valida sin modificar el texto. Si una fila está dañada se aparta con su motivo, y las demás siguen.

**Ocultamiento de datos personales.** Varias capas de reglas buscan nombres, teléfonos, correos y RUT: por formato, por contexto («Sra.», «Dr.», «su hija»), por parejas de palabras con mayúscula y con una lista de nombres y apellidos comunes en Chile. Los parentescos y las negaciones se conservan, porque si «Madre Rosa Soto usa insulina» quedara como «[NOMBRE] usa insulina», parecería que habla de la paciente.

**Revisión previa al envío.** Usa reglas distintas a las anteriores, más generales: cualquier `@`, un «+56» o 7 dígitos seguidos que no sean una fecha. Si encuentra algo, la nota no se envía. El cliente del modelo solo acepta textos que pasaron por esta revisión. No detecta un nombre que la etapa anterior no haya visto.

**Extracción.** Se hace una sola llamada por nota. El modelo entrega cada dato junto con un fragmento copiado de la nota, e indica si el dato está, no está o es confuso. No conoce los límites del estudio, así que no puede decidir si un criterio se cumple. Las [instrucciones](../src/trial_screening/assistant/instructions.md) están en un archivo aparte.

**Verificación.** Se explica en la sección siguiente.

**Evaluación y decisión.** El código aplica la regla de cada criterio y clasifica al paciente. La decisión se probó con las 2.916 combinaciones posibles de valores.

**Guardado.** Se guardan los códigos, el resultado y las frases citadas, pero no el texto de la nota. Cada evaluación queda como una corrida nueva y no reemplaza a las anteriores.

**Aviso.** Se arma con una plantilla y tiene como máximo 60 palabras. Si no cabe, se quitan las citas más largas, que igual se pueden ver en el detalle. Se crea un aviso por cada «posible candidato» y por cada «revisar». Cuando el médico abre a su paciente, el aviso queda como visto, y después puede aceptar evaluarlo o descartarlo.

Si algo falla en una nota, por ejemplo porque el modelo no responde, queda como «no procesada» con su motivo. Es distinto de «revisar», que es un resultado clínico y lo mira el médico.

## Cómo se verifica un dato

Que una frase esté en la nota no asegura que respalde el dato. «Glicemia 121 mg/dL» puede estar en la nota y no sirve para afirmar que la HbA1c es 121. Por eso, con la verificación extra, el código lee la nota por su cuenta y acepta un dato solo si llega a lo mismo que el modelo. Las reglas son seis:

1. La cita debe estar literalmente en la nota. Se guarda el texto de la nota y no el que escribió el modelo.
2. El dato debe ir junto al nombre de su criterio, en la misma parte de la frase, sin una coma o un punto entre medio.
3. La fecha del diagnóstico debe ir junto a la diabetes, y la de otro estudio, junto a la participación.
4. Un «no» o un «sin» antes del nombre, o un «negativo» después, niega la mención.
5. Una lista de medicamentos sin insulina respalda que el paciente no la usa.
6. Todas las menciones de un criterio deben llevar al mismo valor.

Si alguna no se cumple, el criterio queda sin información. El código nunca reemplaza la respuesta del modelo por la suya, porque su lectura es más básica y también puede fallar.

Al evaluar se puede elegir entre tres estrategias:

| Estrategia | Opción | Qué hace |
|---|---|---|
| IA con verificación extra | `--verify code` (por defecto) | Aplica las seis reglas |
| IA | `--verify none` | Solo comprueba que la cita esté en la nota y traiga el número o la fecha |
| Palabras clave | `--evaluator keyword_rule` | No usa el modelo. Es la regla simple con que los [requisitos](requirements.md#reglas-de-negocio) piden comparar |

Los resultados de cada una están en [evaluación](evaluation.md).

## Los módulos

El código está en `src/trial_screening/`. Cada módulo corresponde a una etapa o a un uso.

| Módulo | Qué hace | Cómo está implementado |
|---|---|---|
| `cli` | Recibe los comandos y muestra los resultados | [Flujos de usuario](implementation/user-flows.md) |
| `screening` | Ejecuta las etapas en orden | [Recorrido de una evaluación](implementation/evaluation-flow.md) |
| `notes` | Lee las notas, busca citas e interpreta números y fechas | [Recorrido](implementation/evaluation-flow.md) y [verificación](implementation/verification.md) |
| `privacy` | Oculta los datos personales y autoriza el envío | [Ocultamiento](implementation/privacy.md) |
| `assistant` | Pregunta al modelo, graba sus respuestas y las verifica | [Extracción](implementation/extraction.md) y [verificación](implementation/verification.md) |
| `keyword_rule` | Obtiene los datos con palabras clave | [Verificación](implementation/verification.md) |
| `eligibility` | Evalúa los criterios y clasifica | [Criterios](implementation/study-rules.md) |
| `storage` | Guarda y consulta en SQLite | [Recorrido](implementation/evaluation-flow.md#la-base-de-datos) |
| `alerts` y `queries` | Arman los avisos y muestran lo guardado | [Flujos de usuario](implementation/user-flows.md) |
| `measurement` | Compara los resultados con las respuestas esperadas | [Medición](implementation/measurement.md) |
| `domain` y `study` | Tipos comunes, criterios, límites y textos en español | [Criterios](implementation/study-rules.md) |

El modelo no recibe los límites del estudio, y solo el módulo de medición lee las respuestas oficiales. Hay pruebas que fallan si alguna de esas separaciones se rompe.

La app web está en `webapp/`, fuera del programa. Llama a los mismos comandos y funciones, y no contiene reglas clínicas.

## Los datos guardados

Se usa una base SQLite con 7 tablas:

```mermaid
erDiagram
    runs ||--o{ evaluations : "agrupa"
    runs ||--o{ unprocessed_notes : "registra"
    evaluations ||--|{ criterion_evaluations : "siempre 7"
    criterion_evaluations ||--o{ quotes : "respaldada por"
    evaluations ||--o| alerts : "genera"
    alerts ||--o{ alert_responses : "recibe"
```

Una corrida (`runs`) se guarda completa o no se guarda. Las respuestas del médico se agregan sin borrar las anteriores, y vale la última decisión.

## Las respuestas grabadas

Cada vez que se consulta al modelo, el texto enviado, ya sin los datos personales detectados, y las respuestas quedan en un archivo JSON en `data/recorded/`. La evaluación siempre se hace leyendo ese archivo. Así cualquier persona puede repetir los resultados sin instalar un modelo ni pagar por usarlo. Hay cuatro grabaciones publicadas, dos de `gemma4:e4b` y dos de Claude Haiku. Antes de publicar una hay que buscar datos personales en ella, porque un nombre que no se haya ocultado también quedaría ahí.

Una grabación deja de servir si cambian las instrucciones, el modelo, sus parámetros o el texto que se envía. En ese caso la corrida se detiene con un error y hay que volver a preguntar.
