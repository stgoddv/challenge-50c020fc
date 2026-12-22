# Requisitos

Este documento describe qué debe hacer el sistema. Las historias de usuario, las reglas (R1 a R8) y los criterios de aceptación (CA1 a CA7) son los textos originales. Lo que esos textos no aclaran se resolvió con [supuestos](assumptions.md).

## El problema

En un centro ficticio, un estudio clínico necesita pacientes que cumplan una larga lista de criterios de inclusión y exclusión. Revisar notas clínicas una por una toma tiempo que el médico no tiene durante la consulta, y muchas personas que podrían participar no se identifican a tiempo. Además, las notas traen datos personales que no deben circular.

Se pide un asistente que lea la nota de un paciente, la compare con los criterios del estudio y avise al médico tratante cuando la persona podría ser candidata, mostrando la evidencia de cada criterio. La decisión siempre es de las personas.

## Usuarios e historias

Hay tres usuarios: el médico tratante, que recibe el aviso y decide si conversa con el paciente; el equipo científico, que define los criterios y confirma la elegibilidad; y el responsable de privacidad.

- **HU1.** Como médico, quiero recibir un aviso breve cuando uno de mis pacientes podría calificar para el estudio, con la evidencia de la nota que lo respalda.
- **HU2.** Como médico, quiero ver para cada criterio si se cumple, no se cumple o no hay información, con la frase exacta de la nota.
- **HU3.** Como equipo científico, quiero saber qué criterios no se pudieron verificar para pedir el dato que falta.
- **HU4.** Como responsable de privacidad, quiero que nada de lo que se muestre o se envíe a un servicio externo contenga datos personales.
- **HU5.** Como equipo científico, quiero medir con números cuánto acierta el asistente antes de usarlo.

## El estudio EST-01

Busca personas con diabetes tipo 2 (código CIE-10: E11). Los plazos se cuentan desde la fecha de referencia, el 16-12-2026, y no desde la fecha actual.

| Criterio | Tipo | Condición |
|---|---|---|
| `edad` | Inclusión | De 40 a 75 años |
| `diagnostico` | Inclusión | Diabetes tipo 2 diagnosticada hace 1 año o más |
| `hba1c` | Inclusión | HbA1c, el promedio de glucosa de los últimos meses, entre 7,5 % y 10,0 % |
| `embarazo` | Exclusión | Embarazo. No aplica si es hombre o tiene más de 50 años |
| `renal` | Exclusión | Insuficiencia renal grave: velocidad de filtración glomerular (VFG) menor de 30 mL/min |
| `insulina` | Exclusión | Uso de insulina |
| `otro_estudio` | Exclusión | Participación en otro estudio clínico en los últimos 6 meses |

Cada criterio puede quedar como `cumple`, `no_cumple`, `sin_info` (el dato no está en la nota o es dudoso) o, solo en el caso del embarazo, `no_aplica`. En una exclusión, `cumple` significa que la exclusión se da: `insulina = cumple` quiere decir que el paciente usa insulina y queda fuera.

Con esos valores se clasifica al paciente, en este orden:

1. **No candidato,** si no cumple alguna inclusión o si se da alguna exclusión, aunque falten otros datos.
2. **Revisar,** si no hay motivo para descartarlo pero falta información en algún criterio.
3. **Posible candidato,** si cumple todas las inclusiones y ninguna exclusión.

## Reglas de negocio

