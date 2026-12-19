# Componentes

Las partes del código, qué hace cada una y quién puede usar a quién. Los diagramas siguen el modelo C4 ([D105](minor-decisions.md#d105)); el de contexto está en
[diseño](../design.md).

## Cuáles son

| Grupo | Componente | En el código | Qué hace |
|---|---|---|---|
| Entrada | Comandos | `cli` | Recibe la orden, llama a un flujo y muestra lo que devuelve. No contiene reglas |
| Flujos | Evaluación | `screening` | Ejecuta en orden los pasos de [evaluar una nota](evaluate-notes.md) y cierra la corrida |
| | Avisos | `alerts` | [Redacta avisos](alerts.md) y registra la respuesta del médico |
| | Consultas | `queries` | [Muestra lo guardado](queries.md) a quien puede verlo |
| | Medición | `measurement` | [Compara corridas](measurement.md) con las respuestas esperadas y comprueba las condiciones |
| Obtener los datos de la nota | Asistente | `assistant` | Extrae los datos con el modelo y los [verifica](verification.md). Incluye el cliente del modelo |
| | Regla simple | `keyword_rule` | Los obtiene con palabras clave, para comparar |
| Compartidos | Lectura y citas | `notes` | Lee notas, las divide en frases, busca citas en ellas e interpreta números y fechas |
| | Privacidad | `privacy` | Oculta datos personales, y autoriza o bloquea un texto |
| | Elegibilidad | `eligibility` | Evalúa los 7 criterios y clasifica |
| | Almacenamiento | `storage` | Guarda y consulta. Único lugar con SQL |
| Base | Tipos comunes | `domain` | Qué es cada cosa: nota, cita, evaluación, resultado |
| | Estudio | `study` | Criterios, umbrales, tabla de términos y textos en español |

En el código van en inglés; en los documentos, con sus nombres en español. Se parte con unos 20 archivos en total, y se divide el que crezca.

## Con qué criterio se separó

Un componente se separa si cambia por un motivo propio, si se describe en una frase y si se puede probar solo. Lo que cambia junto va junto
([D103](minor-decisions.md#d103)).

- **Un componente por flujo, y no por paso.** Cada flujo tiene otro usuario y otro motivo para cambiar.
- **Privacidad y Elegibilidad no van dentro de Evaluación,** porque Medición también las usa.
- **Extracción y verificación van juntas en el Asistente,** en archivos distintos. Hacia afuera son una sola pieza, que la Regla simple reemplaza completa.
- **Que la cita esté en la nota se comprueba en Lectura y citas,** y no en el Asistente, para que valga también para la Regla simple
  ([D54](minor-decisions.md#d54)).
- **Los textos en español van en un solo módulo,** porque los comparten avisos, consultas y reporte.
- **La tabla de términos va en Estudio,** porque la usan la verificación, la privacidad y las instrucciones del modelo ([D49](minor-decisions.md#d49)).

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

    CLI --> EVAL
    EVAL -->|"1. lee<br/>4. comprueba citas"| READ
    EVAL -->|"2. oculta"| PRIV
    EVAL -->|"3. obtiene datos"| ASSIST
    EVAL -.->|"3. o bien"| RULE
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
    DB[("Resultados")]

    CLI --> ALERTS & VIEWS
    ALERTS -->|"lee resultados,<br/>guarda avisos"| STORE
    VIEWS -->|"lee"| STORE
    VIEWS -->|"causas del<br/>resultado"| ELIG
    STORE --> DB

    classDef own fill:#1f4e79,stroke:#8ab4d8,color:#ffffff
    class CLI,ALERTS,VIEWS,STORE,ELIG,DB own
```

## Medir

```mermaid
flowchart LR
    CLI["<b>Comandos</b><br/>Reciben la orden y<br/>muestran el resultado"]
    MEAS["<b>Medición</b><br/>Calcula aciertos<br/>y condiciones"]
    STORE["<b>Almacenamiento</b><br/>Guarda y consulta<br/>resultados"]
    ELIG["<b>Elegibilidad</b><br/>Evalúa los 7 criterios<br/>y clasifica"]
    PRIV["<b>Privacidad</b><br/>Oculta y revisa<br/>datos personales"]
    READ["<b>Lectura y citas</b><br/>Lee notas y busca<br/>citas en ellas"]
    ANSWERS["Respuestas esperadas"]
    REPORTS["Reportes"]

    CLI --> MEAS
    MEAS -->|"lee corridas"| STORE
    MEAS -->|"mide al modelo<br/>sin verificar"| ELIG
    MEAS -->|"comprueba<br/>lo enviado"| PRIV
    MEAS -->|"comprueba<br/>las citas"| READ
    MEAS -->|"compara"| ANSWERS
    MEAS -->|"escribe"| REPORTS

    classDef own fill:#1f4e79,stroke:#8ab4d8,color:#ffffff
    classDef external fill:#5a5a5a,stroke:#b0b0b0,color:#ffffff
    class CLI,MEAS,STORE,ELIG,PRIV,READ,REPORTS own
    class ANSWERS external
```

## Quién puede usar a quién

Cada grupo usa solo los de abajo en la tabla, y los componentes de un mismo grupo no se llaman entre sí, salvo Estudio, que usa los Tipos comunes. Además:

- el Asistente no conoce los umbrales del estudio: en `study`, umbrales y términos van en archivos distintos;
- la Regla simple no usa la verificación del Asistente;
- solo Medición lee las respuestas esperadas. Evaluación lee solo los códigos de nota de ese archivo;
- solo el cliente del modelo sale a la red;
- la revisión previa al envío no usa los patrones del paso que oculta: comparten solo el formato de las marcas.

## Garantías que da la estructura

Python no impide todo. La última columna dice qué pasa de verdad si alguien se equivoca.

| Garantía | Origen | Cómo se asegura | Si alguien se equivoca |
|---|---|---|---|
| El modelo no recibe un texto sin revisar | R6 | El cliente recibe un texto autorizado, un tipo propio que solo crea Privacidad. Los nombres ocultados van aparte | Pasar texto común falla al ejecutar |
| Toda cita guardada es literal y sin marcas | R3, CA2 | Una sola comprobación, común al Asistente y la Regla simple | Falla al ejecutar, y Medición lo vuelve a comprobar con otro código |
| Una falla no se vuelve «no candidato» | R5 | «No procesada» es otro tipo y otra tabla, sin campo de resultado. La evaluación exige los 7 criterios | Falla al ejecutar |
| Ninguna nota se pierde | Nuestro | Al cerrar la corrida se cuadran las filas | Falla al ejecutar |
| Nada queda a medias ni repetido | Nuestro | Una transacción por evaluación, y claves únicas | La base lo impide |
| El asistente no ve las respuestas ni los umbrales | R8 | Están en módulos que no importa | Lo detecta una prueba que revisa las importaciones |
| Los plazos usan la fecha de referencia | Requisitos, 4.1 | Es una constante del estudio. Elegibilidad no pide la hora al sistema | La misma prueba, y los casos límite |
| Nadie ve un paciente ajeno | HU1 | Cada vista exige quién pregunta, y los comandos no consultan la base directamente | Sin ese dato, falla. La identidad no se comprueba: es un límite |
| Los errores no filtran texto | R6 | Toda excepción de una nota se convierte en un código fijo | Una prueba busca un dato personal en toda la salida |

**Lo que la estructura no puede garantizar:** que solo un dato bien verificado descarte a un paciente (R5). Depende de que la verificación sea buena, y se cubre con pruebas y medición.

**Al construir,** dos descuidos fáciles: las librerías de validación y de línea de comandos repiten por defecto el valor recibido en sus errores, y hay que desactivarlo; y el error de una extracción
fallida debe llevar los tokens gastados, porque también se informan.

**Pruebas que hacen cumplir lo anterior:** una recorre los 7 criterios y falla si a uno le falta su entrada en alguna tabla; otra revisa las importaciones. Conviene además abrir la base en modo de solo
lectura para consultar, y crear el reporte de forma que falle si ya existe.

## El cliente del modelo

Una interfaz, `ModelClient`: recibe las instrucciones, el texto autorizado, el formato y los números de repetición y de intento, y devuelve la respuesta, los tokens y el tiempo. Cada canal tiene su propia clase
([D24](minor-decisions.md#d24)).

| Adaptador | Para qué |
|---|---|
| `claude -p` | Ajustar y medir en el equipo propio. Nunca para usuarios: ahí va Bedrock |
| Ollama | Modelos locales |
| Grabación | Repite respuestas reales guardadas ([D11](../decisions.md#d11), [D25](minor-decisions.md#d25)) |
| Respuestas inventadas | Solo en las pruebas, para simular fallas |
| Bedrock | Se agrega cuando se use |

- **Dentro de cada clase:** cómo se llama, cómo se pide el formato, el nombre del modelo, cómo se leen los tokens y la traducción de sus errores.
- **Fuera, igual para todas:** instrucciones con el esquema, validación, verificación, reintentos y qué hacer si falla. Un error también trae sus tokens.
- **`claude -p`:** se apagan sus reintentos (`MAX_STRUCTURED_OUTPUT_RETRIES=1` y `CLAUDE_CODE_MAX_RETRIES`), su segunda llamada (`CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`) y las actualizaciones
  (`DISABLE_AUTOUPDATER=1`); se usa el nombre completo del modelo y no un alias, que puede cambiar entre dos corridas; la versión del programa queda en `model_settings`; y se suman los tokens de caché, que
  llegan en campos aparte. Además, la nota va por la entrada estándar y no como argumento; y se quita `ANTHROPIC_API_KEY` del entorno, porque con
  ella cobraría por API. El comando y sus diferencias con Bedrock están en [pruebas de acceso](../research/model-access-tests.md).
- **Grabar:** una opción de evaluar guarda las respuestas, con sus tokens y su tiempo, en `data/recorded/`, que git ignora hasta revisarla ([D26](minor-decisions.md#d26)). Las de notas etiquetadas se
  graban recién en la primera medición.

## Por dónde entra el usuario

Solo comandos ([D14](../decisions.md#d14)). No tienen reglas, y los flujos devuelven datos y no texto impreso, para que una API pueda usarlos después sin cambiarlos.
