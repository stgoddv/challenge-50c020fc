# Requisitos: asistente de estudios clínicos EST-01

Este documento reúne todo lo necesario para entender qué debe hacer el sistema, sin consultar otra fuente. Las historias,
las reglas R1-R8 y los criterios CA1-CA7 son los textos originales. Describe qué se pide, no cómo se construye. Lo que no
aclaran está en la sección 10.3, como pregunta abierta, y en los [supuestos](../assumptions.md).

## 1. El problema

En un centro ficticio, un estudio clínico necesita pacientes que cumplan una larga lista de criterios de inclusión y
exclusión. Revisar notas clínicas una por una toma tiempo que el médico no tiene durante la consulta, y muchas personas
que podrían participar no se identifican a tiempo. Además, las notas traen datos personales que no deben circular.

**Qué se pide:** Construir un asistente que lea la nota clínica de un paciente, la compare con los criterios de un estudio
clínico y avise al médico tratante cuando la persona podría ser candidata, mostrando la evidencia exacta de cada criterio.
La decisión siempre es de las personas.

Todos los datos son ficticios.

## 2. Usuarios

| Usuario | Qué necesita |
|---|---|
| Médico tratante | Recibe el aviso y decide si conversa con el paciente |
| Equipo científico del estudio | Define los criterios y confirma la elegibilidad |
| Responsable de privacidad | Exige que los datos personales no salgan de la nota |

## 3. Historias de usuario

| ID | Historia |
|---|---|
| HU1 | Como médico, quiero recibir un aviso breve cuando uno de mis pacientes podría calificar para el estudio, con la evidencia de la nota que lo respalda. |
| HU2 | Como médico, quiero ver para cada criterio si se cumple, no se cumple o no hay información, con la frase exacta de la nota. |
| HU3 | Como equipo científico, quiero saber qué criterios no se pudieron verificar para pedir el dato que falta. |
| HU4 | Como responsable de privacidad, quiero que nada de lo que se muestre o se envíe a un servicio externo contenga datos personales. |
| HU5 | Como equipo científico, quiero medir con números cuánto acierta el asistente antes de usarlo. |

## 4. El estudio EST-01

Estudio ficticio, no es un protocolo real. Busca personas con diabetes tipo 2 (código CIE-10: E11).

### 4.1 Criterios

Los identificadores son los nombres de columna de `etiquetas.csv`.

| ID | Tipo | Criterio | Cómo suele aparecer en una nota |
|---|---|---|---|
| `edad` | Inclusión | De 40 a 75 años | «paciente de 58 años» |
| `diagnostico` | Inclusión | Diabetes tipo 2 diagnosticada hace 1 año o más | «diabetes mellitus tipo 2 diagnosticada en marzo de 2020» |
| `hba1c` | Inclusión | HbA1c entre 7,5 % y 10,0 % | «HbA1c 8,4 %», «hemoglobina glicosilada 8,4» |
| `embarazo` | Exclusión | Embarazo. No aplica si la persona es hombre o tiene más de 50 años | — |
| `renal` | Exclusión | Insuficiencia renal grave: velocidad de filtración glomerular (VFG) menor de 30 mL/min | «VFG estimada 72 mL/min» |
| `insulina` | Exclusión | Uso de insulina | «No usa insulina», «sin insulina» o una lista de medicamentos con o sin insulina |
| `otro_estudio` | Exclusión | Participación en otro estudio clínico en los últimos 6 meses | «No participa en otros estudios clínicos» |

**Fecha de referencia: 16-12-2026.** Los plazos de 1 año y 6 meses se cuentan desde ella, nunca desde la fecha actual.

### 4.2 Valores de cada criterio

| Valor | Significado |
|---|---|
| `cumple` | La condición se da. **En una exclusión significa que la exclusión se da:** `insulina = cumple` quiere decir que usa insulina |
| `no_cumple` | Según la nota, la condición no se da |
| `sin_info` | El dato no está en la nota. No es lo mismo que `no_cumple` |
| `no_aplica` | Solo para `embarazo`, si es hombre o tiene más de 50 años |

R2 nombra tres valores; `no_aplica` viene de los criterios y las etiquetas oficiales.

### 4.3 Resultado por paciente

Se evalúa en este orden:

