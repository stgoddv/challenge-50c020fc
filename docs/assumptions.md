# Supuestos

Lo que los [requisitos](requirements.md) no dicen y no nos corresponde decidir a quienes construimos el sistema. En un proyecto real cada
punto de esta página es una pregunta para la clínica. Mientras no haya respuesta, se aplica lo que dice aquí.

- Cada supuesto se define solo en este documento. Los demás documentos, el código y las pruebas lo citan por su código (S1, L1…).
- Lo que sí nos toca decidir, porque es técnico, está en [decisiones](decisions.md).
- Los códigos no se reutilizan: un supuesto reemplazado se marca así, no se borra.
- **Estado:** todos están vigentes y por confirmar. Si uno cambia, en el mismo cambio se ajusta todo lo que lo cita.

**En caso de duda elegimos lo que deja el caso en manos de una persona.** R5 lo pide, y «revisar» cuesta tiempo, mientras que un descarte
equivocado pierde al paciente. Hay dos excepciones: donde el error posible es
solo un aviso de más (S6, S9, S11, L20), y donde la nota trae el dato y lo leemos tal cual. De estas últimas, cuatro pueden descartar a alguien: la edad escrita (S2), un
examen antiguo si es el único (S8), las palabras exactas del criterio renal (S7) y una insulina retomada (L28).

## Preguntas para el equipo científico

Definen los criterios y confirman la elegibilidad.

