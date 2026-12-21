# Medir el asistente

Toma corridas **ya guardadas**, las compara con las respuestas esperadas y comprueba las condiciones obligatorias. **No ejecuta el asistente**
([D90](minor-decisions.md#d90)):

```
evaluar las notas    → crea la corrida 7 y sus avisos
medir la corrida 7   → compara y reporta
```

Y otro comando pone varias corridas ya medibles [en una sola tabla](#comparar-varias-corridas).

Se miden corridas del asistente y de la regla simple. El programa no calcula el costo, porque ninguno de los dos modelos cobra por llamada. Los tokens están en la grabación, y con ellos se hizo a mano una
[estimación por estrategia](../../reports/README.md#cuánto-cuesta-cada-estrategia), como si Claude se pagara por uso.

- **Propósito:** saber con números cuánto acierta el asistente antes de usarlo, y cómo le va frente a una regla simple.
- **Usuario:** equipo científico (HU5).
- **Entra:** una corrida del asistente con sus avisos, una de la regla simple, las respuestas esperadas y, si las hay, las repeticiones del asistente. **Sale:** un reporte.
- **Qué se mide y con qué mínimos no se define aquí,** sino en el [plan de evaluación](evaluation-plan.md). Este flujo lo aplica.

## Qué debe cumplir

| Origen | Qué exige | Dónde se cubre |
|---|---|---|
| R8, RF10 | Medir con las 30 etiquetadas y comparar con una regla simple | Paso 2 |
| CA1, CA4, CA5 | Ningún candidato descartado; HbA1c ausente; uso de insulina | Paso 2, contra respuestas |
| CA2, CA3, CA6, R7 | Citas literales, sin datos personales, avisos completos de 60 palabras o menos | Paso 2, sobre todas las notas |
| R8, RF11 | Costo por nota, si el servicio es pagado | Paso 3 |
| CA7 | Ambas métricas y 3 errores explicados en el README | Paso 3, y una persona |
| RNF5 | Que se pueda volver a ejecutar | Medir una corrida guardada da siempre lo mismo, con el mismo código |

## Riesgos que guían el diseño

1. **Contaminar la medición** mirando las 30 notas antes de tiempo.
2. **Una regla simple hecha para perder,** que haría ver mejor al asistente.
3. **Medir algo distinto de lo que se usa.**
4. **Comprobar la privacidad con las mismas reglas que la aplican:** no vería lo que ellas no ven.
5. **Aprobar en vacío:** si no hay avisos, «todos cumplen» es cierto y no dice nada.

## Paso 1. Cargar

- **Entra:** los identificadores de las corridas y las respuestas esperadas. **Sale:** pares nota a nota, listos para comparar.
- **De dónde salen las respuestas.** Se eligen según el archivo que leyó la corrida. Las oficiales, además, hay que pedirlas ([D123](minor-decisions.md#d123)):

  | La corrida leyó | Se compara con |
  |---|---|
  | Un archivo de notas propias | La respuesta escrita junto a cada nota ([D121](minor-decisions.md#d121)) |
  | `notas_clinicas.csv` | Nuestras respuestas para las 30 notas sin etiqueta, en `data/expected/unlabeled-notes.csv` |
  | `notas_clinicas.csv`, y se mide con `--official` | `etiquetas.csv`. Así se hizo la [medición oficial](#la-medición-oficial) |

- **Criterios de aceptación:**
  - medir contra las respuestas oficiales exige una opción explícita. Con una corrida de notas propias, se detiene (`official_notes_required`);
  - toda nota con respuesta esperada está en la corrida. Si falta, se informa y cuenta como error;
  - una nota «no procesada» cuenta como error y se informa aparte;
  - es el único lugar que lee las **respuestas** oficiales. Evaluar puede leer solo los códigos de nota, para elegir cuáles procesar;
  - sirve igual para las notas oficiales y para las propias, cambiando las respuestas esperadas;
  - las columnas se leen por su nombre. Si falta una, o si una palabra no es de las oficiales, se detiene: con columnas corridas saldrían cifras creíbles pero falsas. El error no dice la nota ni el valor;
  - dos corridas se comparan solo si leyeron el mismo archivo, con las mismas notas, el mismo texto y la misma versión del código, y si la segunda es de la regla simple ([D124](minor-decisions.md#d124));
  - una repetición cumple lo mismo, es del mismo modelo, confirmó los datos de la misma forma y tiene **otras respuestas grabadas**: dos corridas evaluadas desde la misma grabación, o desde una copia, coinciden siempre, y no probarían nada.
- **Si falla:** si no se indica la corrida, o no existe, se detiene y muestra las que hay ([D82](minor-decisions.md#d82)). También se detiene si ninguna nota de la corrida tiene respuesta esperada, si ya no encuentra el archivo
  de las notas, o si sus notas ya no son las que leyó la corrida (`notes_changed`). Lo mismo si la grabación de la corrida ya no está, o no trae todas sus notas: sin ella no se puede comprobar CA3. Cambiar solo una respuesta esperada no lo impide. De un archivo que estaba fuera del proyecto solo se guardó el nombre, así que esa corrida
  no se puede medir, salvo que se copien las mismas notas a la raíz del proyecto.
- **Qué no hace:** no corrige respuestas oficiales ni completa resultados.
- **Origen:** R8, HU5 y el plan de evaluación.

## Paso 2. Comparar y comprobar

- **Entra:** los pares del paso 1, los avisos de la corrida, las notas originales y la grabación. **Sale:** aciertos, errores, y condiciones cumplidas, no cumplidas o sin comprobar.

### A. Contra las respuestas

En las 30 etiquetadas o en las propias: resultado por paciente, valor de los 7 criterios, métrica principal, tabla de esperado contra obtenido y límites.

- El asistente y la regla simple se miden con el mismo código, las mismas notas y la misma métrica.
- Una nota «no procesada» tiene su propia columna, y cuenta como resultado errado y 7 criterios errados.
- El resultado se compara tal como se guardó. No se vuelve a calcular, porque eso taparía un error de la decisión.
- La comparación con la regla simple informa qué notas acierta solo cada uno.
- **Dos modelos van en dos reportes,** cada uno al lado de la misma corrida de la regla simple: las cifras salen del mismo código y las mismas notas, y se leen juntas. Ponerlos en uno solo no agrega una medida, y con 30 notas no se podría concluir cuál es mejor.
- Con repeticiones, cuenta cuántas notas dieron el mismo resultado en todas. Una que no se procesó en alguna no cuenta como igual, aunque haya fallado siempre. De las demás muestra el resultado de cada corrida, para ver si cambia la conclusión. La métrica sale siempre de la corrida oficial. CA3 también: para buscar en la grabación de una repetición, se mide esa corrida aparte.

### B. Sin respuestas

En todas las notas de la corrida, contra el archivo del que salieron ([D91](minor-decisions.md#d91)):

| Condición | Qué comprueba |
|---|---|
| Citas (CA2) | Toda cita está tal cual en **su** nota, también las que van dentro de los avisos. Que todo `cumple` y `no_cumple` lleve cita (R2) no se mide: una evaluación no se puede crear ni leer sin ella |
| Datos personales (CA3) | Ninguno en la salida ni en lo enviado al modelo |
| Avisos (R7, CA6), solo en corridas del asistente | Hay exactamente uno por cada posible candidato y cada «revisar», y ninguno para el resto. Cada uno tiene 60 palabras o menos, contadas por espacios, dice que podría calificar y que la decisión es del médico, y pone cada criterio bajo su título y en ningún otro, con todas sus citas o solo con su nombre. Sus datos personales se miran en CA3, porque los patrones pueden dar una falsa alarma. Si la corrida no tiene sus avisos, no se cumple. En la regla simple y en una corrida sin confirmar queda «sin casos», porque no los crean |

**Medición comprueba con código propio.** Si buscara datos personales con la misma función que los filtró al guardar, pasaría siempre.

**Lo que no se comprobó no cuenta como cumplido:**

- una condición sin ninguna nota donde comprobarla dice «sin casos»;
- si un candidato no se procesó, CA1 no dice «se cumple»: «Incompleta: sin falla en 9 de 10; 1 sin comprobar». En CA4 y CA5, una nota no procesada es una falla;
- CA3 nunca dice «se cumple» solo con reglas, porque no ven nombres: queda «pendiente» hasta que se indica una lista hecha aparte;
- CA3 «no se cumple» si aparece un dato de la lista tal como se escribió, o si una nota se retiró de la grabación, porque solo se retira por eso ([D26](minor-decisions.md#d26)). Si aparece solo una parte de un dato, o lo ve una regla, dice «Por mirar a mano»: las reglas no distinguen un teléfono de una fecha con números, y un apellido también puede ser una palabra común. En los dos casos dice además si falta la lista, o una nota en ella: si no, descartar la duda parecería cumplir la condición.

En CA4, sin HbA1c nadie puede quedar como posible candidato, aunque otro dato ya lo descartara.

**Cómo se comprueba CA3** ([D92](minor-decisions.md#d92)):

- se busca con reglas, en las citas, en los avisos, en lo enviado al modelo y en lo que respondió, cualquier correo, teléfono o RUT: una `@`; 7 dígitos o más, separados por hasta 4 signos o por cualquier cantidad de espacios; o 6 tras «fono», «teléfono», «tel»,
  «cel» o «celular». Son patrones propios, y ven los correos, teléfonos y RUT que el ocultamiento cubre y los números largos que la revisión previa bloquea. No ven nombres, ni un número de 6 dígitos tras una etiqueta mal escrita («Télefono 212345»). Pueden dar una falsa alarma, que se mira a
  mano. Si la grabación trae una segunda ronda, se busca también en ella, aunque la corrida no la haya usado: el archivo se puede publicar. Lo enviado está en la grabación que cada corrida dejó anotada, para no medir con la de otra ([D25](minor-decisions.md#d25)).
  **Una grabación usada en una corrida no se edita ni se reemplaza:** la medición lee la que haya hoy con ese nombre, y no nota el cambio ([T20](known-limits.md#t20));
- **un modelo local** lista los datos personales de las notas ([D149](minor-decisions.md#d149)), después de las corridas y antes del reporte, y se buscan uno por uno en los mismos lugares. No depende de nuestras
  reglas. La lista va en `output/`, que git ignora, y se indica al medir con `--personal-data`. En otra carpeta, git no la ignora;
- cada línea de la lista es un código de nota, una coma y un dato, copiado tal como está en la nota: `CASO-001,Rosa Soto`. Sin el trato («Sra.»), que está en muchas notas. Se busca solo en lo que salió de esa nota, entero y
  también cada una de sus palabras de 3 letras o más, porque un apellido suelto también identifica. Uno más corto va en su propia línea. Si un dato no está en su nota, completo, la medición se detiene: mal escrito no aparecería en ningún lado, y CA3 se daría por cumplida. El reporte dice cuántos datos se buscaron, y nunca cuáles;
- si lo enviado no es igual al original, en esa nota se ocultó algo, y tiene que estar en la lista. Si falta, CA3 queda «incompleta» y dice qué nota es. No ve un dato que falte en una nota que sí está: para eso se muestra la cifra. La
  regla simple no envía nada: su columna usa lo que se supo por el asistente, y medida sola no se puede saber;
- si la lista falta, CA3 figura como «pendiente». Quien repita la medición con las grabaciones también verá «pendiente», porque la lista no se publica;
- no la hace un modelo externo: leería los datos, que es lo que R6 prohíbe. El local los lee en el mismo equipo.

**Qué no mide:** si una cita respalda su criterio. Eso se revisa a mano, como dice el plan. Tampoco si el modelo leyó mal un dato y el criterio dio igual.

- **Origen:** R2, R7, R8, CA1 a CA6, RNF1 a RNF4.

## Paso 3. Reportar

- **Entra:** lo del paso 2, con los tiempos de la grabación y, si las hay, las repeticiones. **Sale:** el reporte, en pantalla. Se guarda en un archivo solo si se pide ([D97](minor-decisions.md#d97)), y entonces se muestra su nombre y con qué respuestas se comparó.
- **Criterios de aceptación:**
  - muestra la métrica del asistente y la de la regla simple, lado a lado (CA7), con los candidatos descartados en la primera fila;
  - usa conteos antes que porcentajes («28 de 30») y separa requisitos de metas propias;
  - dice qué condiciones y mínimos se cumplen y cuáles no, sin esconder los que fallan;
  - ordena los errores del más grave al menos grave, como en el [plan](evaluation-plan.md#2-qué-error-es-peor), con la cita y el motivo, para elegir los 3 que se explican (CA7). El motivo es lo que creyó el sistema, y el reporte lo dice así: «no está en la nota» puede ser justo su error;
  - incluye los aciertos por criterio;
  - incluye las notas correctas por completo y, por criterio, cuántos errores son inventados, omitidos, mal leídos o de una nota no procesada;
  - en la medición oficial, dice el margen de los conteos de aciertos y de descartes. Con las notas de desarrollo no, porque el sistema ya las conocía ([D132](minor-decisions.md#d132)). Nunca el de criterios ni citas;
  - en la medición oficial, dice sobre cuántas notas es cada cifra, porque la corrida lee 60 y solo 30 tienen respuesta. Los resultados, los criterios, los errores, CA1, CA4 y CA5 son de las 30. CA2, CA3, CA6, el
    tiempo, los tokens y lo que no aceptó la verificación son de todas las de la corrida. Una nota sin respuesta no cuenta como error ni como acierto, pero si no se procesó, se nombra. Si la corrida no leyó todas las notas del archivo, también lo dice;
  - en la medición oficial, dice que la primera es a ciegas, salvo en NOTA-025 y NOTA-028;
  - informa el tiempo por nota, sin promedio: la primera respuesta, con el modelo recién cargado, tarda varias veces más y lo movería. Si el servicio es pagado, el costo por nota (RF11). El tiempo y los tokens suman todos los intentos y, si la corrida usó la segunda ronda, también sus preguntas;
  - cuenta, sin juzgarlos, los criterios que quedaron «no verificado». Sale de lo guardado, así que no ve un rechazo que no cambió el criterio: la fecha de una diabetes tipo 1, o un embarazo que no aplica;
  - lleva la fecha de la corrida, no la de hoy, para que medir dos veces dé el mismo texto. No reemplaza a uno anterior;
  - dice qué corridas midió, con qué modelo y versión, y cómo se confirmaron sus datos ([D152](minor-decisions.md#d152)). Si el código que mide es de otra versión, lo advierte, porque las cifras podrían venir del cambio. No se detiene: impediría repetir la medición más adelante;
  - las notas propias se informan aparte, nunca sumadas a las oficiales. Sus mínimos no son los de un grupo de 30: solo se exige que nadie quede descartado por error;
  - no contiene el texto de las notas ni datos personales. Si una cita está alterada o trae un posible dato personal, dice la nota y el criterio, y no copia la cita.
- **Cómo termina el comando:** con 0 si se midió, aunque falle una condición, porque es un resultado y no un error del programa; con 1 si algo impidió medir o guardar el reporte; con 2 si los argumentos no son válidos o
  falta la corrida; con 130 si alguien lo corta.
- **Qué no hace:** no explica los errores ni saca conclusiones: lo hace una persona.
- **Origen:** CA7, RF10, RF11, RNF5.

## Comparar varias corridas

```
compare --runs 3 4 5 6 [--official] [--report ARCHIVO]
```

Pone en una tabla las corridas que se indiquen, en ese orden, una por columna. Sirve para ver qué cambia con cada forma de confirmar los datos, junto a la regla simple o a otro modelo.

- **Usa la misma medición** que `measure`: las mismas respuestas, los mismos conteos y las mismas exigencias. Las corridas tienen que haber leído las mismas notas con el mismo código ([D124](minor-decisions.md#d124)).
- **Qué muestra:** candidatos descartados por error, otros descartes equivocados, resultados correctos, candidatos falsos, enviadas a «revisar» y cuántas eran, no procesadas, criterios correctos, preguntas al modelo por nota, segundos por nota y si el
  texto sale del equipo.
- **Debajo dice qué se gana y qué se paga** con cada una, y no cuál es mejor: depende de cuánto pesa cada error, y eso no lo decide el programa.
- **Qué no hace:** no comprueba las condiciones obligatorias ni muestra los errores. Para eso se mide cada corrida.
- Las preguntas por nota no cuentan los reintentos, que la grabación no guarda. Los segundos sí.
- Los descartes se cuentan como en `measure`: una nota sin procesar no cuenta como un paciente que no se descartó.

## La regla simple

R8 pide comparar con «una regla simple de palabras clave». Es **una opción del comando de evaluar:** hace el mismo recorrido que el asistente y reemplaza solo los pasos 4 (extraer) y 5
(verificar). No reemplaza el cierre del paso 5: sus citas también se comprueban en la nota ([D17](../decisions.md#d17)).

- **Cómo obtiene los datos:** busca unas pocas palabras por criterio, sin mirar mayúsculas ni tildes, y lee lo demás en el mismo tramo: sin una coma, un punto, un punto y coma ni un salto de línea entre ambos.

  | Criterio | Palabras | Qué lee en el tramo |
  |---|---|---|
  | `edad` | «años» | El número más cercano antes, solo la primera vez que la nota dice «años»: después suele ser una duración |
  | `diagnostico` | «diabetes» | «tipo 1» o «tipo 2» después. La primera fecha después y, si no hay, la más cercana antes («En 2014 se diagnosticó diabetes») |
  | `hba1c` | «HbA1c», «hemoglobina glicosilada» | El primer número después |
  | `embarazo` | «embarazo» | Si está negado |
  | `renal` | «VFG», «velocidad de filtración glomerular» | El primer número después |
  | `renal` | «insuficiencia renal grave» | Si está negada |
  | `insulina` | «insulina» | Si está negada. Si la nota no trae la palabra y sí una lista de «Medicamentos:», no la usa |
  | `otro_estudio` | «participa» o «participó», con «estudio» o «estudios» después | Si está negado. Si no, «participa» es hoy, y «participó» lleva la fecha, leída como la del diagnóstico |

- **Qué niega:** «no», «sin» o «niega» antes de la palabra, o «negativo» o «negativa» después.
- **Varias menciones:** entrega todas las que traen el dato, y si llevan a valores distintos el criterio queda dudoso (R5). Una «diabetes» sin tipo ni fecha no cuenta si otra mención trae alguno de los dos; una con solo el tipo sí cuenta, y contra otra con fecha queda dudoso.
- **Qué comparte:** con el asistente, el código que interpreta números y fechas ([D98](minor-decisions.md#d98)). **No usa** la tabla de nombres ni las reglas de la [verificación](verification.md): su corte en tramos se
  parece, pero es propio.
- **En qué falla, y se deja así.** Ninguna de las 30 notas sin etiqueta trae estas frases, y una regla se agrega cuando los datos la piden. Como decide sola, ante una redacción que no conoce se equivoca en vez de dudar. La
  lista da un ejemplo por tipo y no es exhaustiva: también puede fallar en las demás [posibles reglas](possible-rules.md#posibles-reglas-si-aparecen-casos).

  | Tipo de frase | Ejemplo | Qué lee | Hacia dónde falla |
  |---|---|---|---|
  | Un uso que terminó, o de un familiar | «Suspendió insulina», «Su madre usa insulina» | Que la usa | Descarta de más |
  | Algo pedido o pasado | «Se solicita test de embarazo», «Último embarazo en 2012» | Un embarazo actual | Descarta de más |
  | Una forma de negar que no está en su lista | «Nunca ha usado insulina», «Se descarta embarazo», «Insulina: no» | Que sí ocurre | Descarta de más |
  | Una duración antes de la edad | «Diabetes de 10 años de evolución. Paciente de 45 años» | Edad 10 | Descarta de más |
  | Un número que no es el valor | «Se solicita HbA1c en 3 meses» | HbA1c 3. Si la nota no trae otra, CA4 pide «revisar» | Según el número |
  | Una fecha que no es la del diagnóstico | «Control de diabetes tipo 2 del 5 de noviembre de 2026», o una dosis: «metformina 2000 mg» | Noviembre de 2026; año 2000 | Según la fecha |
  | Una negación que es de otra cosa | «No tolera metformina por lo que usa insulina» | Que no la usa, y CA5 pide descartar | Deja pasar a quien debía excluir |
  | Un signo antes del número | «VFG < 30 mL/min» | 30, que no excluye | Deja pasar a quien debía excluir |
  | Otra lista que termina en «medicamentos:» | «Alergia a medicamentos: penicilina» | La lista de lo que toma, sin insulina | Deja pasar a quien faltaba preguntar |

- **En qué se distingue del asistente:** la regla decide sola; el asistente acepta un dato solo si el modelo y una lectura básica del código coinciden. En redacciones normales se espera
  un empate, también en las notas oficiales ([D1](../decisions.md#d1)). La diferencia está en frases como «suspendió insulina» o «su madre usa insulina»: la regla lee un uso y descarta, y el asistente manda a «revisar» si el
  modelo entiende la frase. También puede ser al revés: la regla lee «niega uso de insulina», y el asistente la manda a «revisar».
- **Se construye en serio,** con las notas sin etiqueta, y se congela junto con el asistente. Da el resultado y los 7 criterios, con un fragmento: desde la primera hasta la última palabra que usó,
  sea nombre, valor o negación («Niega uso de insulina»). No genera avisos.
- **Qué se puede concluir:** si el **sistema completo** acierta más que una regla simple. No cuánto aporta el modelo.

## La medición oficial

Se hizo tres veces, y las tres están publicadas en [reportes](../../reports/README.md), con lo que no se puede concluir. Este es el orden que se siguió en las dos primeras:

1. Se cumplió la lista de [lo que debe estar hecho](evaluation-plan.md#qué-debe-estar-hecho-antes-de-la-primera-medición), que incluye habilitar las respuestas oficiales. Después se congelaron el asistente, la regla simple y el código de
   medición ([D102](minor-decisions.md#d102)), con una etiqueta de git: `first-measurement`, y en la segunda, `second-measurement`.
2. Se corrieron los casos reservados. Si uno falla, se informa y no se corrige antes de la oficial ([D93](minor-decisions.md#d93)). En la primera, uno no cumplió CA5.
3. Se ocultan y revisan las 60 notas, sin enviar nada al modelo, y se miran solo conteos.
4. Una corrida del asistente con el modelo local sobre las 60 notas, que es la oficial, y una de la regla simple. Los avisos se crean solos al evaluar con un modelo; si no se pudieron guardar, se crean con `generate-alerts` antes de medir. Después, dos más con el local, solo para ver si cambia el resultado.
5. El modelo local listó los datos personales de las notas ([D149](minor-decisions.md#d149)), y se buscaron en lo que se envió al modelo local.
6. Solo si esa búsqueda sale limpia, una corrida con Claude Haiku, que se informa al lado ([por qué](evaluation-plan.md#7-cómo-se-mide)). Se hizo en la segunda medición, no en la primera. Los dos modelos reciben el mismo texto: si algo quedó a la vista, se sabe antes de que salga del equipo.
7. Se midió. La búsqueda en las dos grabaciones de la segunda salió limpia, y se publicaron ([D26](minor-decisions.md#d26)). Con ellas se repiten las cifras sin un modelo.
8. Se publicó todo, también lo que falló ([D101](minor-decisions.md#d101)).

**Qué cambió de la primera a la segunda.** Solo que el asistente reconoce «insulinoterapia» ([D150](minor-decisions.md#d150)). La segunda ya no es a ciegas.

**La tercera compara las [formas de confirmar un dato](verification.md#elegir-cómo-se-confirma-cada-dato),** con los dos modelos y el código congelado en la etiqueta `third-measurement`:

- Se corrieron por primera vez las 12 notas de los [segundos reservados](../../data/trap-cases/README.md#segundos-reservados), con las tres formas y la regla simple.
- En las 60 notas oficiales no se volvió a hacer la primera pregunta: se completaron las grabaciones de la segunda medición con la segunda ronda, que no hizo ninguna. Por defecto, las cifras son las mismas.
- Se buscaron datos personales en las dos grabaciones de las notas nuevas con las reglas, y también el nombre, el RUT, el teléfono y el correo inventados de CASO-524. Solo apareció una fecha con números, que es una falsa alarma.
