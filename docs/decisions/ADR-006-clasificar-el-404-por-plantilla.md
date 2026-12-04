# ADR-006: Distinguir "sin resultados" de "filtro inválido" con plantillas de URL

**Fecha:** 2026-12-04 · **Estado:** propuesta

Borrador redactado a partir de `ingestion/openf1_urls.py` y `tests/test_openf1_urls.py`. Las alternativas y sus motivos se reconstruyeron al redactarlo y deben validarse antes de aceptar la decisión.

## Contexto
- OpenF1 responde HTTP 404 con `{"detail": "No results found."}` cuando una consulta válida no tiene filas (`pit` de la sesión 7787, que no trae filas pese a tener 65 vueltas de salida registradas) y también cuando el filtro no es admitido (`meetings?session_key=9472`). Las dos respuestas tienen el mismo estado, las mismas cabeceras y el mismo cuerpo de 30 bytes ([T3](../../evidence/s1/t3_extraccion.md), [T5](../../evidence/s1/t5_pruebas.md), [contrato](../data_contract.md), H1 y H2).
- SPEC-001 v0.2 pide registrar el primer caso como `EMPTY` y reintentarlo de forma acotada, y rechazar el segundo (sección 5 y CA-07).
- Si un filtro inválido se tomara por un vacío, el extractor lo reintentaría para siempre o, peor, daría una carrera por completa sin haber pedido nada válido.

## Decisión
La distinción se hace **antes de enviar**, no al leer la respuesta. `ingestion/openf1_urls.py` define las únicas consultas permitidas (endpoints por sesión con `session_key`; `meetings` y `sessions` por `year`, y `sessions` además con `session_name`), con tres funciones puras:
- `build_url` arma la URL o falla con `InvalidQueryError` sin tocar la red.
- `validate_url` acepta sólo una URL idéntica a la que armaría `build_url`.
- `classify_response` devuelve `SUCCEEDED`, `EMPTY` o `FAILED`, con la precondición de que la URL salió de `build_url`: así, un 404 con ese cuerpo sólo puede significar "sin resultados".

Un test de contrato (CA-07 de SPEC-001) fija la premisa con las dos respuestas reales como fixtures: son indistinguibles, la primera pasa `validate_url` y es `EMPTY`, y la segunda no se puede armar.

## Alternativas consideradas
- **Tratar todo 404 como `EMPTY`.** Es lo más simple; esconde los errores de filtro, que es lo que S1 corrigió.
- **Tratar todo 404 como error.** Detendría la carga por datos que legítimamente no existen (la carrera sin `pit`).
- **Sondear con una consulta adicional** (por ejemplo pedir `sessions` antes de cada endpoint) para decidir si el filtro era válido. Duplica solicitudes con un límite de tasa que ya condiciona el diseño, y no distingue un filtro inválido de un vacío real.
- **Inspeccionar el mensaje o las cabeceras.** No hay diferencia observable entre los dos casos.

## Consecuencias
- Las plantillas hay que mantenerlas al día con la API: si OpenF1 admitiera un filtro nuevo o dejara de admitir uno, el cambio lo detecta el test de contrato sólo si se regeneran las fixtures; la API real no se consulta en los tests.
- La plantilla no detecta un filtro bien formado con un valor inexistente (por ejemplo un `session_key` que no existe). Es esperable que responda igual y se clasifique `EMPTY`; no se probó.
- Un 200 que no es una lista y un 404 con otro cuerpo se clasifican `FAILED`. El 429 persistente y el 5xx también, porque los reintentos los resuelve quien llama (SPEC-001, sección 4).
- El módulo existe y está probado, pero todavía no lo usa ningún extractor (S2). La política de reintentos de `EMPTY` (3 corridas o 7 días) es una propuesta de SPEC-001 sin medir.
- Las dos respuestas 404 son mensajes de error y no datos de carreras, de modo que el test no depende de la decisión sobre fixtures reales o sintéticas de [ADR-003](ADR-003-fixtures-y-licencia-de-datos.md).
