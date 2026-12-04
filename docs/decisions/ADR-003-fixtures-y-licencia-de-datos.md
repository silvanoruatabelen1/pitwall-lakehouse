# ADR-003: Fixtures reales o sintéticas, y licencia de los datos redistribuidos

**Fecha:** 2026-12-04 · **Estado:** propuesta (sin decisión)

Este ADR reúne las opciones y no elige. La decisión es de Belén y conviene tomarla antes de mergear a `main`, porque a partir de ahí los recortes quedan en el historial público.

## Contexto
- El `LICENSE` del repositorio de OpenF1 es CC BY-NC-SA 4.0 (verificado el 04/12/2026). Exige atribución, uso no comercial y compartir igual. Ni la documentación ni el README del repositorio dicen de forma expresa que esa licencia alcance a los datos que sirve la API ([contrato de datos](../data_contract.md#licencia-y-uso-de-los-datos)).
- El repositorio es público y contiene hoy 8 archivos de datos en `tests/fixtures/openf1/` (157 KB): recortes reales de hasta 50 filas por endpoint, generados por `exploration/run_s1.py`. Tienen atribución en su README. Hay además dos respuestas 404 reales completas, que son mensajes de error y no datos de carreras.
- SPEC-001 v0.2, CA-07, pide que un test de contrato distinga "sin resultados" de "filtro inválido" "con fixtures reales recortadas".
- SPEC-000 v0.2, sección 6, remite a un ADR el tratamiento de los datos redistribuidos.
- La licencia del código del repositorio no se eligió, y no hay `LICENSE`. Es una decisión distinta de esta, aunque se cruzan en un punto (ver Consecuencias).

## Decisión
Pendiente. Las opciones:

### Opción A: mantener las fixtures reales, con atribución y aviso de uso no comercial
| Ventajas | Riesgos |
|---|---|
| Los tests fijan el comportamiento real de la API, que es lo que se midió en S1 y lo que el CA-07 pide. | Se redistribuyen datos cuyo alcance de licencia no es explícito. Si OpenF1 o un tercero lo objetara, habría que retirarlos del historial de Git, no sólo de la última versión. |
| Ya existen y se regeneran con un comando. | Compartir igual: lo derivado debería llevar la misma licencia o una compatible. El directorio de fixtures no podría quedar bajo una licencia permisiva de código. |
| Detectan cambios de la API al regenerarlas. | El aviso de uso no comercial limita a quien reutilice el repositorio con fines comerciales, aunque sólo sea para los tests. |
| No hace falta cambiar ninguna SPEC. | Un revisor puede leerlo como un proyecto que redistribuye datos con licencia ambigua. |

### Opción B: reemplazarlas por fixtures sintéticas
| Ventajas | Riesgos |
|---|---|
| El repositorio no redistribuye datos de OpenF1: no hay dudas de alcance ni de compartir igual en el código. | Los tests dejan de contrastarse con la realidad. Una fixture sintética refleja lo que uno cree que hace la API, que es el sesgo que S1 corrigió (por ejemplo, un `pit` vacío tomado por legítimo y la salida siempre en la vuelta siguiente). |
| Permite construir a medida los casos de borde (virtual sin cierre, sprint, carrera sin `pit`) y son deterministas. | CA-07 pide "fixtures reales": habría que cambiar SPEC-001 (v0.3) o el criterio quedaría sin cumplir. |
| La licencia del código puede ser una sola para todo el repositorio. | Hay que escribirlas y mantenerlas, y documentar de dónde sale cada valor. |

Lo que no depende de esta decisión: el cuerpo de un 404 (`{"detail": "No results found."}`) es un mensaje de error, no datos de carreras, de modo que el test de contrato del 404 funciona igual con cualquiera de las dos opciones.

## Alternativas consideradas
- **Pedir aclaración a OpenF1** sobre el alcance de la licencia. No bloquea ninguna opción, pero la respuesta puede cambiar el riesgo de A. No se hizo.
- **Quitar también la evidencia con datos (`evidence/s1/`) y los valores del contrato.** Fuera de esta decisión: son agregados y listados, no respuestas de la API, pero el criterio de compartir igual los alcanzaría igual si la licencia cubre los datos.

## Consecuencias
- Con A: el directorio `tests/fixtures/openf1/` lleva su propio aviso de licencia sea cual sea la del código, y el README lo declara. Si se elige una licencia permisiva para el código, esa excepción debe decirse expresamente.
- Con B: hay que reemplazar los 8 archivos de datos (las dos respuestas 404 pueden quedar tal cual), ajustar `exploration/run_s1.py` (hoy los genera desde la caché) y los tests que los leen, y versionar SPEC-001 (CA-07).
- En ambos casos: la licencia del código se elige aparte, y mientras no se elija el repositorio no tiene `LICENSE`.
- El resto del contenido derivado de los datos (evidencia y contrato) queda sujeto a la lectura más restrictiva de la licencia hasta que se aclare.
