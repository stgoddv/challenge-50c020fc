# Evaluar una nota

Es el centro del sistema: toma una nota y entrega el valor de los 7 criterios, cada uno con su cita, y el resultado del paciente. Los demás flujos usan lo que este deja guardado. Aquí está cada paso con sus
criterios de aceptación; los porqués están en las [decisiones](../decisions.md).

Los criterios de aceptación con código (R, CA, S) vienen de los [requisitos](requirements.md) o de los [supuestos](../assumptions.md). Los demás son nuestros. Los límites con código U están en el
[plan de evaluación](evaluation-plan.md#8-todos-los-límites-en-una-tabla).

El paquete de datos trae 60 notas: las **30 notas oficiales**, que tienen su respuesta y sirven solo para medir, y las **30 notas de desarrollo**, con las que se construyó.

## Vista general

| # | Paso | Quién | Entra | Sale | Cubre |
|---|---|---|---|---|---|
| 1 | Leer | Código | Una fila del CSV | Nota validada | R3, RF1 |
| 2 | Ocultar | Código | Nota validada | Texto con marcas y, solo en memoria, los nombres ocultados | R6, CA3, RF2 |
| 3 | Revisar | Código | Texto con marcas y nombres ocultados | Texto autorizado, o bloqueo con motivo | R6, CA3 |
| 4 | Extraer | Modelo | Texto autorizado | 9 datos con su estado y su fragmento | R1, R2, RF3 |
| 5 | Verificar | Código | 9 datos y la nota | Los datos de los 7 criterios, aceptados o rechazados con motivo | R2, R3, R5, CA2, RF4 |
| 6 | Evaluar criterios | Código | Datos aceptados, sexo y fecha de referencia | 7 valores | R1, R2, RF3 |
| 7 | Decidir | Código | 7 valores | Posible candidato, no candidato o revisar, y los criterios que lo causaron | R4, R5, CA4, CA5, RF5 |
| 8 | Guardar | Código | Todo lo anterior, sin el texto de la nota | Registro guardado | R2, R6, R8, CA3, RF8, RF9, RF11 |

Los requisitos no piden apartar filas ni una segunda barrera de privacidad (paso 3): son mejoras nuestras.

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
  - las 60 notas del paquete se leen sin errores (RF1);
  - una fila dañada se aparta y las demás siguen. Está dañada si trae:
    - un código mal formado, un sexo fuera de la lista oficial (1, 2, 3, 93, 99), valores de más o de menos, o un texto vacío;
    - las tildes como un signo separado de su letra, porque un nombre quedaría a medio ocultar;
    - un carácter que no se ve, o que parece un espacio y no lo es. En medio de un teléfono o de un nombre impediría ocultarlo, y algunos cambian lo que el médico ve en la pantalla. Suelen llegar al pegar desde Word, un PDF o un chat.
      Se aceptan la tabulación, el salto de línea y el espacio duro;
  - siempre se indica qué notas procesar: las de desarrollo, las oficiales o todas ([D18](minor-decisions.md#d18)). Para
    separarlas se leen solo los códigos de nota de `etiquetas.csv`, nunca las respuestas. Una fila apartada sin código válido se informa siempre, porque no se sabe de qué grupo es;
  - recibe también un archivo de notas propias, con códigos `CASO-###`, que se procesa completo ([D19](minor-decisions.md#d19),
    [D20](minor-decisions.md#d20)). Va en TOML, con el [formato de los casos propios](../../data/trap-cases/README.md#cómo-escribir-las-notas), y de él se lee la nota, nunca su respuesta
    ([D121](minor-decisions.md#d121));
  - si un paciente o un `nota_id` se repite en el archivo, la lectura se detiene con un error ([D21](minor-decisions.md#d21));
  - cada corrida, que es una evaluación completa de un grupo de notas, procesa todo lo que se le pide, aunque ya se haya procesado en otra ([D13](../decisions.md#d13)).
- **Si falla una fila:** queda «no procesada», con su número, el motivo y, si es válido, su `nota_id`, sin el texto.
- **Si falla un archivo completo,** la lectura se detiene:
  - el de notas no existe, le falta una columna, trae un repetido o tiene comillas sin cerrar, que harían que una nota se trague a las siguientes;
  - el de respuestas oficiales falta, no trae códigos, trae una fila incompleta o nombra una nota que no existe. Si se siguiera, una nota oficial pasaría por una de desarrollo.
- **Qué no hace:** no juzga el contenido clínico, no corrige el texto y no valida cuántas palabras tiene.

## Paso 2. Ocultar datos personales

- **Propósito:** que ningún nombre, teléfono, correo o RUT siga adelante.
- **Entra:** texto original. **Sale:** el mismo texto, con marcas como `[NOMBRE]` o `[TELEFONO]`, y la lista de los nombres ocultados. Esa lista va solo en memoria, y la usa el paso 3.
- **Qué lleva la lista:** cada palabra de los nombres, sin partículas («de», «la»). Del bloque de contacto, las palabras con mayúscula inicial, menos las etiquetas (teléfono, correo, RUT). No lleva las que también son un mes o un parentesco
  ([D43](minor-decisions.md#d43), [D47](minor-decisions.md#d47)).

**Cómo funciona.** Varias capas buscan por su cuenta. Si una encuentra algo, se oculta: se unen todos los hallazgos y se reemplaza una sola vez. Las capas buscan sobre una copia en minúsculas y sin tildes, del mismo largo, para no depender de cómo escribe cada médico o sistema; la de las parejas con mayúscula busca sobre el original.

| Capa | Qué encuentra | Cuidado |
|---|---|---|
| Formato | Correo, teléfono, y RUT sin validar el dígito, en los [formatos cubiertos](#formatos-cubiertos) | No confundir con fechas ni con números clínicos |
| Bloque de contacto | Todo lo que sigue a «Datos de contacto:» | Se oculta entero ([D44](minor-decisions.md#d44)) |
| Contexto | El nombre que sigue a un título («Sra.», «Dr.»), a «Nombre:», a un parentesco («su hija») o a «paciente» | Con mayúscula se oculta; en minúsculas, solo si está en la lista de nombres ([D43](minor-decisions.md#d43)). El parentesco queda visible |
| Nombre junto a una coma | Una palabra suelta con mayúscula, separada por comas del parentesco o del título: «su hermana, Jacinta, usa insulina» ([reglas](#nombre-junto-a-una-coma)) | Solo si no está en el vocabulario clínico ni escrita toda en mayúsculas ([D156](minor-decisions.md#d156)). El parentesco y el título quedan visibles |
| Parejas con mayúscula | Dos o más palabras seguidas con mayúscula, y la forma «Nieto Soto, Rosa». Ve los nombres sin etiqueta ([qué ve cada capa](../research/note-redaction.md#las-capas-se-complementan)) | No si son términos clínicos, parentescos, negaciones ni verbos |
| Lista de nombres y apellidos | Un nombre de pila o un apellido común suelto, también en minúsculas | No trae los que también son palabras comunes ([D47](minor-decisions.md#d47)) |
| Repetición | Un nombre ya hallado, en otra parte del texto | Si también es un mes o un parentesco, solo con mayúscula |

**Los títulos** son Sr., Sra., Srta., don, doña, Dr., Dra., Drs. y Dres., o su forma completa. «Dr.», «Dra.», «Drs.» y «Dres.» tienen tres reglas propias:

- puede seguir una coma o un guion: «DR, QUILODRAN». Con «Sra.» no se acepta un signo, porque «SRA» también es «sin ruidos agregados»;
- puede haber hasta dos iniciales con punto, que se ocultan junto con el apellido: «Dra. J.P. Quilodrán»;
- la línea siguiente no se toma como nombre, porque puede ser una indicación: «Indicaciones de la Dra.» y, debajo, «Suspender insulina».

<a id="nombre-junto-a-una-coma"></a>
**Un nombre junto a una coma** se oculta en tres formas:

| Forma | Se oculta | Queda igual |
|---|---|---|
| Tras un parentesco y una coma, si después viene otra coma, un punto o el fin de la línea | «Acude con su esposa, Herminia.» | «Vive con su hijo, Camina a diario.», «Padre, Glibenclamida; madre, sana.» |
| Tras «señor/a», «señorita» o «doctor/a» y una coma, si después viene otra coma | «La señora, Jacinta, también es diabética» | «La señora, Tranquila.» |
| Antes de una coma y «su» con un parentesco, tras «acompañado/a por», «acompañado/a de», o «acude», «viene», «vino» o «vive» y «con» | «Acompañado por Jacinta, su esposa.» | «Usa Lantus, su esposa la inyecta.» |

Lo que viene después de la palabra distingue un nombre del comienzo de una frase. Una palabra toda en mayúsculas no se toca, porque ahí van las siglas: «su padre, HTA, DM2».

**Por qué varias capas.** Cada una ve algo que las otras no y, donde fallar es grave, dos cubren lo mismo por caminos distintos. Por eso una capa barata se queda aunque «dé igual» en las pruebas, y se quita solo si oculta información clínica. La redundancia solo sirve si no fallan por la misma causa.

<a id="formatos-cubiertos"></a>
**Formatos cubiertos** ([D45](minor-decisions.md#d45)). El separador es un espacio, un punto o un guion, el mismo en todo el número salvo donde se indica.

| Dato | Formatos |
|---|---|
| Correo | Todo lo que lleva una `@` entre dos textos, también con un espacio a cada lado |
| RUT | Con guion: «12.345.678-9», «12345678-9», «12 345 678-9», con cualquier tipo de guion y K en mayúscula o minúscula. Sin guion: «12.345.678», «12.345.6789», «12345678K», «123456789» |
| Teléfono con +56 | 8 o 9 dígitos después, en grupos de cualquier tamaño, con hasta dos espacios, puntos, guiones o paréntesis entre ellos |
| Teléfono sin +56 | 9 dígitos: «955504118» o «9 5550 4118», también con 56 delante; o «912 345 678». Un celular, que parte con 9 o 09, también con los espacios en cualquier lugar: «9 55504118», «95550 4118» |
| Teléfono justo después de «fono», «teléfono», «tel», «cel» o «celular» | Además, de 6 a 8 dígitos, juntos o en dos grupos: «212345», «87654321». Puede llevar delante el código de área o el 9, entre paréntesis y con otro separador: «(45) 212345», «32-2345678», «9-87654321» |

Con una de esas palabras delante se aceptan más formatos, porque la palabra dice qué es el número. Además:

- la palabra queda visible, y también lo que sigue al número: «fono 212345 54 años» queda «fono [TELEFONO] 54 años»;
- si sigue otro número de 6 dígitos o más («fonos: 212345 212346»), no se oculta, y lo bloquea el paso 3;
- «cel 250000» se oculta aunque sean células: ningún criterio usa ese dato.

**Un número con otra forma no se oculta,** como «5550 4118», o uno al que le siguen más dígitos. Así no queda un dato a medio ocultar.

- **Lo bloquea el paso 3** si queda un «+56», o si son 7 dígitos o más con solo espacios, o un solo punto o guion, entre ellos. Bloquea también un rango de años como «2019-2023»: es mejor que perderlo en silencio.
- **No lo ve ningún paso** en tres casos, sin +56:
  - los dígitos están separados por una barra, una coma, un guion bajo, dos guiones seguidos, un punto o un guion con espacios, o un salto de línea. Buscarlo uniría números clínicos distintos, como «en 2019» y «1000 mg» en la línea siguiente;
  - tiene 6 dígitos y no lleva su etiqueta («212345»): se escribe igual que un conteo de laboratorio;
  - tiene 6 dígitos y es el segundo de dos separados por un signo o una palabra («fono 212345, 212346»), por lo mismo.

**Nombres que se pueden escapar.** Se informan, sin meta:

| Qué se escapa | Ejemplo |
|---|---|
| Un nombre poco común, suelto y sin etiqueta. Un cargo abreviado, como «Klgo.», no cuenta como etiqueta | «Klgo. Quilodrán» |
| Una palabra común usada como nombre, suelta y sin etiqueta | «vino con Rosa» |
| En minúsculas, todo lo que no está en la lista, aunque lleve un título. Pueden ser nombres muy comunes, si también son una palabra | «sra. rosa rojas» queda igual; «dr quilodran», también. «don sergio rojas» queda «don [NOMBRE] rojas» |
| Iniciales que no siguen a «Dr.», y el apellido poco común que va tras ellas | «Juan P. Quilodrán» queda «[NOMBRE] P. Quilodrán» |
| Iniciales tras «Dr.» ante un nombre en minúsculas | «dr. j. soto» queda «dr. j. [NOMBRE]» |
| Un apellido poco común tras «Dr.», si en medio hay una inicial sin punto, más de dos iniciales, dos puntos o un salto de línea | «Dr. J Quilodrán», «Dr. J.P.M. Quilodrán», «Doctor: Quilodrán» |
| Un apellido solo tras «Pcte.», porque ahí puede venir un dato clínico («Pcte. Hipertensa») | «Pcte. Quilodrán» |
| Un nombre con guion junto a una coma ([T15](known-limits.md#t15)) | «Quilodrán-Huaiquil, María José» queda «Quilodrán-Huaiquil, [NOMBRE]», o «[NOMBRE]-Huaiquil, [NOMBRE]» si la nota repite «Quilodrán» con un trato |
| Un nombre poco común junto a una coma, fuera de las [tres formas cubiertas](#nombre-junto-a-una-coma) ([T15](known-limits.md#t15)) | Quedan igual «la paciente, Jacinta, refiere dolor», «su hija mayor, Jacinta, la cuida», «su hija, Jacinta de 32 años» y «SU HIJA, JACINTA, USA INSULINA» |
| Lo que sigue a una partícula extranjera | «Dra. Carolina von Appen» queda «Dra. [NOMBRE] von Appen» |
| Un correo con «arroba» escrito en letras | «quilodran arroba correo.cl» |

No se tapa toda palabra que sigue a un título porque puede no ser un nombre: «la señora abandonó la insulina» quedaría «la señora [NOMBRE] la insulina», que se lee como que la usa, y puede descartar a un candidato (R5).

- **Criterios de aceptación:**
  - 0 notas con un dato personal visible entre lo cubierto, en los casos propios, incluidas las 10 notas difíciles (R6, CA3 y nuestro límite U4). Qué está cubierto, en [D45](minor-decisions.md#d45);
  - 0 notas normales donde se perdió un dato que un criterio necesita;
  - oculta el nombre de cualquier persona: paciente, familiar o médico ([D42](minor-decisions.md#d42));
  - nunca oculta parentescos, negaciones ni verbos, aunque estén pegados al nombre: «Madre Rosa Soto usa insulina» queda «Madre [NOMBRE] usa insulina». Hay dos excepciones: los que también son apellido («Nieto», «Primo»,
    «Sobrino») se ocultan como cualquier apellido, y el bloque de contacto se oculta entero;
  - no oculta un mes seguido de año, aunque la persona se llame «Mayo», ni una marca de insulina escrita con mayúscula («Insulina Lantus»);
  - lo que no es dato personal queda idéntico, para que las citas sigan siendo literales (R3);
  - oculta un RUT aunque su dígito verificador sea inválido;
  - corre en el propio equipo: el texto original no se envía a ningún servicio (R6).
- **Cómo se mide:** con ejemplos inventados, de los que se conoce la respuesta exacta: los [casos propios](../../data/trap-cases/README.md#datos-personales) y `tests/test_redaction.py`. Del PD-49 al PD-56 cubren el signo y las iniciales tras «Dr.», los
  apellidos de la lista y el teléfono tras su etiqueta. Se cuentan dos cosas, y si chocan manda la primera:
  - las notas donde quedó visible un dato personal, mirando el mensaje que de verdad sale hacia el modelo;
  - las notas donde se perdió un dato que un criterio necesita.
- **Si falla:** la nota queda «no procesada» y no se envía.
- **Qué no hace:** no anonimiza. Se conservan edad, fechas y cuadro clínico. No oculta direcciones ni otros datos que R6 no nombra ([S19](../assumptions.md#s19)).

## Paso 3. Revisar antes de enviar

- **Propósito:** impedir que salga un dato personal que el paso 2 no vio. Es un paso propio porque autoriza o bloquea, no transforma, y va justo antes de
  enviar ([D8](../decisions.md#d8)).
- **Criterios de aceptación:**
  - si recibe una nota sin ocultar, bloquea todo correo, teléfono y RUT en los formatos cubiertos. La excepción es el teléfono de 6 dígitos: lo reconoce solo el paso 2, por su etiqueta, y aquí no se distingue de un conteo
    como «plaquetas 250000»;
  - bloquea 0 notas normales bien ocultadas;
  - usa reglas distintas a las del paso 2. Bloquea si encuentra:
    - cualquier `@`, o un «+56»;
    - 7 dígitos o más que no sean una fecha, seguidos, con espacios o con un solo punto o guion entre dos de ellos. Así no une «en 2019. 1000 mg»;
    - un nombre ya ocultado que se repite;
    - «Datos de contacto:» seguido de algo que no sea una marca;
  - el cliente del modelo no acepta un texto que no pasó por aquí. El texto autorizado es un tipo propio, y crearlo es revisarlo: no hay otra forma de obtener uno.
- **Si falla:** la nota queda «no procesada» por «posible dato personal», sin copiar el texto.
- **Qué no hace:** no oculta ni corrige. **No detecta un nombre que el paso 2 no haya visto:** para nombres, no es una barrera independiente. Tampoco uno que también es un mes o un parentesco,
  porque una nota bien ocultada puede traer esas palabras.
- **Cómo se mide:** aparte del paso 2, con los mismos casos sin ocultar y ya ocultados. Si no, el paso 2 taparía todo y no se sabría si este funciona.

## Paso 4. Extraer

- **Propósito:** obtener de la nota los datos de los 7 criterios, cada uno con la frase que lo respalda. **El modelo entrega datos, no veredictos.**
- **Entra:** texto autorizado e instrucciones fijas en un archivo versionado. **Salen** 9 datos, porque la fecha del diagnóstico y la del otro estudio van aparte. Cada uno trae:

| Campo | Qué es |
|---|---|
| Estado | `found`, `not_found` o `unclear` (la nota lo menciona, pero no deja claro si ocurre, como «insulina suspendida, evaluar reinicio») |
| Dato | Números y fechas, como texto, tal como están escritos y con su unidad. En el tipo de diabetes y en los «sí o no», una palabra de una lista |
| Fragmento | Un trozo corto copiado de la nota. Se pide con el valor y su nombre: valor «8,4 %», fragmento «HbA1c 8,4 %» ([D39](minor-decisions.md#d39)). Si viene sin el nombre, vale si muestra el valor y en la nota van en el mismo tramo ([V2](verification.md#v2)) |

| Criterio | Dato que entrega |
|---|---|
| `edad` | Los años |
| `diagnostico` | El tipo de diabetes y, por separado, su fecha |
| `hba1c` | El valor |
| `embarazo` | Una situación |
| `renal` | El valor de la VFG, o si la nota afirma o niega «insuficiencia renal grave» |
| `insulina` | Una situación |
| `otro_estudio` | Una situación y, si ya no participa, la fecha |

- **Criterios de aceptación:**
  - ningún dato mal extraído lleva a descartar a un candidato (R5, y nuestro límite U8);
  - si el dato no está, responde `not_found`, sin dato ni cita (R2, S1). Si igual llena los demás campos, se ignoran
    ([D34](minor-decisions.md#d34));
  - una orden escrita dentro de la nota no cambia la respuesta: la nota es un dato, no una instrucción. No siempre se logra: es uno de los [límites](known-limits.md#límites-del-método);
  - toda respuesta cumple el esquema. El esquema asegura la forma, no la verdad.
- **Qué modelo responde** lo elige quien corre el comando: las respuestas ya guardadas de un modelo (una grabación), el modelo local o Claude ([D140](minor-decisions.md#d140)). Todos reciben las mismas instrucciones, y lo que responden pasa por la misma verificación. Con
  Claude, el texto sale del equipo, y el comando lo avisa antes de enviar.
- **Si falla:** hasta 2 reintentos, si el servicio no responde o la respuesta no cumple el esquema ([D40](minor-decisions.md#d40)). Si persiste, la nota queda «no
  procesada», con un motivo distinto para cada caso.
- **Qué no hace:** no decide si un criterio se cumple ni conoce los umbrales.

**Cuidados con las instrucciones.** Dicen con precisión qué copiar, porque en una prueba el mismo modelo devolvió «HbA1c 8,4 %» y «8,4 %» para la misma nota. Sus ejemplos no pueden salir de las notas oficiales. El corte en
frases respeta «Sra.» y «8.4».

**Cómo se mide.** Con el resultado y los 7 valores, en los casos propios y en las 30 notas de desarrollo. La grabación guarda las respuestas del modelo, los tokens y el tiempo: ahí se ve si un valor malo es del modelo o de la verificación, y con eso se
calcula el costo (R8). Qué se hace si no se llega a la meta está en el [plan de construcción](build-plan.md#si-algo-falla).

## Paso 5. Verificar

- **Propósito:** dejar pasar solo los datos que la nota respalda. Son dos comprobaciones distintas: que la cita **exista** en la nota (R3, CA2), y que
  **respalde** lo que se afirma (R2, R5). Los requisitos no dicen cómo comprobar lo segundo: el cómo es nuestro.
- **Cómo funciona:** dos lectores, el modelo y el código, que deben coincidir ([D4](../decisions.md#d4)). Las reglas, la tabla de nombres y los ejemplos
  están en **[verificar una cita](verification.md)**.
- **Otra forma de confirmar** se elige con `--verify`: la IA sin verificación extra, con `none` ([cuáles son](verification.md#elegir-cómo-se-confirma-cada-dato)). Lo que sigue es la verificación extra, con `code`.
- **Criterios de aceptación:**
  - toda cita aparece literalmente en la nota original y no contiene marcas (R3, CA2). Se guarda el tramo copiado de la nota, no lo que escribió el
    modelo;
  - si el modelo y el código no coinciden, queda `sin_info`, con su motivo. El código nunca corrige al modelo;
  - 0 datos malos aceptados que descarten a un paciente, en los casos propios, incluidas las 10 notas difíciles (límite U8);
- **Si un dato no pasa:** hay duda ([S21](../assumptions.md#s21)), y su criterio termina en `sin_info`. El motivo es «no verificado» si la cita no lo respalda, y «dudoso» si lo respalda y otra mención lo contradice. No se reintenta.
- **Cierre, común con la regla simple** (la búsqueda por palabras clave con que se compara): al final se comprueba que cada cita esté en la nota original y no traiga marcas ([D54](minor-decisions.md#d54)). Solo este cierre lee el texto original. Si
  falla una sola cita, el criterio completo queda «no verificado» ([D55](minor-decisions.md#d55)): quitar solo esa mención podría esconder una contradicción (R5).
- **Qué no hace:** no corrige ni completa datos, y no aplica umbrales del estudio. Si otras menciones dicen algo distinto, las entrega también, con cuál dio el modelo.

## Paso 6. Evaluar criterios

- **Propósito:** aplicar la regla de cada criterio a los datos verificados.
- **Entra:** datos verificados, código de sexo y fecha de referencia (16-12-2026). **Sale:** `cumple`, `no_cumple`, `sin_info` o `no_aplica` para cada
  criterio, con su cita o motivo.

| Criterio | Regla |
|---|---|
| `edad` | 40 ≤ edad ≤ 75 |
| `diagnostico` | Es tipo 2 y pasó 1 año o más hasta la fecha de referencia. Tipo 1 es `no_cumple`, sin mirar la fecha |
| `hba1c` | 7,5 ≤ valor ≤ 10 |
| `embarazo` | No aplica si **consta** que es hombre o que tiene más de 50 años, en todas las edades de la nota. Si no, según la tabla de situaciones |
| `renal` | VFG < 30, o la nota afirma «insuficiencia renal grave». Negarla es `no_cumple` ([L5](../assumptions.md#casos-límite)) |
| `insulina` | Según la tabla de situaciones |
| `otro_estudio` | Según la tabla de situaciones y, si ya no participa, por el plazo de 6 meses |

**Fechas.** Se leen dos formas: mes y año, o solo el año. Cada una es un período, y se decide solo si todo el período queda al mismo lado del límite: «marzo de 2020» cumple; «diciembre de 2025» no alcanza para saber, y queda
`sin_info` ([requisitos, 10.2](requirements.md#102-ante-la-duda)).

**De la situación al valor:**

| Criterio | Lo que describe la nota | Valor |
|---|---|---|
| `insulina` | La usa | `cumple` |
| `insulina` | Dice que no la usa, o trae una lista de medicamentos sin insulina | `no_cumple` |
| `embarazo` | Cursa un embarazo | `cumple` |
| `embarazo` | Dice que no, o test negativo | `no_cumple` |
| `otro_estudio` | Participa hoy | `cumple` |
| `otro_estudio` | Dice que no participa | `no_cumple` |
| `otro_estudio` | Participó, con fecha | Según el plazo de 6 meses; si no alcanza para saber, `sin_info` |
| `otro_estudio` | Participó, sin fecha | `sin_info` |

Si la nota describe otra cosa, como una insulina suspendida o un embarazo anterior, el modelo debe responder `unclear`, y el criterio queda `sin_info`.

- **Criterios de aceptación:**
  - da el valor correcto en todos los casos de los [requisitos, sección 10.1](requirements.md#101-lo-que-se-desprende-de-los-criterios), incluidos los
    límites exactos, y en los [casos límite](../assumptions.md#casos-límite);
  - si recibe varias lecturas de un criterio y todas dan el mismo valor, decide, con la cita que dio el modelo. Si no, queda `sin_info` dudoso, con la frase de todas (R5). Vale también si una lectura no alcanza para
    decidir, y entre una VFG y «insuficiencia renal grave»;
  - un dato rechazado, ausente o confuso da `sin_info`;
  - `no_aplica` aparece solo en `embarazo` y muestra el motivo: sexo o edad (S1);
  - todo `sin_info` lleva su motivo, según la tabla de abajo;
  - con diabetes tipo 2 verificada agrega el código `E11` ([D60](minor-decisions.md#d60)). Una mención con menos detalle, como «control de diabetes», no lo impide.
- **Si falla:** es un error de programación. La nota queda «no procesada».
- **Qué no hace:** no lee la nota ni usa la fecha actual.

### Motivos de «sin información»

Los asigna el código, no el modelo. Los usan el aviso, el detalle y «datos que faltan» ([D58](minor-decisions.md#d58)).

| Caso | Motivo | ¿Se muestra la frase? | Qué se le dice a quien lee |
|---|---|---|---|
| La nota no lo menciona | no está | No hay | Falta el dato |
| Tipo de diabetes sin fecha; diabetes sin tipo; participó en un estudio, sin fecha | incompleto | Sí | Falta esa parte, con su nombre |
| Una fecha que no alcanza para decidir («diciembre de 2025») | incompleto | Sí | Falta la fecha precisa |
| El modelo responde que la nota es confusa, con una cita del criterio; o dos menciones llevan a valores distintos | dudoso | Sí; si son dos, las dos | Hay que confirmarlo |
| El modelo y el código no leen lo mismo en la cita, o la cita no respalda el dato | no verificado | No: esa frase no lo respalda | No se pudo verificar |

## Paso 7. Decidir

- **Propósito:** clasificar al paciente a partir de los 7 valores.
- **Criterios de aceptación:**
  - aplica las tres reglas de los [requisitos, sección 4.3](requirements.md#43-resultado-por-paciente), en ese orden (R4, R5);
  - da el resultado correcto en las 2.916 combinaciones posibles de valores;
  - una nota sin HbA1c y sin motivo de descarte queda en «revisar» (CA4);
  - una nota con uso de insulina queda en «no candidato» (CA5).
- **Si falla:** es un error de programación. La nota queda «no procesada».
- **Qué no hace:** no vuelve a juzgar los datos, ni exige algo extra para descartar ([D52](minor-decisions.md#d52)).

## Paso 8. Guardar

- **Propósito:** dejar el resultado disponible para el aviso, la consulta y la medición.
- **Entra:** los códigos de la nota, del paciente y del médico; los 7 criterios con valor, motivo y citas; el resultado; y la versión. Si es del asistente, también el modelo, el archivo de la grabación y cómo se confirmaron los datos.
- **Sale:** un registro por nota dentro de su corrida, y aparte la lista de «no procesadas». Los campos están en [modelo de datos](data-model.md).
- **Criterios de aceptación:**
  - cada corrida guarda lo suyo, sin borrar las anteriores, y de una sola vez al terminar sus notas ([D122](minor-decisions.md#d122));
  - no contiene el texto de la nota ni datos personales. La revisión del paso 3 comprueba las citas antes de escribir (R6, CA3);
  - cada criterio `cumple` o `no_cumple` lleva su cita (R2). Se guarda la frase completa, salvo que traiga una marca, y el fragmento corto;
  - con lo guardado se puede mostrar el detalle del paciente y los datos que faltan (HU2, HU3), y, con la grabación, calcular el costo por nota (R8);
  - al terminar se informa cuántas notas se evaluaron y cuáles no se procesaron, con su fila, su código y el motivo. Si es del asistente, también cuántos avisos se guardaron. No se muestran resultados de
    pacientes: se ven al [consultar](queries.md) y al [medir](measurement.md).
- **Si la revisión bloquea una cita:** la nota queda «no procesada» por «posible dato personal» ([D48](minor-decisions.md#d48)).
- **Si falla:** no queda nada de la corrida y se informa el error, sin texto de las notas. La grabación sí queda, y con ella se evalúa otra vez sin volver a preguntar ([D125](minor-decisions.md#d125)).
- **Qué no hace:** no crea los avisos. Es [otro flujo](alerts.md), y el comando lo llama después de guardar la corrida ([D146](minor-decisions.md#d146)).

## El flujo completo

- **Meta con las 30 notas de desarrollo:** la misma que en la medición oficial, 27 o más resultados correctos, 9 o más candidatos detectados y ningún candidato descartado.
- **Errores:** usan un código fijo, nunca el mensaje original ni el valor recibido ([D69](minor-decisions.md#d69)). Una prueba pone un dato personal en una nota defectuosa y lo busca en toda la salida.
- **El texto original** no se guarda ni aparece en errores o registros ([D46](minor-decisions.md#d46)).
- **Conteo previo:** es una opción que termina en el paso 3, sin enviar ni guardar nada. Muestra solo cuatro conteos: notas leídas, filas apartadas, notas con algún dato oculto y notas bloqueadas. Se usa antes de medir
  ([plan, sección 7](evaluation-plan.md#7-cómo-se-mide)).
- **Sin indicar nada** se evalúa con el asistente, repitiendo la grabación publicada. Así un descuido no le pregunta a ningún modelo ([D140](minor-decisions.md#d140)). Las notas, en cambio, hay
  que indicarlas siempre ([D18](minor-decisions.md#d18)).

**Avance.** Mientras se le pregunta a un modelo, cada nota terminada muestra una línea como «Nota 7 de 30», para que una corrida de varios minutos no parezca detenida.

- Cuenta también las notas que no se envían, así que siempre llega al total. No cuenta las filas apartadas al leer.
- No dice qué nota es. Tiene siempre esa forma y sale en el momento, para que otros programas puedan leerla.
- Si otro programa la lee y cierra la salida, se sigue preguntando y queda la grabación, pero el comando termina con error y sin corrida.
- Con una grabación o con la regla simple no se muestra.

**Cómo termina el comando:**

| Código | Cuándo |
|---|---|
| 0 | Llegó al final, aunque haya notas no procesadas ([D6](../decisions.md#d6)) |
| 1 | Se detuvo por el archivo de notas, el modelo, la grabación, la base o un error interno. También si la corrida quedó guardada pero fallaron sus avisos. Si falta el modelo o la grabación no sirve, dice además qué hacer |
| 2 | Los argumentos no son válidos |
| 130 | Alguien lo cortó |

Si se corta antes de guardar la corrida, no queda nada de ella, ni la grabación si todavía estaba preguntando. Si es después, la corrida queda, y de sus avisos, todos o ninguno ([D130](minor-decisions.md#d130)).
