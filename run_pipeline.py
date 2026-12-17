"""
Ejecuta el flujo completo en cualquier sistema operativo (Windows, macOS, Linux), con las mismas
4 etapas y en el mismo orden que el DAG de Airflow:

    1. extracción (API Socrata IDEAM)   ingestion/extract_ideam.py
    2. transformación (dbt build)       dbt_project/
    3. validación de calidad            quality/run_quality_checks.py
    4. consultas y tablero              sql/run_queries.py + reports/build_report.py

Uso (con el entorno virtual activado):
    python run_pipeline.py                     # todo
    python run_pipeline.py --desde dbt         # sin volver a llamar a la API
    python run_pipeline.py --start 2026-11 --end 2026-11
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable  # el Python del entorno virtual activo
ETAPAS = ["ingesta", "dbt", "calidad", "reporte"]


def correr(titulo: str, cmd: list[str], cwd: Path = ROOT) -> None:
    print(f"\n{'=' * 70}\n== {titulo}\n== $ {' '.join(cmd)}\n{'=' * 70}", flush=True)
    t0 = time.time()
    r = subprocess.run(cmd, cwd=cwd)
    if r.returncode != 0:
        print(f"\n!! La etapa '{titulo}' falló (código {r.returncode}). El flujo se detiene aquí.")
        sys.exit(r.returncode)
    print(f"-- OK en {time.time() - t0:.1f} s", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2024-01")
    ap.add_argument("--end", default="2026-11")
    ap.add_argument("--desde", choices=ETAPAS, default="ingesta", help="etapa desde la cual empezar")
    a = ap.parse_args()
    desde = ETAPAS.index(a.desde)
    (ROOT / "data" / "warehouse").mkdir(parents=True, exist_ok=True)

    if desde <= 0:
        correr("1/4 Extracción (API Socrata IDEAM)",
               [PY, "ingestion/extract_ideam.py", "--start", a.start, "--end", a.end])
    if desde <= 1:
        correr("2/4 Transformación y pruebas (dbt build)",
               [PY, "-m", "dbt.cli.main", "build", "--profiles-dir", "."], cwd=ROOT / "dbt_project")
    if desde <= 2:
        correr("3/4 Validación de calidad", [PY, "quality/run_quality_checks.py"])
    if desde <= 3:
        correr("4a/4 Consultas SQL", [PY, "sql/run_queries.py"])
        correr("4b/4 Tablero", [PY, "reports/build_report.py"])
    print(f"\nListo. Abre {ROOT / 'reports' / 'tablero_umbral.html'} en el navegador.")


if __name__ == "__main__":
    main()
