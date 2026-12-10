"""Paso 0 de S3: corre s3_probe_notebook.py una vez en serverless y borra lo que creó.

Crea un volumen temporal y un notebook en la carpeta del usuario, y los elimina al terminar.

    python exploration/s3_probe.py --profile pitwall --report evidence/s3/paso0_autoloader.json
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
from datetime import timedelta
from pathlib import Path

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.catalog import VolumeType
from databricks.sdk.service.jobs import NotebookTask, SubmitTask
from databricks.sdk.service.workspace import ImportFormat, Language

VOLUME = "s3_probe_tmp"


def redact(text: str) -> str:
    """Quita correos y URL: la evidencia no lleva datos de la cuenta."""
    return re.sub(r"https?://\S+", "<url>", re.sub(r"[\w.+-]+@[\w.-]+", "<usuario>", text))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    w = WorkspaceClient(profile=args.profile)
    notebook = f"/Users/{w.current_user.me().user_name}/pitwall_s3_probe"
    source = Path(__file__).with_name("s3_probe_notebook.py").read_bytes()
    root = f"/Volumes/pitwall/bronze/{VOLUME}"
    w.volumes.create(
        catalog_name="pitwall", schema_name="bronze", name=VOLUME, volume_type=VolumeType.MANAGED
    )
    try:
        w.workspace.upload(
            notebook,
            io.BytesIO(source),
            format=ImportFormat.SOURCE,
            language=Language.PYTHON,
            overwrite=True,
        )
        waiter = w.jobs.submit(
            run_name="pitwall-s3-probe",
            tasks=[
                SubmitTask(
                    task_key="probe",
                    notebook_task=NotebookTask(
                        notebook_path=notebook, base_parameters={"probe_root": root}
                    ),
                    timeout_seconds=900,
                    # Un solo intento: el reintento automático de serverless mezcla resultados.
                    disable_auto_optimization=True,
                )
            ],
        )
        with contextlib.suppress(Exception):  # se espera FAILED: se rompe un stream a propósito
            waiter.result(timeout=timedelta(minutes=20))
        run = w.jobs.get_run(waiter.run_id)
        task = run.tasks[0]
        results = json.loads(w.files.download(f"{root}/results.json").contents.read())
        results["task"] = {
            "attempts": len(run.tasks),
            "result_state": task.state.result_state.value,
            "error": (w.jobs.get_run_output(task.run_id).error or "").strip()[:200],
        }
        report = redact(json.dumps(results, indent=2, ensure_ascii=False))
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(report + "\n", encoding="utf-8", newline="\n")
        print(report)
    finally:
        for what, remove in (
            ("notebook", lambda: w.workspace.delete(notebook)),
            ("volumen", lambda: w.volumes.delete(f"pitwall.bronze.{VOLUME}")),
        ):
            try:
                remove()
                print(f"borrado: {what}")
            except Exception as exc:
                print(f"NO se pudo borrar el {what}: {type(exc).__name__}")


if __name__ == "__main__":
    main()