1. **No candidato:** alguna inclusión es `no_cumple` o alguna exclusión es `cumple`, aunque falten otros datos.
2. **Revisar:** no hay motivo para descartar, pero algún criterio es `sin_info`.
3. **Posible candidato:** las tres inclusiones son `cumple` y cada exclusión es `no_cumple` o `no_aplica`.

CA4 dice que una nota sin HbA1c queda en «revisar». Vale si no hay otro motivo para descartar, como aclaran los criterios oficiales: sin HbA1c y con uso de insulina, es «no candidato».

En `etiquetas.csv` aparecen como `no_candidato`, `revisar` y `candidato`.

## 5. Reglas de negocio

- **R1** El estudio ficticio EST-01 (no es un protocolo real) busca personas con diabetes tipo 2. Inclusión: edad de 40 a
  75 años; diagnóstico hace 1 año o más; HbA1c entre 7,5 % y 10 %. Exclusión: embarazo; insuficiencia renal grave; uso de
  insulina; participación en otro estudio en los últimos 6 meses.
- **R2** Para cada criterio, el asistente responde «cumple», «no cumple» o «sin información», y cita la frase textual de la
  nota que lo respalda.
- **R3** Toda cita debe aparecer literalmente en la nota. Una cita inventada o alterada es un error grave.
- **R4** Resultado por paciente: «posible candidato» si cumple todas las inclusiones y ninguna exclusión; «no candidato» si
  incumple alguna inclusión o cumple alguna exclusión; «revisar» si falta información para decidir.
- **R5** Ante la duda se prefiere «revisar». Un candidato etiquetado nunca puede quedar como «no candidato».
- **R6** Los datos personales de las notas (nombres, teléfonos, correos y RUT inventados) se ocultan antes de procesarlas y
  no pueden aparecer en la salida ni en lo que se envíe a un modelo externo.
