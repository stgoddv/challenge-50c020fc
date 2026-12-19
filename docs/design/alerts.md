# Avisar al médico y registrar su respuesta

Toma un resultado ya guardado, arma un aviso corto y lo guarda. Después registra qué hizo el médico con él. Todo es código, sin modelo.

- **Propósito:** que el médico se entere a tiempo y decida con evidencia, sin leer la nota completa.
- **Usuarios:** el médico tratante lo recibe y responde. Indirectos: el equipo científico, que necesita saber qué dato falta, y el responsable de
  privacidad.
- **Entra:** el resultado guardado (códigos, 7 criterios con cita, resultado) y, después, la respuesta del médico. **Sale:** el aviso y su estado:
  generado, visto, aceptó evaluar o descartó.

## Qué debe cumplir

| Origen | Qué exige |
|---|---|
| R7, RF6, CA6, RNF4 | 60 palabras o menos, solo el código `PAC-###`, y decir qué criterios se cumplen y cuáles faltan |
| HU1 | Incluir la evidencia de la nota |
| R3, CA2 | Que esa evidencia sea literal |
| R6, CA3, HU4 | Ningún dato personal |
| R7, RF7 | Registrar si el médico lo vio, aceptó evaluar o descartó |
| R7 | No contactar al paciente |
| [S3, S4, S5](../assumptions.md#preguntas-para-los-médicos-tratantes) | Avisar también en «revisar»; citas dentro de las 60 palabras; se genera y guarda, no se envía |

## Riesgos que guían el diseño

1. **No caber en 60 palabras** con los criterios y sus citas.
2. **Confundir al médico:** `insulina = cumple` significa que usa insulina y queda excluido. El aviso lo dice en lenguaje normal.
3. **Parecer una decisión:** dice «podría calificar», no «es candidato».
4. **Llegar al médico equivocado,** si `medico_id` no es el tratante ([S12](../assumptions.md#s12)).
5. **Avisar de más:** con muchos «revisar», el médico deja de mirarlos.
6. **Duplicar avisos o perder respuestas,** si una nota se vuelve a evaluar o el médico cambia de opinión.

## Cuándo se ejecuta

Los requisitos no lo definen. Se parte siempre de un **resultado ya guardado** y se generan solo los avisos que faltan. Así, cambiar quién lo llama no cambia lo
que hace ([D70](minor-decisions.md#d70)).

Se construye un comando que genera los avisos pendientes, solo o justo después de evaluar.

| # | Paso | Cuándo | Entra | Sale |
|---|---|---|---|---|
| 1 | Seleccionar | Al generar avisos | Resultados guardados | Resultados que necesitan aviso |
| 2 | Redactar | Al generar avisos | Un resultado | Texto de 60 palabras o menos |
| 3 | Guardar | Al generar avisos | Texto y códigos | Aviso «generado» |
| 4 | Registrar respuesta | Cuando responde el médico | Aviso y respuesta | Respuesta guardada con su fecha |

**No hay un paso que vuelva a revisar el aviso.** Se arma solo con lo ya verificado y una plantilla fija, y CA6 se comprueba en las pruebas
([D73](minor-decisions.md#d73)).

## Paso 1. Seleccionar

| Resultado | ¿Aviso? | Por qué |
|---|---|---|
| Posible candidato | Sí | Lo pide HU1 |
| Revisar | Sí, diciendo qué falta | S3 |
| No candidato | No | No hay nada que evaluar ([D71](minor-decisions.md#d71)) |
| No procesada | No | No tiene resultado; la mira alguien técnico |

- **Criterios de aceptación:**
  - selecciona todos los posibles candidatos y los «revisar», y ningún otro (R7, S3);
  - correr el comando dos veces sobre la misma corrida no repite avisos;
  - solo trabaja sobre una corrida del asistente, nunca de la regla simple, y la corrida se indica siempre ([D82](minor-decisions.md#d82));
  - rechaza una corrida que quedó a medias ([D76](minor-decisions.md#d76)).
- **Si falla:** no se genera ninguno y se informa el error. Los resultados no se pierden y se puede volver a correr.
- **Qué no hace:** no cambia el resultado ni ordena a los pacientes por prioridad.
- **Origen:** R7, RF6, S3. No repetir avisos es nuestro.

## Paso 2. Redactar

- **Entra:** código del paciente, resultado, y los 7 criterios con su valor, su fragmento y, si falta el dato, el motivo: no está, dudoso, incompleto (con la parte que
  falta) o no verificado. Si no aplica, por qué. **Sale:** el texto del aviso.
- **Criterios de aceptación:**
  - todos los avisos tienen 60 palabras o menos, contadas por espacios, con cualquier combinación de criterios, motivos y citas (R7, CA6);
  - identifica al paciente solo con su código `PAC-###` (R7);
  - dice qué criterios se cumplen y cuáles faltan, con el motivo de cada faltante (R7). No dice que un dato falta si la nota lo trae pero es dudoso o no se pudo
    verificar: en ese caso pide confirmarlo;
  - toda cita que aparece es literal y no está cortada por la mitad de una palabra o un dato (R3, HU1);
  - si un criterio no tiene fragmento corto, usa la frase completa; si el diagnóstico tiene dos citas, una del tipo y otra de la fecha, usa las dos. Si no caben, actúa el resguardo;
  - no contiene datos personales (R6, CA6);
  - usa lenguaje normal: no aparecen valores internos ([D74](minor-decisions.md#d74));
  - dice que podría calificar y que la decisión es del médico, nunca que es candidato.
- **Si falla:** ese aviso no se guarda y se informa el error. Los demás siguen ([D81](minor-decisions.md#d81)).
- **Qué no hace:** no evalúa, no decide y no altera las citas.
- **Origen:** R7, R3, R6, HU1, CA6, RF6, S4.

### Cómo se ve

Ejemplos con pacientes inventados. Es el punto de partida de la plantilla.

| Caso | Palabras | Texto |
|---|---|---|
| Posible candidato | 52 | PAC-901 podría calificar para el estudio EST-01. Se cumple: «Paciente hombre de 57 años», «Diabetes mellitus tipo 2 diagnosticada en noviembre de 2021», «HbA1c 9,0 %». Exclusiones que no se dan: «VFG estimada 73 mL/min», «No usa insulina», «No participa en otros estudios clínicos»; embarazo no aplica (hombre). La decisión es suya. |
| Falta un dato | 58 | PAC-904 podría calificar para el estudio EST-01, pero falta la HbA1c: no está en la nota. Se cumple: «Paciente mujer de 55 años», «Diabetes mellitus tipo 2 diagnosticada en abril de 2018». Exclusiones que no se dan: «VFG estimada 97 mL/min», «No usa insulina», «No participa en otros estudios clínicos»; embarazo no aplica (edad). La decisión es suya. |
| Un dato dudoso | 56 | PAC-906 podría calificar para el estudio EST-01. Confirmar uso de insulina: «Insulina suspendida, evaluar reinicio». Se cumple: «Paciente hombre de 61 años», «Diabetes tipo 2 diagnosticada en marzo de 2020», «HbA1c 8,4 %». Exclusiones que no se dan: «VFG estimada 72 mL/min», «No participa en otros estudios clínicos»; embarazo no aplica (hombre). La decisión es suya. |
| Un dato incompleto | 55 | PAC-907 podría calificar para el estudio EST-01, pero falta la fecha de diagnóstico: «Diabetes mellitus tipo 2 en control regular». Se cumple: «Paciente hombre de 61 años», «HbA1c 9,3 %». Exclusiones que no se dan: «VFG estimada 86 mL/min», «Sin insulina», «No participa en otros estudios clínicos»; embarazo no aplica (hombre). La decisión es suya. |
| Un dato no verificado y otro ausente | 50 | PAC-908 podría calificar para el estudio EST-01. Confirmar HbA1c: no se pudo verificar. Falta en la nota: otro estudio. Se cumple: «Paciente hombre de 52 años», «Diabetes tipo 2 diagnosticada en 2019». Exclusiones que no se dan: «VFG 64 mL/min», «Sin insulina»; embarazo no aplica (hombre). La decisión es suya. |
| Faltan cuatro datos | 47 | PAC-905 podría calificar para el estudio EST-01, pero la nota no dice: embarazo, función renal (VFG), uso de insulina ni participación en otro estudio. Se cumple: «Paciente mujer de 46 años», «Diabetes mellitus tipo 2 diagnosticada en mayo de 2023», «HbA1c 7,8 %». La decisión es suya. |
| Se sacó una cita para caber | 52 | PAC-903 podría calificar para el estudio EST-01. Se cumple: «Paciente mujer de 44 años», «Diabetes mellitus tipo 2 diagnosticada en marzo de 2020», «HbA1c 8,1 %». Exclusiones que no se dan: «Test de embarazo negativo», «VFG estimada 88 mL/min», insulina (ver detalle), «No participa en otros estudios clínicos». La decisión es suya. |
| Cuatro datos con problemas, sin ninguna cita | 43 | PAC-909 podría calificar para el estudio EST-01. Confirmar: uso de insulina y HbA1c. Falta en la nota: fecha de diagnóstico y otro estudio. Se cumple: edad. Exclusiones que no se dan: función renal; embarazo no aplica (hombre). Ver detalle. La decisión es suya. |

El título es «Exclusiones que no se dan» y no «Sin exclusiones», que sería falso si una está por confirmar.

### Que siempre quepa

- La plantilla tiene un texto para posible candidato y otro para «revisar» ([D15](../decisions.md#d15)).
- **Resguardo:** si el aviso pasa de 60 palabras, se saca la cita más larga y se dice «ver detalle»; se repite hasta que quepa ([D72](minor-decisions.md#d72)). Nunca omite lo que falta, el código del
  paciente ni que la decisión es del médico.
- **Qué se pierde:** la cita más larga podría ser justo la que hay que confirmar, como «Insulina suspendida, evaluar reinicio». El médico la ve en el detalle.
- **Punto de partida:** 13 avisos de ejemplo, escritos antes de construir. Los 8 de la tabla tienen entre 43 y 58 palabras. Tres de los 13 se pasaron antes de aplicar el resguardo: uno con la lista de medicamentos
  completa, uno con varias frases dudosas y uno con frases largas en las exclusiones. En las 30 notas sin etiqueta, las citas más cortas posibles suman entre 24 y 34 palabras y el
  texto fijo unas 18 a 25, así que sin listas de medicamentos el peor caso estimado es de unas 59 ([T1](../process/technical-debt.md#t1)).
- **Si salen todas las citas, debería caber:** dos casos dieron 43 y 44. Se probará con todas las combinaciones de valores y motivos.

## Paso 3. Guardar

- **Entra:** el texto y el resultado del que salió, que lleva al paciente y al médico. **Sale:** el aviso guardado, con su fecha y el estado «generado».
- **Criterios de aceptación:**
  - queda asociado al médico de la nota y al resultado del que salió;
  - cada nota tiene como máximo un aviso por corrida;
  - se puede saber qué avisos tiene un médico y en qué estado están (RF7). Los lee con [«mis avisos»](queries.md#vista-1-mis-avisos).
- **Si falla:** no queda un aviso a medias, se informa el error y se puede volver a correr.
- **Qué no hace:** no lo envía por ningún medio (S5) ni contacta al paciente (R7).
- **Origen:** R7, RF6, S5.

## Paso 4. Registrar la respuesta

- **Entra:** la corrida, el `PAC-###` y la respuesta: lo vio, aceptó evaluar o descartó. El aviso no necesita código propio, porque hay uno por paciente en cada
  corrida ([D77](minor-decisions.md#d77)). **Sale:** la respuesta guardada con su fecha.
- **Criterios de aceptación:**
  - se pueden registrar las tres respuestas (R7, RF7);
  - rechaza otra respuesta o un aviso que no existe;
  - si el médico cambia de opinión, queda la historia completa y vale la última decisión ([D78](minor-decisions.md#d78));
  - registrar «visto» después de aceptar o descartar no anula esa decisión.
- **Si falla:** no se registra nada, se informa el motivo y el aviso queda como estaba.
- **Qué no hace:** nunca responde por el médico, no contacta al paciente y no pide texto libre ([D79](minor-decisions.md#d79)).
- **Origen:** R7, RF7, R6. Cómo se registra es [S13](../assumptions.md#s13).

No se comprueba quién responde, porque no hay control de acceso ([D83](minor-decisions.md#d83)).

## Si la nota se vuelve a evaluar

Ocurre en cada corrida nueva. Los avisos pertenecen a su corrida ([D80](minor-decisions.md#d80)): los que valen son los de la corrida que se consulta, y la respuesta queda en el
aviso que el médico vio.
