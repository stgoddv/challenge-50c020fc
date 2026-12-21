# Verificar una cita

Detalle del paso 5 de [evaluar una nota](evaluate-notes.md). La decisión y sus alternativas están en [D4](../decisions.md#d4), y la evidencia, en la
[investigación](../research/quote-verification.md).

**El problema.** Que una cita exista no prueba nada: «glicemia 121 mg/dL» está en la nota y no respalda una HbA1c de 121.

**La idea.** Dos lectores: el modelo entiende la frase, y el código la lee de una forma mucho más básica. El dato se acepta solo si los dos leen lo mismo en la cita. Si no, hay duda, y R5 dice qué
hacer: «Ante la duda se prefiere «revisar»».

- El código no corrige al modelo, aunque tenga con qué: su lectura también puede fallar.
- **Las redacciones raras no tienen una regla propia.** En «suspendió insulina», el código solo ve que la nota nombra la insulina sin un «no», y el modelo entiende que ya no la usa. No coinciden: «revisar».
- Cada regla sale de una frase de los requisitos. Las que se pensaron y las notas todavía no piden están en
  [posibles reglas](possible-rules.md#posibles-reglas-si-aparecen-casos).

Esto es lo que se hace por defecto. Quien evalúa puede [elegir otra forma](#elegir-cómo-se-confirma-cada-dato).

## Cuándo hay duda

Los requisitos no la definen. Es un supuesto nuestro ([S21](../assumptions.md#s21)), con tres casos:

1. **La cita no respalda la respuesta.** No está en la nota, no muestra el dato, su tramo no nombra el criterio, o el código lee ahí otro valor.
2. **No se reconoce lo que dice la frase.** El modelo responde que es confusa, o el número o la fecha vienen en una forma que el código no sabe leer, o
   hay más de una edad o de una fecha en el mismo tramo y no se sabe cuál es. En los exámenes vale el número que sigue al nombre (V2).
3. **La nota se contradice.** Otra mención del mismo criterio lleva a un valor distinto.

En los tres, el criterio queda `sin_info`. Se miran en ese orden: si la cita no respalda el dato, queda «no verificado», aunque la nota además se contradiga.

## Las reglas

| # | Regla | De dónde sale |
|---|---|---|
| <a id="v1"></a>V1 | **La cita es literal.** El código busca en la nota el fragmento que copió el modelo. Se guarda el texto de la nota, no el que escribió el modelo | R3: «Toda cita debe aparecer literalmente en la nota» |
| <a id="v2"></a>V2 | **El dato va con el nombre de su criterio,** en el mismo tramo: sin una coma, un punto, un punto y coma ni un salto de línea entre ambos | R2: la frase «que lo respalda». Dónde se corta el tramo es criterio nuestro ([D57](minor-decisions.md#d57)) |
| <a id="v3"></a>V3 | **La fecha del diagnóstico es la que va con la diabetes,** y la de otro estudio, la que va con la participación. Es V2 para las fechas | R1: «diagnóstico hace 1 año o más» y «participación en otro estudio en los últimos 6 meses» |
| <a id="v4"></a>V4 | **Un «no» o un «sin» antes del nombre, o un «negativo» o «negativa» después, niega la mención,** si va en el mismo tramo. Vale para embarazo, insulina, otro estudio e «insuficiencia renal grave»; en el diagnóstico no se lee. Sin ellos, la mención se lee como que ocurre | Criterios: «No usa insulina», «sin insulina», «No participa en otros estudios clínicos». «Negativo» sale de las notas sin etiqueta: «Test de embarazo negativo». «Negativa» es la misma palabra: «Prueba de embarazo negativa» |
| <a id="v5"></a>V5 | **Una lista de medicamentos sin insulina respalda que no la usa.** Es la frase completa que empieza con «Medicamentos:» y trae algo después | Criterios: «una lista de medicamentos con o sin insulina» |
| <a id="v6"></a>V6 | **Todas las menciones del criterio llevan al mismo valor.** El código busca cada lugar de la nota donde está el nombre del criterio, y lo lee con V2 a V4 | R5: «Ante la duda se prefiere «revisar»» |

- **V1.** Al comparar se toleran solo diferencias que no cambian lo escrito: espacios, tipo de comillas y forma Unicode de una misma letra ([D113](minor-decisions.md#d113)). Se busca como palabras completas: «8,4» no está en «18,4». La cita es el fragmento solo si
  está dentro de la frase del dato y trae enteros el dato y la palabra que lo niega. Si no, como «usa insulina» sacado de «No usa insulina», «4 %» de «HbA1c 8,4 %» o dos frases juntas, la cita pasa a ser la frase del dato. Si el modelo dice que es confusa, la cita es el tramo entero donde está el nombre del criterio: una
  parte puede decir lo contrario, como «usar insulina» de «Niega usar insulina». Una duda sobre una fecha muestra solo el fragmento. Si la cita trae una marca como `[NOMBRE]`, no queda cita que mostrar y el criterio queda
  `sin_info` ([D55](minor-decisions.md#d55)). Si una cita está dentro de otra del mismo dato, se muestra solo la más larga.
- **V2.** El fragmento debe tocar el dato: el número, la fecha, el tipo de diabetes o, en los «sí o no», el nombre del criterio. En «HbA1c 8,4 % en ayunas», «en ayunas» no respalda nada. El nombre, en cambio, se exige en el tramo de la nota,
  porque el modelo suele copiar «61 años» o «junio de 2015» solos. La coma o el punto de un decimal no separan: «8,4» y «8.4» son el mismo número. En los exámenes, el número va justo después del nombre, con «estimada» o dos puntos como lo único en medio («VFG
  estimada 72 mL/min»), y su unidad es la del criterio o no trae («hemoglobina glicosilada 8,4»). Así, «HbA1c previa 11,2 %» y «VFG > 60» no se reconocen.
- **V4.** El código lee el «no» en la nota, aunque el fragmento del modelo lo haya dejado fuera.
- **V5.** La lista vale solo si el modelo se apoya en ella. Una lista sin insulina no contradice un uso escrito aparte: «Usa insulina NPH. Medicamentos: metformina 850 mg» excluye (CA5). Al revés sí: si el modelo cita la lista, ese uso la
  contradice.
- **V6.** No contradice una mención que no trae el dato («se solicita HbA1c»), ni una que repite a otra con menos detalle («control de diabetes tipo 2», si otra trae el tipo y la fecha). El tipo y la fecha pueden venir de frases distintas, y la
  fecha se compara también con la de la frase del tipo. El paso 5 no conoce los umbrales, así que no sabe si dos números llevan al mismo valor. Entrega la mención que dio el modelo y las que dicen algo distinto, y el paso 6 las compara
  ([D118](minor-decisions.md#d118)).

## Elegir cómo se confirma cada dato

Se elige al evaluar, con `--verify`, y solo vale con el asistente ([D152](minor-decisions.md#d152)).

| Valor | Qué dato se acepta | Avisos |
|---|---|---|
| `code`, por defecto | El que el código también lee: las reglas V1 a V6 | Sí |
| `second-round` | Los de `code` y, si el código no reconoció la frase, el que el modelo repite ante una segunda pregunta | Sí |
| `none` | Lo que dijo el modelo, si su cita está literal en la nota y el número o la fecha está en esa cita. Una glicemia tomada por HbA1c pasa | No: sirve solo para comparar |

En las tres toda cita es literal (R3), y las tres evalúan y deciden igual. Qué dio cada una, cuánto cuesta y cuál conviene está en los [resultados](../../reports/README.md#qué-estrategia-elegir).

### La segunda ronda

**El problema que resuelve.** «DM2 diagnosticada en 2018» es clara, pero el código no conoce «DM2», y con `code` queda en «revisar». Agregar palabras a la tabla no termina nunca.

1. **Cuándo se pregunta.** Si el criterio quedó «no verificado», el modelo respondió `found` con una cita literal y un valor que se sabe leer, y ninguna mención que lee el código dice otra cosa. Una mención de diabetes sin tipo o sin fecha no
   dice otra cosa.
2. **Qué se pregunta.** Un solo criterio, con el mismo texto ya autorizado. No se le dice que ya respondió, ni qué. Las preguntas están en `assistant/second-questions.toml`, y la respuesta tiene la misma forma que la primera.
3. **Cuándo se acepta.** Los dos valores son iguales, ya convertidos, y las dos citas están en la nota. «2018» y «marzo de 2018» no son iguales. En la HbA1c y la VFG, las dos citas nombran el examen (CA4), con un nombre de la tabla de abajo. Basta que
   una palabra empiece con él: «VFGe». Se muestra la cita de la primera respuesta. Además, la cita tiene que poder respaldar el dato:
   - **un límite o un número negado no es un resultado** ([D5](../decisions.md#d5)): «VFG < 30», «VFG por debajo de 30», «VFG no llega a 30». Se mira el tramo de la nota donde están el examen y su número, aunque la cita lo haya dejado fuera;
   - **el número es del examen que nombra:** si entre los dos hay una coma, un punto, un punto y coma o un salto de línea, y después una letra, es de otra cosa: «HbA1c pendiente; glicemia 8,4 mmol/L». «La VFG, 52 mL/min» sí vale;
   - **la edad** trae «año» o «años», y **un «sí o no»** (embarazo, insulina, otro estudio), al menos dos palabras. El tipo de diabetes no lo exige: «DM2» es una sola.
4. **No cambia lo que descarta.** Un dato no se usa si con él algún criterio pasa a descartar al paciente (R5), ni si deja de hacerlo: una edad que solo leyó el modelo no anula un embarazo que el código sí leyó. Si nadie leyó un embarazo, una edad aceptada sí
   sirve para «embarazo no aplica».
5. **Si falla,** el criterio queda como con `code`. La nota nunca deja de procesarse por eso. Son los mismos reintentos que la primera vez ([D40](minor-decisions.md#d40)).

**Si el código lee otra cosa, no se pregunta, aunque lea mal.** «Nunca ha necesitado insulina» nombra la insulina con una negación que el código no conoce: lee un uso, y queda en «revisar». Es a propósito: el código no reconoce la frase, pero sí que se
nombra la insulina, y CA5 pide no dejarla pasar.

Los porqués de estos límites están en [D153](minor-decisions.md#d153).

## Nombres de cada criterio

Una sola tabla, para verificar y para instruir al modelo ([D49](minor-decisions.md#d49)). Cada nombre está en los criterios del estudio o en las notas sin etiqueta, salvo «insulinoterapia», que salió de un caso propio ([D150](minor-decisions.md#d150)).

| Criterio | Nombres | Dato que lo acompaña |
|---|---|---|
| `edad` | paciente | Un número antes de «años»: «Paciente mujer de 58 años» |
| `diagnostico` | diabetes | «tipo 1» o «tipo 2», y una fecha con mes y año, o solo el año |
| `hba1c` | HbA1c, hemoglobina glicosilada | Un número, en % o sin unidad |
| `embarazo` | embarazo | Si ocurre: «Cursa embarazo de 12 semanas», «Test de embarazo negativo» |
| `renal` | VFG, velocidad de filtración glomerular | Un número, en mL/min o sin unidad |
| `renal` | insuficiencia renal grave | Si ocurre. Son las palabras del criterio ([S7](../assumptions.md#s7)) |
| `insulina` | insulina, insulinoterapia | Si la usa |
| `otro_estudio` | «participa» o «participó», con «estudio» o «estudios» en el mismo tramo | Si participa hoy, o la fecha que trae: «No participa en otros estudios clínicos», «Participa actualmente en el estudio ABC-123», «Participó en un estudio que terminó en enero de 2025» |

Se comparan sin mirar mayúsculas ni tildes, y como palabras completas: «prediabetes» no es «diabetes».

## Ejemplos que fijan el comportamiento

Cada uno es una prueba, con la respuesta del modelo escrita a mano. Son frases inventadas: muestran que las reglas hacen lo que dicen, no cuánto acierta el asistente.

| # | Texto | Responde el modelo | Qué pasa | Resultado |
|---|---|---|---|---|
| 1 | «Exámenes recientes: HbA1c 8,4 %, colesterol LDL 110 mg/dL» | 8,4 | El número sigue a «HbA1c» (V2) | Aceptado |
| 2 | «Función renal: creatinina 0,9 mg/dL, VFG estimada 72 mL/min» | VFG 0,9 | Una coma separa 0,9 de «VFG» (V2) | `sin_info` |
| 3 | «Glicemia en ayunas 121 mg/dL» | HbA1c 121 | El tramo de la cita no nombra la HbA1c (V2) | `sin_info` |
| 4 | «Diabetes mellitus tipo 2 diagnosticada en marzo de 2026, hipertensión arterial» | Marzo de 2026 | La fecha va con la diabetes (V3) | Aceptado: no cumple el plazo |
| 5 | «Hipertensión diagnosticada en octubre de 2026, diabetes mellitus tipo 2» | Octubre de 2026 | Una coma separa la fecha de la diabetes (V3) | `sin_info` |
| 6 | «No usa insulina» | No la usa, con el fragmento «usa insulina» | El código lee el «no» en la nota (V4), y la cita pasa a ser la frase completa (V1) | Aceptado |
| 7 | «Test de embarazo negativo» | No hay embarazo | «Negativo» va después del nombre (V4) | Aceptado |
| 8 | «Medicamentos: metformina 850 mg, insulina NPH 10 UI en la mañana» | La usa | El código lee la mención sin un «no» (V4) | Aceptado: excluye (CA5) |
| 9 | «Medicamentos: metformina 850 mg, losartán 50 mg» | No la usa, por la lista | La lista no trae insulina (V5) | Aceptado |
| 10 | «No usa insulina. Medicamentos: metformina 850 mg, insulina NPH 10 UI» | No la usa | Dos menciones con valores distintos (V6) | `sin_info` |
| 11 | «HbA1c 11,2 % en marzo. HbA1c 8,9 % en noviembre» | 8,9 | Llevan a valores distintos (V6) | `sin_info` |
| 12 | «Usa insulina NPH, su hija la administra» | La usa | Los dos leen lo mismo | Aceptado: excluye (CA5) |
| 13 | «Insuficiencia renal grave», sin VFG | La tiene | Son las palabras del criterio | Aceptado: excluye |
| 14 | «Suspendió insulina en marzo» | No la usa | El código lee una mención sin un «no»: no coinciden | `sin_info` |
| 15 | «Se evaluará iniciar insulina» | No la usa | Igual que el 14 | `sin_info` |
| 16 | «Su madre usa insulina» | Que es confuso, o que el paciente no la usa | Igual que el 14 | `sin_info` |
| 17 | «En diálisis», sin VFG | Insuficiencia grave | El tramo de la cita no trae un nombre del criterio (V2) | `sin_info` |
| 18 | «DM2 diagnosticada en 2018» | Tipo 2, 2018 | «DM2» no está en la tabla de nombres (V2) | `sin_info` |

Del 14 al 18 no hay una regla para cada uno: caen en la duda. Cubren el opcional de probar con «notas ambiguas, abreviadas o con negaciones».

## Qué queda abierto

| Límite | Ejemplo | Qué pasa |
|---|---|---|
| **Un descarte falso,** si los dos lectores se equivocan igual | «Su madre usa insulina», y el modelo responde que la usa el paciente | El código lee lo mismo, y se descarta. La defensa es el modelo, y por eso se prueba con casos propios |
| **Lo mismo, con una negación que el código no lee** | «No tiene diabetes tipo 1», y el modelo responde tipo 1; «Insulina: no», y responde que la usa | Igual: **puede descartar**. En el diagnóstico, solo si la nota no dice también «diabetes tipo 2»: ahí se contradicen y va a «revisar» |
| **Lo mismo, en los exámenes** | Un rango («HbA1c 7,2 - 7,8 %», del que se lee solo el primer número), una meta («HbA1c 7,0 % como meta»), otra unidad escrita sin «/» («HbA1c 66 mmol») o un riesgo («Riesgo de insuficiencia renal grave») | Igual: el código lee el número o las palabras junto a su nombre, y **puede descartar** |
| **Un diagnóstico claro en «revisar»** | «Diabetes tipo 2, diagnosticada en 2015»: la coma separa la fecha | No se pierde a nadie, pero se revisa un caso de más |
| **Una respuesta correcta en «revisar»** | «Diabetes tipo 2 diagnosticada en 2015. Control de diabetes en marzo de 2026»: la fecha del control se lee como otra fecha de la diabetes (V6) | Igual |
| **Un uso claro de insulina en «revisar»** | «Sin hipoglicemias con insulina NPH»: el código lee el «sin» como que no la usa | No se pierde a nadie, pero incumple CA5 |
| **Un candidato falso** | «Medicamentos: metformina, Lantus 10 UI», si el modelo no reconoce la marca: el código tampoco ([T4](known-limits.md#t4)) | Un aviso de más. El médico ve la lista en el [detalle](queries.md#vista-2-detalle-de-un-paciente): en el aviso casi nunca [cabe](alerts.md#que-siempre-quepa) |
| **Lo mismo, con una lista que no nombra nada** | «Medicamentos: sin cambios», y el modelo responde que no la usa | Igual |
| **Lo mismo, con una participación escrita de otra forma** | «Ha participado en un estudio hasta agosto de 2026. No participa en otros estudios», y el modelo cita solo la segunda | Igual: el código no ve la primera, y no hay contradicción |

Con `second-round` se agregan otros, y todos pueden dar **un candidato falso, nunca un descarte.** Están en los [límites](known-limits.md#límites-del-método).

Ninguno aparece en las 30 notas sin etiqueta.
