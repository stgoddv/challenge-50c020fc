# Medir el asistente

Toma corridas **ya guardadas**, las compara con las respuestas esperadas y comprueba las condiciones obligatorias. **No ejecuta el asistente**
([D90](minor-decisions.md#d90)):

```
evaluar las notas    → crea la corrida 7
generar los avisos   → de la corrida 7
medir la corrida 7   → compara y reporta
```

- **Propósito:** saber con números cuánto acierta el asistente antes de usarlo, y cómo le va frente a una regla simple.
- **Usuario:** equipo científico (HU5).
- **Entra:** una o más corridas del asistente con sus avisos, una de la regla simple y las respuestas esperadas. **Sale:** un reporte.
- **Qué se mide y con qué mínimos no se define aquí,** sino en el [plan de evaluación](../evaluation-plan.md). Este flujo lo aplica.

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
- **Criterios de aceptación:**
  - medir contra las respuestas oficiales exige una opción explícita;
  - toda nota con respuesta esperada está en la corrida. Si falta, se informa y cuenta como error;
  - una nota «no procesada» cuenta como error y se informa aparte;
  - una corrida es **válida** si terminó, tiene todas las notas pedidas y como máximo una quedó por «servicio sin respuesta» ([D96](minor-decisions.md#d96)). Solo se miden las
    válidas, y el reporte dice cuántas se anularon. Una «respuesta inválida» es falla del modelo: cuenta como error y no anula;
  - varias corridas del asistente solo se juntan si usan el mismo modelo, canal, configuración, instrucciones y reglas. La 1 es la más antigua de las válidas
    ([D94](minor-decisions.md#d94));
  - es el único lugar que lee las **respuestas** oficiales. Evaluar puede leer solo los códigos de nota, para elegir cuáles procesar;
  - sirve igual para las notas oficiales y para las propias, cambiando las respuestas esperadas.
- **Si falla:** si una corrida no existe o las corridas no son comparables, se detiene y dice por qué.
- **Qué no hace:** no corrige respuestas oficiales ni completa resultados.
- **Origen:** R8, HU5 y el plan de evaluación.

## Paso 2. Comparar y comprobar

- **Entra:** los pares del paso 1, los avisos de la corrida y las notas originales. **Sale:** aciertos, errores, y condiciones cumplidas, no cumplidas o sin comprobar.

### A. Contra las respuestas

En las 30 etiquetadas o en las propias: resultado por paciente, valor de los 7 criterios, métrica principal, tabla de esperado contra obtenido y límites.

- El asistente y la regla simple se miden con el mismo código, las mismas notas y la misma métrica.
- Con varias corridas, condiciones y límites se exigen en cada una, sin promediar. La 1 es la cifra principal. Se cuenta cuántas notas dieron lo mismo en todas.
- Una nota «no procesada» tiene su propia columna, y cuenta como resultado errado y 7 criterios errados.
- La comparación con la regla simple informa cuántas notas acierta solo cada uno y su valor p.
- Aparte, sin límite, **cuánto acierta el modelo solo:** se aplican los pasos 6 y 7 al dato que entregó antes de verificarlo, que ya está guardado. Si las reglas cambiaron desde la
  corrida, queda «no se pudo comprobar» ([D95](minor-decisions.md#d95)). Como el fragmento no se guarda, la cita de ese dato es la frase que señaló el modelo.
- En los casos propios se cuentan los **pares resueltos,** también para la regla simple: el criterio que cambia sale bien en las dos versiones, y también el resultado del paciente.
  Los pares cuyas dos versiones llevan la misma respuesta van aparte.

### B. Sin respuestas

En todas las notas de la corrida, contra el archivo del que salieron ([D91](minor-decisions.md#d91)):

| Condición | Qué comprueba |
|---|---|
| Citas (R2, CA2) | Todo `cumple` y `no_cumple` lleva cita. Toda cita está tal cual en su nota, también las que van dentro de los avisos |
| Datos personales (CA3) | Ninguno en la salida ni en lo enviado al modelo |
| Avisos (R7, CA6), solo en corridas del asistente | Hay exactamente uno por cada posible candidato y cada «revisar», y ninguno para el resto. Cada uno tiene 60 palabras o menos, contadas por espacios, dice qué se cumple y nombra todo lo que falta |

**Medición comprueba con código propio,** y solo reutiliza el del asistente para *reproducir* lo que pasó: volver a ocultar, y aplicar los pasos 6 y 7. Si buscara datos personales con la
misma función que los filtró al guardar, pasaría siempre.

**Cómo se comprueba CA3** ([D92](minor-decisions.md#d92)):

- se busca en toda la salida, con reglas, cualquier correo, teléfono, RUT o marca sin reemplazar;
- lo enviado al modelo no se guarda, pero sí su **huella**. Se vuelve a ocultar y numerar cada nota, y se comparan: si calza, se revisa ese texto; si no, queda «no se pudo comprobar». Sin
  huella, no se envió nada, como en la regla simple;
- **una persona** lista los datos personales de las 10 notas, después de las corridas y antes del reporte, y se buscan uno por uno, también en las respuestas grabadas. No depende de nuestras
  reglas. La lista va en `output/`, que git ignora, y se indica al medir;
- si la lista falta, CA3 figura como «pendiente», y el reporte siguiente dice que es la misma corrida, ahora con la lista. Quien repita la medición con las grabaciones también verá
  «pendiente», porque la lista no se publica;
- no la hace un agente ni un modelo como juez: serían un modelo externo leyendo los datos, que es lo que R6 prohíbe. En producción, con muchas notas y sin lista, serviría un modelo **local**
  sobre una muestra.

**Qué no mide:** los datos que entrega el modelo. Si lee 8,9 donde dice 8,4, el criterio puede dar igual. De eso se encarga un programa aparte, junto a las pruebas, con el dato y la frase
esperados de cada caso propio ([D32](minor-decisions.md#d32)). Tampoco decide si una cita respalda su criterio: eso se revisa a mano, como dice el plan.

- **Origen:** R2, R7, R8, CA1 a CA6, RNF1 a RNF4.

## Paso 3. Reportar

- **Entra:** lo del paso 2, con los tokens y tiempos de las corridas. **Sale:** un archivo en `reports/`.
- **Criterios de aceptación:**
  - muestra la métrica del asistente y la de la regla simple, lado a lado (CA7), con una columna «siempre revisar» de referencia y los candidatos descartados en la primera fila;
  - usa conteos antes que porcentajes («28 de 30») y separa requisitos de metas propias;
  - dice qué condiciones y mínimos se cumplen y cuáles no, sin esconder los que fallan;
  - ordena los errores del más grave al menos grave, con la cita y el motivo, para elegir los 3 que se explican (CA7);
  - incluye los aciertos por criterio y cuántas veces se activó el resguardo de los avisos;
  - informa el costo por nota con una tabla de precios con fecha, contando las notas fallidas, o el tiempo por nota si el modelo es local (RF11);
  - lleva su fecha, no reemplaza a uno anterior y dice cuántas mediciones oficiales previas hay en `reports/` ([D97](minor-decisions.md#d97));
  - dice qué corridas midió, con qué modelo, canal, instrucciones, reglas y versión del código, y si viene de una grabación;
  - las notas propias se informan aparte, nunca sumadas a las oficiales;
  - no contiene el texto de las notas ni datos personales. Si encuentra uno, dice la nota y el tipo, nunca el valor.
- **Qué no hace:** no explica los errores ni saca conclusiones: lo hace una persona.
- **Origen:** CA7, RF10, RF11, RNF5.

## La regla simple

R8 pide comparar con «una regla simple de palabras clave». Es **una opción del comando de evaluar:** hace el mismo recorrido que el asistente y reemplaza solo los pasos 4 (extraer) y 5
(verificar). No reemplaza el cierre del paso 5: sus citas también se comprueban en la nota ([D17](../decisions.md#d17)).

- **Cómo obtiene los datos:** una lista corta de nombres por criterio, el primer número o fecha que los sigue, y negaciones directas («no», «sin», «niega»). Para la edad, el primer número antes de «años». Para
  la insulina, si hay una lista de «Medicamentos:» y ninguna palabra de insulina, cuenta como que no la usa. **No usa** la tabla de términos ni las
  señales de la [verificación](verification.md). Sí comparte con el asistente el código que interpreta números y fechas ([D98](minor-decisions.md#d98)).
- **Se construye en serio,** con las notas sin etiqueta, y se congela junto con el asistente. Da el resultado y los 7 criterios, con un fragmento: desde la primera hasta la última palabra que usó,
  sea nombre, valor o negación («Niega uso de insulina»). No genera avisos.
- **Qué se puede concluir:** si el **sistema completo** acierta más que una regla simple. No cuánto aporta el modelo, que se informa aparte.

## La medición oficial

1. Se cumple la lista de [lo que debe estar hecho](../evaluation-plan.md#qué-debe-estar-hecho-antes-de-la-primera-medición). Después se congelan el asistente, la regla simple y el código de
   medición ([D102](minor-decisions.md#d102)).
2. Se corren los casos reservados. Si uno falla, se informa; no se corrige antes de la oficial ([D93](minor-decisions.md#d93)).
3. Se ocultan y revisan las 60 notas, sin enviar nada al modelo, y se miran solo conteos.
4. Tres corridas del asistente, siempre sobre las 60 notas, y una de la regla simple, que no varía.
5. Se generan los avisos de las tres corridas.
6. Una persona lista los datos personales de las 10 notas.
7. Se mide. Si la búsqueda en las respuestas grabadas sale limpia, se publican junto con el reporte ([D26](minor-decisions.md#d26)).
8. Se publica, salga como salga ([D101](minor-decisions.md#d101)).
