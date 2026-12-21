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

Cada vez que se evalúa un grupo de notas, con el asistente o con la regla simple, se crea una corrida ([D13](../decisions.md#d13)). En la segunda medición oficial fueron cinco, todas sobre las mismas 60 notas: la oficial del
asistente, dos más para ver si cambia el resultado, una con Claude y la regla simple.

### De quién es el resultado

Pertenece a la **nota**, y se muestra por paciente, como pide R4. La evaluación guarda también los códigos del paciente y del médico ([D61](minor-decisions.md#d61)).

**Trampa de los datos:** el número de la nota nunca coincide con el del paciente (0 de 60). Una prueba detecta si se confunden.

### Dónde vive el texto de la nota

En `notas_clinicas.csv`, que simula la ficha clínica. La base guarda códigos, resultado, frases citadas y avisos, y para comprobar una cita se lee otra vez el archivo
([D9](../decisions.md#d9)). Leer las notas queda en una sola parte del código: conectar una ficha real cambia esa parte y no el resto.

### Notas no procesadas

Van en una lista aparte ([D62](minor-decisions.md#d62)).

- **Motivos:** fila mal formada, posible dato personal, el modelo no respondió, su respuesta no tiene la forma pedida, o error de nuestro código.
- El motivo es un código de una lista fija, nunca el mensaje original ni texto de la nota. Una fila sin `nota_id` válido se identifica por su número de fila.

## Tablas

Son 7, con 40 columnas. A una base creada antes de los avisos se le agregan sus dos tablas al abrirla, y a una de antes de poder elegir cómo se confirman los datos, su columna: sus corridas del asistente quedan como `code`, que es lo
que se hacía. Los nombres y los valores guardados van en inglés,
como el resto del código; los valores oficiales se traducen al leer y al mostrar.

```mermaid
erDiagram
    runs {
        int id PK
        text evaluator "assistant o keyword_rule"
        text source_file "ruta relativa"
        text notes_fingerprint "huella de codigos y textos"
        text started_at "en UTC"
        text version "huella de instrucciones y codigo"
        text model "cual respondio. Solo del asistente"
        text recording_file "ruta relativa. Solo del asistente"
        text verification "none, code o second-round. Solo del asistente"
    }
    evaluations {
        int id PK
        int run_id FK
        text note_id
        text patient_id
        text doctor_id
        text outcome
        text icd10_code
    }
    criterion_evaluations {
        int id PK
        int evaluation_id FK
        text criterion
        text value
        text unknown_reason "solo si es unknown"
        text missing_part "solo si es incomplete"
        text not_applicable_reason "solo si es not_applicable"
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
        text reason
    }
    alerts {
        int id PK
        int evaluation_id FK
        text body
        text created_at
    }
    alert_responses {
        int id PK
        int alert_id FK
        text response "seen, accepted o dismissed"
        text created_at
    }

    runs ||--o{ evaluations : "agrupa"
    runs ||--o{ unprocessed_notes : "registra"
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
| `model` | Saber qué modelo respondió. Del local, su nombre y el comienzo de su huella, porque el mismo nombre puede pasar a otros pesos al descargarlo de nuevo. De Claude, su nombre completo, que es lo único que informa. También está en la grabación, pero ese archivo puede borrarse |
| `notes_fingerprint` | Saber si el archivo todavía trae las notas que leyó la corrida. Se calcula de sus códigos y textos, sin la respuesta esperada: corregirla no invalida la corrida. No cubre el sexo: si se corrige, hay que volver a evaluar. Si no calza, no se mide ni se compara ([D124](minor-decisions.md#d124)) |
| `version` | Saber si dos corridas son comparables. Se calcula del contenido ([D68](minor-decisions.md#d68)) |
| `recording_file` | Saber qué archivo tiene lo enviado en esa corrida; al repetir, es el archivo usado. Sin él, CA3 podría medirse con la grabación de otra ([D25](minor-decisions.md#d25)) |
| `verification` | Saber cómo se confirmaron los datos. La misma grabación sirve para las tres formas, y sin esto dos corridas distintas se verían iguales ([D152](minor-decisions.md#d152)) |

**Lo que no se guarda, y por qué:**

| Qué | Por qué no |
|---|---|
| Texto de la nota | Ver arriba |
| Tipo de identificador | Ninguna regla lo usa ([D22](minor-decisions.md#d22)) |
| Sexo | Se usa al evaluar y queda el motivo del `no_aplica`. Se puede volver a leer del CSV |
| Cantidad de notas leídas | Son las evaluadas más las no procesadas |
| Qué selección se pidió | Se deduce del archivo y de los códigos de nota guardados |
| Criterios que causaron el resultado, estado del aviso, cantidad de palabras, médico que responde | Se calculan con lo guardado |
| Estudio y criterios | Son parámetros fijos del código, incluida la fecha de referencia |
| Etiquetas | Solo las lee la medición, desde su archivo |
| Tokens y tiempo por nota | Están en la grabación, y medir la necesita igual para CA3. R8 pide el costo solo si el servicio es pagado |
| Mediciones | Se vuelven a calcular cuando se piden. Las oficiales dejan sus archivos en `reports/` ([D97](minor-decisions.md#d97)) |

### Quién cuida que los datos sean correctos

**Lo impide la base:** una corrida guardada a medias, porque va en una sola transacción ([D122](minor-decisions.md#d122)); dos evaluaciones de la misma nota o del mismo paciente en una corrida; un criterio repetido en
una evaluación; una fila no procesada repetida; valores fuera de los permitidos; un `sin_info` sin motivo; un `no_aplica` que no sea de embarazo; una cita o un aviso vacíos; dos avisos para la misma evaluación; avisos guardados a medias ([D130](minor-decisions.md#d130)). Las relaciones entre
tablas se activan en cada conexión, porque SQLite no las comprueba sola.

**Lo cuida el código:**

- cada evaluación trae sus 7 criterios;
- evaluadas + no procesadas = filas leídas, y ninguna en ambas;
- el resultado calza con los 7 valores, y todo `cumple` o `no_cumple` lleva al menos una cita.
