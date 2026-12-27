"""S6, Parte 1: Gold recalculado con el SQL nuevo frente a lo que midió S5 con los mismos datos.

Compara conteo y suma de hashes por tabla contra `evidence/s5/verificacion.json` (el segundo
recálculo de S5) antes y después de recalcular. Se espera que todo sea igual salvo `model_params`,
que suma las dos filas de temporadas de la cifra de pérdida. Recalcula con el warehouse, igual que
`s5_run_gold.py`.

    python exploration/s6_gold_vs_s5.py --profile pitwall
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from databricks.sdk import WorkspaceClient
from s3_verify import query
from s5_verify import snapshot

from pitwall.gold import TABLES, statement

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_CHANGES = {"model_params": 2}  # filas nuevas respecto de S5


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    args = parser.parse_args()

    s5 = json.loads((ROOT / "evidence/s5/verificacion.json").read_text(encoding="utf-8"))
    s5_snapshot = s5["recompute"]["second"]
    w = WorkspaceClient(profile=args.profile)
    warehouse = next(iter(w.warehouses.list())).id

    before = snapshot(w, warehouse)
    seconds = {}
    for table in TABLES:
        started = time.monotonic()
        query(w, warehouse, statement(table))
        seconds[table.name] = time.monotonic() - started
    after = snapshot(w, warehouse)

    lines = [
        "| Tabla | Filas S5 | Filas antes | Filas ahora | Hash antes = S5 | Hash ahora = S5 | s |",
        "|---|---|---|---|---|---|---|",
    ]
    ok = True
    for table in TABLES:
        name = table.name
        ref, was, now = s5_snapshot[name], before[name], after[name]
        extra = EXPECTED_CHANGES.get(name, 0)
        same_before = (was["rows"], was["hash"]) == (ref["rows"], ref["hash"])
        same_now = (now["rows"], now["hash"]) == (ref["rows"], ref["hash"])
        expected = now["rows"] == ref["rows"] + extra and (same_now or extra > 0)
        ok &= same_before and expected
        lines.append(
            f"| {name} | {ref['rows']} | {was['rows']} | {now['rows']} | "
            f"{'sí' if same_before else 'NO'} | "
            f"{'sí' if same_now else ('cambia (esperado)' if extra else 'NO')} | "
            f"{seconds[name]:.0f} |"
        )
    text = "\n".join(lines)
    print(text)
    print("TODO IGUAL SALVO LO ESPERADO" if ok else "HAY DIFERENCIAS")
    out = ROOT / "evidence/s6/gold_vs_s5.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text + "\n", encoding="utf-8", newline="\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
