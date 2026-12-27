"""S6, prueba A: foto de Gold (fila por fila) y de Silver (conteos y hash) de una corrida.

`save` guarda cada tabla de Gold completa, con los tipos de sus columnas, y de cada tabla de Silver
(y de su cuarentena) el conteo y la suma de hashes de las columnas de negocio, sin las de linaje
(las que empiezan con `_`). `compare` vuelve a sacar la foto y la compara con la guardada:

- Gold, fila por fila por clave: exacto en textos, enteros, fechas y booleanos; con tolerancia
  absoluta de 1e-6 en decimales. Informa qué columnas coinciden exacto y cuáles sólo por tolerancia.
- `model_params` frente a S5: la suma de hashes de las filas que ya existían en S5 tiene que dar la
  de `evidence/s5/verificacion.json`; las demás son las filas nuevas.
- Silver: conteo y hash de negocio por tabla.

    python exploration/s6_snapshot.py save --profile pitwall --out RUTA/antes.json
    python exploration/s6_snapshot.py compare --profile pitwall --before RUTA/antes.json

Corre contra el warehouse (sólo lectura). La foto tiene datos: no va al repositorio.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementState
from s3_verify import query

from pitwall.bronze import ENDPOINTS
from pitwall.gold import TABLES
from pitwall.silver import SPECS

ROOT = Path(__file__).resolve().parents[1]
PAGE = 10_000
TOLERANCE = 1e-6
DECIMAL_TYPES = {"DOUBLE", "FLOAT", "DECIMAL"}
# Las filas que S6 suma a model_params respecto de S5 (SPEC-003 §4).
NEW_PARAMS = ("pit_loss_first_season", "pit_loss_last_season")


def fetch(w: WorkspaceClient, warehouse: str, sql: str) -> tuple[list[tuple[str, str]], list[list]]:
    """Columnas con su tipo y todas las filas (el resultado llega en trozos)."""
    response = w.statement_execution.execute_statement(
        statement=sql, warehouse_id=warehouse, wait_timeout="50s"
    )
    while response.status.state in (StatementState.PENDING, StatementState.RUNNING):
        time.sleep(2)
        response = w.statement_execution.get_statement(response.statement_id)
    if response.status.state != StatementState.SUCCEEDED:
        raise RuntimeError(f"consulta fallida: {response.status.error.message[:300]}")
    columns = [(c.name, str(c.type_name.value)) for c in response.manifest.schema.columns]
    rows = list(response.result.data_array or [])
    chunk = response.result
    while chunk.next_chunk_index is not None:
        chunk = w.statement_execution.get_statement_result_chunk_n(
            response.statement_id, chunk.next_chunk_index
        )
        rows += chunk.data_array or []
    return columns, rows


def gold_table(w, warehouse, table) -> dict:
    order = ", ".join(table.keys)
    columns: list[tuple[str, str]] = []
    rows: list[list] = []
    offset = 0
    while True:
        sql = (
            f"SELECT * FROM pitwall.gold.{table.name} ORDER BY {order} LIMIT {PAGE} OFFSET {offset}"
        )
        columns, page = fetch(w, warehouse, sql)
        rows += page
        if len(page) < PAGE:
            return {"keys": list(table.keys), "columns": columns, "rows": rows}
        offset += PAGE


def business_columns(w, warehouse, name: str) -> list[str]:
    """Columnas de una tabla de Silver sin las de linaje y proceso (las que empiezan con `_`)."""
    return [
        r["column_name"]
        for r in query(
            w,
            warehouse,
            "SELECT column_name FROM pitwall.information_schema.columns "
            f"WHERE table_schema = 'silver' AND table_name = '{name}' "
            "AND NOT startswith(column_name, '_') ORDER BY ordinal_position",
        )
    ]


def row_hash(columns: list[str]) -> str:
    return (
        "CAST(sum(CAST(xxhash64("
        + ", ".join(f"`{c}`" for c in columns)
        + ") AS DECIMAL(38, 0))) AS STRING)"
    )


def silver_counts(w, warehouse) -> dict[str, dict]:
    result = {}
    for spec in SPECS:
        for name in (spec.name, f"{spec.name}_quarantine"):
            columns = business_columns(w, warehouse, name)
            row = query(
                w,
                warehouse,
                f"SELECT count(*) AS n, {row_hash(columns)} AS h FROM pitwall.silver.{name}",
            )[0]
            result[name] = {"rows": int(row["n"]), "hash": row["h"], "columns": len(columns)}
    return result


def silver_sessions(w, warehouse) -> dict[str, dict[str, list]]:
    """Por tabla de Silver con `session_key`: filas y hash de negocio de cada sesión."""
    result = {}
    for spec in SPECS:
        columns = business_columns(w, warehouse, spec.name)
        if "session_key" not in columns:
            continue
        rows = query(
            w,
            warehouse,
            f"SELECT session_key, count(*) AS n, {row_hash(columns)} AS h "
            f"FROM pitwall.silver.{spec.name} GROUP BY session_key",
        )
        result[spec.name] = {r["session_key"]: [int(r["n"]), r["h"]] for r in rows}
    return result


def bronze_files(w, warehouse) -> dict[str, dict[str, int]]:
    """Por endpoint de Bronze: filas de cada archivo de origen."""
    return {
        endpoint: {
            r["f"]: int(r["n"])
            for r in query(
                w,
                warehouse,
                f"SELECT _source_file AS f, count(*) AS n FROM pitwall.bronze.{endpoint} "
                "GROUP BY _source_file",
            )
        }
        for endpoint in ENDPOINTS
    }


def take(w, warehouse) -> dict:
    return {
        "gold": {t.name: gold_table(w, warehouse, t) for t in TABLES},
        "silver": silver_counts(w, warehouse),
        "silver_sessions": silver_sessions(w, warehouse),
        "bronze_files": bronze_files(w, warehouse),
    }


def compare_gold(before: dict, after: dict) -> dict:
    """Fila por fila por clave. Por columna: celdas idénticas, celdas distintas que entran en la
    tolerancia (sólo decimales) y celdas distintas fuera de ella."""
    names = [n for n, _ in before["columns"]]
    types = dict(before["columns"])
    key_at = [names.index(k) for k in before["keys"]]

    def index(table):
        return {tuple(row[i] for i in key_at): row for row in table["rows"]}

    old, new = index(before), index(after)
    report = {
        "rows_before": len(old),
        "rows_after": len(new),
        "only_before": len(old.keys() - new.keys()),
        "only_after": len(new.keys() - old.keys()),
        "same_columns": names == [n for n, _ in after["columns"]],
        "columns": {},
    }
    for i, name in enumerate(names):
        decimal = types[name] in DECIMAL_TYPES
        exact = tolerance = outside = 0
        for key in old.keys() & new.keys():
            a, b = old[key][i], new[key][i]
            if a == b:
                exact += 1
            elif (
                decimal
                and a is not None
                and b is not None
                and abs(float(a) - float(b)) <= TOLERANCE
            ):
                tolerance += 1
            else:
                outside += 1
        report["columns"][name] = {
            "type": types[name],
            "exact": exact,
            "tolerance": tolerance,
            "outside": outside,
        }
    return report


def compare_bronze(before: dict, after: dict) -> dict:
    """Archivos de Bronze que aparecieron (con sus filas), desaparecieron o cambiaron de filas."""
    report = {}
    for endpoint, now in after.items():
        was = before.get(endpoint, {})
        report[endpoint] = {
            "new": {f: n for f, n in now.items() if f not in was},
            "gone": sorted(f for f in was if f not in now),
            "changed": sorted(f for f, n in now.items() if f in was and was[f] != n),
        }
    return report


def compare_sessions(before: dict, after: dict) -> list[dict]:
    """Sesiones de Silver cuyas filas o hash de negocio cambiaron, aparecieron o se fueron."""
    changes = []
    for table, now in after.items():
        was = before.get(table, {})
        for key in sorted(set(now) | set(was)):
            if was.get(key) != now.get(key):
                changes.append(
                    {
                        "table": table,
                        "session_key": key,
                        "before": was.get(key),
                        "after": now.get(key),
                    }
                )
    return changes


def verdict(report: dict) -> str:
    cols = report["columns"].values()
    if (
        report["only_before"]
        or report["only_after"]
        or not report["same_columns"]
        or any(c["outside"] for c in cols)
    ):
        return "DIFIERE"
    return "por tolerancia" if any(c["tolerance"] for c in cols) else "idéntica"


def params_against_s5(w, warehouse) -> dict:
    s5 = json.loads((ROOT / "evidence/s5/verificacion.json").read_text(encoding="utf-8"))
    ref = s5["recompute"]["second"]["model_params"]
    excluded = ", ".join(f"'{n}'" for n in NEW_PARAMS)
    row = query(
        w,
        warehouse,
        "SELECT count(*) AS n, CAST(sum(CAST(xxhash64(*) AS DECIMAL(38, 0))) AS STRING) AS h "
        f"FROM pitwall.gold.model_params WHERE name NOT IN ({excluded})",
    )[0]
    new = query(
        w, warehouse, f"SELECT name FROM pitwall.gold.model_params WHERE name IN ({excluded})"
    )
    return {
        "s5": ref,
        "old_rows_now": {"rows": int(row["n"]), "hash": row["h"]},
        "same_as_s5": (int(row["n"]), row["h"]) == (ref["rows"], ref["hash"]),
        "new_rows": sorted(r["name"] for r in new),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    save = sub.add_parser("save")
    save.add_argument("--out", required=True)
    cmp_ = sub.add_parser("compare")
    cmp_.add_argument("--before", required=True)
    cmp_.add_argument("--out", help="JSON con el resultado de la comparación")
    for p in (save, cmp_):
        p.add_argument("--profile", required=True)
    args = parser.parse_args()

    w = WorkspaceClient(profile=args.profile)
    warehouse = next(iter(w.warehouses.list())).id
    shot = take(w, warehouse)
    if args.command == "save":
        Path(args.out).write_text(json.dumps(shot), encoding="utf-8")
        for name, t in shot["gold"].items():
            print(f"gold   {name:22} {len(t['rows']):>7} filas, {len(t['columns'])} columnas")
        for name, s in shot["silver"].items():
            print(f"silver {name:22} {s['rows']:>7} filas")
        for endpoint, files in shot["bronze_files"].items():
            print(f"bronze {endpoint:13} {sum(files.values()):>7} filas en {len(files)} archivos")
        return 0

    before = json.loads(Path(args.before).read_text(encoding="utf-8"))
    result = {"gold": {}, "silver": {}, "params_vs_s5": params_against_s5(w, warehouse)}
    ok = True
    for name, table in shot["gold"].items():
        result["gold"][name] = compare_gold(before["gold"][name], table)
        print(f"gold   {name:22} {verdict(result['gold'][name])}")
        ok &= verdict(result["gold"][name]) != "DIFIERE"
    for name, now in shot["silver"].items():
        was = before["silver"][name]
        same = (was["rows"], was["hash"]) == (now["rows"], now["hash"])
        result["silver"][name] = {"before": was, "after": now, "same": same}
        print(
            f"silver {name:22} {was['rows']:>6} -> {now['rows']:>6} "
            f"{'igual' if same else 'DIFIERE'}"
        )
        ok &= same
    if "bronze_files" in before:
        result["bronze"] = compare_bronze(before["bronze_files"], shot["bronze_files"])
        for endpoint, r in result["bronze"].items():
            added = sum(r["new"].values())
            print(
                f"bronze {endpoint:13} archivos nuevos {len(r['new'])} (+{added} filas) | "
                f"desaparecidos {len(r['gone'])} | con otras filas {len(r['changed'])}"
            )
            ok &= not r["gone"] and not r["changed"]
    if "silver_sessions" in before:
        result["silver_sessions"] = compare_sessions(
            before["silver_sessions"], shot["silver_sessions"]
        )
        print("silver: sesiones con cambios:", len(result["silver_sessions"]))
        for c in result["silver_sessions"]:
            print("   ", c["table"], c["session_key"], c["before"], "->", c["after"])
    print("model_params, filas previas frente a S5:", result["params_vs_s5"])
    if args.out:
        Path(args.out).write_text(json.dumps(result, indent=1), encoding="utf-8")
    return 0 if ok and result["params_vs_s5"]["same_as_s5"] else 1


if __name__ == "__main__":
    sys.exit(main())
