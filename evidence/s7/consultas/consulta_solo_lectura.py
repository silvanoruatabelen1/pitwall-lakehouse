"""Corre UN `SELECT` por el SQL warehouse y vuelca el resultado a un JSON.

Uso: `python consulta_solo_lectura.py <warehouse_id> <archivo.sql> <salida.json>`. Usa el perfil
`pitwall` de la CLI de Databricks. **Rechaza** todo lo que no sea un `SELECT` o un `WITH` sin
sentencias de escritura, así que no puede crear ni modificar nada.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time

PROFILE = "pitwall"
PROHIBIDAS = re.compile(
    r"\b(create|insert|update|delete|drop|alter|merge|replace|grant|truncate|copy|optimize|vacuum"
    r"|call|set|use)\b",
    re.I,
)


def _cli(*args: str) -> dict:
    out = subprocess.run(
        ["databricks", *args, "-p", PROFILE], capture_output=True, text=True, encoding="utf-8"
    )
    if out.returncode:
        raise SystemExit(out.stderr[:500])
    return json.loads(out.stdout) if out.stdout.strip() else {}


def run(sql: str, warehouse: str, timeout: int = 50) -> tuple[list[str], list[list]]:
    texto = sql.strip().rstrip(";")
    sin_literales = re.sub(r"'[^']*'", "''", re.sub(r"--[^\n]*", "", texto))
    if not re.match(r"^(select|with)\b", texto, re.I) or PROHIBIDAS.search(sin_literales):
        raise SystemExit("rechazada: no es un SELECT puro")
    cuerpo = {
        "warehouse_id": warehouse,
        "statement": texto,
        "wait_timeout": f"{timeout}s",
        "format": "JSON_ARRAY",
        "disposition": "INLINE",
        "on_wait_timeout": "CONTINUE",
    }
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(cuerpo, f)
        ruta = f.name
    try:
        r = _cli("api", "post", "/api/2.0/sql/statements", "--json", "@" + ruta)
    finally:
        os.unlink(ruta)
    sid = r["statement_id"]
    while r["status"]["state"] in ("PENDING", "RUNNING"):
        time.sleep(3)
        r = _cli("api", "get", f"/api/2.0/sql/statements/{sid}")
    if r["status"]["state"] != "SUCCEEDED":
        raise SystemExit(json.dumps(r["status"])[:600])
    columnas = [c["name"] for c in r["manifest"]["schema"]["columns"]]
    filas = r.get("result", {}).get("data_array", [])
    for i in range(1, r["manifest"].get("total_chunk_count", 1)):
        filas += _cli("api", "get", f"/api/2.0/sql/statements/{sid}/result/chunks/{i}").get(
            "data_array", []
        )
    return columnas, filas


if __name__ == "__main__":
    wh, archivo, salida = sys.argv[1:4]
    with open(archivo, encoding="utf-8") as f:
        cols, rows = run(f.read(), wh)
    with open(salida, "w", encoding="utf-8") as f:
        json.dump({"cols": cols, "rows": rows}, f)
    print(len(rows), "filas;", cols)
