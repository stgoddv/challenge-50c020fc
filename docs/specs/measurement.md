# Medir el asistente

Toma corridas **ya guardadas**, las compara con las respuestas esperadas y comprueba las condiciones obligatorias. Una corrida es una evaluación completa de un grupo de notas. **Medir no ejecuta el asistente** ([D90](minor-decisions.md#d90)):

```
evaluar las notas    → crea la corrida 7 y sus avisos
medir la corrida 7   → compara y reporta
```

Otro comando pone varias corridas [en una sola tabla](#comparar-varias-corridas).

- **Propósito:** saber con números cuánto acierta el asistente antes de usarlo, y cómo le va frente a la **regla simple**, que solo busca palabras clave.
- **Usuario:** equipo científico (HU5).
- **Entra:** una corrida del asistente con sus avisos, una de la regla simple, las respuestas esperadas y, si las hay, las repeticiones: otras corridas del asistente, para ver si el resultado cambia. **Sale:** un reporte.
- **Qué se mide y con qué mínimos** se define en el [plan de evaluación](evaluation-plan.md). Este flujo lo aplica.
- **No calcula el costo,** porque ninguno de los dos modelos cobra por llamada. Con los tokens de la grabación se hizo a mano una [estimación](../../reports/README.md#cuánto-cuesta-cada-estrategia), como si Claude se pagara por uso.

## Qué debe cumplir

| Origen | Qué exige | Dónde se cubre |
|---|---|---|
| R8, RF10 | Medir con las 30 notas oficiales y comparar con una regla simple | Paso 2 |
| CA1, CA4, CA5, RNF1 | Ningún candidato descartado; HbA1c ausente; uso de insulina | Paso 2, contra respuestas |
| R2, CA2, CA3, CA6, R7, RNF2 a RNF4 | Citas literales, sin datos personales, avisos completos de 60 palabras o menos | Paso 2, sobre todas las notas |
| R8, RF11 | Costo por nota, si el servicio es pagado | Fuera del programa: ninguno de los dos modelos cobra por llamada, y hay una estimación hecha a mano |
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
  | `notas_clinicas.csv` | Nuestras respuestas para las 30 notas de desarrollo, las que no traen respuesta oficial, en `data/expected/unlabeled-notes.csv` |
  | `notas_clinicas.csv`, y se mide con `--official` | `etiquetas.csv`. Así se hizo la [medición oficial](#la-medición-oficial) |

- **Criterios de aceptación:**
  - medir contra las respuestas oficiales exige una opción explícita. Con una corrida de notas propias, se detiene (`official_notes_required`);
  - toda nota con respuesta esperada está en la corrida. Si falta, se informa y cuenta como error;
  - una nota «no procesada» cuenta como error y se informa aparte;
  - es el único lugar que lee las **respuestas** oficiales. Evaluar puede leer solo los códigos de nota, para elegir cuáles procesar;
  - sirve igual para las notas oficiales y para las propias, cambiando las respuestas esperadas;
  - las columnas se leen por su nombre. Si falta una, o si una palabra no es de las oficiales, se detiene: con columnas corridas saldrían cifras creíbles pero falsas. El error no dice la nota ni el valor;
  - dos corridas se comparan solo si leyeron el mismo archivo, con las mismas notas, el mismo texto y la misma versión del código, y si la segunda es de la regla simple ([D124](minor-decisions.md#d124));
  - una repetición cumple lo mismo, es del mismo modelo, confirmó los datos de la misma forma y tiene **otras respuestas grabadas.** Dos corridas evaluadas desde la misma grabación, o desde una copia, coinciden siempre, y no probarían nada.
- **Se detiene si:**
  - no se indica la corrida, o no existe. Muestra las que hay ([D82](minor-decisions.md#d82));
  - ninguna nota de la corrida tiene respuesta esperada;
  - ya no encuentra el archivo de las notas. De uno que estaba fuera del proyecto solo se guardó el nombre: para medir esa corrida hay que copiar las mismas notas a la raíz del proyecto;
  - las notas ya no son las que leyó la corrida (`notes_changed`). Cambiar solo una respuesta esperada no lo impide;
  - la grabación de la corrida ya no está, o no trae todas sus notas: sin ella no se puede comprobar CA3, la condición de privacidad.
- **Qué no hace:** no corrige respuestas oficiales ni completa resultados.

## Paso 2. Comparar y comprobar

- **Entra:** los pares del paso 1, los avisos de la corrida, las notas originales y la grabación. **Sale:** aciertos, errores, y condiciones cumplidas, no cumplidas o sin comprobar.

### A. Contra las respuestas

En las 30 notas oficiales o en las propias: resultado por paciente, valor de los 7 criterios, métrica principal, tabla de esperado contra obtenido y límites.

- El asistente y la regla simple se miden con el mismo código, las mismas notas y la misma métrica.
- Una nota «no procesada» tiene su propia columna, y cuenta como resultado errado y 7 criterios errados.
- El resultado se compara tal como se guardó. No se vuelve a calcular, porque eso taparía un error de la decisión.
- La comparación con la regla simple informa qué notas acierta solo cada uno.
- **Dos modelos van en dos reportes,** cada uno al lado de la misma corrida de la regla simple. Ponerlos en uno solo no agrega una medida, y con 30 notas no se podría concluir cuál es mejor.
- **Con repeticiones,** cuenta cuántas notas dieron el mismo resultado en todas. De las demás muestra el resultado de cada corrida, para ver si cambia la conclusión. Una que no se procesó en alguna no cuenta como igual, aunque haya fallado siempre.
- La métrica sale siempre de la corrida oficial, y CA3 también. Para buscar en la grabación de una repetición, se mide esa corrida aparte.

### B. Sin respuestas

En todas las notas de la corrida, contra el archivo del que salieron ([D91](minor-decisions.md#d91)). Se comprueban tres condiciones, **con código propio:** si se buscaran datos personales con la misma función que los filtró al guardar, pasaría siempre.

**Citas (CA2).** Toda cita está tal cual en **su** nota, también las que van dentro de los avisos. Que todo `cumple` y `no_cumple` lleve cita (R2) no se mide: una evaluación no se puede crear ni leer sin ella.

**Avisos (R7, CA6).** Solo en corridas del asistente. Cumplen si:

- hay exactamente uno por cada posible candidato y cada «revisar», y ninguno para el resto;
- cada uno tiene 60 palabras o menos, contadas por espacios;
- dice que podría calificar y que la decisión es del médico;
- pone cada criterio bajo su título y en ningún otro, con todas sus citas o solo con su nombre.

Si la corrida no tiene sus avisos, no se cumple. En la regla simple y en una corrida sin confirmar los datos queda «sin casos», porque no los crean. Los datos personales de los avisos se miran en CA3.

**Datos personales (CA3).** No hay ninguno en la salida ni en lo enviado al modelo. [Cómo se comprueba](#cómo-se-buscan-los-datos-personales).

**Lo que no se comprobó no cuenta como cumplido:**

- una condición sin ninguna nota donde comprobarla dice «sin casos»;
- si un candidato no se procesó, CA1 no dice «se cumple»: «Incompleta: sin falla en 9 de 10; 1 sin comprobar». En CA4 y CA5, una nota no procesada es una falla.

En CA4, sin HbA1c nadie puede quedar como posible candidato, aunque otro dato ya lo descartara.

#### Cómo se buscan los datos personales

Se busca en las citas, en los avisos, en lo enviado al modelo y en lo que respondió, de dos formas ([D92](minor-decisions.md#d92)).

**1. Con reglas,** distintas de las que ocultan. Buscan:

- una `@`;
- 7 dígitos o más, separados por hasta 4 signos o por cualquier cantidad de espacios;
- 6 dígitos tras «fono», «teléfono», «tel», «cel» o «celular».

Ven los correos, teléfonos y RUT que el ocultamiento cubre, y los números largos que la revisión previa bloquea. No ven nombres, ni un número de 6 dígitos tras una etiqueta mal escrita («Télefono 212345»). Pueden dar una falsa alarma, que se mira a mano.

**2. Con una lista** de los datos personales de las notas, que hizo **un modelo local** ([D149](minor-decisions.md#d149)) después de las corridas y antes del reporte. No depende de nuestras reglas. No la hace un modelo externo, porque leería los datos, que es lo que R6 prohíbe.

- **Dónde va:** en `output/`, que git ignora, y se indica al medir con `--personal-data`. En otra carpeta, git no la ignora.
- **Cómo se escribe:** cada línea es un código de nota, una coma y un dato, copiado tal como está en la nota: `CASO-001,Rosa Soto`. Sin el trato («Sra.»), que está en muchas notas. Si un dato no está completo en su nota, la medición se detiene: mal escrito no aparecería en ningún
  lado, y CA3 se daría por cumplida.
- **Cómo se busca:** cada dato, solo en lo que salió de su nota. Entero, y también cada una de sus palabras de 3 letras o más, porque un apellido suelto también identifica. Uno más corto va en su propia línea.
- **Si falta una nota:** si lo enviado no es igual al original, en esa nota se ocultó algo, y tiene que estar en la lista. Si no está, CA3 queda «incompleta» y dice qué nota es. No ve un dato que falte en una nota que sí está: para eso el reporte dice cuántos datos se buscaron, y nunca cuáles.

La regla simple no envía nada: su columna usa lo que se supo por el asistente, y medida sola no se puede saber.

**Qué dice el reporte:**

| CA3 | Cuándo |
|---|---|
| «No se cumple» | Aparece un dato de la lista tal como se escribió. O una nota se retiró de la grabación, porque solo se retira por eso ([D26](minor-decisions.md#d26)) |
| «Por mirar a mano» | Aparece solo una parte de un dato, o lo ve una regla. Las reglas no distinguen un teléfono de una fecha con números, y un apellido también puede ser una palabra común |
| «Pendiente» | Falta la lista: las reglas solas no ven nombres. Quien repita la medición con las grabaciones publicadas también verá esto, porque la lista no se publica |
| «Incompleta» | Falta en la lista una nota donde se ocultó algo |

En los dos primeros casos dice además si falta la lista, o una nota en ella. Si no, descartar la duda parecería cumplir la condición.

**Dos cuidados con la grabación:**

- Si trae una segunda lectura, se busca también en ella, aunque la corrida no la haya usado: el archivo se puede publicar.
- **Una grabación usada en una corrida no se edita ni se reemplaza.** Cada corrida deja anotado el nombre de la suya, para no medir con la de otra ([D25](minor-decisions.md#d25)). La medición lee la que haya hoy con ese nombre, y no nota el cambio ([T20](known-limits.md#t20)).

#### Qué no se mide

Si una cita respalda su criterio: eso se revisa a mano, como dice el plan. Tampoco si el modelo leyó mal un dato y el criterio dio igual.

## Paso 3. Reportar

- **Entra:** lo del paso 2, con los tiempos de la grabación y, si las hay, las repeticiones. **Sale:** el reporte, en pantalla. Se guarda en un archivo solo si se pide ([D97](minor-decisions.md#d97)), y entonces se muestra su nombre y con qué respuestas se comparó.
- **Qué muestra:**
  - la métrica del asistente y la de la regla simple, lado a lado (CA7), con los candidatos descartados en la primera fila;
  - qué condiciones y mínimos se cumplen y cuáles no, sin esconder los que fallan;
  - las notas correctas por completo, los aciertos por criterio y, de los errores, cuántos son inventados, omitidos, mal leídos o de una nota no procesada;
  - los errores, del más grave al menos grave, como en el [plan](evaluation-plan.md#2-qué-error-es-peor), con la cita y el motivo, para elegir los 3 que se explican (CA7);
  - cuántos criterios quedaron «no verificado», sin juzgarlos. Sale de lo guardado, así que no ve un rechazo que no cambió el criterio: la fecha de una diabetes tipo 1, o un embarazo que no aplica;
  - el tiempo por nota, sin promedio: la primera respuesta, con el modelo recién cargado, tarda varias veces más y lo movería. El tiempo y los tokens suman todos los intentos y las preguntas de la segunda lectura, si se usó;
  - la mediana es el menor valor que cubre la mitad de las notas: con 30, la 15.ª. El p95 cubre el 95 %. Así, cada cifra es siempre el tiempo de una nota que existe, y se comprueba a mano ([D132](minor-decisions.md#d132)).
- **Qué aclara:**
  - qué corridas midió, con qué modelo y versión, y cómo se confirmaron sus datos ([D152](minor-decisions.md#d152)). Si el código que mide es de otra versión, lo advierte, porque las cifras podrían venir del cambio. No se detiene: impediría repetir la medición más adelante;
  - que el motivo de un error es lo que creyó el sistema: «no está en la nota» puede ser justo su error;
  - qué es requisito y qué es meta propia. Usa conteos antes que porcentajes («28 de 30»).
- **En la medición oficial, además:**
  - el margen de los conteos de aciertos y de descartes. Con las notas de desarrollo no, porque el sistema ya las conocía ([D132](minor-decisions.md#d132)). Nunca el de criterios ni citas. Se redondea hacia afuera;
  - sobre cuántas notas es cada cifra, porque la corrida lee 60 y solo 30 tienen respuesta. Los resultados, los criterios, los errores, CA1, CA4 y CA5 son de las 30. CA2, CA3, CA6, el tiempo, los tokens y lo que no aceptó la verificación son de todas las de la corrida;
  - si la corrida no leyó todas las notas del archivo. Una sin respuesta no cuenta como error ni como acierto, pero si no se procesó, se nombra;
  - que la primera es a ciegas, salvo en NOTA-025 y NOTA-028.
- **Qué nunca hace:**
  - sumar las notas propias a las oficiales. Van aparte, y sus mínimos no son los de un grupo de 30: solo se exige que nadie quede descartado por error;
  - mostrar el texto de las notas o un dato personal. Si una cita está alterada o trae un posible dato personal, dice la nota y el criterio, y no copia la cita;
  - usar la fecha de hoy. Lleva la de la corrida, para que medir dos veces dé el mismo texto;
  - reemplazar un reporte anterior, ni explicar los errores o sacar conclusiones: eso lo hace una persona.

**Cómo termina el comando:**

| Código | Cuándo |
|---|---|
| 0 | Se midió, aunque falle una condición: es un resultado y no un error del programa |
| 1 | Algo impidió medir o guardar el reporte |
| 2 | Los argumentos no son válidos, o falta la corrida |
| 130 | Alguien lo cortó |

## Comparar varias corridas

```
compare --runs 3 4 5 6 [--official] [--report ARCHIVO]
```

Pone en una tabla las corridas que se indiquen, en ese orden, una por columna. Sirve para ver qué cambia con cada forma de confirmar los datos, junto a la regla simple o a otro modelo.

- **Usa la misma medición** que `measure`: las mismas respuestas, conteos y exigencias. Las corridas tienen que haber leído las mismas notas con el mismo código ([D124](minor-decisions.md#d124)).
- **Qué muestra:** candidatos descartados por error, otros descartes equivocados, resultados correctos, marcados candidatos por error, enviadas a «revisar» y cuántas eran, no procesadas, criterios correctos, preguntas al modelo por nota, segundos por nota y si el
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
- **En qué falla, y se deja así.** Ninguna de las 30 notas de desarrollo trae estas frases, y una regla se agrega cuando los datos la piden. Como decide sola, ante una redacción que no conoce se equivoca en vez de dudar. La
  tabla da un ejemplo por tipo y no es exhaustiva: también puede fallar en las demás [posibles reglas](possible-rules.md#posibles-reglas-si-aparecen-casos).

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
- **Se construye en serio,** con las notas de desarrollo, y se congela junto con el asistente. Da el resultado y los 7 criterios, con un fragmento: desde la primera hasta la última palabra que usó,
  sea nombre, valor o negación («Niega uso de insulina»). No genera avisos.
- **Qué se puede concluir:** si el **sistema completo** acierta más que una regla simple. No cuánto aporta el modelo.

## La medición oficial

Se hizo tres veces, y las tres están publicadas en los [reportes](../../reports/README.md), con lo que no se puede concluir. El orden y las reglas están en el [plan](evaluation-plan.md#7-cómo-se-mide). El código quedó fijo antes de cada una ([D102](minor-decisions.md#d102)), con una etiqueta de git, y cada reporte
dice la versión que midió.

| Medición | Etiqueta | Qué cambió |
|---|---|---|
| Primera | `first-measurement` | Es la única a ciegas, salvo en NOTA-025 y NOTA-028. Una de las 10 notas difíciles, las que se reservaron para la primera medición, no cumplió CA5, el uso de insulina |
| Segunda | `second-measurement` | Cambió en el código solo que el asistente reconoce «insulinoterapia» ([D150](minor-decisions.md#d150)). Además se corrió Claude Haiku |
| Tercera | `third-measurement` | Compara las [formas de confirmar un dato](verification.md#elegir-cómo-se-confirma-cada-dato), con los dos modelos |

**En las dos primeras,** después de congelar y de correr las 10 notas difíciles ([D93](minor-decisions.md#d93)):

1. Se ocultaron y revisaron las 60 notas, sin enviar nada al modelo, y se miraron solo conteos.
2. Se hizo una corrida del asistente con el modelo local, que es la oficial, y una de la regla simple. Después, dos más con el local, para ver si cambia el resultado. Los avisos se crean solos al evaluar; si no se pudieron guardar, se crean con `generate-alerts` antes de medir.
3. El modelo local listó los datos personales de las notas, y se buscaron en lo que se le había enviado.
4. En la segunda, y solo porque esa búsqueda salió limpia, se hizo la corrida con Haiku. Los dos modelos reciben el mismo texto: si algo quedó a la vista, se sabe antes de que salga del equipo.
5. Se midió y se publicó todo, también lo que falló ([D101](minor-decisions.md#d101)). La búsqueda en las dos grabaciones de la segunda salió limpia, y se publicaron ([D26](minor-decisions.md#d26)): con ellas se repiten las cifras sin un modelo.

**En la tercera:**

- Se corrieron por primera vez las 12 [notas nuevas](../../data/trap-cases/README.md#notas-nuevas), con las tres formas y la regla simple.
- En las 60 notas del paquete no se volvió a hacer la primera pregunta: se completaron las grabaciones de la segunda medición con la segunda lectura, que no hizo ninguna. Por defecto, las cifras son las mismas.
- Se buscaron datos personales en las dos grabaciones de las notas nuevas con las reglas, y también el nombre, el RUT, el teléfono y el correo inventados de CASO-524. Solo apareció una fecha con números, que es una falsa alarma.
