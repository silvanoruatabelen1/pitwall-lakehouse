# ADR-001: Diseño de la exploración de OpenF1

**Fecha:** 2026-12-01 · **Estado:** propuesta

Borrador redactado a partir del código de [exploration/](../../exploration/README.md). Las alternativas y sus motivos se reconstruyeron al redactarlo y deben validarse antes de aceptar la decisión.

## Contexto
El Sprint 1 requiere medir OpenF1 para redactar el [contrato de datos](../data_contract.md) y revisar los supuestos de las SPEC. La fuente no tiene SLA, tiene un límite de tasa que la documentación no declara (se cita 30 por minuto; fuente a confirmar, [documentación](https://openf1.org/docs/)) y sus datos se distribuyen bajo CC BY-NC-SA 4.0. El extractor de SPEC-001 todavía no existe.

## Decisión
1. **Herramienta separada del extractor.** El código vive en `exploration/`, no en `ingestion/`. No tiene SPEC propia: sus criterios de aceptación (S1-CA-01 a S1-CA-07) figuran en su README.
2. **Entrada y salida separada del perfilado.** `openf1_client.py` hace las solicitudes y `profiling.py` contiene funciones puras, testeables sin red.
3. **Cortesía con la fuente.** Solicitudes secuenciales con al menos 2,5 s entre sí, marca de tiempo persistida en disco para respetar el intervalo entre corridas, hasta 5 intentos ante 429, 5xx o error de red, uso de `Retry-After` numérico y corte si pide más de 120 s. El contacto del User-Agent se toma de `PITWALL_CONTACT`; sin él no hay solicitudes.
4. **Caché local por URL y variante.** Se guardan las respuestas 200 y 404 en `.cache/openf1/`, fuera de Git. Una nueva descarga de la misma URL exige una variante explícita (reproducibilidad y snapshots).
5. **Muestra intencional y corte fijo.** Diez sesiones elegidas para cubrir casos, con la fecha de corte `AS_OF` escrita en el código para que la selección no cambie al reejecutar.
6. **Evidencia generada.** El script escribe `evidence/s1/` y reemplaza las tablas de campos del contrato entre sus marcas.
7. **Qué se versiona.** Recortes de respuestas reales (hasta 50 filas por endpoint) como fixtures con atribución; de los snapshots, sólo estados, tamaños, fechas y hashes (crudo y canónico). La redistribución de esos recortes quedó abierta tras verificar la licencia de la fuente: ver [ADR-003](ADR-003-fixtures-y-licencia-de-datos.md).
8. **Snapshots manuales.** La comparación se corre a mano, sin cron, por tratarse de una medición puntual.

## Alternativas consideradas
| Alternativa | Motivo del descarte |
|---|---|
| Escribir directamente el extractor de SPEC-001 | Su comportamiento depende de lo que la exploración mide (sin resultados, filtros, límite de tasa) |
| Explorar en un notebook sin versionar el código | Las cifras del contrato no se podrían regenerar ni testear |
| Descargar todas las sesiones de 2023 a 2026 | Más solicitudes y tiempo para un objetivo que es descubrir casos; a cambio, la muestra no permite generalizar |
| Muestra aleatoria | Podría omitir bandera roja, lluvia o auto de seguridad |
| Sin caché | Repetiría solicitudes en cada ajuste del perfilado |
| Versionar las respuestas crudas completas | Incorpora datos al repositorio, contra las reglas del proyecto |
| Fixtures sintéticos | No reflejarían los tipos y nulos de la fuente |

## Consecuencias
- La evidencia se puede regenerar sin llamar a la API sólo donde exista la caché. En un clon limpio se descargan datos nuevos, que pueden diferir, y el registro acumulado de intentos de T3 no se reconstruye.
- Un 404 queda en caché: si la fuente completa datos más tarde, la exploración no lo ve sin una variante nueva o sin borrar la caché.
- El intervalo mínimo no tiene bloqueo entre procesos simultáneos.
- Un `Retry-After` expresado como fecha no se interpreta: se aplica el backoff exponencial.
- Reejecutar `run_s1` sobrescribe `evidence/s1/`, los fixtures y las tablas de campos del contrato.
- Queda duplicación potencial con el extractor de S2. Al escribirlo habrá que decidir qué se reutiliza, bajo su SPEC.
- La ausencia de SPEC para `exploration/` es una excepción a la regla de desarrollo guiado por especificaciones. Aceptar este ADR implica aceptarla para herramientas de medición.
