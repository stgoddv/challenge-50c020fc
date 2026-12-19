# Modelo de datos

Qué existe en el problema, qué se guarda y dónde. Se usa SQLite ([D12](../decisions.md#d12)).

Tres niveles que no conviene confundir: el **modelo de dominio** (qué existe), las **tablas** (cómo se guarda) y las **clases y funciones** (cómo se
escribe). Que algo sea entidad no significa que tenga tabla propia.

## Entidades

| Entidad | Qué es | Para qué sirve | Origen |
|---|---|---|---|
| Estudio | EST-01, con su fecha de referencia | Producción | R1 |
| Criterio | Cada una de las 7 condiciones, de inclusión o exclusión | Producción | R1 |
| Paciente | Solo su código y su sexo | Producción | R7, datos |
| Médico | El tratante, que recibe el aviso; solo su código | Producción | R7, datos |
| Nota clínica | El texto que se evalúa | Producción | Datos |
| Corrida | Una ejecución que evalúa un grupo de notas con una misma configuración | Producción y medición | Nuestra |
| Evaluación | El resultado de una nota en una corrida | Producción | R4 |
| Evaluación de criterio | El valor de un criterio, con su cita o motivo | Producción | R2, R3 |
| Nota no procesada | Una fila que no se pudo evaluar, con su motivo | Producción | Nuestra |
| Aviso | El texto para el médico | Producción | R7 |
| Respuesta del médico | Lo vio, aceptó evaluar o descartó | Producción | R7 |
| Etiqueta | La respuesta correcta de una nota | Solo medición | R8, datos |

No son entidades: la cita, que es un dato de la evaluación de criterio; el equipo científico y el responsable de privacidad, de quienes no se guarda nada; y la medición, que es un
reporte calculado.

La medición usa las entidades de producción y las compara con las etiquetas. La dependencia va en un solo sentido: la medición conoce al asistente, pero el asistente no conoce las
etiquetas.

```mermaid
erDiagram
    ESTUDIO["Estudio"]
    CRITERIO["Criterio"]
    MEDICO["Médico"]
    PACIENTE["Paciente"]
    NOTA["Nota clínica"]
    ETIQUETA["Etiqueta"]
    CORRIDA["Corrida"]
    EVALUACION["Evaluación"]
    EVAL_CRITERIO["Evaluación de criterio"]
    NO_PROCESADA["Nota no procesada"]
    AVISO["Aviso"]
    RESPUESTA["Respuesta del médico"]

    ESTUDIO ||--|{ CRITERIO : "define 7"
    MEDICO ||--|{ NOTA : "atiende"
    PACIENTE ||--|| NOTA : "tiene"
    NOTA ||--o| ETIQUETA : "respuesta correcta"
    NOTA ||--o{ EVALUACION : "una por corrida"
    CORRIDA ||--o{ EVALUACION : "agrupa"
    CORRIDA ||--o{ NO_PROCESADA : "registra"
    EVALUACION ||--|{ EVAL_CRITERIO : "siempre 7"
    CRITERIO ||--o{ EVAL_CRITERIO : "se evalúa en"
    EVALUACION ||--o| AVISO : "genera"
    AVISO ||--o{ RESPUESTA : "recibe"
```

- El médico de un aviso es el de su nota.
- Un paciente tiene una sola nota, como en los datos. Con fichas reales serían varias.
- De las notas, solo 30 tienen etiqueta. Un «no candidato» no genera aviso.

### Qué es una corrida

Cada vez que se evalúa un grupo de notas, con el asistente o con la regla simple, se crea una corrida ([D13](../decisions.md#d13)). Ejemplo:

| Corrida | Quién evaluó | Notas | Resultado |
|---|---|---|---|
| 1, 2 y 3 | El asistente, con la misma configuración | Las mismas 60 | 60 evaluaciones cada una |
| 4 | La regla simple | Las mismas 60 | 60 evaluaciones |

En producción las notas llegarían de a una. Lo útil que queda es saber con qué modelo, instrucciones y reglas se obtuvo cada resultado, así que probablemente la corrida pase de ser un
lote a ser la versión del asistente que evaluó cada nota.

### De quién es el resultado

Pertenece a la **nota**, y se muestra por paciente, como pide R4, llegando a través de ella ([D61](minor-decisions.md#d61)).

**Trampa de los datos:** el número de la nota nunca coincide con el del paciente (0 de 60). Hará falta una prueba que detecte si se confunden.

### Dónde vive el texto de la nota

Se guarda una nota **sin texto** ([D9](../decisions.md#d9)):

| | En producción | Aquí |
|---|---|---|
| Dónde vive el texto | En la ficha clínica | En `notas_clinicas.csv`, que la simula |
| Cómo se obtiene | Se pide a la ficha, con un permiso propio | Se lee del archivo |
| Qué guardamos nosotros | Códigos, resultado, frases citadas, aviso y huella del texto enviado | Lo mismo |
| Cómo se vuelve a comprobar una cita | Se pide la nota otra vez | Se lee el archivo otra vez |

Leer las notas queda en una sola parte del código: conectar una ficha real cambia esa parte y no el resto.

### Notas no procesadas

Van en una lista aparte ([D62](minor-decisions.md#d62)).

- **Motivos:** fila mal formada, paciente o nota repetida, posible dato personal, servicio sin respuesta, respuesta inválida del modelo o error de nuestro código.
- El motivo es un código de una lista fija, nunca el mensaje original ni texto de la nota. Una fila sin `nota_id` válido se identifica por su número de fila.
- **En producción:** una cola de fallidas (DLQ) para lo que conviene reintentar, con solo el `nota_id` en el mensaje. Las filas mal formadas se rechazan al entrar, y los posibles datos
  personales van a una revisión con acceso restringido. La cola no reemplaza la lista: sin ella nadie vería qué pacientes quedaron sin evaluar.

## Tablas

Los nombres y los valores guardados van en inglés, como el resto del código; los valores oficiales se traducen al leer y al mostrar. Los tipos y nombres de columna son un punto de
partida.

```mermaid
erDiagram
    runs {
        int id PK
        text evaluator "assistant o keyword_rule"
        text note_selection "unlabeled, labeled, all o own_file"
        text source_file "ruta relativa"
        text started_at
        text finished_at "vacio si quedo a medias"
        text model "nombre completo"
        text channel "claude-cli, ollama, recorded..."
        text model_settings "JSON, con la repeticion"
        text prompt_version
        text rules_version
        text code_version "huella del codigo"
    }
    notes {
        text note_id PK
        text patient_id
        text doctor_id
    }
    evaluations {
        int id PK
        int run_id FK
        text note_id FK
        text outcome
        text icd10_code
        int input_tokens
        int output_tokens
        int duration_ms
        int retries
        text sent_text_hash
    }
    criterion_evaluations {
        int id PK
        int evaluation_id FK
        text criterion
        text value
        text reason
        text missing_part
        text model_answer "JSON, sin el fragmento"
    }
    quotes {
        int id PK
        int criterion_evaluation_id FK
        text fragment
        text full_sentence "vacia si trae una marca"
    }
    unprocessed_notes {
        int id PK
        int run_id FK
        int row_number
        text note_id "si es valido"
        text patient_id "si es valido"
        text doctor_id "si es valido"
        text reason
        text sent_text_hash "vacia si no se envio"
        int input_tokens
        int output_tokens
        int duration_ms
        int retries
    }
    alerts {
        int id PK
        int evaluation_id FK
        text body
        text created_at
        int was_shortened
    }
    alert_responses {
        int id PK
        int alert_id FK
        text response "seen, accepted o dismissed"
        text created_at
    }

    runs ||--o{ evaluations : "agrupa"
    runs ||--o{ unprocessed_notes : "registra"
    notes ||--o{ evaluations : "una por corrida"
    evaluations ||--|{ criterion_evaluations : "siempre 7"
    criterion_evaluations ||--o{ quotes : "respaldada por"
    evaluations ||--o| alerts : "genera"
    alerts ||--o{ alert_responses : "recibe"
```

### Con qué criterio se eligen los campos

Un campo se incluye si lo exige un requisito o un uso concreto de los flujos, o si es trazabilidad que después no se puede recuperar ([D63](minor-decisions.md#d63)). Algunos que no son
evidentes:

| Campo | Para qué |
|---|---|
| `quotes`, varias por criterio | El diagnóstico puede llevar dos, del tipo y de la fecha, y una contradicción muestra dos frases |
| `input_tokens` y `output_tokens` separados | Se cobran a distinto precio. Se suman todos los intentos, también de las notas fallidas |
| `model_answer` | Saber si un error fue del modelo o de la verificación, y cuánto acierta el modelo solo ([D64](minor-decisions.md#d64)) |
| `finished_at` | Saber si una corrida quedó a medias |
| `sent_text_hash` | Comprobar CA3 sobre lo que se envió de verdad ([D67](minor-decisions.md#d67)) |
| `channel` | No juntar corridas hechas por canales distintos ([D10](../decisions.md#d10)) |
| `prompt_version`, `rules_version`, `code_version` | Saber si dos corridas son comparables. Se calculan del contenido ([D68](minor-decisions.md#d68)) |

`rules_version` cubre `privacy`, `notes`, `assistant` sin los adaptadores, `keyword_rule`, `eligibility` y `study`.

**Lo que no se guarda, y por qué:**

| Qué | Por qué no |
|---|---|
| Texto de la nota | Ver arriba |
| Tipo de identificador | Ninguna regla lo usa ([D22](minor-decisions.md#d22)) |
| Sexo | Se usa al evaluar y queda el motivo del `no_aplica`. Se puede volver a leer del CSV |
| Cantidad de notas leídas | Se comprueba al cerrar la corrida |
| Criterios que causaron el resultado, estado del aviso, cantidad de palabras, médico que responde | Se calculan con lo guardado |
| Estudio y criterios | Son parámetros fijos del código, incluida la fecha de referencia |
| Etiquetas | Solo las lee la medición, desde su CSV |

### Quién cuida que los datos sean correctos

**Lo impide la base:** dos evaluaciones de la misma nota en una corrida; un criterio repetido en una evaluación; dos avisos para la misma evaluación; una fila no procesada repetida; valores
fuera de los permitidos; un `sin_info` sin motivo; un `no_aplica` que no sea de embarazo; una cita vacía. Las relaciones entre tablas se activan en cada conexión, porque SQLite no las comprueba
sola.

**Lo cuida el código:**

- cada evaluación se guarda junto con sus 7 criterios y sus citas, o no se guarda nada;
- si una nota ya guardada llega con otro paciente u otro médico, es un error: no se reemplaza;
- al cerrar la corrida, evaluadas + no procesadas = filas leídas, y ninguna en ambas;
- el resultado calza con los 7 valores, y todo `cumple` o `no_cumple` lleva al menos una cita;
- una fila con `nota_id` válido que no se procesó guarda sus códigos en `unprocessed_notes`, no en `notes`.

### Por qué las mediciones no tienen tabla

Cada medición oficial deja un reporte con fecha en `reports/`, que va en git y no se reemplaza ([D97](minor-decisions.md#d97)). Una tabla serviría donde se mida de forma periódica y por varias
personas, y se puede agregar después sin perder nada: las corridas quedan guardadas, y basta volver a medirlas para llenarla. **Se adelanta si ocurre una de estas tres cosas:**

1. hubo que abrir tres o más reportes para responder una misma pregunta, como «¿mejoró con el último cambio?»;
2. alguien empezó a llevar los resultados a mano, en una planilla o un documento;
3. se perdió o se pisó una medición que hacía falta.

Si se agrega, guarda fecha, corrida, versión del código, conjunto de notas y aciertos, y el reporte se arma con esos mismos datos para que no digan cosas distintas.
