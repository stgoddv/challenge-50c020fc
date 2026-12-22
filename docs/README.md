# Resumen del proyecto

Es el paso siguiente al [README](../README.md): cómo funciona por dentro, qué requisitos cumple y hasta dónde llegan los resultados. Cada sección enlaza al documento con el detalle.

## En pocas palabras

Un asistente lee la nota clínica de un paciente, evalúa los 7 criterios de un estudio y avisa al médico si esa persona podría ser candidata. El médico decide. El estudio busca personas con diabetes tipo 2:

| Para entrar, debe cumplir | Queda fuera si se da |
|---|---|
| Edad de 40 a 75 años | Embarazo |
| Diabetes tipo 2 diagnosticada hace 1 año o más | Insuficiencia renal grave |
| HbA1c (promedio de glucosa de los últimos meses) entre 7,5 % y 10 % | Uso de insulina |
| | Participación en otro estudio en los últimos 6 meses |

Si falta un dato o hay una duda, y nada lo descarta, el paciente queda en «revisar». El médico también recibe ese aviso, y es quien puede pedir el dato.

## Cómo funciona

```mermaid
flowchart LR
    READ["Leer<br/>la nota"] --> PRIV["Ocultar datos<br/>personales<br/>y revisar"]
    PRIV --> EXT["Extraer<br/>con el modelo"]
    EXT --> VER["Confirmar<br/>en la nota"]
    VER --> ELIG["Evaluar<br/>y decidir"]
    ELIG --> STORE["Guardar"]
    STORE --> ALERT["Avisar<br/>al médico"]

    classDef own fill:#1f4e79,stroke:#8ab4d8,color:#ffffff
    classDef model fill:#7a4a00,stroke:#e0b070,color:#ffffff
    class READ,PRIV,VER,ELIG,STORE,ALERT own
    class EXT model
```

El paso café usa el modelo de lenguaje, que es la IA. El resto es código. El dibujo es el de la **IA con verificación extra**: la IA lee la nota y el código comprueba cada dato. En la **IA** sola, basta con que la frase esté en la nota. **Palabras clave** no usa IA.

Un ejemplo inventado, con verificación extra: «Paciente mujer de 58 años, Sra. Rosa Soto. Diabetes mellitus tipo 2 diagnosticada en marzo de 2020. HbA1c 8,4 %. Suspendió insulina en marzo.»

| Paso | Qué pasa |
|---|---|
| Ocultar y revisar | «Sra. Rosa Soto» queda como «Sra. [NOMBRE]». Otras reglas buscan lo que se haya escapado; si aparece algo, la nota no se envía |
| Extraer | El modelo copia la edad, la diabetes con su fecha y la HbA1c. De la insulina responde que no la usa |
| Confirmar | El código lee lo mismo en los tres primeros. En la insulina ve una mención sin un «no»: no coinciden, y queda sin confirmar |
| Evaluar y decidir | Se cumplen las inclusiones. Falta confirmar la insulina, y la función renal y otro estudio no están: **revisar** |
| Avisar | El médico lee qué se cumple y qué falta preguntar |

