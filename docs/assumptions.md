# Supuestos

Lo que los [requisitos](requirements.md) no dicen y tuvimos que suponer. Cada supuesto se define solo aquí; los demás
documentos, el código y las pruebas lo citan por su código.

Estados: **propuesto**, **aceptado** o **descartado**. Los códigos no se reutilizan.

| Código | Responde a | Supuesto | Estado |
|---|---|---|---|
| S1 | P1 | Un criterio sin información no lleva cita. Uno que no aplica muestra el motivo: sexo o edad | Aceptado |
| S2 | P2 | Se usa la edad escrita en la nota | Aceptado |
| S3 | P3 | Se avisa al médico también cuando el resultado es «revisar», indicando qué dato falta | Aceptado |
| S4 | P4 | El aviso incluye las citas dentro de las 60 palabras | Aceptado |
| S5 | P5 | El aviso se genera y queda guardado, pero no se envía por ningún medio | Aceptado |

## Por qué, y qué pasa si nos equivocamos

**S1.** No existe una frase que respalde un dato ausente, e inventarla violaría R3. Si se esperaba otra cosa, cambia lo que
se muestra, no el resultado del paciente.

**S2.** Los criterios dan como ejemplo «paciente de 58 años», y la nota no trae fecha de nacimiento. Si nos equivocamos,
afecta solo a quien cumplió 40 o 76 años entre la nota y la fecha de referencia.

**S3.** R7 pide decir qué criterios faltan, y a un posible candidato no le falta ninguno. Además, el médico es quien puede
pedir el dato. Si nos equivocamos, el médico recibe avisos de más.

**S4.** HU1 pide el aviso «con la evidencia de la nota que lo respalda». Si nos equivocamos, el aviso resulta más denso de
lo necesario.

**S5.** Los requisitos no nombran ningún medio de envío. Si se necesitara uno, habría que agregarlo.
