#!/usr/bin/env bash
# Ejecución equivalente al DAG, sin Airflow (misma secuencia de etapas).
set -euo pipefail
cd "$(dirname "$0")"
if [ -d .venv/Scripts ]; then BIN=.venv/Scripts; else BIN=.venv/bin; fi
PY=$BIN/python
export PYTHONUTF8=1   # en Windows, forzar UTF-8 en archivos y consola
mkdir -p data/warehouse   # la base DuckDB no se versiona; DuckDB no crea la carpeta
echo "== 1/4 Extracción (API Socrata IDEAM)"; $PY ingestion/extract_ideam.py --start "${START:-2024-01}" --end "${END:-2026-11}"
echo "== 2/4 dbt build";                       (cd dbt_project && ../$BIN/dbt build --profiles-dir .)
echo "== 3/4 Validación de calidad";           $PY quality/run_quality_checks.py
echo "== 4/4 Consultas y reporte";             $PY sql/run_queries.py && $PY reports/build_report.py