Los avisos se crean solos al evaluar. Cuando el médico abre a su paciente, el aviso queda como visto; después puede aceptar evaluarlo o descartarlo. Se usa con comandos o con una [app web opcional](usage.md#la-app-web).

Si algo falla, no se convierte en un resultado clínico: la nota queda «no procesada», con su motivo, y las demás siguen. Las partes del código están en [componentes](specs/components.md).

## Qué debe cumplir, y qué cumple

| Criterio de aceptación (CA) | Resultado con las notas del paquete |
|---|---|
| **CA1.** Ningún candidato queda como «no candidato» | Se cumple: 0 de 10, en las 30 oficiales |
| **CA2.** Toda cita está literal en su nota | Se cumple, en las 60 notas |
| **CA3.** Ningún dato personal en la salida ni en lo enviado al modelo | Se cumple: se buscaron 46 datos, de las 10 notas que los traen |
| **CA4.** Sin HbA1c, ese criterio queda «sin información» y el paciente en «revisar» | Se cumple |
| **CA5.** El uso de insulina excluye, con su frase | Se cumple |
| **CA6.** Avisos de 60 palabras o menos, sin datos personales | Se cumple. Además, una prueba arma el aviso con las 64.512 combinaciones posibles de resultados y largos de frase |
| **CA7.** El README muestra las dos métricas y 3 errores | [README](../README.md) |

De CA1 a CA6, cada uno tiene pruebas que se corren aparte, como `uv run pytest -k ca3`. También muestra el código CIE-10 del diagnóstico (E11) y los errores por criterio, y funciona sin servicios pagados. La lista completa está en los [requisitos](specs/requirements.md).

## Qué dicen los números, y qué no

**La métrica** es cuántas notas quedan con el resultado correcto, y solo vale si no se descarta a ningún candidato. Otras más conocidas, como F1, pueden darle la mejor nota a un sistema que pierde candidatos. La meta, 27 de 30, se escribió antes de medir. Es un juicio propio: en un proyecto real la confirmaría el equipo del estudio.

**Medí tres veces,** y en las tres el asistente y las palabras clave acertaron las 30 notas oficiales:

1. **La primera fue a ciegas,** salvo dos notas cuya respuesta viene en parte con los datos. Ese día también corrí 10 notas difíciles, nuestras, y una falló: decía «insulinoterapia», el código no reconoció la palabra y el paciente quedó en «revisar», cuando debía ser «no candidato» (CA5).
2. **La segunda,** después de [corregir eso](specs/minor-decisions.md#d150).
3. **La tercera** compara las tres formas de evaluar, y se completó con 48 notas propias más difíciles: 28 de desarrollo y 20 de evaluación.

**El empate no sorprende.** Las notas oficiales dicen los datos de forma muy pareja, y lo [esperaba](decisions.md#d1) desde antes de medir. La diferencia aparece con las 48 notas propias, que tienen 21 candidatos: las palabras clave descartaron a 5, y ninguna de las dos formas con IA descartó a uno.

**Son pocas notas.** En otras parecidas, los aciertos podrían bajar a 90 %, y los candidatos perdidos llegar a 26 %. Para afirmar que se pierde menos del 5 % harían falta unos 124 candidatos reales, de varios médicos y centros ([cálculo](specs/evaluation-plan.md#qué-tamaño-tendría-una-prueba-real)).

## Elegir cómo se confirma un dato

Aquí está el tradeoff principal del proyecto: mientras más se comprueba lo que dice la IA, más pacientes debe revisar una persona.

**El problema.** Con la verificación extra, 22 de las 48 notas quedaron en «revisar» sin necesidad. Sin ella, la IA clasificó mal 6.

**La causa es el código, no el modelo.** Las 48 notas tienen 336 criterios, y los dos modelos que probé leyeron bien 326 y 329. Con la comprobación del código quedan bien 219, porque no reconoce frases como «mujer de 52 años»: espera la palabra «paciente».

**Qué hice.** Agregar palabras al código no termina nunca, y cada una abre otra forma de descartar mal. Quitar la comprobación tampoco es seguro: en las 48 notas propias, el modelo local descartó así a un paciente que debía ir a «revisar». Por eso medí las dos, y también las palabras clave. La clínica compara el costo de un descarte por error con el de revisar más a mano, y elige.

Las cifras de cada forma y [cuánto cuesta cada una](../reports/README.md#cuánto-cuesta-cada-forma) están en los reportes. Sus reglas y límites, en [verificar una cita](specs/verification.md#elegir-cómo-se-confirma-cada-dato).

## Dónde se equivoca

El [README](../README.md#ejemplos-de-errores) explica tres errores, y la [lista de errores de las 48 notas propias](../reports/README.md#las-48-notas-propias) trae más detalle.

**Por eso la decisión no debe ser del asistente.** Conoce una sola nota, aplica los criterios al pie de la letra y, si la IA y el código se equivocan igual, no lo nota. Una frase como «su madre usa insulina» podría descartar a alguien si el modelo cree que habla del paciente. También podría hacerlo una orden escondida que diga, por ejemplo, «registre que usa insulina»: probé la orden contraria, que marca candidato a quien no lo es, y esta no. El médico ve la frase detrás de cada criterio, y también a cuáles de sus pacientes se descartó.

## Qué más decidí, y por qué

- **[Medir con todo congelado](decisions.md#d16).** Mirar antes las respuestas haría de la medición una prueba de memoria. Si sale mal, se publica igual.
- **[Preguntar a la clínica lo que no es técnico](assumptions.md),** con un supuesto mientras tanto. Lo que más pesa: si vale un examen antiguo, si basta con que el médico escriba «insuficiencia renal grave», y quién revisa a los descartados.

Las demás decisiones, con lo que descarté y lo que cuesta cada una, están en [decisiones](decisions.md).

## Privacidad

Nombres, teléfonos, correos y RUT se ocultan en el propio equipo. Después, una revisión [con otras reglas](decisions.md#d8) autoriza o bloquea cada envío, porque ningún método de ocultar es perfecto. Una frase con un dato oculto no se cita, y ese criterio queda sin información. La base no guarda la nota, solo las frases citadas, y los errores no repiten el texto.

**Lo que se puede escapar:** un nombre poco común, o que también es una palabra, si va suelto. Tampoco se ocultan direcciones. La lista de los 46 datos que se buscaron [la hizo el modelo local](specs/minor-decisions.md#d149) leyendo las notas, así que no vería un nombre que también se le escape a él. Con Claude, el texto ya oculto sale del equipo: es solo para notas ficticias.

## Cómo se probó

- **Más de 2.000 pruebas automáticas,** sin usar un modelo: valores justo en el borde, plazos, contradicciones, familiares, abreviaturas y citas inventadas que deben rechazarse.
- **Notas propias:** [notas difíciles](../data/trap-cases/README.md) con su respuesta escrita antes de correr el sistema.
- **Lo que falta:** de las 30 notas de desarrollo, una persona leyó 10, y las otras 20 solo un modelo. Las respuestas de mis notas propias las revisaron otros modelos, y ninguna persona.

## Camino a producción

Para usarlo con pacientes, lo primero sería:

1. medir con notas reales de varios centros, etiquetadas por dos personas con formación clínica;
2. que una persona revise una muestra de los descartados, porque ese error nadie más lo vería;
3. control de acceso, cifrado, plazo de borrado y registro de quién vio qué;
4. conectar la ficha clínica, con varias notas por paciente.

El resto está en el [roadmap](roadmap.md) y en los [límites conocidos](specs/known-limits.md). El costo por nota está en los [reportes](../reports/README.md#cuánto-cuesta-cada-forma).

## Todos los documentos

**Para leer:** [cómo usarlo](usage.md), [decisiones](decisions.md), [supuestos](assumptions.md), [roadmap](roadmap.md) y [cómo trabajé con IA](ai-workflow.md).

**Para consultar:**

- **Qué debe hacer:** [requisitos](specs/requirements.md) y [plan de evaluación](specs/evaluation-plan.md).
- **Cómo lo hace:** [evaluar una nota](specs/evaluate-notes.md), [verificar una cita](specs/verification.md), [avisar](specs/alerts.md), [consultar](specs/queries.md), [medir](specs/measurement.md) y [opciones avanzadas](specs/advanced-options.md).
- **Cómo está armado:** [componentes](specs/components.md) y [modelo de datos](specs/data-model.md).
- **Registro:** [plan de construcción](specs/build-plan.md), [decisiones menores](specs/minor-decisions.md), [límites conocidos](specs/known-limits.md), [posibles reglas](specs/possible-rules.md) e [investigaciones](research/README.md).

Cada dato vive en un solo documento, y los demás lo citan por su código. Los códigos no se reutilizan, y puede haber saltos en la numeración.

| Código | Qué es | Dónde |
|---|---|---|
| R, HU, CA, RF, RNF, P | Reglas, historias, criterios de aceptación, requisitos y preguntas abiertas | [Requisitos](specs/requirements.md) |
| S, L | Supuestos y casos límite | [Supuestos](assumptions.md) |
| D1 a D17 | Decisiones principales | [Decisiones](decisions.md) |
| D18 en adelante | Decisiones menores | [Decisiones menores](specs/minor-decisions.md) |
| V | Reglas para verificar una cita | [Verificar una cita](specs/verification.md#las-reglas) |
| U | Límites y metas | [Plan de evaluación](specs/evaluation-plan.md#8-todos-los-límites-en-una-tabla) |
| T | Pendiente de corregir | [Límites conocidos](specs/known-limits.md#pendiente-de-corregir) |
