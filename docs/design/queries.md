# Consultar resultados

Muestra lo que ya está guardado, en tres vistas. **Solo lee:** crear avisos y registrar respuestas es de [otro flujo](alerts.md).

| Vista | Para quién | Qué responde | Cubre |
|---|---|---|---|
| Mis avisos | Médico | ¿Qué avisos tengo y en qué estado están? | HU1, S5 |
| Detalle de un paciente | Médico y equipo científico | ¿En qué se basó este resultado? | HU2, RF8 |
| Datos que faltan | Equipo científico | ¿Qué datos hay que pedir? | HU3, RF9 |

Las tres comparten los mismos pasos, todos código: buscar la corrida, filtrar lo que puede ver quien pregunta y mostrar. Cómo se verían los comandos, con nombres por
confirmar al construir:

```
list-alerts --run 7 --as MED-03
show-patient PAC-012 --run 7 --as MED-03
list-missing --run 7 --as research-team
```

## Reglas comunes a las tres vistas

- **Criterios de aceptación:**
  - indicar quién pregunta y qué corrida es obligatorio. Sin corrida, da un error con las disponibles ([D82](minor-decisions.md#d82));
  - cada corrida dice si la produjo el asistente o la regla simple, y sobre qué notas;
  - cada vista dice de qué corrida y fecha es;
  - un médico ve solo a sus pacientes. El equipo científico ve el detalle y los datos que faltan de todos, pero no los avisos;
  - no aparecen datos personales, solo códigos y citas (R6, HU4);
  - ningún error repite lo que se escribió ([D69](minor-decisions.md#d69));
  - mostrar no cambia nada de lo guardado.
- **Si falla:** si la corrida o el médico no existen, o un código está mal escrito, lo dice y no muestra nada más.
- **Qué no hacen:** no evalúan, no cambian resultados y no comprueban la identidad de quien pregunta.

## Vista 1. Mis avisos

- **Entra:** la corrida y el médico. **Sale:** sus avisos, cada uno con el código del paciente, el texto, el estado y su fecha.
- **Criterios de aceptación:**
  - muestra todos los avisos de ese médico y ninguno de otro;
  - el texto es el mismo que se guardó, sin cambios;
  - el estado es el vigente: generado, visto, aceptó evaluar o descartó (R7);
  - mostrarlo no lo marca como visto: eso lo registra el médico ([D85](minor-decisions.md#d85));
  - dice qué pacientes suyos no se pudieron evaluar, por su código ([D71](minor-decisions.md#d71));
  - dice cuántos pacientes suyos quedaron como «no candidato», y sus códigos, para que pueda abrir el detalle si algo le extraña. No es un aviso
    ([D86](minor-decisions.md#d86));
  - si no tiene avisos, lo dice.
- **Qué no hace:** no registra la respuesta ni envía nada.
- **Origen:** HU1, R7, S5. El equipo científico no los ve: ningún requisito lo pide ([S14](../assumptions.md#s14)).

## Vista 2. Detalle de un paciente

- **Entra:** la corrida, quién pregunta y un `PAC-###`. **Sale:** el resultado y los 7 criterios.
- **Criterios de aceptación:**
  - muestra siempre los 7 criterios, con su valor oficial y una explicación: «Uso de insulina (exclusión): cumple. Usa insulina, así que queda excluido» (R2, HU2,
    [D88](minor-decisions.md#d88));
  - cada criterio `cumple` o `no_cumple` lleva la frase completa de la nota. Si esa frase trae un dato personal oculto, lleva el fragmento corto (HU2, R3, R6);
  - un `sin_info` muestra el motivo y, si la nota trae algo dudoso o incompleto, la frase. Un `no_aplica` muestra si es por sexo o por edad (S1);
  - en una contradicción muestra las dos frases;
  - señala qué criterios causaron el resultado, y muestra el código CIE-10 `E11` junto al diagnóstico;
  - si un médico pide un paciente que no es suyo, se rechaza.
- **Si falla:** distingue un paciente que no existe de uno «no procesado». Del segundo dice por qué, sin texto de la nota.
- **Qué no hace:** no muestra la nota completa, ni la original ni con los datos ocultados ([D89](minor-decisions.md#d89)). Tampoco recomienda qué hacer: la decisión es del
  médico.
- **Origen:** HU2, RF8, R2, R3, R6, S1.

## Vista 3. Datos que faltan

- **Entra:** la corrida y quién pregunta. **Sale:** una fila por criterio sin verificar: paciente, su médico, resultado, criterio y motivo. El médico aparece para saber a quién
  pedirle el dato.
- **Criterios de aceptación:**
  - incluye todos los criterios `sin_info` de todos los pacientes, sin importar su resultado (HU3, RF9), con los de «revisar» primero ([D87](minor-decisions.md#d87));
  - el motivo dice qué hacer: pedir el dato si no está; completarlo si es incompleto, diciendo qué parte falta; o confirmarlo si es dudoso o no se pudo verificar;
  - lista las notas que no se pudieron procesar, con su motivo. Las que no traen códigos válidos, por número de fila;
  - si no falta nada, lo dice.
- **Qué no hace:** no pide el dato ni contacta a nadie.
- **Origen:** HU3, RF9. El orden es nuestro.

## Quién puede ver qué

| | Pregunta | Aquí |
|---|---|---|
| Autenticación | ¿Eres quien dices ser? | No se comprueba: la identidad se declara en el comando y se da por cierta. Es un límite |
| Autorización | ¿Tienes permiso para ver esto? | Sí: es una regla de código y se prueba |

| Comando | Médico | Equipo científico |
|---|---|---|
| Evaluar, generar avisos, medir | Sin control de acceso: son comandos de operación, pensados para el equipo científico ([D84](minor-decisions.md#d84)) | Igual |
| Mis avisos | Los suyos | No |
| Detalle | Sus pacientes | Todos ([S15](../assumptions.md#s15)) |
| Datos que faltan | No | Sí |
| Responder un aviso | Los suyos | No |

El paciente se asocia al médico por el `medico_id` de su nota ([S12](../assumptions.md#s12)).

**En producción:** login y roles; varios médicos y notas por paciente, desde la ficha clínica; y registro de quién vio qué. Al agregar el login cambia de dónde viene la
identidad, no las reglas.
