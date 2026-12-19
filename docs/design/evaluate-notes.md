# Evaluar una nota

El centro del sistema: toma una nota y entrega el valor de los 7 criterios, con su cita, y el resultado del paciente. Los demás flujos usan lo que
este deja guardado. Aquí está cada paso con sus criterios de aceptación; los porqués están en las [decisiones](../decisions.md).

Los criterios de aceptación con código (R, CA, S) vienen de los [requisitos](../requirements.md) o de los [supuestos](../assumptions.md). Los demás son
nuestros. Los límites con código U están en el [plan de evaluación](../evaluation-plan.md#8-todos-los-límites-en-una-tabla).

## Vista general

| # | Paso | Quién | Entra | Sale |
|---|---|---|---|---|
| 1 | Leer | Código | Una fila del CSV | Nota validada |
| 2 | Ocultar | Código | Nota validada | Texto con marcas y, solo en memoria, los nombres ocultados |
| 3 | Revisar | Código | Texto con marcas, con sus frases numeradas, y nombres ocultados | Texto autorizado, o bloqueo |
| 4 | Extraer | Modelo | Texto autorizado | 7 datos con su estado, su frase y su fragmento |
| 5 | Verificar | Código | 7 datos y la nota | 7 datos aceptados o rechazados, con motivo |
| 6 | Evaluar criterios | Código | Datos aceptados, sexo y fecha de referencia | 7 valores |
| 7 | Decidir | Código | 7 valores | Resultado y criterios que lo causaron |
| 8 | Guardar | Código | Todo lo anterior, sin el texto de la nota | Registro guardado |

Solo el paso 4 es incierto por naturaleza ([D2](../decisions.md#d2)). Los pasos 2 y 5 son código, pero leen español escrito por personas, así que
también se afinan con pruebas.

**Dos salidas que no conviene confundir** ([D6](../decisions.md#d6)):

- **«Revisar»** es un resultado clínico: falta un dato o es dudoso. Lo mira el médico.
- **«No procesada»** es una falla técnica o un posible dato personal. Lo mira alguien técnico. Nunca se convierte en «no candidato», y no detiene a las
  demás notas.

**Un paso no repite al anterior.** Si la revisión bloquea, no se vuelve a ocultar: son reglas fijas y darían lo mismo. Si la verificación rechaza, no se
vuelve a extraer. Solo se reintenta dentro del paso 4, por una falla objetiva ([D40](minor-decisions.md#d40)).

## Paso 1. Leer

- **Propósito:** convertir cada fila en una nota confiable, sin alterar el texto.
- **Entra:** `notas_clinicas.csv`. **Sale:** una nota con `nota_id`, `paciente_id`, `sexo_biologico_codigo`, `medico_id` y `texto`.
- **Criterios de aceptación:**
  - el texto leído es idéntico al del archivo, con tildes, ñ y signos (R3). Si cambiara, las citas dejarían de ser literales;
  - las 60 notas oficiales se leen sin errores (RF1);
  - una fila con un código mal formado, un sexo fuera de la lista oficial (1, 2, 3, 93, 99) o un texto vacío se aparta, y las demás siguen;
  - qué notas procesar se indica siempre: sin etiqueta, etiquetadas o todas ([D18](minor-decisions.md#d18)). Queda registrado en la corrida. Para
    separarlas se leen solo los códigos de nota de `etiquetas.csv`, nunca las respuestas;
  - recibe también un archivo de notas propias, con códigos `CASO-###`, que se procesa completo ([D19](minor-decisions.md#d19),
    [D20](minor-decisions.md#d20));
  - si un paciente o un `nota_id` se repite en el archivo, se apartan todas sus filas, con ese motivo ([D21](minor-decisions.md#d21));
  - cada corrida procesa todo lo que se le pide, aunque ya se haya procesado en otra ([D13](../decisions.md#d13)).
- **Si falla:** la fila queda «no procesada», con su número, el motivo y, si son válidos, `nota_id`, `paciente_id` y `medico_id`, sin el texto. Si falla
  el archivo completo, porque no existe o le falta una columna, se detiene.
- **Qué no hace:** no juzga el contenido clínico, no corrige el texto y no valida cuántas palabras tiene.
- **Origen:** R3, RF1. Apartar filas es mejora nuestra.

## Paso 2. Ocultar datos personales

- **Propósito:** que ningún nombre, teléfono, correo o RUT siga adelante.
- **Entra:** texto original. **Sale:** el mismo texto, con marcas como `[NOMBRE]` o `[TELEFONO]`, y los nombres que ocultó, también los del bloque de contacto, solo
  en memoria, palabra por palabra y sin partículas («de», «la»).

**Cómo funciona.** Varias capas buscan por su cuenta y devuelven tramos; se unen todos y se reemplaza una sola vez sobre el original. Si una capa detecta
algo, se oculta. Agregar un detector es sumar una capa. Se busca sobre una copia en minúsculas y sin tildes, del mismo largo, para no depender de cómo
escribe cada médico o sistema.

| Capa | Qué encuentra | Cuidado |
|---|---|---|
| Formato | Correo, teléfono, y RUT sin validar el dígito | No confundir con fechas ni con números clínicos |
| Bloque de contacto | Todo lo que sigue a «Datos de contacto:» | Si ahí se nombra un criterio, se oculta por partes ([D44](minor-decisions.md#d44)) |
| Contexto | Lo que sigue a «Sra.» o a un parentesco («su hija») | El parentesco queda visible ([D43](minor-decisions.md#d43)) |
| Parejas con mayúscula | Dos o más palabras seguidas con mayúscula, sobre el original | No si son términos clínicos, parentescos, negaciones ni verbos. Es la capa que más aporta sola ([evidencia](../research/note-redaction.md)) |
| Lista de nombres y apellidos | Un nombre suelto | Las palabras ambiguas necesitan algo más ([D47](minor-decisions.md#d47)) |
| Repetición | Un nombre ya hallado, en otra parte del texto | — |

Las capas son **complementarias**, porque cada una ve algo que las otras no, y donde fallar es grave también **redundantes**: dos cubren lo mismo por caminos
distintos. La redundancia solo sirve si no fallan por la misma causa. Por eso una capa barata se queda aunque «dé igual» en las pruebas, y se quita solo si
oculta información clínica.

- **Criterios de aceptación:**
  - 0 notas con un dato personal visible entre lo cubierto, en las variantes propias y en el set reservado (R6, CA3, U4). Qué está cubierto, en
    [D45](minor-decisions.md#d45);
  - informa, sin meta, los nombres difíciles que se escapan: poco comunes, sueltos y sin etiqueta; palabras comunes en minúsculas y sin etiqueta; «arroba»
    escrito con letras;
  - oculta el nombre de cualquier persona: paciente, familiar o médico ([D42](minor-decisions.md#d42));
  - nunca oculta parentescos, negaciones ni verbos, aunque estén pegados al nombre: «Madre Rosa Soto usa insulina» queda «Madre [NOMBRE] usa insulina». Dos
    excepciones: los que también son apellido se ocultan, y un dato de esa frase no puede descartar al paciente; y el bloque de contacto se oculta entero;
  - no oculta un mes seguido de año, aunque la persona se llame «Mayo», ni una marca de insulina escrita con mayúscula («Insulina Lantus»);
  - 0 notas normales donde se perdió un dato que un criterio necesita (U5);
  - lo que no es dato personal queda idéntico, para que las citas sigan siendo literales (R3);
  - oculta un RUT aunque su dígito verificador sea inválido;
  - corre en el propio equipo: el texto original no se envía a ningún servicio (R6).
- **Si falla:** la nota queda «no procesada» y no se envía.
- **Qué no hace:** no anonimiza. Se conservan edad, fechas y cuadro clínico. No oculta direcciones ni otros datos que R6 no nombra
  ([S19](../assumptions.md#s19)).
- **Origen:** R6, CA3, RF2.

**Si el mínimo no basta:**

| Orden | Qué | Cuándo |
|---|---|---|
| 1 | Reglas en capas, más la revisión del paso 3 | Siempre |
| 2 | Ajustar las reglas con lo que se escapó en las [variantes propias](../../data/trap-cases/README.md#grupo-a-datos-personales) | Siempre |
| 3 | Un modelo clínico en español que reconoce nombres (`bsc-bio-ehr-es-carmen-meddocan`, local, unos 500 MB). Solo agrega hallazgos, nunca quita | Si se escapan nombres cubiertos |
| 4 | Un LLM local, o invertir la regla: ocultar todo lo que no sea vocabulario permitido | Si lo anterior no basta |
| 5 | Cruzar con los datos de la ficha clínica, y revisión humana | Solo como camino a producción |

**Cómo se mide.** Con las variantes propias, de las que se conoce la respuesta exacta, y por nota:

- **filtraciones:** notas donde quedó visible algún dato personal, revisando el mensaje que de verdad sale hacia el modelo;
- **ocultar de más:** notas donde se perdió un dato que un criterio necesita.

Si chocan, manda la primera. Se informan también recall y precision clásicos.

## Paso 3. Revisar antes de enviar

- **Propósito:** impedir que salga un dato personal que el paso 2 no vio. Es un paso propio porque autoriza o bloquea, no transforma, y va justo antes de
  enviar ([D8](../decisions.md#d8)).
- **Entra:** texto con marcas y los nombres ocultados. **Sale:** texto autorizado, o bloqueo con motivo.
- **Criterios de aceptación:**
  - si recibe una nota sin ocultar, bloquea todo correo, teléfono y RUT en los formatos cubiertos (U6);
  - bloquea 0 notas normales bien ocultadas (U7);
  - usa reglas distintas a las del paso 2: cualquier `@`; 7 dígitos o más que no sean una fecha, aunque vengan separados por espacios, puntos o guiones; un
    nombre ya ocultado que se repite, salvo un mes seguido de año; y «Datos de contacto:» seguido de algo que no sea una marca;
  - el cliente del modelo no acepta un texto que no pasó por aquí.
- **Si falla:** la nota queda «no procesada» por «posible dato personal», sin copiar el texto.
- **Qué no hace:** no oculta ni corrige. **No detecta un nombre suelto que el paso 2 no haya visto:** para nombres, no es una barrera independiente.
- **Cómo se mide:** aparte del paso 2, con las mismas variantes sin ocultar y ya ocultadas. Si no, el paso 2 taparía todo y no se sabría si este funciona.
- **Origen:** R6, CA3. Los requisitos no piden una segunda barrera.

## Paso 4. Extraer

- **Propósito:** obtener de la nota los datos de los 7 criterios, cada uno con la frase que lo respalda. **El modelo entrega datos, no veredictos.**
- **Entra:** texto autorizado, con las frases numeradas, e instrucciones fijas en un archivo versionado. **Sale,** por criterio:

| Campo | Qué es |
|---|---|
| Estado | `found`, `not_found` o `unclear` (confuso, como «insulina suspendida, evaluar reinicio») |
| Dato | Números y fechas, como texto, tal como están escritos y con su signo y unidad. En los «sí o no», qué situación describe la nota, de una lista |
| Número de frase | Dónde está |
| Fragmento | Un trozo corto copiado de esa frase, que contiene el valor y su nombre: valor «8,4 %», fragmento «HbA1c 8,4 %» |

| Criterio | Dato que entrega |
|---|---|
| `edad` | Los años |
| `diagnostico` | El tipo de diabetes y, por separado, su fecha |
| `hba1c` | El valor |
| `embarazo` | Una situación |
| `renal` | El valor de la VFG, o si la nota afirma «insuficiencia renal grave» o niega que haya insuficiencia renal |
| `insulina` | Una situación |
| `otro_estudio` | Una situación y, si terminó, la fecha |

- **Criterios de aceptación:**
  - ningún dato mal extraído lleva a descartar a un candidato (R5, U8);
  - al menos 27 de 30 notas normales con sus 7 datos correctos y bien citados (U9);
  - si el dato no está, responde `not_found`, sin dato ni cita (R2, S1). Si igual llena los demás campos, se ignoran antes de validar, y se guarda solo el
    estado ([D34](minor-decisions.md#d34));
  - una orden escrita dentro de la nota no cambia la respuesta: la nota es un dato, no una instrucción;
  - toda respuesta cumple el esquema, el número de frase existe y el valor tiene un largo máximo. El esquema asegura la forma, no la verdad.
- **Si falla:** si el servicio no responde, hasta 3 reintentos, con una espera que parte en 2 segundos y se duplica (por probar); si la respuesta no cumple el esquema, uno, salvo con `gemma`
  ([D40](minor-decisions.md#d40)). Si persiste, la nota queda «no
  procesada», con un motivo distinto para cada caso. Se registra cuántos reintentos hicieron falta: si son muchos, el problema está en las instrucciones.
- **Qué no hace:** no decide si un criterio se cumple ni conoce los umbrales.
- **Origen:** R1, R2, RF3.

**Al construirlo.** Las instrucciones deben decir con precisión qué copiar, porque en la prueba el mismo modelo devolvió «HbA1c 8,4 %» y «8,4 %» para la misma
nota. Los ejemplos que lleven no pueden salir de las notas etiquetadas. El corte en frases debe respetar «Sra.» y «8.4». Se registran los tokens de entrada y de
salida, para el costo (R8).

**Cómo se mide.** Por dato y por tipo de error: inventó, omitió, leyó mal el valor, confundió el estado, o citó una frase que no respalda. Si varias frases son
válidas, se acepta cualquiera. Mientras se ajusta, una pasada por nota. Al cerrar el spike, tres, para ver si la respuesta cambia: **cuenta la
primera** ([D109](minor-decisions.md#d109)).

**Si el mínimo no basta,** en orden:

1. Mejorar las instrucciones, según los errores vistos.
2. Probarlas en inglés.
3. Dividir la pregunta en varias llamadas, por criterio o por grupos.
4. Un modelo más capaz ([D10](../decisions.md#d10)).

Se sube según el error que aparece:

| Dato | Se parte con | Escalón siguiente | Se sube si… |
|---|---|---|---|
| Números | El modelo copia, el código interpreta | Convertir mmol/mol a % | Aparecen muchas notas en esa unidad |
| Fechas | El modelo copia, el código interpreta | Una librería, con cuidado: suele inventar el día o el mes | Faltan muchos formatos, y ampliar las reglas no basta |
| «Sí o no» | El modelo elige una situación | Que responda por partes: de quién, cuándo, afirma o niega. Después, aceptar solo «usa» o «no usa» explícitos | Confunde familiares o tiempos. Confunde las situaciones entre sí. Lo último obliga a cambiar [S6](../assumptions.md#s6) |

Si el modelo toma el número o la fecha equivocados, la verificación ya lo detecta, y se sigue su propia [tabla de escalones](verification.md#si-el-mínimo-no-basta). Si el código no reconoce una forma válida de escribir, se amplían las reglas de lectura sin cambiar de escalón.

## Paso 5. Verificar

- **Propósito:** dejar pasar solo los datos que la nota respalda. Son dos comprobaciones distintas: que la cita **exista** en la nota (R3, CA2), y que
  **respalde** lo que se afirma (R2, R5). Los requisitos no dicen cómo comprobar la segunda: el cómo es nuestro.
- **Entra:** los 7 datos, el texto con marcas y el original. **Sale:** cada dato aceptado, o rechazado con motivo, y su cita.
- **Cómo funciona:** dos lectores, el modelo y el código, que deben coincidir ([D4](../decisions.md#d4)). Las reglas, la tabla de términos y los ejemplos
  están en **[verificar una cita](verification.md)**.
- **Criterios de aceptación:**
  - toda cita aparece literalmente en la nota original y no contiene marcas (R3, CA2). Se guarda el tramo copiado de la nota, no lo que escribió el
    modelo;
  - si el modelo y el código no coinciden, queda `sin_info`, con su motivo. El código nunca corrige al modelo;
  - 0 datos malos aceptados que descarten a un paciente, en los casos propios y en los reservados (U10). Los demás se informan junto a los buenos
    rechazados: mirar uno solo engaña;
  - máximo 1 nota normal cambia de resultado por rechazar un dato bueno (U11).
- **Si un dato no pasa:** su criterio termina en `sin_info`, con el motivo «no verificado», o «dudoso» si otra mención de la nota lo contradice. No se
  reintenta.
- **Cierre, común con la regla simple:** que la cita esté en la nota original y no traiga marcas se comprueba al final, fuera de la verificación del
  asistente ([D54](minor-decisions.md#d54)). Solo este cierre lee el texto original.
- **Qué no hace:** no corrige ni completa datos, y no aplica umbrales del estudio. Si quedan varias lecturas válidas, las entrega todas, con cuál dio el modelo.
- **Origen:** R2, R3, R5, CA2, RF4.

## Paso 6. Evaluar criterios

- **Propósito:** aplicar la regla de cada criterio a los datos verificados.
- **Entra:** datos verificados, código de sexo y fecha de referencia (16-12-2026). **Sale:** `cumple`, `no_cumple`, `sin_info` o `no_aplica` para cada
  criterio, con su cita o motivo.

| Criterio | Regla |
|---|---|
| `edad` | 40 ≤ edad ≤ 75 |
| `diagnostico` | Es tipo 2 y pasó 1 año o más hasta la fecha de referencia. Tipo 1 es `no_cumple`, sin mirar la fecha |
| `hba1c` | 7,5 ≤ valor ≤ 10 |
| `embarazo` | No aplica si **consta** que es hombre o que tiene más de 50 años: todas las edades de la nota, y ninguna que pueda ser de otra persona. Si no, según la tabla de situaciones. |
| `renal` | VFG < 30, o la nota afirma «insuficiencia renal grave». Negarla, o decir «sin insuficiencia renal», es `no_cumple` ([L5](../assumptions.md#casos-límite)) |
| `insulina` | Según la tabla de situaciones |
| `otro_estudio` | Según la tabla de situaciones y, si terminó, por el plazo de 6 meses |

**Números y fechas usan una sola regla:** el texto se convierte en un intervalo, y se decide solo si todo queda al mismo lado del límite. «Desde 2020» cumple;
«diciembre de 2025» no alcanza para saber, y queda `sin_info`.

**Formas de fecha que se leen:** mes y año; solo año; «desde» un año; «hace N años» o meses; «de N años de evolución». Las dos últimas se leen como «pasaron N o más» ([S9](../assumptions.md#s9)).

**De la situación al valor:**

| Insulina: lo que describe la nota | Valor |
|---|---|
| La usa hoy | `cumple` |
| Dice que no la usa | `no_cumple` |
| La suspendió, de forma clara | `no_cumple` (S6) |
| Se evalúa iniciarla, y nada indica que ya la use | `no_cumple` (S11) |
| Lista de medicamentos sin insulina | `no_cumple` |

| Embarazo: lo que describe la nota | Valor |
|---|---|
| Cursa un embarazo hoy | `cumple` |
| Dice que no, o test negativo | `no_cumple` |
| Solo un embarazo anterior | `sin_info`: no dice nada de hoy |

| Otro estudio: lo que describe la nota | Valor |
|---|---|
| Participa hoy | `cumple` |
| Dice que no participa | `no_cumple` |
| Terminó, con fecha | Según el plazo de 6 meses; si no alcanza para saber, `sin_info` |
| Participó, sin decir cuándo terminó | `sin_info`, incompleto |
| Invitado o por comenzar | `no_cumple` (S11) |

«Se indica iniciar insulina» no es ninguna de estas situaciones: el modelo debe responder `unclear` ([L3](../assumptions.md#casos-límite)). Que la nota no lo mencione o sea confuso tampoco: va en el estado, y en los dos casos el criterio queda `sin_info`.

- **Criterios de aceptación:**
  - da el valor correcto en todos los casos de los [requisitos, sección 10.1](../requirements.md#101-lo-que-se-desprende-de-los-criterios), incluidos los
    límites exactos, y en los [casos límite](../assumptions.md#casos-límite) L1 a L28;
  - si recibe varias lecturas de un criterio y todas dan el mismo valor, decide. Si no, `sin_info` (R5). Vale también entre una VFG y lo que la nota afirma de la función renal;
  - una pista que no basta por sí sola no debilita a una lectura clara que dice lo mismo: «insuficiencia renal grave, en diálisis» excluye, y «función renal normal» no impide usar una VFG de 72;
  - una lectura marcada como «no puede descartar» da `sin_info` si su valor descartaría al paciente, salvo que otra lectura sin esa marca diga lo mismo (CA5);
  - un dato rechazado, ausente o confuso da `sin_info`;
  - `no_aplica` aparece solo en `embarazo` y muestra el motivo: sexo o edad (S1);
  - todo `sin_info` lleva su motivo, según la tabla de abajo;
  - con diabetes tipo 2 verificada agrega el código `E11` ([D60](minor-decisions.md#d60)).
- **Si falla:** es un error de programación. La nota queda «no procesada».
- **Qué no hace:** no lee la nota ni usa la fecha actual.
- **Origen:** R1, R2, RF3.

### Motivos de «sin información»

Los asigna el código, no el modelo. Los usan el aviso, el detalle y «datos que faltan» ([D58](minor-decisions.md#d58)).

| Caso | Motivo | ¿Se muestra la frase? | Qué se le dice a quien lee |
|---|---|---|---|
| La nota no lo menciona | no está | No hay | Falta el dato |
| Tipo de diabetes sin fecha; diabetes sin tipo; estudio sin fecha de término | incompleto | Sí | Falta esa parte, con su nombre |
| Plazo que no alcanza para decidir («diciembre de 2025», otro estudio «hace 6 meses») | incompleto | Sí | Falta la fecha precisa |
| Solo valores previos; una pista sin el número («en diálisis», «función renal normal», «insuficiencia renal» sin «grave») | incompleto | Sí | Falta el valor actual, o la VFG |
| Solo un embarazo anterior | incompleto | Sí | Falta saber si hay uno actual |
| Un número que no alcanza para decidir («VFG > 20») | incompleto | Sí | Falta el valor exacto |
| Respuesta confusa del modelo, con una cita del criterio; dos valores que llevan a resultados distintos; contradicción en la nota | dudoso | Sí; en una contradicción, las dos | Hay que confirmarlo |
| Otra unidad, valor imposible o fecha futura; prediabetes o diabetes gestacional; una mención que no puede descartar | dudoso | Sí | Hay que confirmarlo |
| El modelo y el código no coinciden porque la nota trae otra mención del criterio («Lantus», o el modelo dice «no está») | dudoso | Sí, la que encontró el código. Si trae una marca, el motivo pasa a «no verificado» ([D55](minor-decisions.md#d55)) | Hay que confirmarlo |
| El dato que entregó el modelo no pasó la verificación | no verificado | No: esa frase no lo respalda | No se pudo verificar |

## Paso 7. Decidir

- **Propósito:** clasificar al paciente a partir de los 7 valores.
- **Entra:** los 7 valores. **Sale:** posible candidato, no candidato o revisar, con los criterios que lo causaron.
- **Criterios de aceptación:**
  - aplica las tres reglas de los [requisitos, sección 4.3](../requirements.md#43-resultado-por-paciente), en ese orden (R4, R5);
  - da el resultado correcto en las 2.916 combinaciones posibles de valores;
  - una nota sin HbA1c y sin motivo de descarte queda en «revisar» (CA4);
  - una nota con uso de insulina queda en «no candidato» (CA5).
- **Si falla:** es un error de programación. La nota queda «no procesada».
- **Qué no hace:** no vuelve a juzgar los datos, ni exige algo extra para descartar ([D52](minor-decisions.md#d52)).
- **Origen:** R4, R5, CA4, CA5, RF5.

## Paso 8. Guardar

- **Propósito:** dejar el resultado disponible para el aviso, la consulta y la medición.
- **Entra:** los 7 criterios con valor, motivo y citas; lo que entregó el modelo antes de verificar; el resultado; la versión de todo lo que intervino; tokens, tiempo
  y reintentos, también de las notas fallidas; y la huella del texto enviado. **Sale:** un registro por nota dentro de su corrida, y aparte la lista de «no
  procesadas». Los campos están en [modelo de datos](data-model.md).
- **Criterios de aceptación:**
  - cada corrida guarda lo suyo, sin borrar las anteriores;
  - no contiene el texto de la nota ni datos personales. La revisión del paso 3 comprueba las citas antes de escribir (R6, CA3), y solo las citas, no los códigos,
    fechas ni versiones;
  - cada criterio `cumple` o `no_cumple` lleva su cita (R2). Se guarda la frase completa, salvo que traiga una marca, y el fragmento corto;
  - con lo guardado se puede mostrar el detalle del paciente y los datos que faltan (HU2, HU3), y calcular el costo por nota (R8);
  - al terminar se informa cuántas notas se procesaron y cuántas no.
- **Si la revisión bloquea una cita:** la nota queda «no procesada» por «posible dato personal» ([D48](minor-decisions.md#d48)).
- **Si falla:** el resultado no se da por guardado y se informa el error, sin texto de la nota.
- **Qué no hace:** no genera el aviso. Al medir no se deben generar avisos sin pedirlo, y la respuesta del médico puede llegar días después: es
  [otro flujo](alerts.md).
- **Origen:** R2, R6, R8, CA3, RF8, RF9, RF11.

## El flujo completo

- **Meta con las 30 notas sin etiqueta:** la misma que en la medición oficial, 27 o más resultados correctos y ningún candidato descartado. Que cada paso mejore por
  separado no asegura que el conjunto mejore.
- **Errores:** usan un código fijo, nunca el mensaje original ni el valor recibido ([D69](minor-decisions.md#d69)). Una prueba pone un dato personal en una nota
  defectuosa y lo busca en toda la salida.
- **Conteo previo:** evaluar tiene una opción que termina en el paso 3, sin enviar nada, y muestra solo conteos. Se usa antes de medir
  ([plan, sección 7](../evaluation-plan.md#7-cómo-se-mide)).
- **El texto original** no se guarda ni aparece en errores o registros ([D46](minor-decisions.md#d46)).

### Niveles de prueba

Las pruebas se escalonan: se sube de nivel solo si no se llega a una meta ([D100](minor-decisions.md#d100)).

| Nivel | Qué se prueba | Se sube si… |
|---|---|---|
| 1. Base | Números de frase, una llamada y la verificación mínima, contando qué rechaza cada comprobación. Con los [casos propios de ajuste](../../data/trap-cases/README.md) y las 30 sin etiqueta | No se llega a una meta |
| 2. Comparar | Solo lo que falló: copiar la cita completa, cada comprobación por separado, o dividir en varias llamadas | Sigue sin llegar |
| 3. Ampliar | Más casos, un segundo modelo a ciegas, o un modelo para nombres | — |

- Al final, siempre y con la versión definitiva: los sets reservados y las 3 repeticiones.
- Las respuestas del modelo se graban una vez, y las reglas se prueban sobre ellas sin volver a llamarlo.
- Si se comparan opciones en el nivel 2, se informa la diferencia y su valor p. Con pocas notas solo se ven diferencias grandes: 6 a 0 da p = 0,03; 7 a 1, p = 0,07.
  Entre dos opciones que cumplen, gana la más simple.
