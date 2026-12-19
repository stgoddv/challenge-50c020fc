# Comprobar que una cita respalda el dato extraído

Investigación del 2026-12-18. Revisión de publicaciones, más un boceto propio de reglas sobre frases inventadas. No se ejecutó ningún modelo.
Cómo se obtiene la cita está en [extraction-with-quotes.md](extraction-with-quotes.md).

## Pregunta

Si la cita existe en la nota, ¿qué errores quedan sin ver, y qué puede comprobar el código sin rechazar demasiados datos correctos?

## Respuesta corta

Comprobar que la cita existe detecta pocos errores: la mayoría usa texto real que no respalda el dato, o afirma un «no» que otra parte de la nota
contradice. Las listas de patrones funcionan con las frases previstas y fallan con las nuevas; exigir que se reconozca cada palabra corrige eso, pero
rechaza muchos datos buenos. Por eso el código lee la nota por su cuenta y el dato se acepta solo si coincide con el del modelo. Una segunda
lectura con otro modelo, a ciegas, queda para cuando las pruebas muestren que no basta.

## Qué encontramos

### Dónde están los errores

En [VERGE (2026)](https://arxiv.org/abs/2609.04366), con notas clínicas reales en inglés y un modelo de 8 mil millones de parámetros, el verificador
mandó a corregir 367 datos. Las categorías se superponen:

| Motivo | Proporción |
|---|---|
| Texto real mal usado | 60,5 % |
| Un «no» con evidencia contraria en la misma nota | 51,5 % (189 de 367) |
| Cita que calza débilmente | 12,5 % |
| Texto sin base en la nota | 2,2 % |

Con números hay un riesgo propio: en 126.002 extracciones financieras con campos numéricos, el 10,1 % traía una cifra que no estaba ni en la cita ni en el
documento, muchas por cálculos del modelo ([gTrex, 2026](https://arxiv.org/abs/2612.09958), otro dominio). Por eso aquí el modelo copia y no calcula
([D5](../decisions.md#d5)).

En [Johns Hopkins (2026)](https://arxiv.org/abs/2609.15964), un modelo acompañó el 98,0 % de sus afirmaciones con cita literal, pero solo el 37,1 % quedó
respaldado por completo; los mejores rondaron 75 %. Son respuestas sobre guías clínicas, más complejas que un dato por cita. Pedir que la cita respalde
cada punto subió el respaldo 11,3 puntos en promedio.

### La similitud de texto no distingue un «no»

[gTrex (2026)](https://arxiv.org/abs/2612.09958) introdujo 1.403 cambios que alteran el sentido (cifras, un «no» agregado o quitado), y 1.402 conservaron una
similitud de 0,90 o más. LangExtract 1.7.0, con su ajuste de fábrica, dio por localizadas las 1.403 citas alteradas. Los autores compiten con su propia
herramienta. En nuestra prueba, «no ha participado…» frente a «ha participado…» da 0,97, y «8,4 %» frente a «9,4 %», 0,91.

### Las reglas no generalizan

Boceto propio sobre uso de insulina, con frases inventadas:

| Frases | Patrones: malas aceptadas | Patrones: buenas rechazadas | Vocabulario cerrado: malas aceptadas | Vocabulario cerrado: buenas rechazadas |
|---|---|---|---|---|
| Conocidas al escribir las reglas (47) | 0 de 26 | 2 de 21 | 0 de 26 | 3 de 21 |
| Escritas después, muchas como trampa (44) | **23 de 25** | 5 de 19 | 2 de 25 | **11 de 19** |

- Con patrones pasaron «Su pareja usa insulina», «Antes recibía insulina glargina 20 UI» y «Desconoce si usa insulina».
- Con vocabulario cerrado quedaron dos negaciones parciales: «No usa insulina rápida, solo basal» y «No usa insulina en ayuno». Los rechazos vinieron
  sobre todo de palabras comunes ausentes: «nocturna», «sitagliptina», «gliclazida».
- No son tasas esperables en notas reales: las trampas están muy sobrerrepresentadas, y un mismo autor escribió reglas y frases.

### Las herramientas de negación en español

| Opción | Evidencia | Por qué no se usa |
|---|---|---|
| [NegEx-MES](https://github.com/PlanTL-GOB-ES/NegEx-MES) | Java, MIT, sin cambios desde 2019. Con su lógica reescrita y sus listas acertó 4 de 13 frases nuestras | Solo detecta negación. Falla en «suspendió insulina», «no ha dejado la insulina» y «madre diabética usuaria de insulina» |
| NegEx adaptado | F1 de 0,92 en 1.000 oraciones de radiología ([Cotik, 2016](https://aclanthology.org/W16-2921/)); precisión 0,87 y cobertura 0,49 en otra adaptación ([Stricker, 2015](https://staff.dc.uba.ar/vcotik/docs/papers/NegatedFindingsDetectionIJCAISWS.pdf)) | Varía mucho. En inglés, sin ajustar, fue de 62,3 a 95,3 de F1 según el corpus ([Wu, 2014](https://pmc.ncbi.nlm.nih.gov/articles/PMC4231086/)) |
| ConText, en [medspaCy](https://github.com/medspacy/medspacy) | Agrega hipotético, histórico y otra persona | Su archivo de reglas en español está vacío: hay que escribirlas igual. Se toma la idea, no la biblioteca |
| Modelos entrenados con [NUBes](https://github.com/Vicomtech/NUBes-negation-uncertainty-biomedical-corpus) | F1 de 0,95 en marcas de negación y 0,92 en su alcance; en duda, 0,84 y 0,80 ([Solarte-Pabón, 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC9044225/)) | Marcan expresiones, no responden «¿usa insulina hoy?». Agregan PyTorch y varios modelos |
| [MEDSPANER](https://huggingface.co/medspaner/roberta-es-clinical-trials-neg-spec-ner) | F1 de 0,833 en lo negado y 0,713 en lo dudoso; [otro modelo](https://huggingface.co/medspaner/roberta-es-clinical-trials-attributes-ner), 0,629 en futuro, 0,703 en antecedente y 0,808 en familiar, con solo 20 casos. Cifras de sus autores | Licencia CC BY-NC 4.0, sin uso comercial, y las mismas dependencias |
| Inferencia textual (NLI) | Con negaciones trampa en español, mBERT y BETO bajan a 52 % y 51,2 %; elegir siempre la clase más común da 41,5 % ([InferES, 2022](https://arxiv.org/abs/2210.03068)) | Falla justo en la negación. No encontramos pruebas en notas clínicas en español |

### Un modelo que verifica a otro

- **Ayuda.** En VERGE la precisión subió de 0,764 a 0,849 con la misma cobertura (0,705 y 0,702).
- **También daña aciertos.** Sumamos en su tabla III 98 cambios correctos y 35 que arruinaron un dato bueno, cerca de 1 de cada 4. La suma no calza con los
  80 cambios de su tabla IV: es un orden de magnitud.
- **Un juez puede ser permisivo.** GPT-4o reconoció el 96,1 % de los hechos respaldados, pero detectó solo el 64,7 % de los no respaldados
  ([FactEHR, 2025](https://arxiv.org/abs/2412.12422)). [SourceCheckup (2025)](https://pmc.ncbi.nlm.nih.gov/articles/PMC12003634/) halló 88,7 % de acuerdo entre su
  juez y médicos. No se contradicen: un acuerdo alto puede ocultar los errores que deja pasar.
- **Conviene preguntar a ciegas.** Responder la pregunta de control sin ver la respuesta original superó a hacerlo viéndola: 63,7 contra 60,8 en exactitud
  de hechos, fuera del ámbito clínico ([CoVe, 2023](https://arxiv.org/abs/2309.11495)).
- **Volver a preguntarle al mismo modelo no sirve de control.** Sin ayuda externa, GPT-4 pasó de 95,5 % a 91,5 % y 89,0 % tras corregirse dos veces, en problemas de
  matemática ([Huang, 2023](https://arxiv.org/abs/2310.01798)), y los modelos tienden a favorecer sus propias respuestas
  ([Panickssery, 2024](https://arxiv.org/abs/2404.13076), leído en resumen). Si se suma un segundo modelo, conviene que sea de otra familia.
- **Cambiar de modelo ayuda solo en parte.** Cuando dos se equivocan, coinciden en el mismo error cerca del 60 % de las veces, en un banco de preguntas
  ([Kim, 2025](https://arxiv.org/abs/2506.07962)).
- **La vigencia es difícil también para modelos grandes.** Clasificar medicamentos en activos, suspendidos o ninguno: F1 de 78,1 % con GPT-4o sin ejemplos,
  en inglés ([Shao, 2025](https://arxiv.org/abs/2506.11137)).
- **Reintentar no es neutro.** En VERGE, 16,1 % de los casos seguía oscilando tras cinco rondas, y repetir hasta agradar a un juez puede subir su nota sin mejorar
  la calidad ([Pan, 2024](https://arxiv.org/abs/2407.04549), ensayos escritos).

## Qué decidimos

La regla vigente es la de los dos lectores ([D4](../decisions.md#d4)), y su detalle está en [verification.md](../design/verification.md). Cambió respecto
de lo que recomendaba la investigación:

| Tema | Recomendaba la investigación | Se decidió | Por qué |
|---|---|---|---|
| Frases de sí o no | Aceptar solo frases reconocidas por completo | Dos lectores que deben coincidir. El código usa nombres por criterio y señales con dirección, y revisa todas las menciones de la nota | Rechazar 11 de 19 datos buenos no permite llegar a la meta. La frase completa tampoco servía: «usa insulina NPH, niega hipoglicemias» se rechazaba por un «niega» ajeno |
| Contradicción | Menciones contrarias en la nota | Otra mención del paciente que lleva a un valor distinto del criterio. Nada más cuenta | Sin definición cerrada, casi todo pasa o casi todo se rechaza |
| Lista sin insulina | Lista completa, actual, cerrada y sin palabras desconocidas | Vale si trae un encabezado de lista o un medicamento conocido, si va completa hasta el punto y si el código no encuentra en toda la nota una mención de insulina que la contradiga | El mínimo no exige reconocer cada palabra. Queda abierto que una marca ausente de la lista dé un candidato falso |
| Vara para descartar | Más exigente que para aceptar un dato | La misma para todos ([D52](../design/minor-decisions.md#d52)) | La duda ya termina en «revisar». Exigir más puede mandar descartes claros a «revisar» |
| Segunda lectura con otro modelo | Como segunda fase, si se rechaza más del 10 % de los datos correctos | Solo si las pruebas la piden: un descarte falso que las reglas no resuelven, o demasiados datos buenos rechazados | Con 7 datos por nota, un 10 % ya afectaría a cerca de la mitad de las notas. La meta es por nota: máximo 1 cambia de resultado |
| Reintento | Uno, por fallas de forma de la cita | Ninguno por la verificación. Solo se reintenta si el servicio no responde o la respuesta no cumple el esquema | Con número de frase la cita existe; si no respalda, reintentar invita a ajustarla |
| «Hace N años» | Calcularlo solo si hay fecha de la nota | Se lee como «pasaron N o más», porque la nota es anterior a la fecha de referencia y desde entonces solo pasó más tiempo ([S9](../assumptions.md#s9), [D5](../decisions.md#d5)) | Permite decidir casos claros sin inventar un mes |

Se mantuvo: mostrar siempre el tramo copiado de la nota y nunca el texto del modelo; comparar textos exactos y no similitud; que el verificador acepte o rechace, pero no
corrija ni conozca los umbrales; no convertir unidades; y que la segunda lectura, si llega, sea a ciegas.

## Qué tan firme es

- **Bien respaldado:** que una cita literal no prueba respaldo, que la similitud no detecta un «no» y que un juez puede ser permisivo.
- **Medido en otro contexto:** VERGE, FactEHR y Shao usan notas en inglés; gTrex, textos no clínicos; CoVe y Kim, preguntas generales.
- **Boceto propio:** explica por qué fallan las reglas. No evalúa el sistema ni estima tasas.
- **Juicio nuestro, sin evidencia publicada:** la regla de los dos lectores y los tamaños de sus ventanas. Se ajustan con los casos propios.
- **Límite que no desaparece:** un error pasa si el modelo se equivoca y el código no conoce esa redacción. Cero errores en 60 casos malos solo permite afirmar
  «hasta 4,9 %» (95 % de confianza); en 100, «hasta 3,0 %», y eso si fueran representativos.
- **Sin confirmar:** cualquiera de estas opciones en notas chilenas; NLI clínico en español; NegEx-MES original (se usó una reescritura de su lógica); el listado
  completo de insulinas registradas en Chile; y la revisión por pares de VERGE, gTrex y las demás publicaciones de 2026, salvo la de Johns Hopkins (ML4H 2026).

## Detalle para construir

### Diferencias de texto

Lo que encontró la investigación al comparar una cita con la nota. Sirve para entender un rechazo. Qué se tolera está decidido en [D113](../design/minor-decisions.md#d113).

| Diferencia | ¿Inocua? |
|---|---|
| Forma Unicode (é en uno o dos códigos) | Sí. La comparación directa falla: comparar ambos textos en NFC |
| Espacios repetidos, salto de línea, espacio duro | Sí |
| Comillas y guiones tipográficos | Sí, salvo un guion que sea signo menos o rango |
| Mayúsculas | Casi siempre. Cambian unidades, como mW y MW |
| Tildes | No. «participó» y «participo», «usó» y «uso» cambian tiempo o persona |
| Coma o punto decimal | No para la cita. Al leer el número, ambos valen |
| Puntos suspensivos que unen trozos | No. Lo omitido puede cambiar el sentido |
| Cualquier letra, cifra o palabra distinta | No |

- No usar NFKC: convierte «10²» en «102» y «7½» en «71⁄2». [Unicode](https://www.unicode.org/reports/tr15/) advierte que no se aplique a ciegas.
- **Cita recortada, el caso más peligroso:** «usa insulina» es literal dentro de «No usa insulina», y «8,4» dentro de «18,4». Exigir bordes de palabra y de número, y
  revisar la frase completa que contiene la cita.
- **Cita repetida:** evaluar todas las apariciones. Si difieren, queda como dudosa.
- **Cita corta:** no fijar un mínimo de letras, «58 años» es válida. Exigir que traiga el dato y su nombre.

### Insulinas

**Principios activos**, según la [OMS, ATC A10A](https://atcddd.fhi.no/atc_ddd_index/?code=A10AE) (actualizado el 2026-01-20): humana, lispro, asparta, glulisina, glargina,
detemir, degludec e icodec. Mezclas: glargina + lixisenatida, degludec + liraglutida, degludec + asparta e icodec + semaglutida.

**Tipos y abreviaturas** (lista nuestra): NPH, isófana, cristalina, regular, rápida, basal, premezcla, «ins.».

**Marcas:**

| Origen | Marcas |
|---|---|
| España, [registro CIMA de la AEMPS](https://cima.aemps.es/cima/rest/medicamentos?atc=A10AE) | Abasaglar, Actrapid, Apidra, Awiqli, Bysumlog, Dazparda, Fiasp, Humalog, Humulina, Insulatard, Insuman, Lantus, Levemir, Lyumjev, Mixtard, NovoMix, NovoRapid, Ondibta, Onswik, Ryzodeg, Semglee, Suliqua, Toujeo, Tresiba, Xultophy |
| Comprobadas en Chile | Basaglar, Lantus y Humulin N ([Clapes UC, 2025](https://s3.us-east-2.amazonaws.com/assets.clapesuc.cl/informe_diabetes_publicar_c9a9beb8df.pdf)); Humalog ([Salcobrand](https://salcobrand.cl/products/insulina-lispro-100ui-ml-inyectable-8567a606-1104-4d26-9b9e-66dfd8a5d15e)); Insulatard ([Cenabast, 2026](https://www.cenabast.cl/wp-content/uploads/2026/03/ANALISIS-ECONOMICO-DE-LOS-MEDICAMENTOS-INCLUIDOS-EN-LA-LEY-CENABAST.pdf)) |

- La fuente oficial chilena es el [registro del ISP](https://registrosanitario.ispch.gob.cl/). La página abre, pero no se logró extraer un listado. Incluir marcas de más no hace daño.
- **No son insulina:** semaglutida, liraglutida y dulaglutida por sí solas. «Resistencia a la insulina» e «insulinemia» no indican uso.
- **Sí contienen insulina:** Xultophy y Suliqua.

### Casos de prueba de la verificación

La función recibe la nota, el criterio y una respuesta falsa o correcta, y devuelve si la acepta, el motivo y el tramo. No necesita modelo. El inventario propuesto tiene unos 110 casos;
se parte con unos 40, más otros 40 reservados.

| Grupo | Casos | Ejemplos |
|---|---|---|
| Literalidad | 20 | Tildes, NFC, comillas, recorte del «no», cita repetida, trozos unidos, cita inventada |
| Números | 25 | 8,4 y 84, previa, meta, > 60, unidad, glicemia con el mismo número |
| Fechas | 15 | Mes y año, solo año, «hace 5 años», fecha de otra persona |
| Sí o no | 35 | Negación, suspensión, retomó, plan, familiar, duda, doble negación |
| Ausencia | 15 | Lista completa, recortada, con marca, con error de escritura, lista de suspendidos |

- Al menos dos casos por motivo de rechazo, y el mismo texto con la respuesta correcta y la contraria.
- **Alteraciones automáticas:** tomar casos buenos y cambiar una cifra, quitar el «no» o cambiar el mes. Todos deben rechazarse.
- **Propiedad fija:** el tramo mostrado siempre es parte exacta de la nota.
- **Grupo reservado:** unas 40 frases escritas por alguien que no vio las reglas. Es la prueba más informativa: en el boceto, las frases propias dieron 0 errores y las posteriores, 23 de 25.
- **Qué medir, en orden:** malas aceptadas, sobre todo las que descartan; buenas rechazadas por criterio; motivo correcto; y pacientes enviados a «revisar».

## Fuentes

Todas se abrieron, salvo que se indique.

**Artículos, leídos en sus resultados, tablas o secciones principales:** [VERGE](https://arxiv.org/abs/2609.04366) · [gTrex](https://arxiv.org/abs/2612.09958) ·
[Johns Hopkins, Verifiable by Construction](https://arxiv.org/abs/2609.15964) · [FactEHR](https://arxiv.org/abs/2412.12422) ·
[SourceCheckup](https://pmc.ncbi.nlm.nih.gov/articles/PMC12003634/) · [CoVe](https://arxiv.org/abs/2309.11495) · [Shao y otros](https://arxiv.org/abs/2506.11137) ·
[Solarte-Pabón y otros](https://pmc.ncbi.nlm.nih.gov/articles/PMC9044225/) · [Cotik y otros](https://aclanthology.org/W16-2921/) ·
[Stricker y otros](https://staff.dc.uba.ar/vcotik/docs/papers/NegatedFindingsDetectionIJCAISWS.pdf) · [InferES](https://arxiv.org/abs/2210.03068)

**Solo el resumen, o resumen e introducción:** [Kim y otros](https://arxiv.org/abs/2506.07962) · [Pan y otros](https://arxiv.org/abs/2407.04549) ·
[ConText, 2009](https://pubmed.ncbi.nlm.nih.gov/19435614/)

**Con un lector automático de páginas:** [Wu y otros](https://pmc.ncbi.nlm.nih.gov/articles/PMC4231086/) · [Unicode UAX #15](https://www.unicode.org/reports/tr15/) ·
fichas de MEDSPANER ([negación](https://huggingface.co/medspaner/roberta-es-clinical-trials-neg-spec-ner),
[atributos](https://huggingface.co/medspaner/roberta-es-clinical-trials-attributes-ner))

**Código y corpus:** [NegEx-MES](https://github.com/PlanTL-GOB-ES/NegEx-MES), código y listas · [medspaCy](https://github.com/medspacy/medspacy), archivos de reglas ·
[NUBes](https://github.com/Vicomtech/NUBes-negation-uncertainty-biomedical-corpus), artículo y licencia

**Medicamentos:** [OMS, ATC A10A](https://atcddd.fhi.no/atc_ddd_index/?code=A10AE), cinco subgrupos · [CIMA, AEMPS](https://cima.aemps.es/cima/rest/medicamentos?atc=A10AE), datos
completos de A10AB a A10AE · Clapes UC, en parte · Cenabast, solo las menciones de insulina · Salcobrand, ficha comercial
