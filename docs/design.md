# Diseño

Cómo funciona el asistente, en pocas páginas. Cada sección enlaza al documento con el detalle.

**Estado:** diseño aprobado. Está programado el recorrido completo, con el asistente y con la regla simple: leer, ocultar, obtener los datos, evaluar, decidir, guardar, medir, avisar y consultar. El modelo no necesitó ajustes con las notas de desarrollo ([detalle](roadmap.md#ajustar-el-modelo)). Falta la medición oficial.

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
    REPORTS["<b>Reportes</b><br/>[Archivos]<br/>Uno por medición oficial"]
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
| Evaluar | Lee las notas y guarda, para cada una, los 7 criterios con su cita y el resultado | Equipo científico | [evaluate-notes.md](design/evaluate-notes.md) |
| Avisar | Arma un aviso de hasta 60 palabras desde un resultado guardado, y registra qué hizo el médico | Médico | [alerts.md](design/alerts.md) |
| Consultar | Muestra los avisos, el detalle de un paciente y los datos que faltan | Médico y equipo científico | [queries.md](design/queries.md) |
| Medir | Compara corridas guardadas con las respuestas esperadas y con una regla simple | Equipo científico | [measurement.md](design/measurement.md) |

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
verdad: cómo se obtienen los datos y la función que pregunta al modelo ([D11](decisions.md#d11)). Los diagramas, las reglas de dependencia y las garantías están en [components.md](design/components.md).

## Qué se guarda

Una base SQLite con 7 tablas: corridas, evaluaciones, criterios, citas, notas no procesadas, avisos y respuestas. El texto de la nota no se copia
([D9](decisions.md#d9)). Los campos y las relaciones están en [data-model.md](design/data-model.md).

## Privacidad

| Por dónde podría salir un dato personal | Qué lo impide |
|---|---|
| Lo que se envía al modelo | Se oculta en el propio equipo, y una segunda revisión con otras reglas autoriza o bloquea ([D7](decisions.md#d7), [D8](decisions.md#d8)). El modelo local corre en el mismo equipo, en una dirección fija ([D127](design/minor-decisions.md#d127)). Con Claude, el texto ya oculto sale a un proveedor, solo si se pide y con un aviso antes ([D142](design/minor-decisions.md#d142)) |
| Las citas guardadas y los avisos | No se acepta una cita con una marca, y la misma revisión las comprueba antes de guardar |
| La base de datos | No guarda la nota. Guarda frases citadas, ya revisadas |
| Los mensajes de error | Usan un código fijo y nunca repiten lo recibido ([D69](design/minor-decisions.md#d69)) |
| La grabación, con lo enviado al modelo y sus respuestas | No entra a git hasta buscar en ella, con reglas y con la lista que hace una persona ([D26](design/minor-decisions.md#d26)) |
| El texto libre de un médico | No se pide ([D79](design/minor-decisions.md#d79)) |

**Lo que queda fuera:** un nombre puede no detectarse si es poco común o también es una palabra («Rosa»), cuando va suelto y sin etiqueta, o en minúsculas («sra. rosa rojas»); las direcciones y otros datos que los requisitos no nombran no se ocultan; y no hay control de
acceso, así que quién pregunta se declara y se da por cierto.

## Qué pasa cuando algo falla

| Falla | Qué hace el sistema |
|---|---|
| Una fila mal formada | Se aparta como «no procesada», con su motivo, y las demás siguen |
| Un paciente o una nota repetidos en el archivo | La lectura se detiene con un error ([D21](design/minor-decisions.md#d21)) |
| Posible dato personal antes de enviar o al guardar | La nota no sigue. La mira alguien técnico |
| El modelo no responde, o responde con un formato inválido | Hasta dos reintentos ([D40](design/minor-decisions.md#d40)). Si persiste, «no procesada» |
| El modelo entrega un dato que la nota no respalda | El criterio queda sin información, y el paciente, en «revisar», salvo que otro criterio lo descarte |
| Un aviso no se puede generar o guardar | No queda ninguno nuevo de esa corrida, y se generan otra vez ([D130](design/minor-decisions.md#d130)) |
| El modelo no está instalado o no corre, o Claude no tiene la sesión de una suscripción | El comando se detiene antes de preguntar, y dice qué falta |
| No hay una grabación publicada, o no trae una nota pedida | El comando se detiene, y dice cómo preguntarle a un modelo ([D141](design/minor-decisions.md#d141)) |
| La corrida se corta, o la base falla | No queda nada de ella, y se corre otra vez ([D122](design/minor-decisions.md#d122)). Si el modelo ya había respondido todo, se repite desde la grabación ([D125](design/minor-decisions.md#d125)) |

## Límites conocidos

Los del método, que no se resuelven programando más. Lo que sí falta corregir está en [deuda técnica](process/technical-debt.md), y lo que se agregaría para un uso real, en el
[roadmap](roadmap.md#5-camino-a-producción).

| Límite | Qué sí se cumple | Qué se hace al respecto |
|---|---|---|
| Que la cita respalde el dato lo deciden dos lectores, y pueden equivocarse igual | Toda cita es literal (R3, CA2) | Se mide, y ante la duda, «revisar». Está escrito [qué queda abierto](design/verification.md#qué-queda-abierto) |
| Una nota clara queda en «revisar» si usa una forma que el código no lee, como «DM2» o «hace 5 años» | No se descarta a nadie por eso | Es un resultado declarado. Se amplía solo si un caso lo pide ([posibles reglas](roadmap.md#posibles-reglas-si-aparecen-casos)) |
| Un nombre puede no detectarse si es poco común o también es una palabra, cuando va suelto y sin etiqueta, o en minúsculas | Correos, teléfonos y RUT en los formatos cubiertos, y todo lo que sigue a «Datos de contacto:» | Se declaran los formatos cubiertos y se informa lo que escapa en las pruebas |
| Con Claude, la nota sale a un proveedor, que la guarda según la cuenta: [30 días, o 5 años si su dueño permite usar sus datos para mejorar los modelos](https://code.claude.com/docs/en/data-usage) | Sale sin los datos personales que se detectan, y solo si se pide con `--model claude` (R6). Un nombre que no se detecta, como en la fila anterior, también sale | Solo para notas ficticias, o sin datos de pacientes reales ([S18](assumptions.md#s18)). Con el modelo local o una grabación no sale nada |
| La llamada a Claude usa el proxy que tenga configurado el equipo, que puede ver el texto si inspecciona el tráfico | El modelo local no lo usa ([D127](design/minor-decisions.md#d127)) | Se declara. Sin él, Claude Code no funcionaría en una red que lo exige ([D143](design/minor-decisions.md#d143)) |
| Claude Code agrega contexto propio a cada pregunta, y no dice cuál. No se sabe si incluye datos de la cuenta o la ruta de la carpeta donde corre, que en Windows trae el nombre del usuario. En un equipo administrado siguen rigiendo los ajustes de la organización | No entran las instrucciones, la memoria ni las herramientas de quien lo corre ([D142](design/minor-decisions.md#d142)) | Se declara. Puede cambiar con una versión nueva de Claude Code, y la huella de la grabación no lo nota |
| La respuesta de Claude no se puede fijar: no hay temperatura ni semilla, y su razonamiento no se apaga | Una grabación da siempre lo mismo (RNF5) | Para comparar corridas se usa la grabación. Con el modelo local, la misma pregunta dio siempre la misma respuesta |
| La opción de Claude es para uso individual, con la suscripción de cada uno | Nadie usa la cuenta de otro, y no se cobra por llamada, salvo que la cuenta tenga activados los [créditos de uso](https://code.claude.com/docs/en/costs) y se acabe el cupo ([D143](design/minor-decisions.md#d143)) | Las [condiciones](https://code.claude.com/docs/en/legal-and-compliance) piden una clave de API o un proveedor de nube para un producto que usan otros: es camino a producción |
| Solo se ocultan los cuatro tipos de dato que nombra R6 | Nombres de cualquier persona, teléfonos, correos y RUT | En las 30 notas sin etiqueta no aparecen otros ([S19](assumptions.md#s19)) |
| Una marca de insulina sin la palabra «insulina», como «Lantus», puede dar un candidato falso si el modelo no la reconoce ([T4](process/technical-debt.md#t4)) | Un uso escrito con esa palabra excluye, con su frase (CA5), salvo que un «sin» o un «no» de otra cosa vaya antes en el mismo tramo | CA5 se mide en todas las notas que correspondan y en los casos propios |
| Un descarte no lo revisa nadie, salvo que el médico abra el detalle | «Mis avisos» dice cuántos hubo, y sus códigos | En un uso real, una persona revisaría una muestra ([S17](assumptions.md#s17)) |
| No hay control de acceso: cualquiera que use los comandos ve todo | «Mis avisos» muestra a cada médico solo los suyos | Login, roles y registro de accesos son camino a producción |
| La base local no se cifra ni vence, y guarda frases clínicas | No guarda la nota ni datos personales, y todo es ficticio | Cifrado y plazo de retención son camino a producción ([S20](assumptions.md#s20)) |
| No haber descartado a ningún candidato en 30 notas no asegura que no ocurra en otras, y lo más probable es un empate con la regla simple | CA1 y la comparación que pide R8 | Los márgenes están escritos antes de medir, en el [plan de evaluación](evaluation-plan.md#9-qué-no-demuestra) |
