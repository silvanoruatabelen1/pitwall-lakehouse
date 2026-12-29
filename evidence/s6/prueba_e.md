# Prueba E: PR, plan en CI y primer deploy desde Actions (2026-12-28)

## Antes de abrir el PR

El environment `databricks-deploy` (consultado por la API pública de GitHub): existe, exige una
revisora (la dueña del repositorio), la autorrevisión está apagada para que pueda aprobar un deploy
que dispara su propio push, los administradores no pueden saltearlo y sólo permite desplegar desde
`main`.

## PR y merge

- PR #1 desde `s6-orquestacion`: 26 commits, 38 archivos, sin conflictos con `main` (que no se movió
  desde que se creó la rama).
- CI en verde en el push y en el PR. `deploy.yml` en el PR corrió `validate` y `plan`: **0 para
  agregar, 0 para cambiar, 0 para borrar, 4 sin cambios**. La caja de merge marcó 5 checks exitosos
  y 1 salteado (el job `deploy`, que sólo corre en un push a `main`).
- Merge commit y no squash, como en S4 y S5, para conservar los 26 commits. El árbol de `main`
  quedó idéntico al de la rama, o sea que se despliega lo mismo que pasó el CI.

## Deploy desde `main`

El push disparó dos corridas: `ci` (verde) y `deploy.yml`.

| Etapa | Resultado |
|---|---|
| `plan` | `success`, 7 s. Mismo plan: 0 para agregar, 0 para cambiar, 0 para borrar, 4 sin cambios. |
| `deploy` | Esperó la revisión del environment, que aprobó la revisora (GitHub registra la aprobación a su nombre). Luego `success`, 8 s. |

## Después del deploy

| Qué | Resultado |
|---|---|
| ID del job | El mismo, con la misma fecha de creación (2026-12-10 13:17 UTC). |
| Settings del job | Idénticos a los de antes del deploy. |
| Pipeline `silver`, esquema `quality`, volumen `autoloader_state` | Mismos IDs. |
| `bundle plan` | Otra vez 0 para agregar, 0 para cambiar, 0 para borrar, 4 sin cambios. |
| Archivos del bundle | Los 15 archivos regulares (`src/pitwall/*.py` y `sql/gold/*.sql`) son idénticos por sha256 entre el workspace y el repo, y no sobra ninguno. |

## Qué cubre y qué no

- Cubre que el token del CI puede desplegar el bundle: hasta ahora desde Actions había subido
  archivos al volumen, corrido el job y consultado sus propios tokens; con este deploy ejerció
  también `bundle deploy`.
- **El deploy no cambió ningún recurso**: el estado desplegado a mano desde la rama ya era el del
  repo, así que el plan estaba vacío y «mismo ID» se cumple sin haberse puesto a prueba. No se
  probó un deploy que modifique recursos desde CI, ni que el workflow frene un plan que borra o
  recrea (lo hace por diseño, no se provocó).
- GitHub avisa que `actions/checkout` (fijado por SHA a v4.4.0) apunta a Node.js 20, deprecado:
  hoy corre forzado en Node 24 y funciona.
