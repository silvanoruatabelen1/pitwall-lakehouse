# ADR-002: Catálogo `pitwall`, un esquema por capa y volumen administrado

**Fecha:** 2026-12-04 · **Estado:** propuesta

Documenta la configuración inicial que se hizo a mano en Databricks el 30/11/2026, única excepción a "todo como código" (CLAUDE.md, RNF-02 de SPEC-000). Se redacta después del hecho: las alternativas y sus motivos se reconstruyeron al escribirlo y deben validarse antes de aceptar la decisión.

## Contexto
- Free Edition ofrece Unity Catalog con acceso por tres niveles (catálogo, esquema, objeto) y un único tipo de cómputo, serverless.
- El proyecto aplica la arquitectura medallón: datos crudos, Bronze, Silver y Gold. SPEC-003 fija los esquemas `pitwall.bronze`, `pitwall.silver` y `pitwall.gold`, y CLAUDE.md la ruta de aterrizaje `/Volumes/pitwall/raw/landing/`.
- Un asset bundle se despliega sobre un catálogo que ya existe. CA-S1 de SPEC-000 pide que un tercero reproduzca el proyecto en su propio workspace.

## Decisión
1. Un único catálogo, `pitwall`, con un esquema por capa: `raw`, `bronze`, `silver` y `gold`.
2. Un volumen **administrado** (`MANAGED`), `pitwall.raw.landing`, como zona de aterrizaje de los archivos de la extracción.
3. La creación inicial se hizo a mano con SQL en el editor de la interfaz. Es lo único que no está definido como código.

La captura del catálogo muestra además los esquemas `default` e `information_schema`. No están en las sentencias archivadas y no se usan.

### Qué evidencia respalda esto
| Hecho | Evidencia | Límite |
|---|---|---|
| Existen el catálogo y seis esquemas, con fecha de creación del 30/11/2026 (08:42 y 08:44) | [s0-01](../../evidence/s0-01-catalogo-esquemas.png), [s0-02](../../evidence/s0-02-show-schemas.png) | No muestran las sentencias que los crearon ni los permisos |
| Existe el volumen `landing`, tipo `MANAGED` | [s0-03](../../evidence/s0-03-volumen-landing.png) | Se ve `CREATE VOLUME IF NOT EXISTS`, así que no prueba que se haya creado en esa ejecución. No muestra su contenido |

Las sentencias que crearon el catálogo y los esquemas no están archivadas. Equivalente idempotente, **reconstruido para reproducir y no el texto ejecutado**:

```sql
CREATE CATALOG IF NOT EXISTS pitwall;
CREATE SCHEMA IF NOT EXISTS pitwall.raw;
CREATE SCHEMA IF NOT EXISTS pitwall.bronze;
CREATE SCHEMA IF NOT EXISTS pitwall.silver;
CREATE SCHEMA IF NOT EXISTS pitwall.gold;
CREATE VOLUME IF NOT EXISTS pitwall.raw.landing;
```

## Alternativas consideradas
- **Un catálogo por capa** (`pitwall_bronze`, `pitwall_silver`…). Permite permisos más finos por capa, pero multiplica los objetos y no aporta nada con un solo usuario. Se descartó por tamaño del proyecto, no por una limitación.
- **Usar el catálogo por defecto del workspace.** Es lo más corto, pero los nombres dependerían del workspace y de otros objetos ajenos al proyecto, y un tercero no podría reproducirlo con los mismos nombres (CA-S1).
- **Volumen externo.** Exige configurar una ubicación externa sobre almacenamiento propio. No se evaluó en Free Edition; el administrado no requiere configurar nada.
- **Crear también el catálogo desde el bundle.** Un bundle necesita un catálogo existente donde desplegar. No se verificó qué recursos de Unity Catalog puede declarar un bundle en Free Edition.

## Consecuencias
- La excepción manual queda acotada a este ADR: catálogo, esquemas y volumen. Todo lo demás (jobs, pipelines, tablas) va como código.
- Falta archivar el SQL de creación como código (por ejemplo en `sql/`): hoy un tercero depende de este ADR para recrearlo. Pendiente.
- En S6 conviene evaluar si los esquemas y el volumen pueden declararse en el bundle, dejando a mano sólo el catálogo. No verificado.
- El volumen administrado queda atado al almacenamiento del catálogo: el contenido se borra con el volumen.
- Los permisos no se configuraron ni se verificaron; RNF-04 pide permisos mínimos sobre catálogo y volumen y sigue pendiente.