| Código | Pregunta | Qué hacemos mientras | Por qué | Si nos equivocamos |
|---|---|---|---|---|
| <a id="s6"></a>S6 | Si suspendió la insulina, ¿puede entrar? ¿Desde hace cuánto? | Cuenta como que no la usa. Si la nota deja duda, como «evaluar reinicio», sin información | El criterio excluye el «uso de insulina» y, si la suspendió, hoy no la usa | Un candidato de más; el médico ve la frase y lo descarta |
| <a id="s8"></a>S8 | Con dos valores de HbA1c o VFG, ¿cuál manda? ¿Sirve uno antiguo? | Si los dos llevan a lo mismo, se usa. Si no, sin información. Uno que la nota marca como «previo» no cuenta, y uno antiguo sirve si es el único | Los criterios no dicen cuál usar, y ante la duda se prefiere «revisar» (R5) | Con dos valores, se revisa un caso de más. **Puede descartar:** si la única HbA1c es 7,3 %, de 2021, queda «no candidato» |
| <a id="s2"></a>S2 | ¿Vale la edad escrita en la nota, o la que tendría en la fecha de referencia? | Vale la escrita | Los criterios dan como ejemplo «paciente de 58 años», y la nota no trae fecha de nacimiento | **Puede descartar:** quien dice 39 años y cumplió 40 antes del 16-12-2026, queda «no candidato» |
| <a id="s7"></a>S7 | «Insuficiencia renal grave» escrita por el médico, sin VFG, ¿basta para excluir? ¿Y «en diálisis»? | La primera excluye. La segunda queda sin información, con la frase a la vista | La primera son las palabras exactas del criterio. La segunda es otra expresión: darla por equivalente sería una regla médica que nadie nos dio | La primera descarta a alguien por la palabra del médico, sin el examen. La segunda hace revisar un caso que se podía descartar |
| <a id="s9"></a>S9 | ¿Cómo se cuenta «hace 1 año» para el plazo del diagnóstico, o «hace 3 meses» para otro estudio? | «Hace N» se lee como «pasaron N o más», en años o en meses. Así «hace 1 año» cumple, y otro estudio «hace 6 meses» queda sin información | Son las palabras del criterio, «1 año o más», y la nota es anterior a la fecha de referencia: desde entonces solo pasó más tiempo. Con esta lectura, un «hace N» nunca descarta | Un candidato de más; el médico ve la frase |
| <a id="s10"></a>S10 | Si la nota no menciona embarazo, otro estudio o insulina, ¿se pregunta o se asume que no? | Sin información. La excepción es una lista de medicamentos sin insulina ni ninguna de sus marcas o tipos (NPH, glargina, Lantus), que cuenta como que no usa | Los criterios dicen que «sin información no es lo mismo que no cumple», y ponen la lista como ejemplo. Se pregunta igual, porque puede llenar «revisar» de pacientes que nadie consideraría dudosos | Más pacientes en «revisar» de los necesarios |
| <a id="s11"></a>S11 | Un plan, como «se evaluará iniciar insulina» o «invitado a otro estudio», ¿cuenta? | Cuenta como que hoy no ocurre, si nada indica lo contrario | Es un plan, no un hecho | Un candidato de más; el médico ve la frase |
| <a id="s15"></a>S15 | HU2 pide el detalle de un paciente para el médico. ¿Lo ve también el equipo científico? | Sí, el de cualquier paciente, y también los datos que faltan | «Confirma la elegibilidad», y para eso necesita la evidencia | Se le quita el permiso. Ningún resultado cambia |
| <a id="s16"></a>S16 | ¿Qué error cuesta más: perder a un candidato o avisar de más? ¿Cuánto acierto hace falta para usarlo? | Nunca perder uno, y al menos 27 de 30 resultados correctos | Lo primero viene de R5 y CA1. Lo segundo es juicio nuestro, razonado en el [plan de evaluación](evaluation-plan.md#4-métrica-principal-) | Se acepta un sistema insuficiente, o se rechaza uno útil |
| <a id="s17"></a>S17 | ¿Alguien debe revisar a los pacientes descartados? | No se asigna a nadie. El médico ve cuántos de los suyos quedaron como «no candidato» y sus códigos | «La decisión siempre es de las personas», y HU1 pide avisar cuando un paciente «podría calificar». Sin esto, un descarte no lo vería nadie | Un descarte equivocado pasa inadvertido. En uso real, alguien revisaría una muestra |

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

Cómo se lee una frase concreta con los criterios y con los supuestos de arriba. Cada una tendrá una prueba con su código.

| Código | La nota dice… | Qué hacemos | Por qué | Si nos equivocamos |
|---|---|---|---|---|
| L1 | «Suspendió insulina», clara y vigente | `insulina = no_cumple` | S6 | Un candidato de más |
| L2 | «Se evaluará iniciar insulina» | `no_cumple`, si nada indica que ya la use | S11 | Un candidato de más |
| L28 | «Suspendió insulina en marzo, la retomó en mayo» | `insulina = cumple` | Es una secuencia, no una contradicción: hoy la usa (CA5) | Se descarta a alguien que la dejó después, si la nota no lo dice |
| L5 | «Insuficiencia renal grave», sin VFG | `renal = cumple`. «Sin insuficiencia renal grave» o «sin insuficiencia renal», `no_cumple`: si no hay, tampoco hay una grave. Si es de un familiar, no cuenta. Si hay una VFG que no calza, `sin_info` | S7 | Se descarta a alguien por la palabra del médico, sin el examen |
| L8 | Dos valores de HbA1c o VFG, ninguno marcado como «previo» | Si llevan a resultados distintos, `sin_info` | S8 | Se revisa un caso de más |
| L10 | HbA1c o VFG antigua, y es la única | Se usa | S8 | Se decide con un examen viejo |
| L11 | HbA1c o VFG sin unidad | Se acepta si está junto a su nombre y el valor es posible | Los criterios traen el ejemplo «hemoglobina glicosilada 8,4» | Se lee mal un valor en otra unidad que parezca posible |
| L14 | Diabetes tipo 2 diagnosticada «hace N años» | Desde «hace 1 año» o «hace 12 meses», cumple. «Hace 11 meses» o menos, `sin_info` | S9 | Un candidato de más |
| L15 | Terminó otro estudio «hace N meses» | 7 o más, `no_cumple`. 6 o menos, `sin_info` | S9 | Se revisa un caso que quizás se podía descartar |
| L17 | No consta que sea hombre ni que tenga más de 50 años: sexo intersexual, no informado o desconocido, o falta la edad | `embarazo` sí aplica; sin mención, `sin_info` | Los criterios solo exceptúan a hombres y mayores de 50 | Se revisa un caso de más |
| L18 | La columna dice hombre y la nota afirma un embarazo actual | **Reemplazado** el 2026-12-19: es `no_aplica`, como dicen los [requisitos](requirements.md#101-lo-que-se-desprende-de-los-criterios). Antes quedaba `sin_info` | Los criterios no hacen excepciones: si es hombre, no aplica | — |
| L20 | «No participa en otros estudios clínicos» | `no_cumple`, aunque hable del presente y no de los 6 meses | Los criterios traen ese ejemplo | Un candidato de más, si terminó uno hace menos de 6 meses |
| L21 | Invitado a otro estudio, o por comenzarlo | `no_cumple` | S11 | Un candidato de más |
| L23 | «En estudio por anemia» | Cuenta como que no menciona otro estudio clínico | «Estudio» va en otro sentido | Una participación escrita de forma ambigua queda sin información |

### Ejemplos de duda

No son reglas nuestras. Aplican dos del estudio: si el dato no está en la nota, el criterio queda «sin información», y ante la duda se prefiere «revisar» (R5). Sirven para probar que el sistema lo hace. Todos dan `sin_info`, con la frase a la
vista si hay una.

| Código | La nota dice… |
|---|---|
| L3 | «Se indica iniciar insulina» |
| L4 | «Suspendida temporalmente», «evaluar reinicio» |
| L6 | «Insuficiencia renal» sin «grave», y sin VFG |
| L7 | «En diálisis», sin VFG |
| L9 | Solo valores marcados como «previos» |
| L12 | HbA1c o VFG en otra unidad, como mmol/mol |
| L13 | «VFG > 20»: puede estar a cualquier lado del límite. «VFG < 30» y «VFG > 60» sí deciden |
| L16 | Una fecha posterior a la de referencia |
| L19 | Solo un embarazo anterior |
| L22 | Participó en un estudio, sin decir cuándo terminó |
| L24 | Un atraso menstrual o un test de embarazo pendiente |
| L25 | «Diabetes tipo 2 desde enero de 2026 con mal control»: la fecha puede ser del mal control |
| L26 | Diabetes sin decir el tipo, prediabetes o solo diabetes gestacional |
| L27 | «Función renal normal», sin VFG |

## Otras opciones que se evaluaron

| Código | Se descartó | Por qué |
|---|---|---|
| S7 | Mandar a «revisar» también «insuficiencia renal grave» | Son las palabras del criterio, escritas por un médico |
| S7 | Aceptar equivalentes, como «en diálisis», o que los interprete el modelo | Sería agregar una regla médica, y en el segundo caso quedaría oculta |
| S7 | Ignorar la frase si no hay una VFG | Pierde una exclusión escrita en la nota |
| S8 | Usar el más reciente | Los criterios no lo dicen, y con 8,1 % en agosto y 7,3 % en noviembre descartaría a alguien por una regla nuestra |
| S8 | Usar el primero, o que elija el modelo | El orden no dice cuál es el actual, y la regla quedaría oculta en el modelo |

## Historia

| Fecha | Cambio |
|---|---|
| 2026-12-18 | S1 a S5 |
| 2026-12-18 | Se agregan S6 a S20 y los casos límite L1 a L27. S1 pasa a mostrar la frase cuando el dato es dudoso: antes decía «sin cita» en todos los casos, y quien lee no sabía qué aclarar. S4 aclara qué pasa si las citas no caben |
| 2026-12-19 | Dos lecturas independientes de los criterios del estudio, hechas antes de ver este documento, coincidieron en lo central. Por ellas «hace 1 año» ahora cumple (S9, L14), «la retomó» cuenta como uso (L28) y «sin insuficiencia renal» despeja el criterio (L5). L18 deja de ser una excepción al criterio, y L9 vale también con varios valores previos. Catorce casos límite pasan a ser ejemplos de duda: no agregaban nada a las reglas del estudio. Con dos exámenes distintos ya no se elige el más reciente (S8) |
