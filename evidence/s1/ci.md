# Tests y CI del Sprint 1 (S1-CA-07)

## GitHub Actions

Consultado el 01/12/2026 en la API pública de GitHub, sin credenciales. Salida resumida:

| Corrida | Workflow | Evento | Commit | Estado | Resultado |
|---|---|---|---|---|---|
| 4 | `ci` | `push` a `s1-contrato-datos` | `3f387f9` | `completed` | `success` |

El workflow instala el paquete con Python 3.11 y ejecuta `ruff check`, `ruff format --check` y `python -m pytest`; falla si no se recolecta ningún test.

## Local, antes del primer commit del sprint

Python 3.14.7:

```text
ruff check .            All checks passed!
ruff format --check .   44 files already formatted
python -m pytest -q     38 passed
```

Búsqueda por patrones en los archivos a commitear (URL del repositorio, usuario, correo, tokens, hosts de Databricks y rutas del perfil local): sin coincidencias. `.cache/` está ignorada por Git y las fixtures tienen como máximo 50 filas.

## Alcance

La corrida listada es anterior al commit que agrega este archivo. La búsqueda por patrones no reemplaza un escáner de secretos en el CI (RNF-04), que sigue pendiente.
