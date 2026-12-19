# Deuda técnica

Lo que sabemos que está incompleto y decidimos no corregir todavía. Todo hallazgo cierto de una revisión que quede sin corregir termina aquí, sin importar su gravedad.

No son los [límites del método](../design.md#límites-conocidos), que no se resuelven programando más, ni las [mejoras](../roadmap.md#4-mejoras-opcionales). Los códigos no se reutilizan: lo
resuelto se marca así, no se borra.

| Código | Qué falta | Por qué no se corrigió | Consecuencia | Cuándo retomarlo |
|---|---|---|---|---|
| <a id="t1"></a>T1 | La estimación de 59 palabras del aviso supone las citas más cortas. Si la insulina se respalda con la lista de medicamentos, suma 15 a 17 palabras más | El [resguardo](../design/alerts.md#que-siempre-quepa) ya impide pasar de 60 | Se activará más de lo estimado, y esos avisos irán con menos citas | Al medir los avisos con las notas sin etiqueta |
| <a id="t2"></a>T2 | El sistema responde distinto si un paciente «no es suyo» o «no existe» | Los datos son ficticios y no hay autenticación | Confirma que un código existe | Al agregar un login |
| <a id="t3"></a>T3 | Si un archivo trae varias notas de un paciente, se apartan todas ([D21](../design/minor-decisions.md#d21)) | En los datos oficiales no ocurre, y elegir una sería una decisión clínica | Ese paciente queda sin resultado | Al conectar la ficha clínica: evaluarlas todas y pedir el código de la nota |
| <a id="t4"></a>T4 | El código no reconoce una insulina mal escrita («insluina»), una marca que no esté en la tabla, ni una pista como «un inyectable» o «bomba» | La investigación proponía exigir que la lista de medicamentos no tuviera palabras desconocidas, y eso rechaza listas buenas. Se prefirió partir sin esa regla | Si el modelo tampoco la ve y dice «lista sin insulina», sale un candidato falso. Si el modelo la ve, queda en «revisar» | Si aparece en los casos propios o en la medición |
| <a id="t5"></a>T5 | Las comprobaciones de un PR no son obligatorias: se puede integrar uno que falla, uno con conflictos no las corre, y un PR puede cambiar las suyas o silenciar un hallazgo | El plan gratuito de GitHub no las exige en un repositorio privado ([D110](../design/minor-decisions.md#d110)) | Depende de que quien aprueba mire el resultado y los cambios en `.github/` | Si el repositorio pasa a ser público o cambia de plan: exigirlas |
| <a id="t6"></a>T6 | Un cambio en las notas o respuestas oficiales se ve en un PR solo como «archivo binario» ([D117](../design/minor-decisions.md#d117)), y ninguna prueba compara su huella | No cambian, y todavía no hay código que las lea | Una modificación por error pasaría sin que se note qué cambió | Al escribir la lectura de los datos |
| <a id="t7"></a>T7 | Una prueba que lea las notas oficiales y falle podría mostrarlas en el registro de la CI | Todavía no hay pruebas que las lean | Alguien podría ver notas etiquetadas antes de medir | Al escribir la lectura de los datos: probar con notas inventadas |
| <a id="t8"></a>T8 | Dos estudios ya terminados, uno fuera de los 6 meses y otro dentro, quedan en `sin_info`, aunque el segundo basta para excluir | Cualquier diferencia entre dos menciones se trata igual, y es la regla más simple | Se revisa un caso que se podía descartar | Si aparece en los casos propios o en la medición |
