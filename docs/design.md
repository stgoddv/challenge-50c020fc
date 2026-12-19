# Diseño

Cómo funciona el asistente, en pocas páginas. Cada sección enlaza al documento con el detalle.

**Estado:** diseño aprobado. Todavía no hay código de la solución ni mediciones.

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
    REPORTS["<b>Reportes</b><br/>[Archivos]<br/>Uno por medición"]
    NOTES["<b>Notas clínicas</b><br/>[CSV]<br/>Simula la ficha clínica"]
    ANSWERS["<b>Respuestas esperadas</b><br/>[CSV]<br/>30 notas etiquetadas"]
    MODEL["<b>Modelo de lenguaje</b><br/>[claude -p, Ollama o grabación]<br/>Extrae los datos de la nota"]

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
| Evaluar | Lee las notas y guarda, para cada una, los 7 criterios con su cita y el resultado | Equipo científico | [evaluate-notes.md](design/evaluate-notes.md) |
| Avisar | Arma un aviso de hasta 60 palabras desde un resultado guardado, y registra qué hizo el médico | Médico | [alerts.md](design/alerts.md) |
| Consultar | Muestra los avisos, el detalle de un paciente y los datos que faltan | Médico y equipo científico | [queries.md](design/queries.md) |
| Medir | Compara corridas guardadas con las respuestas oficiales y con una regla simple | Equipo científico | [measurement.md](design/measurement.md) |

Están separados a propósito. Si un aviso falla, la evaluación no se pierde; y se puede repetir una medición sin volver a llamar al modelo.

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

Un ejemplo, con una nota inventada: «Sra. Rosa Soto, 58 años. DM2 diagnosticada en marzo de 2020. HbA1c 8,4 % (previa 11,2 %). Su madre usa insulina.»

| Paso | Qué pasa |
|---|---|
| Ocultar | El nombre se reemplaza: «Sra. [NOMBRE], 58 años…». «Su madre» queda, porque dice de quién es la insulina |
| Revisar | Otras reglas buscan un correo, un número largo o un nombre repetido. Si aparece algo, la nota no se envía |
| Extraer | El modelo entrega: edad «58 años»; tipo 2, «marzo de 2020»; HbA1c «8,4 %»; insulina, no lo menciona del paciente; y marca como ausentes los demás |
| Verificar | El código encuentra 8,4 y 11,2, ve que el segundo es anterior y coincide con el modelo. La insulina es de otra persona |
| Evaluar y decidir | Edad, diagnóstico y HbA1c cumplen. Embarazo no aplica, por la edad. Insulina, función renal y otro estudio quedan sin información. Resultado: **revisar** |
| Avisar | El médico lee qué se cumple y qué falta preguntar |

