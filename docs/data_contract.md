# Contrato de datos — OpenF1

**Versión:** 0.0 (plantilla) · **Se completa:** S1, con mediciones reales sobre una carrera completa.

## 1. Fuente
| Atributo | Valor |
|---|---|
| Proveedor | OpenF1 (proyecto comunitario, sin SLA) |
| URL base | `https://api.openf1.org/v1/` |
| Cobertura | 2023 en adelante |
| Autenticación | No requerida para datos históricos [verificar] |
| Límite de tasa | [completar con documentación vigente] |
| Términos de uso | [completar] |

## 2. Endpoints (completar con mediciones; anotar la carrera usada y enlazar el perfil en `evidence/`)
| Endpoint | Granularidad | Clave natural | Registros por carrera | Tamaño por carrera | Campos con nulos | Observaciones |
|---|---|---|---|---|---|---|
| meetings | | | | | | |
| sessions | | | | | | |
| drivers | | | | | | |
| laps | | | | | | |
| stints | | | | | | |
| pit | | | | | | |
| race_control | | | | | | |
| weather | | | | | | |

## 3. Diccionario por tabla Silver
Una sección por tabla: campo, tipo origen, tipo Silver, nulos permitidos, descripción, regla de calidad asociada.

## 4. Reglas de calidad
Confirmar o ajustar DQ-01 a DQ-06 de SPEC-003 con evidencia y fijar umbrales de aceptación (cuarentena tolerada por corrida).

## 5. Historial
| Versión | Fecha | Cambio |
|---|---|---|
| 0.0 | 29/11/2026 | Plantilla |
