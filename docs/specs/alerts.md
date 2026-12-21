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

Los requisitos no lo definen. Los avisos se crean al terminar `evaluate` con el asistente, apenas la corrida queda guardada ([D146](minor-decisions.md#d146)). Una corrida que solo sirve para comparar no los crea: la de la regla simple y la que se pide sin confirmar los datos (`--verify none`). Se parte siempre de un **resultado ya guardado** y se
generan solo los que faltan: si algo falla, la corrida no se pierde y se crean después con `generate-alerts`.

| Comando | Qué hace |
|---|---|
| `generate-alerts --run 7` | Genera y guarda los avisos que faltan de una corrida, y dice cuántos. Hace falta solo si no se pudieron crear al evaluar, o si la corrida es de antes de que se crearan solos |
| `respond-alert --run 7 --patient PAC-012 --response seen` | Registra la respuesta: `seen` (lo vio), `accepted` (aceptó evaluar) o `dismissed` (descartó) |
| `show-patient --run 7 --patient PAC-012 --doctor MED-03` | Muestra el [detalle](queries.md#vista-2-detalle-de-un-paciente) a su médico, y registra que vio el aviso |

| # | Paso | Cuándo | Entra | Sale |
|---|---|---|---|---|
| 1 | Seleccionar | Al generar avisos | Resultados guardados | Resultados que necesitan aviso |
| 2 | Redactar | Al generar avisos | Un resultado | Texto de 60 palabras o menos |
| 3 | Guardar | Al generar avisos | Todos los textos y sus códigos | Avisos «generados» |
| 4 | Registrar respuesta | Cuando el médico abre al paciente, o responde | Aviso y respuesta | Respuesta guardada con su fecha |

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
  - correr `generate-alerts` sobre una corrida que ya tiene sus avisos no los repite;
  - solo trabaja sobre una corrida del asistente, nunca de la regla simple, y la corrida se indica siempre ([D82](minor-decisions.md#d82)).
- **Si falla:** no se genera ninguno y se informa el error: `not_an_assistant_run` si la corrida es de la regla simple, y `not_a_verified_run` si se hizo sin confirmar los datos (`--verify none`). Los resultados no se pierden y se puede volver a correr.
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
  - si un criterio tiene dos citas, como el tipo y la fecha del diagnóstico, usa las dos y antepone su nombre: una fecha sola no dice de qué es. También lo antepone si la cita no trae una palabra del criterio, como «8,4 %» o una lista de
    medicamentos que no menciona la insulina (R7);
  - un criterio que excluye no tiene lugar en el aviso. Si llega uno, es un error de programación y no se muestra como bueno;
  - no contiene datos personales (R6, CA6);
  - usa lenguaje normal: no aparecen valores internos ([D74](minor-decisions.md#d74));
  - dice que podría calificar y que la decisión es del médico, nunca que es candidato.
- **Si falla:** no se guarda ningún aviso de la corrida y se informa el error ([D130](minor-decisions.md#d130)).
- **Qué no hace:** no evalúa, no decide y no altera las citas.
- **Origen:** R7, R3, R6, HU1, CA6, RF6, S4.

### Cómo se ve

Una sola plantilla, en este orden. Un grupo vacío no aparece ([D131](minor-decisions.md#d131)):

| Grupo | Qué lleva |
|---|---|
| Confirmar, es dudoso | El nombre del criterio y sus frases |
| Confirmar, no se pudo verificar | El nombre, sin frase |
| Falta en la nota | El nombre o, si es incompleto, la parte que falta y su frase |
| Se cumple | Las citas de las inclusiones |
| Exclusiones que no se dan | Las citas de las exclusiones. El embarazo, si no aplica, con su motivo |

El último título no es «Sin exclusiones», que sería falso si una está por confirmar.

Los tres primeros ejemplos salen de las notas sin etiqueta, y los otros dos, de los [casos propios](../../data/trap-cases/README.md), todos con el modelo:

| Caso | Palabras | Texto |
|---|---|---|
| Posible candidato | 54 | PAC-302 podría calificar para el estudio EST-01. Se cumple: «59 años», diagnóstico («Diabetes mellitus tipo 2», «noviembre de 2023»), «HbA1c 8,6 %». Exclusiones que no se dan: embarazo (no aplica: edad), «VFG estimada 80 mL/min», «Sin insulina», participación en otro estudio («Participó en un estudio», «terminó en enero de 2025»). La decisión es suya. |
| Falta un dato | 52 | PAC-340 podría calificar para el estudio EST-01. Falta en la nota: uso de insulina. Se cumple: «47 años», diagnóstico («Diabetes mellitus tipo 2», «marzo de 2023»), «HbA1c 7,7 %». Exclusiones que no se dan: «Test de embarazo negativo», «VFG estimada 82 mL/min», «No participa en otros estudios clínicos». La decisión es suya. |
| Un dato incompleto | 51 | PAC-358 podría calificar para el estudio EST-01. Falta en la nota: la fecha del diagnóstico («Diabetes mellitus tipo 2»). Se cumple: «61 años», «HbA1c 9,3 %». Exclusiones que no se dan: embarazo (no aplica: hombre), «VFG estimada 86 mL/min», «Sin insulina», «No participa en otros estudios clínicos». La decisión es suya. |
| Un dato no verificado | 53 | PAC-911 podría calificar para el estudio EST-01. Confirmar, no se pudo verificar: uso de insulina. Se cumple: «54 años», diagnóstico («Diabetes tipo 2», «mayo de 2017»), «HbA1c 8.3 %». Exclusiones que no se dan: embarazo (no aplica: edad), «velocidad de filtración glomerular 79 mL/min», «No participa en estudios clínicos.». La decisión es suya. |
| Un dato dudoso, y salió una cita | 57 | PAC-910 podría calificar para el estudio EST-01. Confirmar, es dudoso: uso de insulina («insulina NPH 10 UI», «No usa insulina»). Se cumple: «49 años», diagnóstico («diabetes mellitus tipo 2», «octubre de 2020»), «hemoglobina glicosilada 8,9». Exclusiones que no se dan: «Test de embarazo negativo», «VFG 91 mL/min», participación en otro estudio. Ver detalle. La decisión es suya. |

### Que siempre quepa

- **Resguardo:** si el aviso pasa de 60 palabras, salen las citas del criterio que más palabras suma, y en su lugar queda su nombre. Se repite hasta que quepa, y al final se dice una vez «Ver detalle»
  ([D72](minor-decisions.md#d72)). Nunca omite lo que falta, el código del paciente ni que la decisión es del médico.
- **Qué se pierde:** la cita más larga podría ser justo la que hay que confirmar, como «Insulina suspendida». El médico la ve en el detalle.
- **Siempre cabe:** sin ninguna cita, el aviso más largo tiene 56 palabras. Una prueba recorre las 64.512 combinaciones de valores y motivos que dan las reglas.
- **Cuánto se usa:** en las 30 notas sin etiqueta, los 16 avisos tienen entre 47 y 54 palabras y ninguno perdió una cita. En los 14 casos propios de ajuste, que traen frases más largas, 3 de 10.

## Paso 3. Guardar

- **Entra:** los textos de la corrida y los resultados de los que salieron, que llevan al paciente y al médico. **Sale:** los avisos guardados, con su fecha y el estado «generado».
- **Criterios de aceptación:**
  - se guardan todos en una sola transacción, o ninguno ([D130](minor-decisions.md#d130));
  - cada uno queda asociado al médico de la nota y al resultado del que salió;
  - cada nota tiene como máximo un aviso por corrida;
  - se puede saber qué avisos tiene un médico y en qué estado están (RF7). Los lee con [«mis avisos»](queries.md#vista-1-mis-avisos).
- **Si falla:** no queda ningún aviso nuevo, se informa el error y se puede volver a correr.
- **Qué no hace:** no los envía por ningún medio (S5) ni contacta al paciente (R7).
- **Origen:** R7, RF6, S5.

## Paso 4. Registrar la respuesta

- **Entra:** la corrida, el `PAC-###` y la respuesta: lo vio, aceptó evaluar o descartó. El aviso no necesita código propio, porque hay uno por paciente en cada
  corrida ([D77](minor-decisions.md#d77)). **Sale:** la respuesta guardada con su fecha.
- **Criterios de aceptación:**
  - se pueden registrar las tres respuestas (R7, RF7);
  - rechaza otra respuesta, o un aviso que no existe (`alert_not_found`);
  - si el médico cambia de opinión, queda la historia completa y vale la última decisión ([D78](minor-decisions.md#d78));
  - registrar «visto» después de aceptar o descartar no anula esa decisión;
  - cuando el médico abre el detalle de un paciente suyo, se registra «visto» sin otro paso, y solo si el aviso no tiene ninguna respuesta ([D148](minor-decisions.md#d148)). Si el paciente es de otro médico, se rechaza
    (`not_a_patient_of_doctor`), sin decir de quién es. Si no tiene aviso, no se registra nada.
- **Si falla:** no se registra nada, se informa el motivo y el aviso queda como estaba. Al abrir un paciente, el detalle se muestra igual.
- **Qué no hace:** nunca decide por el médico: abrir un paciente registra que lo vio, no que aceptó o descartó. Tampoco contacta al paciente ni pide texto libre ([D79](minor-decisions.md#d79)).
- **Origen:** R7, RF7, R6. Cómo se registra es [S13](../assumptions.md#s13).

No se comprueba quién responde, porque no hay control de acceso ([D83](minor-decisions.md#d83)).

## Si la nota se vuelve a evaluar

Ocurre en cada corrida nueva. Los avisos pertenecen a su corrida ([D80](minor-decisions.md#d80)): los que valen son los de la corrida que se consulta, y la respuesta queda en el
aviso que el médico vio.