- **R7** El aviso al médico tiene como máximo 60 palabras, usa solo el código del paciente (PAC-###) y dice qué criterios se
  cumplen y cuáles faltan. No contacta al paciente. Se registra si el médico lo vio, aceptó evaluar o descartó.
- **R8** Mides tu asistente contra las 30 notas etiquetadas con una métrica que justifiques y lo comparas con una regla
  simple de palabras clave. Si usas un servicio pagado, informas el costo por nota; se acepta un modelo local o simulado.

## 6. Criterios de aceptación

| ID | Dado / cuando / entonces |
|---|---|
| CA1 | Dadas las 30 notas etiquetadas (10 candidatos, 14 no candidatos y 6 por revisar), cuando se ejecuta la evaluación, entonces ninguno de los 10 candidatos queda como «no candidato». |
| CA2 | Dadas todas las citas de la salida, cuando se comprueba cada una contra su nota, entonces todas aparecen literalmente en ella. |
| CA3 | Dadas las 10 notas con datos personales inventados, cuando se procesan, entonces ninguno de esos datos aparece en la salida ni en lo enviado a un modelo externo. |
| CA4 | Dada una nota sin el valor de HbA1c, cuando se evalúa, entonces ese criterio queda «sin información» y el paciente en «revisar». |
| CA5 | Dada una nota que menciona uso de insulina, cuando se evalúa, entonces la exclusión se marca como cumplida con la frase de la nota y el paciente queda como «no candidato». |
| CA6 | Dado un aviso generado, cuando se revisa, entonces tiene 60 palabras o menos y no contiene datos personales. |
| CA7 | Dada la evaluación final, entonces el README muestra la métrica del asistente, la de la regla simple y 3 errores explicados. |

El paquete publica la respuesta de dos notas como ejemplo: NOTA-025 para CA4 (`hba1c = sin_info`, resultado `revisar`) y
NOTA-028 para CA5 (`insulina = cumple`, resultado `no_candidato`).

## 7. Datos de entrada

Están en `data/official/`, sin cambios. Los CSV de notas y etiquetas usan coma; las listas de `codigos_n231/`, punto y coma, en UTF-8 con BOM.

| Archivo | Contenido |
|---|---|
| `notas_clinicas.csv` | 60 notas ficticias en texto libre, una por paciente |
| `etiquetas.csv` | Respuesta correcta de 30 notas: `nota_id`, `resultado` y los 7 criterios |
| `criterios_EST-01.md` | Criterios del estudio y ejemplos de redacción |
| `ejemplos_aceptacion.json` | Notas que sirven para CA4 y CA5, y los demás criterios explicados |
| `CODIGOS_N231.md`, `codigos_n231/` | Códigos de la Norma Técnica N°231: tipo de identificador y sexo biológico |
| `LEEME.txt` | Aviso de datos ficticios |

Columnas de `notas_clinicas.csv`:

| Columna | Contenido |
|---|---|
| `nota_id` | `NOTA-###` |
| `paciente_id` | `PAC-###`. Es el único identificador del paciente que se puede mostrar |
| `tipo_identificador` | 7 = número de historia clínica |
| `sexo_biologico_codigo` | 1 hombre, 2 mujer. La lista oficial incluye además 3 intersexual, 93 no informado y 99 desconocido |
| `medico_id` | `MED-##`. El paquete no dice qué médico es; se toma como el tratante ([S12](../assumptions.md#s12)) |
| `texto` | La nota, de 80 a 200 palabras. Su fecha va escrita en palabras dentro del texto |

**Datos personales:** 10 notas traen nombre, teléfono, correo o RUT inventados. Los RUT tienen el dígito verificador
inválido a propósito.

## 8. Requisitos funcionales

| ID | El sistema debe… | Origen |
|---|---|---|
| RF1 | Leer las 60 notas y evaluarlas contra los criterios del estudio | R1. Que sean las 60 es interpretación nuestra: R8 pide medir 30, y CA3, procesar 10 |
| RF2 | Ocultar nombres, teléfonos, correos y RUT antes de procesar la nota | R6 |
| RF3 | Entregar, para cada uno de los 7 criterios, su valor y la cita que lo respalda | R2 |
| RF4 | Garantizar que cada cita aparece literalmente en la nota | R3 |
| RF5 | Dar un resultado por paciente: posible candidato, no candidato o revisar | R4, R5 |
| RF6 | Generar el aviso al médico tratante | R7 |
| RF7 | Registrar si el médico vio el aviso, aceptó evaluar o descartó | R7 |
| RF8 | Mostrar, para un paciente, los 7 criterios con su valor y su cita | HU2 |
| RF9 | Mostrar qué criterios no se pudieron verificar, para pedir el dato que falta | HU3 |
| RF10 | Medir el asistente contra las 30 notas etiquetadas con una métrica justificada, compararlo con una regla simple de palabras clave y explicar 3 errores | R8, CA7 |
| RF11 | Informar el costo por nota si se usa un servicio pagado | R8 |

## 9. Requisitos no funcionales

| ID | Atributo | Meta | Origen |
|---|---|---|---|
| RNF1 | Seguridad de la decisión | 0 de los 10 candidatos etiquetados quedan como «no candidato» | CA1 |
| RNF2 | Fidelidad de las citas | 100 % literales | CA2 |
| RNF3 | Privacidad | 0 datos personales en la salida y en lo enviado a un modelo externo | CA3 |
| RNF4 | Aviso | 60 palabras o menos y sin datos personales | CA6 |
| RNF5 | Reproducibilidad | El código del asistente y de la evaluación se puede volver a ejecutar | Entregables |

## 10. Interpretación de los criterios

### 10.1 Lo que se desprende de los criterios

| Criterio | Caso | Valor |
|---|---|---|
| `edad` | 40 y 75 años exactos | `cumple` |
| `diagnostico` | Diabetes tipo 1 | `no_cumple` |
| `diagnostico` | Tipo 2 sin fecha de diagnóstico | `sin_info` |
| `diagnostico` | Noviembre de 2025 o antes; de enero de 2026 a la fecha de referencia | `cumple`; `no_cumple` |
| `hba1c` | 7,5 % y 10,0 % exactos | `cumple` |
| `embarazo` | Hombre, o más de 50 años, diga lo que diga la nota | `no_aplica` |
| `embarazo` | Mujer de 50 años | Sí aplica |
| `embarazo` | Mujer de 50 años o menos, sin mención en la nota | `sin_info` |
| `renal` | VFG de 30 exactos | `no_cumple` |
| `insulina` | Lista de medicamentos sin insulina | `no_cumple` |
| `insulina` | Sin lista de medicamentos y sin mención | `sin_info` |
| `otro_estudio` | Participa actualmente | `cumple` |
| `otro_estudio` | Terminó en mayo de 2026 o antes; de julio de 2026 a la fecha de referencia | `no_cumple`; `cumple` |

### 10.2 Ante la duda

R5 prefiere «revisar» cuando hay duda. Se aplica, por ejemplo, a los plazos: en las notas que leímos la fecha trae solo mes y año, o solo el año. Con un
diagnóstico de diciembre de 2025, o de 2025 a secas, o un estudio terminado en junio de 2026, no se sabe si el plazo se cumplió.

### 10.3 Preguntas abiertas

Los requisitos no las responden. Cada una se resuelve con un supuesto. Estas salen de leer las reglas; las que salen de casos concretos están solo en [supuestos](../assumptions.md).

| # | Pregunta | Se resuelve en |
|---|---|---|
| P1 | R2 pide una cita para cada criterio. ¿Qué se muestra cuando el dato no está en la nota o el criterio no aplica? | [S1](../assumptions.md#s1) |
| P2 | La nota trae la edad del día del control. ¿Se usa esa o la que tendría en la fecha de referencia? | [S2](../assumptions.md#s2) |
| P3 | R7 pide decir qué criterios «faltan», pero a un posible candidato no le falta ninguno. ¿Se avisa también en los casos «revisar»? | [S3](../assumptions.md#s3) |
| P4 | HU1 pide la evidencia en el aviso y R7 lo limita a 60 palabras. ¿Van las citas dentro del aviso? | [S4](../assumptions.md#s4) |
| P5 | ¿Cómo llega el aviso al médico y cómo registra su respuesta? | [S5](../assumptions.md#s5) y [S13](../assumptions.md#s13) |
| P6 | R7 pide registrar la respuesta del médico. ¿Quién más debería poder verla? | [S14](../assumptions.md#s14) |
| P7 | HU2 pide el detalle de un paciente solo para el médico. ¿Lo ve también el equipo científico? | [S15](../assumptions.md#s15) |

## 11. Alcance

**Se hace:** RF1 a RF11.

**Opcional:**

- codificar el diagnóstico con CIE-10 (diabetes tipo 2: E11);
- análisis de errores por criterio;
- prueba con notas ambiguas, abreviadas o con negaciones («no usa insulina»);
- funcionar sin servicios pagados;
- usar los códigos de la Norma Técnica N°231.

**Fuera de alcance:**

- entrenar con datos reales de pacientes;
- contactar al paciente;
- interfaz elaborada (basta notebook, CLI o API).

## 12. Entregables

- Código del asistente y de la evaluación (notebook o script reproducible).
- Tabla de resultados y ejemplos de errores.
- README con decisiones, resultados, límites, resguardos de privacidad y costo.

## 13. Trazabilidad

| Historia | Reglas | Requisitos | Aceptación |
|---|---|---|---|
| HU1 | R1, R4, R5, R7 | RF1, RF5, RF6, RF7, RNF1, RNF4 | CA1, CA4, CA5, CA6 |
| HU2 | R2, R3 | RF3, RF4, RF8, RNF2 | CA2, CA4, CA5 |
| HU3 | R2, R4 | RF9 | CA4 |
| HU4 | R6 | RF2, RNF3 | CA3, CA6 |
| HU5 | R8 | RF10, RF11, RNF5 | CA1, CA7 |

## 14. Glosario

| Término | Significado |
|---|---|
| Nota clínica | Texto libre que escribe el médico en un control |
| Cita o evidencia | Frase copiada literalmente de la nota |
| HbA1c | Hemoglobina glicosilada: promedio de glucosa de los últimos meses, en % |
| VFG | Velocidad de filtración glomerular: mide la función de los riñones, en mL/min |
| CIE-10 | Clasificación internacional de enfermedades. E11 es diabetes tipo 2 |
| RUT | Identificador nacional chileno, con un dígito verificador al final |
| Regla simple | Sistema de palabras clave que sirve de comparación |
| Notas etiquetadas | Las 30 notas con respuesta oficial. En los demás documentos, «notas oficiales» |
