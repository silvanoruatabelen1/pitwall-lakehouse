# Tests y CI del Sprint 1 (S1-CA-07)

## GitHub Actions

Consultado en la API pública de GitHub, sin credenciales (corridas 4 y 5 el 01/12/2026, corrida 6 el 04/12/2026). Salida resumida:

| Corrida | Workflow | Evento | Commit | Estado | Resultado |
|---|---|---|---|---|---|
| 4 | `ci` | `push` a `s1-contrato-datos` | `3f387f9` | `completed` | `success` |
| 5 | `ci` | `push` a `s1-contrato-datos` | `25abfec` | `completed` | `success` |
| 6 | `ci` | `push` a `s1-contrato-datos` | `2b180a3` | `completed` | `success` |

El workflow ejecuta `ruff check`, `ruff format --check` y `python -m pytest`; falla si no se recolecta ningún test.

### Corrida 6 (commit `2b180a3`)

Es la primera con las versiones fijadas: runner `ubuntu-24.04`, `actions/checkout` y `actions/setup-python` por SHA de commit, Python 3.11 leído de `.python-version` e instalación con `pip install --require-hashes -r requirements-dev.txt`. Los pasos de la API de GitHub: instalar, lint y tests, los tres en `success`.

Límite: la API pública no devuelve los logs, de modo que de esta corrida no se archivó la cantidad de tests ni la versión exacta de Python instalada en el runner. Esos datos salen sólo de la corrida local de abajo.

## Local, antes del primer commit del sprint

Python 3.14.7:

```text
ruff check .            All checks passed!
ruff format --check .   44 files already formatted
python -m pytest -q     38 passed
```

Búsqueda por patrones en los archivos a commitear (URL del repositorio, usuario, correo, tokens, hosts de Databricks y rutas del perfil local): sin coincidencias. `.cache/` está ignorada por Git y las fixtures tienen como máximo 50 filas.

## Local, 04/12/2026, Python 3.11.18 (el del CI)

Entorno recreado con `uv venv --python 3.11 --seed .venv` e instalado desde `requirements-dev.txt`:

```text
ruff check .            All checks passed!
ruff format --check .   49 files already formatted
python -m pytest -q     83 passed
```

Los 83 tests incluyen los 45 del test de contrato del 404 (`tests/test_openf1_urls.py`). Se comprobó por mutación que ese test falla si `meetings` admite `session_key` y si cualquier 404 cuenta como vacío.

## Alcance

Las corridas 4 y 5 son anteriores al commit que agrega este archivo; la corrida 6 es la del último commit funcional y no incluye los cambios posteriores a `2b180a3`. La búsqueda por patrones no reemplaza un escáner de secretos en el CI (RNF-04), que sigue pendiente.
