"""Ejecuta el SQL de Gold por el SQL warehouse, en orden (S5; la orquestación es de S6).

    python exploration/s5_run_gold.py --profile pitwall            # todas las tablas
    python exploration/s5_run_gold.py --profile pitwall --only fct_pit_loss agg_pit_loss

Cada archivo de `sql/gold/` es una sola sentencia `CREATE OR REPLACE TABLE`. Imprime el tiempo de
cada una y la cantidad de filas resultante. No toca el bundle ni el job.
"""

from __future__ import annotations

import argparse
import sys
import time

from databricks.sdk import WorkspaceClient
from s3_verify import query

from pitwall.gold import TABLES, statement


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--only", nargs="*", help="sólo estas tablas, en el orden del módulo")
    args = parser.parse_args()

    w = WorkspaceClient(profile=args.profile)
    warehouse = next(iter(w.warehouses.list())).id
    unknown = set(args.only or ()) - {t.name for t in TABLES}
    if unknown:
        print(f"tablas desconocidas: {sorted(unknown)}")
        return 2
    for table in TABLES:
        if args.only and table.name not in args.only:
            continue
        started = time.monotonic()
        query(w, warehouse, statement(table))
        rows = query(w, warehouse, f"SELECT count(*) AS n FROM pitwall.gold.{table.name}")[0]["n"]
        print(f"{table.name}: {rows} filas en {time.monotonic() - started:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
