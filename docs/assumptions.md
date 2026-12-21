# Supuestos

Lo que los [requisitos](specs/requirements.md) no dicen y no nos corresponde decidir a quienes construimos el sistema. En un proyecto real cada
punto de esta página es una pregunta para la clínica. Mientras no haya respuesta, se aplica lo que dice aquí.

- Cada supuesto se define solo en este documento. Los demás documentos, el código y las pruebas lo citan por su código (S1, L5…).
- Lo que sí nos toca decidir, porque es técnico, está en [decisiones](decisions.md).
- Los códigos no se reutilizan, y puede haber saltos en la numeración.
- **Estado:** todos están vigentes y por confirmar. Si uno cambia, en el mismo cambio se ajusta todo lo que lo cita.

**En caso de duda elegimos lo que deja el caso en manos de una persona** (S21). R5 lo pide, y «revisar» cuesta tiempo, mientras que un descarte equivocado pierde al paciente. Dos supuestos sí pueden descartar a
alguien, porque la nota trae el dato y lo leemos tal cual: la edad y los exámenes escritos (S2), y las palabras exactas del criterio renal (S7).

## Preguntas para el equipo científico

Definen los criterios y confirman la elegibilidad.

| Código | Pregunta | Qué hacemos mientras | Por qué | Si nos equivocamos |
|---|---|---|---|---|
| <a id="s21"></a>S21 | R5 pide «revisar» ante la duda. ¿Qué cuenta como duda? | Hay duda si la cita no respalda la respuesta, si no se reconoce lo que dice la frase, o si la nota se contradice. El criterio queda sin información. El detalle está en [verificar una cita](specs/verification.md#cuándo-hay-duda). Con la [segunda ronda](specs/verification.md#la-segunda-ronda), una frase que solo no reconoce el código deja de ser duda si el modelo repite el dato y este no descarta | R5 no lo define, y un programa necesita saberlo | Se revisan casos que estaban claros, como «DM2 diagnosticada en 2018» |
| <a id="s2"></a>S2 | ¿Valen la edad y los exámenes escritos en la nota, o hay que ajustarlos a la fecha de referencia? | Valen como están escritos | Los criterios dan como ejemplo «paciente de 58 años» y «HbA1c 8,4 %», sin pedir una fecha | **Puede descartar:** quien dice 39 años y cumplió 40 antes del 16-12-2026, o tiene una HbA1c antigua fuera del rango, queda «no candidato» |
| <a id="s7"></a>S7 | «Insuficiencia renal grave» escrita por el médico, sin VFG, ¿basta para excluir? | Sí. Otras expresiones, como «en diálisis», quedan en duda (S21) | Son las palabras exactas del criterio. Dar otra por equivalente sería una regla médica que nadie nos dio | **Puede descartar** a alguien por la palabra del médico, sin el examen |
| <a id="s10"></a>S10 | Si la nota no menciona embarazo, otro estudio o insulina, ¿se pregunta o se asume que no? | Sin información. Una lista de medicamentos sin insulina cuenta como que no la usa | Los criterios dicen «si el dato no está en la nota, el criterio queda «sin información»», y ponen la lista como ejemplo. Se pregunta igual, porque puede llenar «revisar» de pacientes que nadie consideraría dudosos | Más pacientes en «revisar» de los necesarios |
| <a id="s15"></a>S15 | HU2 pide el detalle de un paciente para el médico. ¿Lo ve también el equipo científico? | Sí, el de cualquier paciente, y también los datos que faltan | «Confirma la elegibilidad», y para eso necesita la evidencia | Habría que agregar control de acceso. Ningún resultado cambia |
| <a id="s16"></a>S16 | ¿Qué error cuesta más: perder a un candidato o avisar de más? ¿Cuánto acierto hace falta para usarlo? | Nunca perder uno, y al menos 27 de 30 resultados correctos | Lo primero viene de R5 y CA1. Lo segundo es juicio nuestro, razonado en el [plan de evaluación](specs/evaluation-plan.md#4-métrica-principal-) | Se acepta un sistema insuficiente, o se rechaza uno útil |
| <a id="s17"></a>S17 | ¿Alguien debe revisar a los pacientes descartados? | No se asigna a nadie. El médico ve cuántos de los suyos quedaron como «no candidato» y sus códigos | «La decisión siempre es de las personas», y HU1 pide avisar cuando un paciente «podría calificar». Sin esto, un descarte no lo vería nadie | Un descarte equivocado pasa inadvertido. En uso real, alguien revisaría una muestra |

## Preguntas para los médicos tratantes

Reciben el aviso y deciden.

| Código | Pregunta | Qué hacemos mientras | Por qué | Si nos equivocamos |
|---|---|---|---|---|
| <a id="s1"></a>S1 | ¿Qué quieren ver cuando un criterio no tiene respuesta? | Si el dato no está, va sin cita. Si es dudoso o incompleto, se muestra la frase. Si no aplica, el motivo: sexo o edad | No existe una frase que respalde un dato ausente, e inventarla violaría R3. Si es dudoso, sin la frase no se sabe qué aclarar | Cambia lo que se muestra, no el resultado del paciente |
| <a id="s3"></a>S3 | ¿Quieren aviso también de los casos por revisar? | Sí, diciendo qué dato falta | R7 pide decir qué criterios faltan, y a un posible candidato no le falta ninguno. Además, el médico es quien puede pedir el dato | Reciben avisos de más |
| <a id="s4"></a>S4 | ¿Van las citas dentro del aviso? | Sí, las que quepan en 60 palabras. Las que no, quedan en el detalle del paciente | HU1 pide el aviso «con la evidencia de la nota que lo respalda» | El aviso resulta más denso de lo necesario |
| <a id="s5"></a>S5 | ¿Por qué medio debe llegar el aviso? | Se genera y queda guardado. El médico lo lee con un comando o en la interfaz web | Los requisitos no nombran ningún medio | Hay que agregar el envío |
| <a id="s12"></a>S12 | ¿El `medico_id` de la nota es el médico tratante? | Sí. A él va dirigido el aviso | Es el único médico que trae el dato, y el aviso es para el tratante | Los avisos llegan a otro médico |
| <a id="s13"></a>S13 | ¿Cómo registran su respuesta? | Con un comando o con un botón de la interfaz web. «Visto» queda registrado cuando el médico abre el detalle de su paciente ([D148](specs/minor-decisions.md#d148)), y aceptar o descartar implica haberlo visto | R7 pide registrar las tres y no dice cómo | Cambia cómo se captura, no qué se guarda |
| <a id="s14"></a>S14 | ¿Quién más puede ver sus avisos y lo que respondieron? | «Mis avisos» muestra a cada médico solo los suyos. No hay control de acceso ([D83](specs/minor-decisions.md#d83)) | Ningún requisito pide que otro los vea, ni pide permisos | Se agrega una vista para el equipo científico, o control de acceso |

## Preguntas para el responsable de privacidad

| Código | Pregunta | Qué hacemos mientras | Por qué | Si nos equivocamos |
|---|---|---|---|---|
| <a id="s18"></a>S18 | Con notas reales, ¿puede ir a un proveedor externo una nota sin nombres, teléfonos, correos ni RUT? | Sí, solo porque estas notas son ficticias | R6 admite un modelo externo si esos datos no llegan a él | Con notas reales se usaría un modelo propio, o un proveedor con retención y uso de datos acordados ([D10](decisions.md#d10)) |
| <a id="s19"></a>S19 | ¿Basta con ocultar esos cuatro tipos de dato? | Sí, y de cualquier persona que la nota nombre. Una dirección o un número de ficha quedarían visibles | Son los que nombra R6. En las 30 notas sin etiqueta no aparecen otros | Queda a la vista un dato que identifica a alguien. Ampliarlo es [camino a producción](roadmap.md#5-camino-a-producción) |
| <a id="s20"></a>S20 | ¿Cuánto tiempo se guardan los resultados y las citas? | Sin plazo, en una base local sin cifrar | Todo es ficticio, y la base no guarda la nota ni datos personales | En un uso real se incumpliría un plazo de retención. Cifrado y borrado son camino a producción |

## Casos límite

Cómo se lee una frase concreta con los criterios y con los supuestos de arriba. Cada una tendrá una prueba con su código.

| Código | La nota dice… | Qué hacemos | Por qué | Si nos equivocamos |
|---|---|---|---|---|
| L5 | «Insuficiencia renal grave», sin VFG | `renal = cumple`. «Sin insuficiencia renal grave», `no_cumple`. Si hay una VFG que lleva a otro valor, `sin_info` | S7, S21 | Se descarta a alguien por la palabra del médico, sin el examen |
| L11 | HbA1c o VFG sin unidad | Se acepta si va con su nombre | Los criterios traen el ejemplo «hemoglobina glicosilada 8,4» | Se lee mal un valor en otra unidad |
| L17 | No consta que sea hombre ni que tenga más de 50 años: sexo intersexual, no informado o desconocido, o falta la edad | `embarazo` sí aplica; sin mención, `sin_info` | Los criterios solo exceptúan a hombres y mayores de 50 | Se revisa un caso de más |
| L18 | La columna dice hombre y la nota afirma un embarazo actual | `no_aplica`, como dicen los [requisitos](specs/requirements.md#101-lo-que-se-desprende-de-los-criterios) | Los criterios no hacen excepciones: si es hombre, no aplica | — |
| L20 | «No participa en otros estudios clínicos» | `no_cumple`, aunque hable del presente y no de los 6 meses | Los criterios traen ese ejemplo | Un candidato de más, si terminó uno hace menos de 6 meses |
| L22 | Participó en un estudio, sin decir cuándo | `sin_info` | «Si el dato no está en la nota, el criterio queda «sin información»» | Se revisa un caso de más |
| L26 | Diabetes sin decir el tipo | `sin_info` | Igual que L22 | Se revisa un caso de más |

Las frases dudosas, como «suspendió insulina» o «en diálisis», están en los [ejemplos de la verificación](specs/verification.md#ejemplos-que-fijan-el-comportamiento).

## Otras opciones que se evaluaron

| Código | Se descartó | Por qué |
|---|---|---|
| S7 | Mandar a «revisar» también «insuficiencia renal grave» | Son las palabras del criterio, escritas por un médico |
| S7 | Aceptar equivalentes, como «en diálisis», o que los interprete el modelo | Sería agregar una regla médica, y en el segundo caso quedaría oculta |
| S21 | Una regla para cada redacción dudosa | Ninguna aparece en las 30 notas sin etiqueta, y siempre habría otra. Las que se pensaron están en [posibles reglas](specs/possible-rules.md#posibles-reglas-si-aparecen-casos) |
| S21 | Creerle al modelo si la cita es literal | Una cita puede existir y no respaldar el dato, y descartar mal a alguien es el error más grave (CA1) |
