# ADR-004: Entorno reproducible y CI con versiones fijadas

**Fecha:** 2026-12-04 · **Estado:** propuesta

Borrador redactado después del hecho, a partir de `.github/workflows/ci.yml`, `.python-version`, `requirements-dev.txt` y `.gitattributes`. Las alternativas y sus motivos se reconstruyeron al redactarlo y deben validarse antes de aceptar la decisión.

## Contexto
- La convención del proyecto es Python 3.11 (CLAUDE.md), pero el entorno local usaba 3.14.7 y el CI, 3.11 ([revisiones](../../evidence/s1/revisiones.md)). La diferencia ya tuvo un efecto medible: el compresor gzip cambia entre versiones y los tamaños de T6 variaron menos de 2 % ([T6](../../evidence/s1/t6_volumetria.md)).
- Una revisión de `bundle-reviewer` marcó acciones fijadas por etiqueta y herramientas sin versión máxima como observación baja.
- El repositorio se edita desde Windows; con `core.autocrlf` los archivos quedaban con finales de línea mezclados y los parches a archivos de texto se volvían poco confiables.

## Decisión
1. **Python 3.11 declarado en `.python-version`.** El CI lo lee con `python-version-file`; el entorno local se crea con la misma versión (README, sección "Entorno local").
2. **Dependencias exactas y con hash.** `requirements-dev.txt` se genera con `uv pip compile` (`--universal --generate-hashes`) y el CI lo instala con `pip install --require-hashes`. El paquete se instala aparte con `--no-deps`, para que no resuelva nada.
3. **Acciones fijadas por SHA de commit**, con la versión en un comentario, y runner `ubuntu-24.04` en lugar de `ubuntu-latest`.
4. **Permisos mínimos y una corrida por referencia.** `permissions: contents: read`, `persist-credentials: false` en el checkout, `concurrency` con cancelación y `timeout-minutes`.
5. **`.gitattributes` con `* text=auto eol=lf`** y los binarios declarados.

## Qué evidencia respalda esto
| Hecho | Evidencia | Límite |
|---|---|---|
| El workflow con las versiones fijadas terminó en `success` (corrida 6, commit `2b180a3`) | [ci.md](../../evidence/s1/ci.md) | La API pública no devuelve logs: no se archivó la versión de Python del runner ni la cantidad de tests |
| 83 tests y `ruff` limpio con Python 3.11.18 en local | [ci.md](../../evidence/s1/ci.md) | Salida transcripta, local |

## Alternativas consideradas
- **Acciones por etiqueta (`@v4`).** Más simple de leer y de actualizar, pero una etiqueta se puede mover y el cambio no queda en el historial del repositorio.
- **`ubuntu-latest`.** Evita mantener la versión, pero cambia sin aviso y puede romper el CI sin un commit que lo explique.
- **Solo `pyproject.toml` con rangos (`requests>=2.31`).** Es lo que había; no da reproducibilidad entre corridas ni protege contra un paquete reemplazado.
- **Otro gestor de bloqueo (`pip-tools`, Poetry, `uv.lock`).** No se evaluaron en detalle; se eligió `uv pip compile` porque produce un `requirements.txt` plano que `pip` instala sin herramientas adicionales en el CI.

## Consecuencias
- Actualizar una dependencia o una acción es un paso manual: regenerar `requirements-dev.txt` o buscar el SHA nuevo. No hay Dependabot ni Renovate configurado; es un pendiente, y sin él las versiones fijadas envejecen sin aviso.
- `requires-python = ">=3.11"` no tiene tope: nada impide instalar el paquete con una versión posterior, y los tamaños gzip pueden variar unos pocos por ciento según la versión.
- No se verificó qué versión de Python usa el runtime serverless de Databricks. Lo que corra allí no está cubierto por esta decisión.
- El CI no incluye un escáner de secretos (RNF-04 sigue pendiente).
