"""Corre las consultas archivadas de `evidence/s5/consultas/*.sql` y guarda su resultado al lado.

    python exploration/s5_consultas.py --profile pitwall               # todas
    python exploration/s5_consultas.py --profile pitwall relanzamiento  # sólo las nombradas

Cada `<nombre>.sql` es una consulta de sólo lectura sobre `pitwall.silver` y `pitwall.gold`. Escribe
`<nombre>.resultado.md` con la fecha, el SQL tal como se corrió y el resultado en una tabla, para
que una afirmación de la documentación se pueda volver a comprobar.
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

from databricks.sdk import WorkspaceClient
from s3_verify import query

FOLDER = Path(__file__).resolve().parents[1] / "evidence" / "s5" / "consultas"


def table(rows: list[dict]) -> str:
    if not rows:
        return "(sin filas)\n"
    head = list(rows[0])
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(str(r[c]) for c in head) + " |" for r in rows]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    parser.add_argument("names", nargs="*", help="nombres sin extensión; por defecto, todas")
    args = parser.parse_args()
    files = sorted(FOLDER.glob("*.sql"))
    if args.names:
        files = [f for f in files if f.stem in args.names]
    if not files:
        print("no hay consultas que correr")
        return 2
    w = WorkspaceClient(profile=args.profile)
    warehouse = next(iter(w.warehouses.list())).id
    for path in files:
        sql = path.read_text(encoding="utf-8")
        statement = "\n".join(
            line for line in sql.splitlines() if not line.lstrip().startswith("--")
        )
        rows = query(w, warehouse, statement.strip().rstrip(";"))
        stamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
        body = (
            f"# {path.stem}\n\nCorrida el {stamp}.\n\n{table(rows)}\n## SQL\n\n```sql\n{sql}```\n"
        )
        path.with_suffix(".resultado.md").write_text(body, encoding="utf-8")
        print(f"== {path.stem}\n{table(rows)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
