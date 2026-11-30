# Sprint 0: herramientas locales y autenticación de la CLI

Salidas de terminal (Windows 11, PowerShell 5.1) del 30/11/2026. Los datos de cuenta están reemplazados por `XXXX`.

## Versiones instaladas

```text
git --version          -> git version 2.53.0.windows.1
python --version       -> Python 3.14.7
databricks -v          -> Databricks CLI v1.28.0
claude --version       -> 2.1.332 (Claude Code)
code --version         -> 1.106.3
```

## Autenticación de la CLI (perfil `pitwall`, OAuth U2M)

Comando: `databricks current-user me`

```json
{
  "active": true,
  "emails": [{ "primary": true, "type": "work", "value": "XXXX" }],
  "groups": [
    { "display": "admins", "type": "direct", "value": "XXXX" },
    { "display": "users", "type": "direct", "value": "XXXX" }
  ],
  "id": "XXXX",
  "userName": "XXXX"
}
```

Nota: el almacenamiento seguro de tokens de Windows (Credential Manager) falló al guardar el token con "The parameter is incorrect". Se usa `DATABRICKS_AUTH_STORAGE=plaintext` como variable de entorno de usuario. La causa exacta no está confirmada por documentación oficial.

## Agentes de Claude Code

```text
claude plugin validate .claude/agents -> Validation passed
```

Delegación comprobada con `data-quality-reviewer`.