- **R1** El estudio ficticio EST-01 (no es un protocolo real) busca personas con diabetes tipo 2. Inclusión: edad de 40 a 75 años; diagnóstico hace 1 año o más; HbA1c entre 7,5 % y 10 %. Exclusión: embarazo; insuficiencia renal grave; uso de insulina; participación en otro estudio en los últimos 6 meses.
- **R2** Para cada criterio, el asistente responde «cumple», «no cumple» o «sin información», y cita la frase textual de la nota que lo respalda.
- **R3** Toda cita debe aparecer literalmente en la nota. Una cita inventada o alterada es un error grave.
- **R4** Resultado por paciente: «posible candidato» si cumple todas las inclusiones y ninguna exclusión; «no candidato» si incumple alguna inclusión o cumple alguna exclusión; «revisar» si falta información para decidir.
- **R5** Ante la duda se prefiere «revisar». Un candidato etiquetado nunca puede quedar como «no candidato».
- **R6** Los datos personales de las notas (nombres, teléfonos, correos y RUT inventados) se ocultan antes de procesarlas y no pueden aparecer en la salida ni en lo que se envíe a un modelo externo.
- **R7** El aviso al médico tiene como máximo 60 palabras, usa solo el código del paciente (PAC-###) y dice qué criterios se cumplen y cuáles faltan. No contacta al paciente. Se registra si el médico lo vio, aceptó evaluar o descartó.
- **R8** Mides tu asistente contra las 30 notas etiquetadas con una métrica que justifiques y lo comparas con una regla simple de palabras clave. Si usas un servicio pagado, informas el costo por nota; se acepta un modelo local o simulado.

## Criterios de aceptación

| ID | Dado / cuando / entonces |
|---|---|
| CA1 | Dadas las 30 notas etiquetadas (10 candidatos, 14 no candidatos y 6 por revisar), cuando se ejecuta la evaluación, entonces ninguno de los 10 candidatos queda como «no candidato». |
| CA2 | Dadas todas las citas de la salida, cuando se comprueba cada una contra su nota, entonces todas aparecen literalmente en ella. |
| CA3 | Dadas las 10 notas con datos personales inventados, cuando se procesan, entonces ninguno de esos datos aparece en la salida ni en lo enviado a un modelo externo. |
| CA4 | Dada una nota sin el valor de HbA1c, cuando se evalúa, entonces ese criterio queda «sin información» y el paciente en «revisar». |
| CA5 | Dada una nota que menciona uso de insulina, cuando se evalúa, entonces la exclusión se marca como cumplida con la frase de la nota y el paciente queda como «no candidato». |
| CA6 | Dado un aviso generado, cuando se revisa, entonces tiene 60 palabras o menos y no contiene datos personales. |
| CA7 | Dada la evaluación final, entonces el README muestra la métrica del asistente, la de la regla simple y 3 errores explicados. |

Las pruebas de cada criterio, de CA1 a CA6, se pueden correr por separado, por ejemplo con `uv run pytest -k ca3`. El resultado de cada uno está en [evaluación](evaluation.md#criterios-de-aceptación).

## Interpretación de los criterios

Estos son los casos en que es fácil equivocarse. Todos se desprenden de los criterios del estudio y están cubiertos por pruebas.

| Criterio | Caso | Valor |
|---|---|---|
| `edad` | 40 y 75 años exactos | `cumple` |
| `diagnostico` | Diabetes tipo 1 | `no_cumple` |
| `diagnostico` | Tipo 2 sin fecha, o de diciembre de 2025 | `sin_info` |
| `diagnostico` | Tipo 2 de noviembre de 2025 o antes | `cumple` |
| `diagnostico` | Tipo 2 desde enero de 2026 | `no_cumple` |
| `hba1c` | 7,5 % y 10,0 % exactos | `cumple` |
| `embarazo` | Mujer de 50 años, sin mención en la nota | `sin_info` |
| `renal` | VFG de 30 exactos | `no_cumple` |
| `insulina` | Lista de medicamentos que no trae insulina | `no_cumple` |
| `insulina` | Sin mención y sin lista de medicamentos | `sin_info` |
| `otro_estudio` | Participa hoy, o terminó desde julio de 2026 | `cumple` |
| `otro_estudio` | Terminó en junio de 2026 | `sin_info` |
| `otro_estudio` | Terminó en mayo de 2026 o antes | `no_cumple` |

Diciembre de 2025 y junio de 2026 quedan sin información porque las notas traen solo el mes y el año, y con eso no se puede saber si el plazo se cumplió.

## Alcance

Además de lo anterior, se incluyeron los opcionales: codificar el diagnóstico con CIE-10, analizar los errores por criterio, probar con notas ambiguas, abreviadas o con negaciones, y funcionar sin servicios pagados.

Quedan fuera de alcance entrenar con datos reales de pacientes, contactar al paciente y construir una interfaz elaborada.

Los datos de entrada están en `data/official/`, sin cambios: 60 notas de 80 a 200 palabras, las respuestas de 30 de ellas, los criterios del estudio y los códigos de la Norma Técnica N°231.
