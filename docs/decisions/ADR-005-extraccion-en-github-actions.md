# ADR-005: La extracción de OpenF1 corre en GitHub Actions y no en Databricks

**Fecha:** 2026-12-04 · **Estado:** propuesta

Formaliza la decisión de partida 2 del [brief](../brief.md), que figuraba "a formalizar como ADR". Se redacta después de reescribir la justificación el 04/12/2026, tras verificar el acceso saliente. Las alternativas y sus motivos se reconstruyeron al escribirlo y deben validarse antes de aceptar la decisión.

## Contexto
- Free Edition ofrece sólo cómputo serverless, con cuota diaria, y acceso saliente restringido a una lista de dominios que no es pública (SPEC-000, sección 6).
- Una solicitud desde un notebook serverless a `api.openf1.org` respondió 200 el 01/12/2026 ([prueba](../../evidence/s1/egress_test.md)). Es una sola solicitud, en un workspace, en un momento: no prueba estabilidad ni respuestas grandes.
- El extractor respeta un intervalo mínimo de 2,5 s entre solicitudes (SPEC-001, sección 4). El backfill de 2023 a 2025 son 426 solicitudes, al menos 17,8 minutos, un cálculo y no una ejecución ([T6](../../evidence/s1/t6_volumetria.md)).
- La premisa original ("Free Edition no llega a OpenF1") resultó falsa en lo medido; el hallazgo H13 del [contrato](../data_contract.md) lo registra.

## Decisión
La extracción corre en un workflow de GitHub Actions (y localmente para pruebas) y sube los archivos al volumen `pitwall.raw.landing`. No corre dentro de Databricks. Las razones, en el orden en que las fija SPEC-001 sección 2:
1. **Cuota.** Esperar el intervalo entre solicitudes consumiría cómputo serverless de la cuota diaria. Este consumo no se midió.
2. **Dependencia de una lista no publicada.** El acceso saliente a OpenF1 funciona hoy, pero la lista de dominios permitidos no es pública y puede variar.
3. **Separación entre extracción y transformación.** Permite reprocesar sin volver a llamar a la API.

## Alternativas consideradas
- **Un job o notebook serverless que llame a la API.** Funciona con el acceso verificado y evitaría el token en el CI, pero gasta cuota en esperas y depende de una lista que puede cambiar. Se descartó por esas dos razones; no se probó una corrida completa.
- **Extracción manual desde la computadora local.** Sirve para pruebas, no para la ingesta programada (CA-S3 de SPEC-000).
- **Un servicio externo de cómputo (por ejemplo una función en la nube).** Agrega una plataforma fuera del alcance y del costo cero.

## Consecuencias
- El workflow necesita credenciales para subir al volumen. Está diseñado con `DATABRICKS_HOST` y `DATABRICKS_TOKEN` como GitHub Secrets; **todavía no están cargados**, ningún workflow los usa y falta el ADR de autenticación de CI (SPEC-001 sección 8).
- El manifiesto se reescribe completo por un solo escritor, garantizado con el grupo de concurrencia de GitHub Actions (SPEC-001, sección 4). Lo que SPEC-001 deja como [NO VERIFICADO] sobre la Files API sigue abierto.
- Si la cuota no fuera un problema real, la decisión se podría revisar: la razón 1 es un supuesto sin medir.
- Un fallo de GitHub Actions detiene la ingesta aunque Databricks esté disponible.
