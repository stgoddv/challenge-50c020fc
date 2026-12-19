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
