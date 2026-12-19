# Supuestos

Lo que los [requisitos](requirements.md) no dicen y no nos corresponde decidir a quienes construimos el sistema. En un proyecto real cada
punto de esta página es una pregunta para la clínica. Mientras no haya respuesta, se aplica lo que dice aquí.

- Cada supuesto se define solo en este documento. Los demás documentos, el código y las pruebas lo citan por su código (S1, L1…).
- Lo que sí nos toca decidir, porque es técnico, está en [decisiones](decisions.md).
- Los códigos no se reutilizan: un supuesto reemplazado se marca así, no se borra.
- **Estado:** todos están vigentes y por confirmar. Si uno cambia, en el mismo cambio se ajusta todo lo que lo cita.

**En caso de duda elegimos lo que deja el caso en manos de una persona.** R5 lo pide, y «revisar» cuesta tiempo, mientras que un descarte
equivocado pierde al paciente. Hay dos excepciones: donde el error posible es
solo un aviso de más (S6, S11, L20), y la palabra del médico que repite el criterio (S7), que sí puede descartar.

## Preguntas para el equipo científico

Definen los criterios y confirman la elegibilidad.

| Código | Pregunta | Qué hacemos mientras | Por qué | Si nos equivocamos |
|---|---|---|---|---|
| <a id="s2"></a>S2 | ¿Vale la edad escrita en la nota, o la que tendría en la fecha de referencia? | Vale la escrita | Los criterios dan como ejemplo «paciente de 58 años», y la nota no trae fecha de nacimiento | Afecta solo a quien cumplió 40 o 76 años entre la nota y la fecha de referencia, y a una mujer que cumplió 51, porque cambia si el embarazo aplica |
| <a id="s6"></a>S6 | Si suspendió la insulina, ¿puede entrar? ¿Desde hace cuánto? | Cuenta como que no usa, si la suspensión es clara y vigente | El criterio dice «uso de insulina» y no da un plazo | Un candidato de más; el médico ve la frase y lo descarta |
| <a id="s7"></a>S7 | «Insuficiencia renal grave» escrita por el médico, sin VFG, ¿basta para excluir? ¿Y «en diálisis»? | La primera excluye. La segunda queda sin información, con la frase a la vista | La primera son las palabras exactas del criterio. La segunda es otra expresión: darla por equivalente sería una regla médica que nadie nos dio | La primera descarta a alguien por la palabra del médico, sin el examen. La segunda hace revisar un caso que se podía descartar |
| <a id="s8"></a>S8 | ¿Sirve una HbA1c o VFG antigua? Con dos valores, ¿cuál manda? | Se usa la más reciente, sin límite de antigüedad. Si no está claro cuál es, o si la única viene marcada como «previa», sin información | Los criterios no dan plazo ni dicen cuál usar. La más reciente refleja cómo está hoy el paciente | Se decide con un examen viejo, o con uno distinto del que querría el estudio. El médico ve la frase |
| <a id="s9"></a>S9 | ¿Cómo se cuenta «hace 1 año» para el plazo del diagnóstico, o «hace 3 meses» para otro estudio? | «Hace N» se lee como «pasó más de N − 1», en años o en meses. Si con eso no se sabe, sin información | Quien escribe suele redondear: «1 año» pueden ser 10 meses. Y la nota es anterior a la fecha de referencia, así que desde entonces solo pasó más tiempo | Se revisa un caso de más |
| <a id="s10"></a>S10 | Si la nota no menciona embarazo, otro estudio o insulina, ¿se pregunta o se asume que no? | Sin información. La excepción es una lista de medicamentos sin insulina, que cuenta como que no usa | Los criterios dicen que «sin información no es lo mismo que no cumple», y ponen la lista como ejemplo. Se pregunta igual, porque puede llenar «revisar» de pacientes que nadie consideraría dudosos | Más pacientes en «revisar» de los necesarios |
| <a id="s11"></a>S11 | Un plan, como «se evaluará iniciar insulina» o «invitado a otro estudio», ¿cuenta? | Cuenta como que hoy no ocurre, si nada indica lo contrario | Es un plan, no un hecho | Un candidato de más; el médico ve la frase |
| <a id="s15"></a>S15 | HU2 pide el detalle de un paciente para el médico. ¿Lo ve también el equipo científico? | Sí, el de cualquier paciente, y también los datos que faltan | «Confirma la elegibilidad», y para eso necesita la evidencia | Se le quita el permiso. Ningún resultado cambia |
| <a id="s16"></a>S16 | ¿Qué error cuesta más: perder a un candidato o avisar de más? ¿Cuánto acierto hace falta para usarlo? | Nunca perder uno, y al menos 27 de 30 resultados correctos | Lo primero viene de R5 y CA1. Lo segundo es juicio nuestro, razonado en el [plan de evaluación](evaluation-plan.md#4-métrica-principal-) | Se acepta un sistema insuficiente, o se rechaza uno útil |
| <a id="s17"></a>S17 | ¿Alguien debe revisar a los pacientes descartados? | No se asigna a nadie. El médico ve cuántos de los suyos quedaron como «no candidato» y sus códigos | «La decisión siempre es de las personas», y R7 solo pide avisar de los posibles candidatos. Sin esto, un descarte no lo vería nadie | Un descarte equivocado pasa inadvertido. En uso real, alguien revisaría una muestra |

## Preguntas para los médicos tratantes

Reciben el aviso y deciden.

| Código | Pregunta | Qué hacemos mientras | Por qué | Si nos equivocamos |
|---|---|---|---|---|
| <a id="s1"></a>S1 | ¿Qué quieren ver cuando un criterio no tiene respuesta? | Si el dato no está, va sin cita. Si es dudoso o incompleto, se muestra la frase. Si no aplica, el motivo: sexo o edad | No existe una frase que respalde un dato ausente, e inventarla violaría R3. Si es dudoso, sin la frase no se sabe qué aclarar | Cambia lo que se muestra, no el resultado del paciente |
| <a id="s3"></a>S3 | ¿Quieren aviso también de los casos por revisar? | Sí, diciendo qué dato falta | R7 pide decir qué criterios faltan, y a un posible candidato no le falta ninguno. Además, el médico es quien puede pedir el dato | Reciben avisos de más |
| <a id="s4"></a>S4 | ¿Van las citas dentro del aviso? | Sí, las que quepan en 60 palabras. Las que no, quedan en el detalle del paciente | HU1 pide el aviso «con la evidencia de la nota que lo respalda» | El aviso resulta más denso de lo necesario |
| <a id="s5"></a>S5 | ¿Por qué medio debe llegar el aviso? | Se genera y queda guardado. El médico lo lee con un comando | Los requisitos no nombran ningún medio | Hay que agregar el envío |
| <a id="s12"></a>S12 | ¿El `medico_id` de la nota es el médico tratante? | Sí. A él va dirigido el aviso, y solo él lo responde | Es el único médico que trae el dato, y el aviso es para el tratante | Los avisos llegan a otro médico, y se rechazan respuestas válidas |
| <a id="s13"></a>S13 | ¿Cómo registran su respuesta? | Con un comando. «Visto» es una respuesta más, y aceptar o descartar implica haberlo visto | R7 pide registrar las tres y no dice cómo | Cambia cómo se captura, no qué se guarda |
| <a id="s14"></a>S14 | ¿Quién más puede ver sus avisos y lo que respondieron? | Nadie: solo el médico al que va dirigido | Ningún requisito pide que otro los vea | Se agrega una vista para el equipo científico |

## Preguntas para el responsable de privacidad

| Código | Pregunta | Qué hacemos mientras | Por qué | Si nos equivocamos |
|---|---|---|---|---|
| <a id="s18"></a>S18 | Con notas reales, ¿puede ir a un proveedor externo una nota sin nombres, teléfonos, correos ni RUT? | Sí, solo porque estas notas son ficticias | R6 admite un modelo externo si esos datos no llegan a él | Con notas reales se usaría un modelo propio, o un proveedor con retención y uso de datos acordados ([D10](decisions.md#d10)) |
| <a id="s19"></a>S19 | ¿Basta con ocultar esos cuatro tipos de dato? | Sí, y de cualquier persona que la nota nombre. Una dirección o un número de ficha quedarían visibles | Son los que nombra R6. En las 30 notas sin etiqueta no aparecen otros | Queda a la vista un dato que identifica a alguien. Ampliarlo es [camino a producción](roadmap.md#5-camino-a-producción) |
| <a id="s20"></a>S20 | ¿Cuánto tiempo se guardan los resultados y las citas? | Sin plazo, en una base local sin cifrar | Todo es ficticio, y no se guarda la nota ni datos personales | En un uso real se incumpliría un plazo de retención. Cifrado y borrado son camino a producción |

## Casos límite

Situaciones concretas que cambian un resultado y que los criterios no resuelven. Las que salen de un supuesto de arriba lo citan; las demás
siguen la regla general de R5. Cada una tendrá una prueba con su código.

`sin_info` va siempre con la frase a la vista, salvo que no haya ninguna.

| Código | La nota dice… | Qué hacemos | Por qué | Si nos equivocamos |
|---|---|---|---|---|
| L1 | «Suspendió insulina», clara y vigente | `insulina = no_cumple` | S6 | Un candidato de más |
| L2 | «Se evaluará iniciar insulina» | `no_cumple`, si nada indica que ya la use | S11 | Un candidato de más |
| L3 | «Se indica iniciar insulina» | `sin_info` | Es una orden ya dada: no es un plan, ni consta que la use | Se revisa un caso de más |
| L4 | «Suspendida temporalmente», «evaluar reinicio», «la retomó» | `sin_info` | La suspensión no es clara o dejó de regir. «La retomó» debería excluir, pero contradice a la suspensión de la misma nota | Se revisa un caso que se podía descartar |
| L5 | «Insuficiencia renal grave», sin VFG | `renal = cumple`. «Sin insuficiencia renal grave», `no_cumple`. Si es de un familiar, no cuenta. Si hay una VFG que no calza, `sin_info` | S7 | Se descarta a alguien por la palabra del médico, sin el examen |
| L6 | «Insuficiencia renal» sin «grave», y sin VFG | `sin_info` | No dice si es grave | Se revisa un caso de más |
| L7 | «En diálisis», sin VFG | `sin_info` | S7. Vale para cualquier pista en lugar del número que pide el criterio | Se revisa un caso que se podía descartar |
| L8 | Dos valores de HbA1c o VFG | El más reciente, si está claro cuál es («previa», fechas). Si no, `sin_info` | S8 | Se usa otro valor que el que querría el estudio |
| L9 | Solo un valor marcado como «previo» | `sin_info` | La nota avisa que no es el actual. Un valor antiguo sin esa marca es distinto: nada dice que haya otro (L10) | Se revisa un caso de más |
| L10 | HbA1c o VFG antigua, y es la única | Se usa | S8 | Se decide con un examen viejo |
| L11 | HbA1c o VFG sin unidad | Se acepta si está junto a su nombre y el valor es posible | Los criterios traen el ejemplo «hemoglobina glicosilada 8,4» | Se lee mal un valor en otra unidad que parezca posible |
| L12 | HbA1c o VFG en otra unidad, como mmol/mol | `sin_info` | Convertir sería agregar una fórmula que nadie dio | Se revisa un caso de más |
| L13 | «VFG > 20» o «HbA1c < 9 %» | Se decide solo si todos los valores posibles dan lo mismo: «VFG < 30» excluye, «VFG > 60» no, «VFG > 20» queda `sin_info` | R5 | Se revisa un caso de más |
| L14 | Diabetes tipo 2 diagnosticada «hace N años» | 2 años o más cumple. «Hace 1 año», «hace 12 meses» y «hace 6 meses», `sin_info` | S9 | Se revisa un caso de más |
| L15 | Terminó otro estudio «hace N meses» | 7 o más, `no_cumple`. 6 o menos, `sin_info` | S9 | Se revisa un caso que quizás se podía descartar |
| L16 | Una fecha posterior a la de referencia | `sin_info` | Es un error de escritura | Se revisa un caso que se podía descartar |
| L17 | No consta que sea hombre ni que tenga más de 50 años: sexo intersexual, no informado o desconocido, o falta la edad | `embarazo` sí aplica; sin mención, `sin_info` | Los criterios solo exceptúan a hombres y mayores de 50 | Se revisa un caso de más |
| L18 | La columna dice hombre y la nota afirma un embarazo actual | `embarazo = sin_info` | Uno de los dos datos está mal. Así una embarazada no queda como candidata por un código mal puesto | Se revisa un caso de más |
| L19 | Solo un embarazo anterior | `sin_info` | No dice nada de hoy | Se revisa un caso de más |
| L20 | «No participa en otros estudios clínicos» | `no_cumple`, aunque hable del presente y no de los 6 meses | Los criterios traen ese ejemplo | Un candidato de más, si terminó uno hace menos de 6 meses |
| L21 | Invitado a otro estudio, o por comenzarlo | `no_cumple` | S11 | Un candidato de más |
| L22 | Participó en un estudio, sin decir cuándo terminó | `sin_info` | No se sabe si pasaron 6 meses | Se revisa un caso de más |
| L23 | «En estudio por anemia» | Cuenta como que no menciona otro estudio clínico | «Estudio» va en otro sentido | Una participación escrita de forma ambigua queda sin información |
| L24 | Un atraso menstrual o un test de embarazo pendiente | `sin_info` | No afirma ni niega | Se revisa un caso de más |
| L25 | «Diabetes tipo 2 desde enero de 2026 con mal control» | `sin_info`. La misma frase con una fecha antigua sí cumple el plazo, y «desde enero de 2026» sin nada detrás es `no_cumple` | La fecha puede ser del mal control y no de la diabetes. Con R5, una frase ambigua no descarta | Se revisa un caso que se podía descartar |
| L26 | Diabetes sin decir el tipo, prediabetes o solo diabetes gestacional | `sin_info`. En la primera falta el tipo; las otras dos quedan como dudosas | El criterio pide tipo 2, y suponerlo sería agregar una regla | Se revisa un caso de más |
| L27 | «Función renal normal», sin VFG | `sin_info` | Igual que L7: solo valen las palabras exactas del criterio, a favor o en contra | Se revisa un caso de más |

## Otras opciones que se evaluaron

| Código | Se descartó | Por qué |
|---|---|---|
| S7 | Mandar a «revisar» también «insuficiencia renal grave» | Son las palabras del criterio, escritas por un médico |
| S7 | Aceptar equivalentes, como «en diálisis», o que los interprete el modelo | Sería agregar una regla médica, y en el segundo caso quedaría oculta |
| S7 | Ignorar la frase si no hay una VFG | Pierde una exclusión escrita en la nota |
| S8 | Mandar siempre a «revisar» con dos valores | Es habitual anotar el valor anterior al lado del actual. Es criterio nuestro: no lo contamos |
| S8 | Usar el primero, o que elija el modelo | El orden no dice cuál es el actual, y la regla quedaría oculta en el modelo |
| L18 | Que valga siempre la columna | Una embarazada podría quedar como candidata |
| L18 | Que valga siempre la nota | Ignora un dato oficial |
| L18 | Dejar la nota «no procesada» | No es una falla técnica, y pierde los otros seis criterios |
| L18 | Buscar en el texto toda señal de sexo | Complejo, y el nombre de contacto suele ser de otra persona |

## Historia

| Fecha | Cambio |
|---|---|
| 2026-12-18 | S1 a S5 |
| 2026-12-18 | Se agregan S6 a S20 y los casos límite L1 a L27. S1 pasa a mostrar la frase cuando el dato es dudoso: antes decía «sin cita» en todos los casos, y quien lee no sabía qué aclarar. S4 aclara qué pasa si las citas no caben |
