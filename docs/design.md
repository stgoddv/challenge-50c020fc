# Diseño

Cómo funciona el asistente, en pocas páginas. Cada sección enlaza al documento con el detalle.

**Estado:** diseño aprobado. Está programado el recorrido completo, con el asistente y con la regla simple: leer, ocultar, obtener los datos, evaluar, decidir, guardar, medir, avisar y consultar. El modelo no necesitó ajustes con las notas de desarrollo ([detalle](specs/build-plan.md#ajustar-el-modelo)). Se midió dos veces con las 30 respuestas oficiales, y los resultados están en [reportes](../reports/README.md).

## La idea

Un modelo de lenguaje lee la nota y copia los datos que encuentra. Todo lo demás lo hace código: ocultar los datos personales antes, comprobar después que cada dato esté de verdad en la
nota, aplicar los criterios, decidir y armar el aviso. Si algo no calza, el caso queda en «revisar» y lo mira una persona.

Tres ideas sostienen el diseño:

1. **El modelo extrae y el código decide** ([D2](decisions.md#d2)). Las reglas del estudio quedan a la vista, y se prueban sin modelo.
2. **Ningún dato se acepta porque el modelo lo diga** ([D4](decisions.md#d4)). El código lee la nota por su cuenta, y solo vale lo que leen ambos.
3. **Ante la duda, «revisar»** (R5). Perder a un candidato es el único error prohibido.

## Quién lo usa y con qué se conecta

```mermaid
flowchart LR
    DOCTOR(["<b>Médico tratante</b><br/>[Persona]<br/>Decide si evaluar<br/>al paciente"])
    TEAM(["<b>Equipo científico</b><br/>[Persona]<br/>Busca candidatos<br/>para el estudio"])

    APP["<b>Aplicación</b><br/>[Comandos, Python]<br/>Evalúa, avisa,<br/>muestra y mide"]
    DB[("<b>Resultados</b><br/>[SQLite]<br/>Evaluaciones, citas,<br/>avisos y respuestas")]
    REPORTS["<b>Reportes</b><br/>[Archivos]<br/>Los de las mediciones<br/>oficiales"]
    NOTES["<b>Notas clínicas</b><br/>[CSV]<br/>Simula la ficha clínica"]
    ANSWERS["<b>Respuestas esperadas</b><br/>[CSV y TOML]<br/>Las oficiales y las nuestras"]
    MODEL["<b>Modelo de lenguaje</b><br/>[Grabación, Ollama o Claude]<br/>Extrae los datos de la nota"]

    DOCTOR -->|"lee sus avisos<br/>y responde"| APP
    TEAM -->|"evalúa, mide y ve<br/>qué datos faltan"| APP
    APP -->|"guarda y lee"| DB
    APP -->|"escribe"| REPORTS
    APP -->|"lee"| NOTES
    APP -->|"compara<br/>al medir"| ANSWERS
    APP -->|"envía la nota sin<br/>datos personales"| MODEL

    classDef person fill:#2b7bb9,stroke:#a9d0ee,color:#ffffff
    classDef own fill:#1f4e79,stroke:#8ab4d8,color:#ffffff
    classDef external fill:#5a5a5a,stroke:#b0b0b0,color:#ffffff
    class DOCTOR,TEAM person
    class APP,DB,REPORTS own
    class NOTES,ANSWERS,MODEL external
```

Celeste, personas. Azul, lo que construimos. Gris, lo que está fuera. Las flechas van de quien usa a lo que usa.

## Cuatro flujos

| Flujo | Qué hace | Quién lo usa | Detalle |
|---|---|---|---|
| Evaluar | Lee las notas y guarda, para cada una, los 7 criterios con su cita y el resultado | Equipo científico | [evaluate-notes.md](specs/evaluate-notes.md) |
| Avisar | Arma un aviso de hasta 60 palabras desde un resultado guardado, y registra qué hizo el médico | Médico | [alerts.md](specs/alerts.md) |
| Consultar | Muestra los avisos, el detalle de un paciente y los datos que faltan | Médico y equipo científico | [queries.md](specs/queries.md) |
| Medir | Compara corridas guardadas con las respuestas esperadas y con una regla simple | Equipo científico | [measurement.md](specs/measurement.md) |

Están separados a propósito. Si un aviso falla, la evaluación no se pierde; y se puede repetir una medición sin volver a llamar al modelo. Los dos primeros se usan juntos: al evaluar con el asistente, el comando guarda la corrida y después crea sus avisos ([D146](specs/minor-decisions.md#d146)), salvo que se pida no confirmar los datos, que sirve solo para comparar.

## El recorrido de una nota

Aquí las flechas son el orden de los pasos.

```mermaid
flowchart LR
    READ["Leer"] --> PRIV["Ocultar datos<br/>personales<br/>y revisar"]
    PRIV --> EXT
    PRIV -.-> RULE["Regla simple"]

    subgraph ASSIST["Asistente"]
        direction LR
        EXT["Extraer<br/>con el modelo"] --> VER["Verificar"]
    end

    VER --> QUOTES["¿La cita está<br/>en la nota?"]
    RULE -.-> QUOTES
    QUOTES --> ELIG["Evaluar criterios<br/>y decidir"]
    ELIG --> STORE["Guardar"]

    classDef own fill:#1f4e79,stroke:#8ab4d8,color:#ffffff
    class READ,PRIV,EXT,VER,RULE,QUOTES,ELIG,STORE own
```

Un ejemplo, con una nota inventada: «Paciente mujer de 58 años, Sra. Rosa Soto. Diabetes mellitus tipo 2 diagnosticada en marzo de 2020. HbA1c 8,4 %. Suspendió insulina en marzo.»

| Paso | Qué pasa |
|---|---|
| Ocultar | El nombre se reemplaza: «Paciente mujer de 58 años, Sra. [NOMBRE]…» |
| Revisar | Otras reglas buscan un correo, un número largo o un nombre repetido. Si aparece algo, la nota no se envía |
| Extraer | El modelo entrega: edad «58 años»; tipo 2, «marzo de 2020»; HbA1c «8,4 %»; insulina, que no la usa, con la frase «Suspendió insulina en marzo»; y marca como ausentes los demás |
| Verificar | El código lee la edad, la diabetes y la HbA1c por su cuenta, y coincide con el modelo. En la insulina lee una mención sin un «no»: no coinciden, y queda sin verificar |
| Evaluar y decidir | Edad, diagnóstico y HbA1c cumplen. Embarazo no aplica, por la edad. Insulina queda sin información, porque no se pudo verificar; función renal y otro estudio, porque no están. Resultado: **revisar** |
| Avisar | El médico lee qué se cumple y qué falta preguntar |

Lo de la insulina no es inventado: así respondió el modelo en un caso de ajuste con esa frase. El código no sabe que la suspendió, pero tampoco acepta la respuesta, y lo confirma una persona. La regla simple lee un uso, y descarta.

La regla simple recorre el mismo camino y reemplaza solo la extracción y la verificación, para que la comparación sea justa ([D17](decisions.md#d17)).

## Las partes del código

Trece componentes: los comandos, uno por flujo, dos formas de obtener los datos (el asistente y la regla simple), cuatro compartidos y dos de base. Solo dos piezas se reemplazan de
verdad: cómo se obtienen los datos y la función que pregunta al modelo ([D11](decisions.md#d11)). Los diagramas, las reglas de dependencia y las garantías están en [components.md](specs/components.md).

## Qué se guarda

Una base SQLite con 7 tablas: corridas, evaluaciones, criterios, citas, notas no procesadas, avisos y respuestas. El texto de la nota no se copia
([D9](decisions.md#d9)). Los campos y las relaciones están en [data-model.md](specs/data-model.md).

## Privacidad

| Por dónde podría salir un dato personal | Qué lo impide |
|---|---|
| Lo que se envía al modelo | Se oculta en el propio equipo, y una segunda revisión con otras reglas autoriza o bloquea ([D7](decisions.md#d7), [D8](decisions.md#d8)). El modelo local corre en el mismo equipo, en una dirección fija ([D127](specs/minor-decisions.md#d127)). Con Claude, el texto ya oculto sale a un proveedor, solo si se pide y con un aviso antes ([D142](specs/minor-decisions.md#d142)) |
| Las citas guardadas y los avisos | No se acepta una cita con una marca, y la misma revisión las comprueba antes de guardar |
| La base de datos | No guarda la nota. Guarda frases citadas, ya revisadas |
| Los mensajes de error | Usan un código fijo y nunca repiten lo recibido ([D69](specs/minor-decisions.md#d69)) |
| La grabación, con lo enviado al modelo y sus respuestas | No entra a git hasta buscar en ella, con reglas y con una lista hecha aparte ([D26](specs/minor-decisions.md#d26)) |
| El texto libre de un médico | No se pide ([D79](specs/minor-decisions.md#d79)) |

**Lo que queda fuera:** un nombre puede no detectarse si es poco común o también es una palabra («Rosa»), cuando va suelto y sin etiqueta, o en minúsculas («sra. rosa rojas»); las direcciones y otros datos que los requisitos no nombran no se ocultan; y no hay control de
acceso, así que quién pregunta se declara y se da por cierto.

## Qué pasa cuando algo falla

| Falla | Qué hace el sistema |
|---|---|
| Una fila mal formada | Se aparta como «no procesada», con su motivo, y las demás siguen |
| Un paciente o una nota repetidos en el archivo | La lectura se detiene con un error ([D21](specs/minor-decisions.md#d21)) |
| Posible dato personal antes de enviar o al guardar | La nota no sigue. La mira alguien técnico |
| El modelo no responde, o responde con un formato inválido | Hasta dos reintentos ([D40](specs/minor-decisions.md#d40)). Si persiste, «no procesada» |
| El modelo entrega un dato que la nota no respalda | El criterio queda sin información, y el paciente, en «revisar», salvo que otro criterio lo descarte |
| Un aviso no se puede generar o guardar | No queda ninguno nuevo ([D130](specs/minor-decisions.md#d130)). La corrida sí queda: el comando termina con 1, y los avisos se crean después con `generate-alerts` |
| El modelo no está instalado o no corre, o Claude no tiene la sesión de una suscripción | El comando se detiene antes de preguntar, y dice qué falta |
| Falta la grabación, o no trae una nota pedida | El comando se detiene, y dice cómo preguntarle a un modelo ([D141](specs/minor-decisions.md#d141)) |
| La corrida se corta, o la base falla, antes de guardarla | No queda nada de ella, y se corre otra vez ([D122](specs/minor-decisions.md#d122)). Si el modelo ya había respondido todo, se repite desde la grabación ([D125](specs/minor-decisions.md#d125)) |

## Límites conocidos

Los límites del método y lo que falta corregir están en [límites conocidos](specs/known-limits.md).
