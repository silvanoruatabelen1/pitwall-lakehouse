"""Serialización de lo extraído: de la respuesta JSON a JSON Lines gzip (SPEC-001 §4 paso 6).

Funciones puras. No modifican los datos: cada elemento de la lista que devuelve la API pasa a
una línea del archivo, con los mismos campos y valores.
"""

from __future__ import annotations

import gzip
import hashlib
import json


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_records(body: bytes) -> list[dict]:
    """Registros de una respuesta 200; ``ValueError`` si no es una lista de objetos JSON."""
    payload = json.loads(body)
    if not isinstance(payload, list) or not all(isinstance(item, dict) for item in payload):
        raise ValueError("la respuesta no es una lista de objetos JSON")
    return payload


def to_jsonl_gz(records: list[dict]) -> bytes:
    """JSON Lines comprimido. ``mtime=0`` evita que la fecha entre en la cabecera gzip: el
    mismo contenido da los mismos bytes."""
    lines = (json.dumps(record, ensure_ascii=False, separators=(",", ":")) for record in records)
    return gzip.compress(("\n".join(lines) + "\n").encode("utf-8"), compresslevel=9, mtime=0)


def from_jsonl_gz(data: bytes) -> list[dict]:
    text = gzip.decompress(data).decode("utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]