La regla simple recorre el mismo camino y reemplaza solo la extracción y la verificación, para que la comparación sea justa ([D17](decisions.md#d17)).

## Las partes del código

Trece componentes: los comandos, uno por flujo, dos formas de obtener los datos (el asistente y la regla simple), cuatro compartidos y dos de base. Solo hay dos interfaces, donde algo se reemplaza de
verdad: cómo se obtienen los datos y el cliente del modelo ([D11](decisions.md#d11)). Los diagramas, las reglas de dependencia y las garantías están en [components.md](design/components.md).

## Qué se guarda

Una base SQLite con 8 tablas: corridas, notas (solo sus códigos), evaluaciones, criterios, citas, notas no procesadas, avisos y respuestas. El texto de la nota no se copia
([D9](decisions.md#d9)). Los campos y las relaciones están en [data-model.md](design/data-model.md).

## Privacidad

| Por dónde podría salir un dato personal | Qué lo impide |
|---|---|
| Lo que se envía al modelo | Se oculta en el propio equipo, y una segunda revisión con otras reglas autoriza o bloquea ([D7](decisions.md#d7), [D8](decisions.md#d8)) |
| Las citas guardadas y los avisos | No se acepta una cita con una marca, y la misma revisión las comprueba antes de guardar |
| La base de datos | No guarda la nota. Guarda frases citadas, ya revisadas |
| Los mensajes de error | Usan un código fijo y nunca repiten lo recibido ([D69](design/minor-decisions.md#d69)) |
| Las respuestas grabadas del modelo | No entran a git hasta buscar en ellas, con reglas y con la lista que hace una persona ([D26](design/minor-decisions.md#d26)) |
| El texto libre de un médico | No se pide ([D79](design/minor-decisions.md#d79)) |

**Lo que queda fuera:** un nombre poco común, suelto y sin etiqueta puede no detectarse; las direcciones y otros datos que los requisitos no nombran no se ocultan; y no hay inicio de sesión, así que quién
pregunta se declara y se da por cierto.

## Qué pasa cuando algo falla

| Falla | Qué hace el sistema |
|---|---|
| Una fila mal formada o un paciente repetido | Se aparta como «no procesada», con su motivo, y las demás siguen |
| Posible dato personal antes de enviar o al guardar | La nota no sigue. La mira alguien técnico |
| El modelo no responde | Reintentos con espera creciente. Si persiste, «no procesada» |
| El modelo responde con un formato inválido | Un reintento, si puede cambiar algo ([D40](design/minor-decisions.md#d40)). Si persiste, «no procesada» |
| El modelo entrega un dato que la nota no respalda | El criterio queda sin información, y el paciente, en «revisar», salvo que otro criterio lo descarte |
| Un aviso no se puede generar | No se guarda a medias, y los demás siguen |
| La corrida se corta | Queda sin fecha de término: no genera avisos ni se mide |

## Límites conocidos

Los del método, que no se resuelven programando más. Lo que sí falta corregir está en [deuda técnica](process/technical-debt.md), y lo que se agregaría para un uso real, en el
[roadmap](roadmap.md#5-camino-a-producción).

| Límite | Qué sí se cumple | Qué se hace al respecto |
|---|---|---|
| Que la cita respalde el dato se verifica con reglas, que pueden fallar en redacciones no previstas | Toda cita es literal (R3, CA2) | Se mide, y ante la duda, «revisar». Hay una lista de [frases que ponen a prueba las reglas](design/verification.md#frases-que-ponen-a-prueba-las-reglas) |
| Un nombre suelto, sin etiqueta y poco común puede no detectarse | Correos, teléfonos y RUT en los formatos cubiertos, y todo lo que sigue a «Datos de contacto:» | Se declaran los formatos cubiertos y se informa lo que escapa en las pruebas |
| Solo se ocultan los cuatro tipos de dato que nombra R6 | Nombres de cualquier persona, teléfonos, correos y RUT | En las 30 notas sin etiqueta no aparecen otros ([S19](assumptions.md#s19)) |
| Una insulina que el modelo no reconozca, o una frase ambigua, puede dejar la nota en «revisar» y no en «no candidato» | La nota no queda como candidata (R5) | CA5 se mide en todas las notas que correspondan y en los casos propios |
| Un descarte no lo revisa nadie, salvo que el médico abra el detalle | «Mis avisos» dice cuántos hubo, y sus códigos | En un uso real, una persona revisaría una muestra ([S17](assumptions.md#s17)) |
| No hay autenticación. Evaluar, generar avisos y medir no tienen control de acceso | Cada médico ve solo sus pacientes y sus avisos, y es una regla que se prueba | Login, roles y registro de accesos son camino a producción |
| La base local no se cifra ni vence, y guarda frases clínicas | No guarda la nota ni datos personales, y todo es ficticio | Cifrado y plazo de retención son camino a producción ([S20](assumptions.md#s20)) |
| No haber descartado a ningún candidato en 30 notas no asegura que no ocurra en otras, y lo más probable es un empate con la regla simple | CA1 y la comparación que pide R8 | Los márgenes están escritos antes de medir, en el [plan de evaluación](evaluation-plan.md#9-qué-no-demuestra) |
