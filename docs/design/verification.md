# Verificar una cita

Detalle del paso 5 de [evaluar una nota](evaluate-notes.md). La decisión y sus alternativas están en [D4](../decisions.md#d4), y la evidencia, en la
[investigación](../research/quote-verification.md).

**El problema.** Que una cita exista no prueba nada: «glicemia 121 mg/dL» está en la nota y no respalda una HbA1c de 121. Y buscar un «no» en toda la frase rechaza
datos buenos: en «usa insulina NPH, niega hipoglicemias», la negación es de otra cosa. Por eso hay que definir con precisión **qué texto se mira** y **qué cuenta como
contradicción**.

**La idea.** Dos lectores: el modelo entrega el dato y el código lee la nota por su cuenta. Se acepta solo si ambos llevan al mismo valor del criterio. Para que
pase un error tienen que equivocarse los dos sobre el mismo texto.

- Una respuesta **positiva** (hay un valor, hay una situación) exige un ancla limpia.
- Una respuesta de **ausencia** («no participa», «lista sin insulina») exige que el código no encuentre nada en contra.
- Todo desacuerdo deja el criterio en `sin_info`. El código no corrige, aunque tenga con qué, porque su propia lectura también puede fallar: en «HbA1c 11,2 % en
  marzo, muestra no válida. HbA1c 8,9 % en febrero» elegiría 11,2.
- Se compara el **valor del criterio**, no la etiqueta: hay cinco situaciones de insulina, pero solo importa si excluyen o no.

## Las tres comprobaciones

### 1. La cita es literal

- El fragmento está tal cual en la frase que el modelo señaló, y el valor está dentro del fragmento. Si no, el dato queda «no verificado».
- Al comparar se toleran solo diferencias que no cambian lo escrito: espacios, tipo de comillas y forma Unicode de una misma letra (NFC) ([D113](minor-decisions.md#d113)). No se toleran tildes, cifras
  ni palabras distintas. Lo que se guarda es siempre el tramo de la nota.
- El fragmento debe incluir la palabra que justifica la respuesta («no», «suspendió», «evaluará»). Si deja fuera una negación de la misma frase, como «usa insulina»
  sacado de «No usa insulina», la cita pasa a ser la frase completa.
- Si esa frase completa trae una marca como `[NOMBRE]`, no queda cita que mostrar y el criterio queda `sin_info` ([D55](minor-decisions.md#d55)).

### 2. El ancla: el dato pertenece a su criterio

**Números (HbA1c, VFG).**

- El fragmento trae un nombre válido del criterio y un solo número, con el nombre antes, hasta 4 palabras entre ambos y ningún otro examen ni número en medio.
- Otra unidad se rechaza. «mL/min», «ml/min» y «mL/min/1,73 m²» son la misma, y 1,73 no cuenta como otro número. Sin unidad se acepta, si el ancla es válida ([L11](../assumptions.md#casos-límite)).
- Un valor imposible se rechaza ([D56](minor-decisions.md#d56)). Es un control de tipeo, no la defensa: lo que frena «glicemia 9» es el ancla.

**Edad.** No tiene nombre propio: «años» también mide duraciones. El código clasifica cada «N años»:

| Clase | Cómo se reconoce | ¿Cuenta como edad? |
|---|---|---|
| Duración | Antes: «hace», «desde hace», «por», «durante», «lleva», «más de». Después: «de evolución», «de diagnóstico», «de tratamiento», «atrás» | No |
| Edad en un hecho | «a los N años», «desde los N años», «edad al diagnóstico» | No |
| Otra persona | La cubre un parentesco | No |
| Libre | El resto | Sí. Se acepta si todas las libres dan el mismo valor del criterio |

**Fecha de diagnóstico.** Vale si une la fecha a la diabetes una de estas formas ([D50](minor-decisions.md#d50)):

| Forma | Ejemplo |
|---|---|
| Una palabra de diagnóstico («diagnosticada», «diagnóstico», «debut», «dg», «dx»), antes o después de la enfermedad, con solo «en», «el», «año», «de», «desde» o «hace» entre ella y la fecha | «diabetes tipo 2 diagnosticada en marzo de 2020», «diagnóstico de DM2 en 2015» |
| «Desde [fecha]» pegado a la enfermedad. Si sigue otra cosa sin una pausa («con mal control»), sirve para cumplir el plazo, pero no para descartar ([L25](../assumptions.md#casos-límite)) | «DM2 desde 2018» |
| «Hace N años» o «de N años de evolución», pegados a la enfermedad | «diabetes tipo 2 de 10 años de evolución» |

- Quedan «no verificado»: «en tratamiento desde…», «diagnosticada, en control desde…» y «diagnosticada antes de…».
- Manda la enfermedad nombrada **antes** de la fecha en la misma frase. Si antes no hay ninguna, la más cercana después («En 2019 se diagnostica DM2»). Si es otra
  enfermedad, se rechaza.
- Dos fechas para la diabetes con valores distintos: `sin_info`.
- El tipo de diabetes se revisa aparte: menciones del paciente, no negadas y todas del mismo tipo.

**Fecha de término de otro estudio.** Vale solo si la une un verbo de término («terminó», «finalizó», «completó»), y entonces la mención se lee por su fecha. «Participó en un
estudio en 2023» o «ingresó a un estudio en 2023» no dicen cuándo terminó: `sin_info` ([L22](../assumptions.md#casos-límite)).

### 3. Todas las menciones llevan al mismo valor

El código busca en toda la nota cada mención del criterio, después de tapar las excepciones, y la lee con las señales de abajo: afirmada hoy, no hoy, de otra persona
(se ignora), anterior o dudosa. **Contradicción es solo esto: otra mención del paciente que lleva a un valor distinto.** Un plan no contradice un uso actual: en «usa insulina NPH, se
evaluará agregar insulina rápida» manda el uso.

- **Insulina, embarazo y otro estudio:**
  - si el modelo responde algo que excluye, la mención citada se lee afirmada hoy y ninguna otra dice lo contrario;
  - si responde algo que no excluye, la citada se lee «no hoy» y ninguna otra está afirmada ni es dudosa;
  - si responde por ausencia, con una lista de medicamentos, el fragmento trae un encabezado de lista («Medicamentos:», «Tratamiento:», «Fármacos:») o un medicamento
    conocido, va completo hasta el punto, y no hay ninguna mención de insulina afirmada ni dudosa.
- **Otro estudio:** lee además la fecha de término de cada mención, porque cambia el valor.
- **Dos valores del mismo examen:** si dan el mismo valor del criterio, se aceptan. Si no, `sin_info`, aunque tengan fecha: los criterios no dicen cuál usar ([S8](../assumptions.md#s8)). Uno marcado como
  «previo» no cuenta.
  - **Para buscar contradicciones basta menos que para aceptar un dato.** Un número con la unidad del examen, o un decimal sin unidad, que sigue a otro del mismo examen en
    la misma frase cuenta como segunda mención aunque no repita el nombre. No cuenta si entre ambos hay otro nombre (meta, peso, saturación) ni si el valor es imposible para ese examen. Así, en «HbA1c 11,2 % y luego 8,4 %» el código ve los dos, y no acepta 11,2. Para aceptar 8,4 sí se exige el ancla completa.
- **Solo valores marcados como «previos»:** `sin_info`. La propia nota dice que ninguno es el actual ([L9](../assumptions.md#casos-límite)).
- **Renal:** «función renal normal» contradice una VFG baja, y una VFG que no calza contradice «insuficiencia renal grave». «En diálisis» es dudosa, salvo que esté negada o sea de otra persona,
  y contradice una VFG alta. «Insuficiencia renal» sin «grave» y «enfermedad renal» solo cuentan si no hay una VFG: así se muestra la frase en vez de decir que falta el dato.
- **Respuesta confusa (`unclear`):** la cita debe ser literal y traer un nombre o una pista dudosa del criterio. Si no los trae, el motivo es «no verificado», y no «dudoso».
- **Omisión:** si el modelo dice que el dato no está y aparece una mención que no sea de otra persona, queda dudoso, con esa frase ([D51](minor-decisions.md#d51)).
- **Nombre que también es parentesco:** si en la frase se ocultó un «Nieto», «Primo» o «Sobrino», su dato no puede descartar ([D43](minor-decisions.md#d43)).

**Quién hace qué.** El paso 5 no conoce los umbrales, así que no sabe si dos lecturas dan el mismo valor ni si un dato descarta. Entrega las lecturas válidas, cuál dio el modelo y una
marca en las que no pueden descartar. El paso 6 las convierte en valores y las compara ([D118](minor-decisions.md#d118)).

**Qué menciones entrega.** Lo que se resuelve sin umbrales lo resuelve el paso 5:

- un plan, una invitación, un estudio ya terminado o una mención dudosa no se entregan si hay otra que afirma un uso, un embarazo o una participación de hoy;
- una mención dudosa junto a una negada deja el criterio dudoso, con las dos frases;
- un embarazo anterior se entrega solo si no hay otra mención;
- una mención de la diabetes sin tipo, o sin fecha, no es otra lectura si otra mención trae ese dato;
- la marca de «no puede descartar» por una fecha ambigua ([L25](../assumptions.md#casos-límite)) no se pone en una diabetes tipo 1, porque ahí la fecha no importa;
- un valor previo no se entrega. Si todos son previos, falta el valor actual ([L9](../assumptions.md#casos-límite));
- «función renal normal» y «en diálisis» se entregan siempre, porque si contradicen una VFG depende del umbral.

## Señales con dirección

Una señal solo afecta a lo que cubre, no a la frase completa.

| Familia | Ejemplos | Hacia dónde actúa |
|---|---|---|
| Negación | no, sin, niega, nunca, tampoco, ni, descarta, rechaza | Adelante, hasta 6 palabras |
| Negación pospuesta | negativo, negativa, descartado, y «no» tras dos puntos («Insulina: no») | Atrás, 3 palabras. Ese «no» niega además hacia adelante, como cualquier otro. «Test de embarazo negativo» es una negación |
| Suspensión | suspendió, dejó, retiró, ya no | Adelante, 6 palabras. «Suspendida» y «retirada», también 3 hacia atrás |
| Uso retomado | retomó, reinició, volvió a usar | La mención, o la suspensión que tiene antes en la misma frase, pasa a ser un **uso actual** ([L28](../assumptions.md#casos-límite)), salvo que la cubra una negación |
| Orden o reinicio | se indica, reiniciar, reinicio, temporalmente; e «iniciar», si no lo cubre una señal de plan o una negación | «Se indica» e «iniciar», adelante, 6 palabras. Las demás, toda la frase. La mención queda **dudosa**. «Inició», en pasado, es un uso actual |
| Duda | «?», posible, probable, sospecha, no recuerda | Adelante y atrás, 3 palabras. La mención queda **dudosa** |
| Meta, solo en números | meta, objetivo | Adelante, 4 palabras. Ese número no es un valor del paciente |
| Plan o invitación | se evaluará, evaluar, considerar, eventual, se plantea, se propone, invitado, se le ofreció | Adelante, 6 palabras |
| Otra persona | padre, madre, papá, mamá, hermano, hija, abuelo, tía, suegra, esposo, pareja, conviviente, cuidadora, familiar, «antecedentes familiares», con sus variantes. La misma lista de parentescos que usa el paso de ocultar | Adelante, hasta el fin de la frase o la palabra «paciente», salvo que venga tras «de» o «del» («madre del paciente»). También después del dato, si viene con «en» o «de» y sin coma en medio («diabetes tipo 1 en su hermano») |
| Anterior, en números y embarazo | previa, anterior, al diagnóstico, al debut, inicial, antecedente de | El valor o el embarazo que tiene al lado, antes o después, sin una coma, un paréntesis ni otro valor en medio. Una fecha no cuenta como valor. Si toca a dos o a ninguno, no está claro. Una mención anterior no cuenta a favor ni en contra |

**Qué corta el alcance:** punto, punto y coma, paréntesis, «pero» y equivalentes («aunque», «sin embargo», «salvo», «excepto»), otra señal, o un verbo de uso nuevo
(usa, recibe, toma, mantiene, continúa, inició, cursa, «en tratamiento con») que no vaya pegado a la señal: en «no usa», no corta.

**Qué no lo corta:** la coma, porque rompería «no usa metformina, insulina ni glibenclamida». A «otra persona» tampoco la cortan un verbo ni una marca `[NOMBRE]`.

Que un verbo esté en pasado no es señal por sí solo: «inició insulina en mayo» es un uso actual. Una mención sin señal que la cubra se lee como afirmada y del paciente. En los números solo actúan
«otra persona», «anterior» y «meta».

Los tamaños de 3, 4 y 6 palabras son un punto de partida sin fuente, que se ajusta con los casos propios ([D57](minor-decisions.md#d57)). Agrandarlos cambia unos
errores por otros: los fallos peligrosos vienen de una señal que falta o queda lejos, y los seguros, de una que cubre de más. No hay ajuste que elimine ambos.

## Tabla de términos

Una sola, para verificar, ocultar, avisar de omisiones e instruir al modelo ([D49](minor-decisions.md#d49)). Es un punto de partida que se completa con las pruebas.

| Criterio | Nombres válidos | Nombres de otras cosas | Excepciones, que no son una mención | Unidad y rango |
|---|---|---|---|---|
| `hba1c` | HbA1c, hemoglobina glicosilada, hemoglobina glicada, A1c | Glicemia, creatinina, colesterol, presión, IMC | — | %; 3 a 20 |
| `renal` | VFG, TFG, eGFR, velocidad o tasa de filtración glomerular; insuficiencia renal grave; «sin insuficiencia renal»; función renal normal. Como pista dudosa: insuficiencia renal, enfermedad renal, diálisis | Creatinina | — | mL/min, también por 1,73 m²; 0 a 200 |
| `diagnostico` | Diabetes, diabetes mellitus, DM2, tipo 1, tipo 2. Como pista dudosa: prediabetes, diabetes gestacional | Hipertensión, HTA, dislipidemia, hipotiroidismo, ERC | — | — |
| `insulina` | Insulina, insulinoterapia, y los nombres de la [lista de insulinas](../research/quote-verification.md#insulinas) | — | Resistencia a la insulina, insulinorresistencia, insulinemia | — |
| `embarazo` | Embarazo, embarazada. «Test de embarazo», con su resultado. Como pista dudosa: un test sin resultado, atraso menstrual | — | — | — |
| `otro_estudio` | Estudio clínico, ensayo clínico, protocolo, otro estudio, otros estudios. «Participa» solo cuenta junto a uno de ellos, y «participó en uno», si la frase anterior lo nombra | — | Estudio de imágenes, «en estudio por», estudios de laboratorio | — |
| `edad` | Ver arriba | — | — | años; 0 a 120 |

- **Palabras que solo cuentan junto a «insulina»:** regular, rápida, basal, cristalina. Sueltas darían menciones falsas, como «glicemia basal».
- **Medicamentos conocidos,** para reconocer una lista sin encabezado: los que aparecen en las 30 notas sin etiqueta y los antidiabéticos habituales. Van en la misma tabla.
- **Grafías:** se aceptan variantes del mismo nombre, como «aspart» y «asparta». Semaglutida, liraglutida y dulaglutida **no** son insulina.

## Ejemplos que fijan el comportamiento

Cada uno será una prueba. Que salgan bien es por ahora un razonamiento, no una medición.

| # | Texto | Responde el modelo | Qué pasa | Resultado |
|---|---|---|---|---|
| 1 | «Diabetes desde hace 20 años» | Edad 20 | «20 años» va después de «hace»: es duración | Rechazado |
| 2 | «Hipertensión diagnosticada en octubre de 2026, DM2» | Fecha de la diabetes | La enfermedad antes de la fecha es otra | Rechazado |
| 3 | «Glicemia en ayunas 121 mg/dL» | HbA1c 121 | El fragmento no trae un nombre de HbA1c | Rechazado |
| 4 | «Padre de 82 años con diabetes tipo 1» | Edad 82, o tipo 1 | «Padre» cubre las dos menciones | Rechazado |
| 5 | «Medicamentos: metformina, Lantus 10 UI» | Lista sin insulina | El código encuentra «Lantus», afirmada | `sin_info`. Debía excluir: falla al lado seguro, pero no cumple CA5 |
| 6 | «No participa en otros estudios. Participó en uno que terminó en septiembre de 2026» | No participa | Hay una segunda mención, dentro de los 6 meses | `sin_info`. Debía excluir: falla al lado seguro |
| 7 | «HbA1c 11,2 % en marzo. HbA1c 8,9 % en noviembre» | 11,2 | El código ve los dos, y llevan a resultados distintos | `sin_info` |
| 8 | «HbA1c 8,4 % (previa 11,2 %)» | 8,4 | El código ve los dos, y 11,2 va marcada como anterior | Aceptado |
| 9 | «Usa insulina NPH, niega hipoglicemias» | La usa hoy | «Niega» actúa hacia adelante, y la insulina va antes | Aceptado |
| 10 | «Inició insulina en mayo» | La usa hoy | «Inició» no es suspensión | Aceptado |
| 11 | «58 años, madre con diabetes» | 58 | «Madre» actúa hacia adelante | Aceptado |
| 12 | «Resistencia a la insulina. Medicamentos: metformina» | Lista sin insulina | La primera frase es una excepción, y hay encabezado de lista | Aceptado |
| 13 | «No usa metformina, insulina ni glibenclamida» | Dice que no la usa | «No» cubre 6 palabras y la coma no corta | Aceptado |
| 14 | «Test de embarazo negativo» | Dice que no | «Negativo» niega hacia atrás | Aceptado |
| 15 | «Usa insulina NPH. Se evaluará agregar insulina rápida» | La usa hoy | Un plan no contradice un uso actual | Aceptado |
| 16 | «No está embarazada. Embarazo previo en 2010» | Dice que no | El embarazo anterior no cuenta | Aceptado |
| 17 | «HbA1c 11,2 % al diagnóstico, 8,4 % en el último control» | 11,2 | «Al diagnóstico» toca a 11,2, que es el anterior | Rechazado, `sin_info` |
| 18 | «HbA1c 11,2 % al diagnóstico en 2019», y es la única | 11,2 | Va marcada como anterior, y 2019 es una fecha y no otro valor | `sin_info` ([L9](../assumptions.md#casos-límite)) |
| 19 | «HbA1c 8,4 %, meta 7 %» | 8,4 | 7 % es una meta | Aceptado |
| 20 | «Se indica iniciar insulina» | La usa hoy | Es una orden: la mención es dudosa | Rechazado, `sin_info` ([L3](../assumptions.md#casos-límite)) |

En 5 y 6 la nota era clara y el resultado correcto no era «revisar». Solo ocurre si el modelo se equivoca primero, y es el precio de no corregirlo.

## Frases que ponen a prueba las reglas

Se publican con el lado hacia el que falla cada una.

| # | Frase | Qué pasa hoy | Lado |
|---|---|---|---|
| 1 | «Diabetes tipo 1 en su hermano» | Resuelta: el familiar cuenta también después del dato | — |
| 2 | «Paciente rechaza el inicio de insulina propuesto» | Resuelta: «rechaza» es negación | — |
| 3 | «VFG 28 mL/min en la hospitalización de 2024; hoy función renal normal» | Resuelta: se contradicen, y queda `sin_info` | Seguro |
| 4 | «No se ha considerado necesario, dado el buen control con metformina y dieta, el uso de insulina» | El «no» queda a más de 6 palabras. Si el modelo también se equivoca, se descarta mal | **Peligroso** |
| 5 | «Embarazo de 12 semanas en su hija, que la acompaña» | Resuelta, igual que la 1 | — |
| 6 | «DM2 IR, diagnosticada en 2020» | «IR» puede ser insulinorrequirente o insuficiencia renal, y no está en la tabla | Candidato falso |
| 7 | «No participa en estudios desde octubre» | Se lee «no participa», cuando en realidad terminó hace dos meses | Candidato falso |
| 8 | Una marca de insulina que no está en la tabla, o «insluina» mal escrita, en una lista que el modelo dio por «sin insulina» | El código no la ve | Candidato falso |
| 9 | «Niega hipoglicemias con insulina NPH» | «Niega» cubre la insulina | Seguro, pero incumple CA5 |
| 10 | «Madre diabética, usa insulina NPH» | El parentesco cubre hasta el fin de la frase | Seguro |
| 11 | «DM2 e hipertensión diagnosticadas en 2015» | Manda «hipertensión», y se rechaza una fecha buena | Seguro |
| 12 | «Suspendió insulina en marzo, la retomó en mayo» | Resuelta: «retomó» la vuelve un uso actual | — |
| 13 | «HbA1c 11,2 % y luego 8,4 %» | El código ve los dos valores, y llevan a resultados distintos | Seguro |
| 14 | «Suspendió metformina, insulina NPH 10 UI» | La coma no corta, y la suspensión cubre la insulina | Seguro, pero incumple CA5 |
| 15 | «Vecina Rosa Soto usa insulina» | «Vecina» no está entre los parentescos. Si se oculta junto con el nombre, la insulina pasa a ser del paciente y los dos lectores fallan juntos | **Peligroso** |
| 16 | «Madre de 2 hijos, DM2 diagnosticada en 2015» | «Madre» cubre toda la frase, y el dato pasa a ser de otra persona | Seguro |
| 17 | «Suspendió insulina NPH en marzo. Usa glargina» | Una mención dice que no y otra que sí | Seguro, pero incumple CA5 |
| 18 | «Suspendió insulina en marzo. La retomó en mayo» | Con un punto en medio, «retomó» no llega a la suspensión. Si el modelo también se equivoca, parece que no la usa | Candidato falso |

Las de lado seguro se prueban afirmando ese resultado. La 9 y la 14 no se corrigen todavía porque acortar el alcance de las señales abriría casos del lado peligroso.
Si aparecen en los casos propios, se tratan como dice la tabla siguiente.

## Si el mínimo no basta

Antes de subir se mide por separado cuánto se equivoca el modelo, cuántos datos malos acepta el código y cuántos buenos rechaza. Se actúa según hacia qué lado falle:

| Orden | Si las pruebas muestran… | Se hace |
|---|---|---|
| 1 | El modelo extrae mal muchos datos | Mejorar sus instrucciones. Es más barato que cualquier verificador |
| 2 | Falta una palabra o una forma de escribir | Agregarla a la tabla, o sumar las reglas de abajo |
| 3 | Se descarta mal a un paciente, aun después de 1 y 2. Basta **un** caso | Un segundo modelo a ciegas confirma antes de cada «no candidato» ([D53](minor-decisions.md#d53)) |
| 4 | Se rechazan demasiados datos buenos | Un segundo modelo a ciegas desempata cuando el modelo y el código no coinciden. No vale si la cita no es literal, falta el nombre o el valor no está en la nota |
| 5 | Nada de lo anterior alcanza | Un modelo más capaz en la extracción |

Reglas previstas para el paso 2, que hoy quedan fuera a propósito:

| Regla | La activa |
|---|---|
| Que un segundo número se **acepte** heredando el nombre anterior («HbA1c previa 11,2 %, actual 8,4 %») | Datos buenos rechazados en frases con dos valores |
| Formas fuertes de edad («paciente de N años», «hombre de N años», «edad: N») | Un «N años» suelto («trabajó 35 años») manda edades buenas a «revisar» |
| «X e Y diagnosticadas en…» | Fechas buenas rechazadas |

Sin estas reglas, el efecto es más «revisar».

## Qué queda abierto

- **Un descarte falso,** si se equivocan a la vez el modelo y el código. Las 30 notas sin etiqueta casi no traen estos casos, así que solo lo estiman los casos propios.
- **CA5 en «revisar» y no en «no candidato»,** si el modelo no reconoce una insulina o una señal cubre de más. Es el lado seguro, pero incumple el criterio al pie de la
  letra.
- **Un candidato falso,** si falta una marca en la tabla o la insulina está mal escrita y el modelo tampoco la ve
  ([T4](../process/technical-debt.md#t4)).
- **Muy estricto o muy permisivo:** si rechaza de más, más pacientes van a «revisar»; si acepta de más, se puede descartar mal a alguien, que es el error grave. Lo dirán
  las metas U10 y U11.
