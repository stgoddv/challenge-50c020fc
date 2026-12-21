# Posibles reglas, si aparecen casos

Se pensaron al diseñar y **no están construidas**: ninguna de las 30 notas de desarrollo, con las que se construyó el sistema, las necesita. Mientras tanto, el asistente manda esos casos a «revisar» ([S21](../assumptions.md#s21)), salvo donde se indica. La comparación por palabras clave, sin IA, decide
sola, y en ellos [puede equivocarse](measurement.md#la-regla-simple).

Una se agrega solo si un caso la pide, de a una, con su prueba y con la frase de los requisitos que la justifica. **La lista no es exhaustiva:** sirve para no partir de cero.

«Revisar» supone que el modelo entiende la frase. Si se equivoca, el código puede leer lo mismo: en «suspendió insulina» ve un uso, y entonces se **descarta**. Los [casos propios](../../data/trap-cases/README.md) lo prueban, y si ocurre, la
regla se agrega.

| Posible regla | La pediría una nota como… | Mientras tanto |
|---|---|---|
| Insulina suspendida, de forma clara: no la usa. Retomada: la usa | «Suspendió insulina en marzo» | «Revisar» |
| Un plan o una invitación no es un hecho, y un uso de hoy manda sobre un plan | «Se evaluará iniciar insulina», «invitado a otro estudio» | «Revisar» |
| Un dato de un familiar no es del paciente | «Su madre usa insulina» | «Revisar», si el modelo lo entiende. Si se equivoca, **puede descartar** |
| Marcas de insulina escritas sin la palabra «insulina» | «Lantus 10 UI en la noche» | «Revisar», si el modelo la reconoce. Si no, se marca candidato por error |
| Leer plazos relativos | «Diabetes tipo 2 hace 5 años», «terminó otro estudio hace 3 meses» | «Revisar» |
| Con dos exámenes, cuál manda; y qué hacer con uno «previo» o «al diagnóstico» | «HbA1c 8,1 % en agosto. HbA1c 7,3 % en noviembre», «HbA1c 11,2 % al diagnóstico» | El primero, «revisar». El segundo se lee como actual, y **puede descartar** |
| Equivalencias de la función renal | «Función renal normal», «en diálisis», «sin insuficiencia renal» | «Revisar» |
| Algo más entre el nombre de un examen y su número | «HbA1c de 8,4 %», «VFG (CKD-EPI) 72» | «Revisar» |
| Números con signo u otras unidades | «VFG > 60 mL/min», HbA1c en mmol/mol | «Revisar». Otra unidad escrita sin «/», como «HbA1c 66 mmol», **puede descartar** |
| Un rango no es un solo número | «HbA1c 7,2 - 7,8 %» | Se lee el primer número, y **puede descartar** |
| Una meta o un riesgo no es un resultado | «HbA1c 7,0 % como meta», «riesgo de insuficiencia renal grave» | «Revisar», si el modelo lo entiende. Si se equivoca, **puede descartar** |
| La fecha separada de su nombre por una coma | «Diabetes tipo 2, diagnosticada en 2015» | «Revisar» |
| Rechazar valores o fechas imposibles | «HbA1c 84 %», un diagnóstico de 2027 | Se lee como está, y **puede descartar** |
| Separar la fecha del diagnóstico de otra que va con la diabetes | «Diabetes tipo 2 en tratamiento desde febrero de 2026» | «Revisar», si el modelo lo entiende. Si se equivoca, **puede descartar** |
| Separar la edad de una duración | «Paciente con diabetes de 20 años de evolución» | «Revisar», o **puede descartar** si el modelo se equivoca |
| Más formas de negar, y hasta dónde llega un «no» | «Niega uso de insulina», «sin hipoglicemias con insulina NPH» | «Revisar». «Insulina: no» y «no tiene diabetes tipo 1» **pueden descartar** si el modelo se equivoca |
| Abreviaturas y otros nombres | «DM2», «Hb glicosilada», «s/ insulina», «embarazada», «mujer de 58 años», «ha participado» | «Revisar». Con «ha participado», se marca candidato por error si otra frase niega la participación de hoy |
| Usos de la palabra que no son el criterio | «Resistencia a la insulina», «embarazo en 2015» | «Revisar» |
| Avisar que el modelo omitió un dato que la nota sí trae | Responde que no hay HbA1c, y la nota trae una | «Revisar», y el motivo dice que falta el dato |
